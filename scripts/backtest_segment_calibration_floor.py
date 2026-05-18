"""
Compare the live impact of two segment-calibration min_rows floors on the
22-day evaluation window.

For each historical prediction-with-odds CSV in the window, re-apply the
existing segment_calibration_map.csv at multiple floor values, then re-evaluate
which rows would have cleared the production pick gates and what the realized
hit rate / unit profit / ROI would have been versus the settled-results CSVs.

This validates the change of the production floor from 75 to 500 against real
historical data, without regenerating the map or touching the trained model.

Usage:
    python scripts/backtest_segment_calibration_floor.py
    python scripts/backtest_segment_calibration_floor.py --floors 75,250,500,1000
    python scripts/backtest_segment_calibration_floor.py --start 2026-05-01 --end 2026-05-16

Output:
    reports/segment_calibration_floor_backtest.csv
    reports/segment_calibration_floor_backtest.md
    reports/latest_segment_calibration_floor_backtest.md
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT_BOOTSTRAP = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT_BOOTSTRAP) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT_BOOTSTRAP))

from backend.project_paths import (
    DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
    DEFAULT_MIN_EDGE,
    DEFAULT_MIN_RECOMMENDED_PROBABILITY,
    REPORTS_PATH,
)
from scripts.segment_calibration import (
    DEFAULT_SEGMENT_CALIBRATION_MAP_PATH,
    apply_segment_calibration,
    load_segment_calibration_map,
)

PREDICTIONS_PATTERN = re.compile(r"batter_hit_predictions_with_odds_(\d{4}-\d{2}-\d{2})\.csv$")
RESULTS_PATTERN = re.compile(r"batter_hit_prediction_results_(\d{4}-\d{2}-\d{2})\.csv$")
DEFAULT_FLOORS = (75, 250, 500, 1000)


def american_odds_unit_profit(american_odds: float, hit: int) -> float:
    if pd.isna(american_odds):
        return 0.0
    if hit == 1:
        if american_odds > 0:
            return float(american_odds) / 100.0
        return 100.0 / abs(float(american_odds))
    if hit == 0:
        return -1.0
    return 0.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", help="YYYY-MM-DD start (inclusive). Default: oldest available.")
    parser.add_argument("--end", help="YYYY-MM-DD end (inclusive). Default: newest available.")
    parser.add_argument(
        "--floors",
        default=",".join(str(value) for value in DEFAULT_FLOORS),
        help="Comma-separated min_rows floors to compare (default: 75,250,500,1000).",
    )
    parser.add_argument(
        "--probability-column",
        default="blended_hit_probability_pct",
        help="Probability column to feed into apply_segment_calibration.",
    )
    parser.add_argument(
        "--min-edge",
        type=float,
        default=DEFAULT_MIN_EDGE,
        help=f"Minimum segment-calibrated edge to pick (default: {DEFAULT_MIN_EDGE}).",
    )
    parser.add_argument(
        "--min-probability",
        type=float,
        default=DEFAULT_MIN_RECOMMENDED_PROBABILITY,
        help=f"Minimum segment-calibrated probability (default: {DEFAULT_MIN_RECOMMENDED_PROBABILITY}).",
    )
    parser.add_argument(
        "--max-implied-probability",
        type=float,
        default=DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
        help=f"Max sportsbook-implied probability (default: {DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY}).",
    )
    parser.add_argument(
        "--require-fresh-pregame",
        action="store_true",
        default=True,
        help="Only count rows with odds_quality_flag == 'fresh_pregame'.",
    )
    parser.add_argument(
        "--map-path",
        default=str(DEFAULT_SEGMENT_CALIBRATION_MAP_PATH),
        help="Segment calibration map CSV to use (default: config/segment_calibration_map.csv).",
    )
    return parser.parse_args()


def collect_files(start: str | None, end: str | None) -> list[tuple[str, Path, Path | None]]:
    """Returns list of (date, predictions_path, results_path) tuples in window."""
    predictions_by_date: dict[str, Path] = {}
    for path in REPORTS_PATH.glob("batter_hit_predictions_with_odds_*.csv"):
        match = PREDICTIONS_PATTERN.search(path.name)
        if match:
            predictions_by_date[match.group(1)] = path

    results_by_date: dict[str, Path] = {}
    for path in REPORTS_PATH.glob("batter_hit_prediction_results_*.csv"):
        match = RESULTS_PATTERN.search(path.name)
        if match:
            results_by_date[match.group(1)] = path

    dates = sorted(predictions_by_date.keys())
    if start:
        dates = [d for d in dates if d >= start]
    if end:
        dates = [d for d in dates if d <= end]
    return [(d, predictions_by_date[d], results_by_date.get(d)) for d in dates]


def load_results_outcomes(results_path: Path | None) -> pd.DataFrame:
    """Return a DataFrame with hit outcome keyed by (batter_id, sportsbook, american_odds)."""
    if results_path is None or not results_path.exists():
        return pd.DataFrame()
    try:
        df = pd.read_csv(results_path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()
    if df.empty:
        return df
    df = df.copy()
    for column in ("batter_id", "sportsbook", "american_odds"):
        if column not in df.columns:
            df[column] = pd.NA
    if "actual_hit" not in df.columns:
        return pd.DataFrame()
    df["actual_hit"] = pd.to_numeric(df["actual_hit"], errors="coerce")
    df["american_odds"] = pd.to_numeric(df["american_odds"], errors="coerce")
    return df[["batter_id", "sportsbook", "american_odds", "actual_hit"]].dropna(subset=["actual_hit"])


def attach_outcomes(predictions_df: pd.DataFrame, outcomes_df: pd.DataFrame) -> pd.DataFrame:
    if predictions_df.empty:
        return predictions_df
    if outcomes_df.empty:
        return predictions_df.assign(actual_hit=pd.NA)
    merged = predictions_df.merge(
        outcomes_df.drop_duplicates(subset=["batter_id", "sportsbook", "american_odds"]),
        on=["batter_id", "sportsbook", "american_odds"],
        how="left",
    )
    return merged


def evaluate_floor(
    predictions_df: pd.DataFrame,
    calibration_map: pd.DataFrame,
    min_rows: int,
    *,
    probability_column: str,
    min_edge: float,
    min_probability: float,
    max_implied_probability: float,
    require_fresh_pregame: bool,
) -> dict[str, float | int]:
    if predictions_df.empty:
        return {
            "min_rows_floor": min_rows,
            "scored_rows": 0,
            "rows_passing_gates": 0,
            "rows_with_actual": 0,
            "hits": 0,
            "hit_rate_pct": 0.0,
            "unit_profit": 0.0,
            "roi_pct": 0.0,
            "avg_edge_pct": 0.0,
            "avg_probability_pct": 0.0,
        }

    scored = apply_segment_calibration(
        predictions_df,
        calibration_map=calibration_map,
        probability_column=probability_column,
        min_rows=min_rows,
    )

    scored["sportsbook_implied_probability_pct"] = pd.to_numeric(
        scored.get("sportsbook_implied_probability_pct"), errors="coerce"
    )
    scored["segment_calibrated_probability_pct"] = pd.to_numeric(
        scored.get("segment_calibrated_probability_pct"), errors="coerce"
    )
    scored["segment_calibrated_edge_pct"] = (
        scored["segment_calibrated_probability_pct"] - scored["sportsbook_implied_probability_pct"]
    )
    scored["american_odds"] = pd.to_numeric(scored.get("american_odds"), errors="coerce")
    scored["actual_hit"] = pd.to_numeric(scored.get("actual_hit"), errors="coerce")

    gate = (
        (scored["segment_calibrated_edge_pct"] >= min_edge)
        & (scored["segment_calibrated_probability_pct"] >= min_probability)
        & (scored["sportsbook_implied_probability_pct"] <= max_implied_probability)
    )
    if require_fresh_pregame and "odds_quality_flag" in scored.columns:
        gate &= scored["odds_quality_flag"].astype(str).eq("fresh_pregame")

    passing = scored[gate].copy()
    with_outcome = passing.dropna(subset=["actual_hit"]).copy()

    hits = int(with_outcome["actual_hit"].sum())
    rows_with_actual = int(len(with_outcome))
    hit_rate_pct = (hits / rows_with_actual * 100.0) if rows_with_actual else 0.0

    with_outcome["unit_profit"] = with_outcome.apply(
        lambda row: american_odds_unit_profit(row["american_odds"], int(row["actual_hit"])),
        axis=1,
    )
    unit_profit = float(with_outcome["unit_profit"].sum())
    roi_pct = (unit_profit / rows_with_actual * 100.0) if rows_with_actual else 0.0

    return {
        "min_rows_floor": int(min_rows),
        "scored_rows": int(len(scored)),
        "rows_passing_gates": int(len(passing)),
        "rows_with_actual": rows_with_actual,
        "hits": hits,
        "hit_rate_pct": round(hit_rate_pct, 2),
        "unit_profit": round(unit_profit, 3),
        "roi_pct": round(roi_pct, 2),
        "avg_edge_pct": round(float(with_outcome["segment_calibrated_edge_pct"].mean()) if rows_with_actual else 0.0, 3),
        "avg_probability_pct": round(
            float(with_outcome["segment_calibrated_probability_pct"].mean()) if rows_with_actual else 0.0, 3
        ),
    }


def main() -> int:
    args = parse_args()
    floors = [int(token.strip()) for token in args.floors.split(",") if token.strip()]
    if not floors:
        print("No floors specified; nothing to do.")
        return 0

    calibration_map = load_segment_calibration_map(Path(args.map_path))
    if calibration_map.empty:
        print(f"ERROR: empty or missing calibration map at {args.map_path}")
        return 1

    print(f"Loaded segment calibration map with {len(calibration_map)} stored cells.")

    files = collect_files(args.start, args.end)
    if not files:
        print("No prediction CSVs found in window.")
        return 0
    print(f"Scanning {len(files)} prediction date(s): {files[0][0]} to {files[-1][0]}")

    all_rows = []
    for game_date, predictions_path, results_path in files:
        try:
            predictions_df = pd.read_csv(predictions_path, low_memory=False)
        except pd.errors.EmptyDataError:
            continue
        predictions_df = predictions_df.copy()
        outcomes_df = load_results_outcomes(results_path)
        merged = attach_outcomes(predictions_df, outcomes_df)
        merged["game_date"] = game_date
        all_rows.append(merged)

    if not all_rows:
        print("No usable rows after merging outcomes.")
        return 0

    combined_df = pd.concat(all_rows, ignore_index=True)
    print(f"Combined input rows: {len(combined_df)}")
    print(
        f"  rows with outcome: {int(combined_df['actual_hit'].notna().sum())} "
        f"(out of {len(combined_df)})"
    )

    summaries = []
    for floor in floors:
        summary = evaluate_floor(
            combined_df,
            calibration_map,
            floor,
            probability_column=args.probability_column,
            min_edge=args.min_edge,
            min_probability=args.min_probability,
            max_implied_probability=args.max_implied_probability,
            require_fresh_pregame=bool(args.require_fresh_pregame),
        )
        summaries.append(summary)
        print(
            f"  floor={floor:5d}: gate_passes={summary['rows_passing_gates']:4d} "
            f"with_actual={summary['rows_with_actual']:4d} "
            f"hits={summary['hits']:4d} hit_rate={summary['hit_rate_pct']:.2f}% "
            f"ROI={summary['roi_pct']:+.2f}% units={summary['unit_profit']:+.3f}"
        )

    summary_df = pd.DataFrame(summaries)
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    csv_path = REPORTS_PATH / "segment_calibration_floor_backtest.csv"
    summary_df.to_csv(csv_path, index=False)

    md_path = REPORTS_PATH / "segment_calibration_floor_backtest.md"
    latest_md_path = REPORTS_PATH / "latest_segment_calibration_floor_backtest.md"
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    window_start = files[0][0]
    window_end = files[-1][0]
    lines = [
        "# Segment Calibration Floor Backtest",
        "",
        f"- Generated at: `{generated_at}`",
        f"- Window: **{window_start}** to **{window_end}**",
        f"- Probability column: `{args.probability_column}`",
        f"- Gates: edge >= {args.min_edge}, prob >= {args.min_probability}, "
        f"implied <= {args.max_implied_probability}, "
        f"fresh_pregame: {bool(args.require_fresh_pregame)}",
        f"- Calibration map: `{args.map_path}`",
        f"- Input rows scanned: {len(combined_df)}",
        f"- Rows with outcome: {int(combined_df['actual_hit'].notna().sum())}",
        "",
        "Each floor re-applies the same stored map at apply time. Cells below the floor are skipped at apply time, and the row falls back to a coarser scope via SEGMENT_COLUMN_LEVELS. No retraining or map regeneration is performed.",
        "",
        "## Floor comparison",
        "",
        "| min_rows floor | gate passes | with actual | hits | hit rate % | unit profit | ROI % | avg edge % | avg prob % |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in summaries:
        lines.append(
            "| {min_rows_floor} | {rows_passing_gates} | {rows_with_actual} | "
            "{hits} | {hit_rate_pct:.2f} | {unit_profit:+.3f} | {roi_pct:+.2f} | "
            "{avg_edge_pct:+.3f} | {avg_probability_pct:.3f} |".format(**row)
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    latest_md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
