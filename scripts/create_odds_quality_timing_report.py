from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import (
    DEFAULT_HOLDOUT_START,
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    REPORTS_PATH,
    best_edge_rows,
    betting_profit_summary,
    load_historical_model_market_rows,
    markdown_table,
    probability_metrics,
    write_report,
)


TIME_WINDOW_BINS = [-10**9, 0, 60, 180, 360, 720, 1440, 2160, 10**9]
TIME_WINDOW_LABELS = [
    "after_first_pitch",
    "0-1h_before",
    "1-3h_before",
    "3-6h_before",
    "6-12h_before",
    "12-24h_before",
    "24-36h_before",
    "36h_plus_before",
]


def add_timing_window(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    minutes = pd.to_numeric(output.get("odds_minutes_before_first_pitch"), errors="coerce")
    output["odds_timing_window"] = pd.cut(
        minutes,
        bins=TIME_WINDOW_BINS,
        labels=TIME_WINDOW_LABELS,
        include_lowest=True,
    ).astype("object")
    output.loc[minutes.isna(), "odds_timing_window"] = "missing_timestamp"
    return output


def summarize_group(rows: pd.DataFrame, group_column: str, probability_column: str = "blended_probability") -> pd.DataFrame:
    if len(rows) == 0 or group_column not in rows.columns:
        return pd.DataFrame()

    output_rows = []
    for group_value, group_df in rows.groupby(group_column, dropna=False):
        best_rows = best_edge_rows(group_df, probability_column)
        profit = betting_profit_summary(best_rows)
        metrics = probability_metrics(group_df, probability_column)
        output_rows.append(
            {
                "section": group_column,
                "bucket": group_value,
                "odds_rows": len(group_df),
                "best_price_rows": len(best_rows),
                "actual_hit_rate_pct": metrics["actual_hit_rate_pct"],
                "avg_probability_pct": metrics["avg_probability_pct"],
                "calibration_error_pct": metrics["calibration_error_pct"],
                "brier_score": metrics["brier_score"],
                "log_loss": metrics["log_loss"],
                "flat_unit_profit": profit["flat_unit_profit"],
                "flat_roi_pct": profit["flat_roi_pct"],
            }
        )

    return pd.DataFrame(output_rows)


def build_quality_summary(rows: pd.DataFrame) -> pd.DataFrame:
    source_rows = add_timing_window(rows)
    summaries = [
        summarize_group(source_rows, "odds_quality_flag"),
        summarize_group(source_rows, "odds_timing_window"),
    ]
    summaries = [summary for summary in summaries if len(summary)]
    if not summaries:
        return pd.DataFrame()
    return pd.concat(summaries, ignore_index=True, sort=False)


def build_report(summary_df: pd.DataFrame, matched_rows: pd.DataFrame, model_label: str, csv_path: Path) -> str:
    dates = sorted(pd.to_datetime(matched_rows["game_date"]).dt.date.unique()) if len(matched_rows) else []
    quality_display = summary_df[summary_df["section"] == "odds_quality_flag"].copy()
    timing_display = summary_df[summary_df["section"] == "odds_timing_window"].copy()

    trusted_rows = quality_display[quality_display["bucket"] == "fresh_pregame"]
    trusted_note = (
        f"- Trusted fresh-pregame rows: **{int(trusted_rows.iloc[0]['odds_rows'])}** odds rows, "
        f"Brier **{trusted_rows.iloc[0]['brier_score']}**, ROI **{trusted_rows.iloc[0]['flat_roi_pct']}%** on best prices."
        if len(trusted_rows)
        else "- No fresh-pregame rows were found."
    )

    return "\n".join(
        [
            "# Odds Quality Timing Audit",
            "",
            "This report checks whether odds timing and book coverage are reliable enough to trust for recommendations and backtests.",
            "",
            "## Executive Read",
            "",
            trusted_note,
            "- Official recommendations now require `odds_quality_flag == fresh_pregame`.",
            "- `possible_live`, `missing_timestamp`, `stale_pregame`, and `thin_market` rows should be review/watchlist material, not automatic picks.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Matched odds/model rows: **{len(matched_rows)}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Quality Flags",
            "",
            markdown_table(quality_display),
            "",
            "## Timing Windows",
            "",
            markdown_table(timing_display),
            "",
            "## Flag Definitions",
            "",
            "- `fresh_pregame`: last update was before first pitch, within 36 hours, and at least 3 books were available for that player price.",
            "- `thin_market`: fewer than 3 books were available for that player price.",
            "- `stale_pregame`: odds were pregame but last updated more than 36 hours before first pitch.",
            "- `possible_live`: odds update was at or after first pitch.",
            "- `missing_timestamp`: `commence_time` or `last_update` was missing.",
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    matched_rows, model_label = load_historical_model_market_rows(
        odds_dir=Path(args.odds_dir),
        model_path=Path(args.model_path),
        holdout_start=args.holdout_start,
        include_live_odds=args.include_live_odds,
        use_current_model=args.use_current_model,
    )
    summary_df = build_quality_summary(matched_rows)

    csv_path = REPORTS_PATH / "odds_quality_timing_audit.csv"
    report_path = REPORTS_PATH / "odds_quality_timing_audit.md"
    latest_path = REPORTS_PATH / "latest_odds_quality_timing_audit.md"
    summary_df.to_csv(csv_path, index=False)
    write_report(build_report(summary_df, matched_rows, model_label, csv_path), report_path, latest_path)

    print(f"Matched rows: {len(matched_rows)}")
    print(f"Wrote odds quality timing CSV: {csv_path}")
    print(f"Wrote odds quality timing report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--use-current-model", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
