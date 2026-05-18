"""
Daily sanity check on the model's prediction distribution.

Reads the latest batter-hit prediction file and verifies the day's model
probabilities are inside reasonable bounds versus a 30-day rolling baseline.
Designed to catch silent regressions like the 2026-05-01 incident, when the
day's avg model probability fell to 26% against a 61.5% actual hit rate
(a 35.5-point miss across an entire slate).

Checks performed (gated on >= MIN_ROWS predictions in the slate):
  * CRITICAL: median model probability outside MEDIAN_BAND (default 0.40-0.70)
  * CRITICAL: avg model probability deviates more than MAX_DEVIATION_PCT
    points from the 30-day rolling average of avg-prob
  * WARN: std of model probability below MIN_STD (collapsed distribution)
  * WARN: more than HIGH_MISSING_RATIO of rows missing the probability column

Writes:
  reports/latest_prediction_distribution_check.{csv,md}
  dashboard_alerts row (dedupe_key prediction_distribution_<date>) when not PASS

Usage:
  python scripts/check_prediction_distribution.py
  python scripts/check_prediction_distribution.py --date 2026-05-17
  python scripts/check_prediction_distribution.py --strict   # exit non-zero on FAIL
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT_BOOTSTRAP = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT_BOOTSTRAP) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT_BOOTSTRAP))

from backend.project_paths import REPORTS_PATH

# Thresholds (override via CLI)
DEFAULT_PROBABILITY_COLUMN = "calibrated_hit_probability_pct"
FALLBACK_PROBABILITY_COLUMNS = (
    "blended_hit_probability_pct",
    "global_calibrated_hit_probability_pct",
    "raw_hit_probability_pct",
    "model_probability",
)
MIN_ROWS = 30
MEDIAN_BAND_LOW_PCT = 40.0
MEDIAN_BAND_HIGH_PCT = 70.0
MAX_DEVIATION_PCT = 10.0
MIN_STD_PCT = 3.0
HIGH_MISSING_RATIO = 0.10
ROLLING_WINDOW_DAYS = 30

DATE_PATTERN = re.compile(r"batter_hit_predictions_with_odds_(\d{4}-\d{2}-\d{2})\.csv$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="YYYY-MM-DD slate to check (default: today).")
    parser.add_argument(
        "--probability-column",
        default=DEFAULT_PROBABILITY_COLUMN,
        help=f"Probability column to check (default: {DEFAULT_PROBABILITY_COLUMN}).",
    )
    parser.add_argument("--min-rows", type=int, default=MIN_ROWS)
    parser.add_argument("--median-low-pct", type=float, default=MEDIAN_BAND_LOW_PCT)
    parser.add_argument("--median-high-pct", type=float, default=MEDIAN_BAND_HIGH_PCT)
    parser.add_argument("--max-deviation-pct", type=float, default=MAX_DEVIATION_PCT)
    parser.add_argument("--min-std-pct", type=float, default=MIN_STD_PCT)
    parser.add_argument("--high-missing-ratio", type=float, default=HIGH_MISSING_RATIO)
    parser.add_argument("--rolling-window-days", type=int, default=ROLLING_WINDOW_DAYS)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when status is FAIL (used to gate the daily pipeline).",
    )
    parser.add_argument(
        "--no-alert",
        action="store_true",
        help="Skip writing a dashboard_alerts row. Reports are still written.",
    )
    return parser.parse_args()


def resolve_today() -> str:
    return date.today().strftime("%Y-%m-%d")


def load_today_predictions(target_date: str) -> tuple[pd.DataFrame, Path]:
    candidates = [
        REPORTS_PATH / f"batter_hit_predictions_with_odds_{target_date}.csv",
        REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
    ]
    for path in candidates:
        if path.exists():
            try:
                df = pd.read_csv(path)
            except pd.errors.EmptyDataError:
                df = pd.DataFrame()
            return df, path
    return pd.DataFrame(), candidates[0]


def pick_probability_column(df: pd.DataFrame, preferred: str) -> str | None:
    if preferred in df.columns and df[preferred].notna().any():
        return preferred
    for column in FALLBACK_PROBABILITY_COLUMNS:
        if column in df.columns and df[column].notna().any():
            return column
    return None


def historical_avg_prob_by_date(probability_column: str, window_days: int, exclude_date: str) -> pd.DataFrame:
    """
    Scans historical predictions_with_odds CSVs and computes per-date mean
    probability so we can build a rolling baseline.
    """
    history_rows: list[dict[str, float | str]] = []
    pattern = "batter_hit_predictions_with_odds_*.csv"
    for path in sorted(REPORTS_PATH.glob(pattern)):
        match = DATE_PATTERN.search(path.name)
        if not match:
            continue
        file_date = match.group(1)
        if file_date == exclude_date:
            continue
        try:
            df = pd.read_csv(path, usecols=lambda col: col == probability_column)
        except (ValueError, pd.errors.EmptyDataError):
            continue
        if probability_column not in df.columns or df.empty:
            continue
        series = pd.to_numeric(df[probability_column], errors="coerce").dropna()
        if series.empty:
            continue
        history_rows.append(
            {
                "game_date": file_date,
                "rows": int(len(series)),
                "avg_probability_pct": float(series.mean()),
            }
        )

    history_df = pd.DataFrame(history_rows)
    if history_df.empty:
        return history_df
    history_df["game_date"] = pd.to_datetime(history_df["game_date"], errors="coerce")
    history_df = history_df.dropna(subset=["game_date"]).sort_values("game_date")
    return history_df.tail(window_days).reset_index(drop=True)


def compute_checks(
    df: pd.DataFrame,
    *,
    target_date: str,
    probability_column: str,
    min_rows: int,
    median_low_pct: float,
    median_high_pct: float,
    max_deviation_pct: float,
    min_std_pct: float,
    high_missing_ratio: float,
    rolling_window_days: int,
) -> dict:
    checks: list[dict] = []
    metrics: dict[str, float | int | str] = {
        "target_date": target_date,
        "probability_column": probability_column,
        "rows_total": int(len(df)),
    }

    if len(df) == 0:
        checks.append(
            {
                "name": "predictions_present",
                "status": "FAIL",
                "severity": "critical",
                "message": "No prediction rows found.",
            }
        )
        return {"checks": checks, "metrics": metrics, "status": "FAIL"}

    if probability_column not in df.columns:
        checks.append(
            {
                "name": "probability_column_present",
                "status": "FAIL",
                "severity": "critical",
                "message": f"Column not found: {probability_column}.",
            }
        )
        return {"checks": checks, "metrics": metrics, "status": "FAIL"}

    series_raw = df[probability_column]
    series = pd.to_numeric(series_raw, errors="coerce").dropna()
    rows_with_value = int(series.shape[0])
    missing_ratio = 0.0 if len(series_raw) == 0 else 1.0 - rows_with_value / len(series_raw)
    metrics["rows_with_probability"] = rows_with_value
    metrics["missing_ratio"] = round(float(missing_ratio), 4)

    if rows_with_value < min_rows:
        checks.append(
            {
                "name": "minimum_rows",
                "status": "SKIP",
                "severity": "info",
                "message": f"Only {rows_with_value} rows with {probability_column} (<{min_rows}); skipping distribution checks.",
            }
        )
        return {"checks": checks, "metrics": metrics, "status": "PASS"}

    median_pct = float(series.median())
    mean_pct = float(series.mean())
    std_pct = float(series.std(ddof=1)) if rows_with_value >= 2 else 0.0
    metrics["median_pct"] = round(median_pct, 3)
    metrics["mean_pct"] = round(mean_pct, 3)
    metrics["std_pct"] = round(std_pct, 3)

    # Check 1: median band
    if median_low_pct <= median_pct <= median_high_pct:
        checks.append(
            {
                "name": "median_band",
                "status": "PASS",
                "severity": "info",
                "message": f"median={median_pct:.2f}% in [{median_low_pct}, {median_high_pct}].",
            }
        )
    else:
        checks.append(
            {
                "name": "median_band",
                "status": "FAIL",
                "severity": "critical",
                "message": (
                    f"median={median_pct:.2f}% outside [{median_low_pct}, {median_high_pct}]. "
                    "Likely a stale feature snapshot or wrong model artifact loaded."
                ),
            }
        )

    # Check 2: standard deviation
    if std_pct >= min_std_pct:
        checks.append(
            {
                "name": "std_floor",
                "status": "PASS",
                "severity": "info",
                "message": f"std={std_pct:.2f}% >= {min_std_pct}.",
            }
        )
    else:
        checks.append(
            {
                "name": "std_floor",
                "status": "WARN",
                "severity": "warning",
                "message": f"std={std_pct:.2f}% < {min_std_pct}; distribution may be collapsed.",
            }
        )

    # Check 3: missing values
    if missing_ratio <= high_missing_ratio:
        checks.append(
            {
                "name": "missing_ratio",
                "status": "PASS",
                "severity": "info",
                "message": f"missing_ratio={missing_ratio:.2%} <= {high_missing_ratio:.0%}.",
            }
        )
    else:
        checks.append(
            {
                "name": "missing_ratio",
                "status": "WARN",
                "severity": "warning",
                "message": f"missing_ratio={missing_ratio:.2%} > {high_missing_ratio:.0%}; many rows lack {probability_column}.",
            }
        )

    # Check 4: rolling baseline deviation
    history_df = historical_avg_prob_by_date(probability_column, rolling_window_days, target_date)
    metrics["rolling_window_days_observed"] = int(len(history_df))
    if history_df.empty:
        checks.append(
            {
                "name": "rolling_deviation",
                "status": "SKIP",
                "severity": "info",
                "message": "No historical predictions found to compute a rolling baseline.",
            }
        )
    else:
        rolling_avg = float(history_df["avg_probability_pct"].mean())
        deviation = abs(mean_pct - rolling_avg)
        metrics["rolling_avg_pct"] = round(rolling_avg, 3)
        metrics["mean_vs_rolling_deviation_pct"] = round(deviation, 3)
        if deviation <= max_deviation_pct:
            checks.append(
                {
                    "name": "rolling_deviation",
                    "status": "PASS",
                    "severity": "info",
                    "message": (
                        f"today_mean={mean_pct:.2f}% vs {len(history_df)}-day rolling={rolling_avg:.2f}% "
                        f"(|deviation|={deviation:.2f} <= {max_deviation_pct})."
                    ),
                }
            )
        else:
            checks.append(
                {
                    "name": "rolling_deviation",
                    "status": "FAIL",
                    "severity": "critical",
                    "message": (
                        f"today_mean={mean_pct:.2f}% vs {len(history_df)}-day rolling={rolling_avg:.2f}% "
                        f"|deviation|={deviation:.2f} > {max_deviation_pct}. Investigate features / model load."
                    ),
                }
            )

    if any(check["status"] == "FAIL" for check in checks):
        status = "FAIL"
    elif any(check["status"] == "WARN" for check in checks):
        status = "WARN"
    else:
        status = "PASS"

    return {"checks": checks, "metrics": metrics, "status": status}


def write_reports(result: dict) -> tuple[Path, Path]:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    csv_path = REPORTS_PATH / "latest_prediction_distribution_check.csv"
    md_path = REPORTS_PATH / "latest_prediction_distribution_check.md"

    checks_df = pd.DataFrame(result["checks"])
    checks_df.to_csv(csv_path, index=False)

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    metrics = result["metrics"]
    lines = [
        "# Prediction Distribution Check",
        "",
        f"- Generated at: `{generated_at}`",
        f"- Target date: `{metrics.get('target_date')}`",
        f"- Probability column: `{metrics.get('probability_column')}`",
        f"- Overall status: **{result['status']}**",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
    ]
    for key, value in metrics.items():
        lines.append(f"| {key} | {value} |")
    lines.extend(
        [
            "",
            "## Checks",
            "",
            "| Check | Status | Severity | Message |",
            "| --- | --- | --- | --- |",
        ]
    )
    for check in result["checks"]:
        lines.append(
            "| {name} | {status} | {severity} | {message} |".format(
                name=check.get("name", ""),
                status=check.get("status", ""),
                severity=check.get("severity", ""),
                message=str(check.get("message", "")).replace("|", "\\|"),
            )
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return csv_path, md_path


def emit_dashboard_alert(result: dict) -> None:
    """
    Best-effort: writes one dedupe-keyed alert per (date, status) so reruns
    update the same row instead of stacking. Never raises; alert is a nice-to-have.
    """
    if result["status"] == "PASS":
        return

    metrics = result["metrics"]
    target_date = metrics.get("target_date", "unknown")
    severity = "critical" if result["status"] == "FAIL" else "warning"
    failed = [check for check in result["checks"] if check["status"] in ("FAIL", "WARN")]
    title = f"Prediction distribution: {result['status']} ({target_date})"
    body_lines = [check["message"] for check in failed]
    body = "\n".join(body_lines) if body_lines else "Distribution checks did not pass."

    try:
        from backend.dashboard_store import upsert_dashboard_alert  # local import for safety
    except Exception as exc:  # noqa: BLE001
        print(f"  could not import dashboard_store ({exc}); skipping alert write.")
        return

    try:
        upsert_dashboard_alert(
            alert_id=f"prediction_distribution_{target_date}_{uuid.uuid4().hex[:8]}",
            dedupe_key=f"prediction_distribution_{target_date}",
            alert_type="prediction_distribution",
            severity=severity,
            title=title,
            body=body,
            details=json.dumps({"metrics": metrics, "checks": failed}, default=str),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  could not upsert dashboard alert ({exc}); continuing.")


def main() -> int:
    args = parse_args()
    target_date = args.date or resolve_today()

    df, source_path = load_today_predictions(target_date)
    print(f"Distribution check for {target_date}")
    print(f"  source: {source_path}")
    print(f"  rows  : {len(df)}")

    probability_column = pick_probability_column(df, args.probability_column)
    if probability_column is None and len(df) > 0:
        print(
            "  WARNING: no usable probability column. "
            f"Tried: {[args.probability_column, *FALLBACK_PROBABILITY_COLUMNS]}"
        )
        probability_column = args.probability_column

    result = compute_checks(
        df,
        target_date=target_date,
        probability_column=probability_column or args.probability_column,
        min_rows=args.min_rows,
        median_low_pct=args.median_low_pct,
        median_high_pct=args.median_high_pct,
        max_deviation_pct=args.max_deviation_pct,
        min_std_pct=args.min_std_pct,
        high_missing_ratio=args.high_missing_ratio,
        rolling_window_days=args.rolling_window_days,
    )

    csv_path, md_path = write_reports(result)
    print(f"  wrote {csv_path}")
    print(f"  wrote {md_path}")

    print(f"\nOverall: {result['status']}")
    for check in result["checks"]:
        print(f"  [{check['status']:4s}] {check['name']:24s} - {check['message']}")

    if not args.no_alert:
        emit_dashboard_alert(result)

    if args.strict and result["status"] == "FAIL":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
