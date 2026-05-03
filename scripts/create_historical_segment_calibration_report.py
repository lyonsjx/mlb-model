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
    PROJECT_ROOT,
    REPORTS_PATH,
    add_common_segments,
    best_edge_rows,
    betting_profit_summary,
    load_historical_model_market_rows,
    markdown_table,
    probability_metrics,
    write_report,
)


SEGMENT_COLUMNS = [
    "sportsbook",
    "probability_bucket",
    "edge_bucket",
    "odds_bucket",
    "batter_stand",
    "opposing_starting_pitcher_throws",
    "matchup_side",
    "batter_experience_bucket",
]


def summarize_segment(df: pd.DataFrame, segment_column: str, min_rows: int) -> pd.DataFrame:
    rows = []
    for segment_value, segment_df in df.groupby(segment_column, observed=False, dropna=False):
        if len(segment_df) < min_rows:
            continue

        metrics = probability_metrics(segment_df, "blended_probability")
        positive_edge_df = segment_df[segment_df["blend_edge_pct"] >= 3].copy()
        profit = betting_profit_summary(positive_edge_df)
        rows.append(
            {
                "segment": segment_column,
                "value": str(segment_value),
                **metrics,
                "edge_3_plus_bets": profit["bets"],
                "edge_3_plus_hit_rate_pct": profit["hit_rate_pct"],
                "edge_3_plus_unit_profit": profit["flat_unit_profit"],
                "edge_3_plus_roi_pct": profit["flat_roi_pct"],
            }
        )

    output = pd.DataFrame(rows)
    if len(output) == 0:
        return output
    return output.sort_values(["calibration_error_pct", "rows"], ascending=[True, False])


def build_segment_report(summary_df: pd.DataFrame, source_df: pd.DataFrame, model_label: str, csv_path: Path, min_rows: int) -> str:
    worst_overconfidence = summary_df.sort_values(["calibration_error_pct", "rows"], ascending=[True, False]).head(20)
    worst_underconfidence = summary_df.sort_values(["calibration_error_pct", "rows"], ascending=[False, False]).head(20)
    best_roi = (
        summary_df[summary_df["edge_3_plus_bets"] >= min_rows]
        .sort_values(["edge_3_plus_roi_pct", "edge_3_plus_bets"], ascending=[False, False])
        .head(20)
    )
    dates = sorted(pd.to_datetime(source_df["game_date"]).dt.date.unique())

    return "\n".join(
        [
            "# Historical Segment Calibration Report",
            "",
            "This report finds where the blended model/market probability is most overconfident or underconfident.",
            "",
            "## Executive Read",
            "",
            "- Negative calibration error means predicted probability exceeded actual hit rate.",
            "- Positive calibration error means actual hit rate exceeded predicted probability.",
            "- Segment rows use best-price deduped batter/game rows to avoid one player appearing five times because five books posted odds.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Unique best-price rows: **{len(source_df)}**",
            f"- Minimum rows per segment: **{min_rows}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Most Overconfident Segments",
            "",
            markdown_table(worst_overconfidence),
            "",
            "## Most Underconfident Segments",
            "",
            markdown_table(worst_underconfidence),
            "",
            "## Best 3%+ Edge ROI Segments",
            "",
            markdown_table(best_roi),
            "",
            "## All Segments",
            "",
            markdown_table(summary_df),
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
    unique_rows = best_edge_rows(add_common_segments(matched_rows), "blended_probability").copy()

    summaries = [
        summarize_segment(unique_rows, segment_column, min_rows=args.min_rows)
        for segment_column in SEGMENT_COLUMNS
        if segment_column in unique_rows.columns
    ]
    summary_df = pd.concat([df for df in summaries if len(df)], ignore_index=True, sort=False) if summaries else pd.DataFrame()

    csv_path = REPORTS_PATH / "historical_segment_calibration.csv"
    report_path = REPORTS_PATH / "historical_segment_calibration.md"
    latest_path = REPORTS_PATH / "latest_historical_segment_calibration.md"
    summary_df.to_csv(csv_path, index=False)
    write_report(build_segment_report(summary_df, unique_rows, model_label, csv_path, args.min_rows), report_path, latest_path)

    print(f"Unique rows: {len(unique_rows)}")
    print(f"Wrote segment CSV: {csv_path}")
    print(f"Wrote segment report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--use-current-model", action="store_true")
    parser.add_argument("--min-rows", type=int, default=100)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
