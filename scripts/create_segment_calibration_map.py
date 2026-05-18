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
    add_common_segments,
    load_historical_model_market_rows,
    markdown_table,
    write_report,
)
from scripts.segment_calibration import (
    DEFAULT_SEGMENT_CALIBRATION_MAP_PATH,
    build_segment_calibration_map,
)


def build_report(calibration_df: pd.DataFrame, source_rows: pd.DataFrame, output_path: Path, min_rows: int, model_label: str) -> str:
    display_df = calibration_df.copy()
    if len(display_df):
        display_df = display_df.sort_values(["scope", "rows"], ascending=[True, False]).head(80)
    dates = sorted(pd.to_datetime(source_rows["game_date"]).dt.date.unique()) if len(source_rows) else []
    return "\n".join(
        [
            "# Segment Calibration Map",
            "",
            "This map powers live segment-adjusted probabilities. Adjustments are shrunk toward zero at prediction time so small segments do not dominate.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Matched odds/model rows: **{len(source_rows)}**",
            f"- Minimum rows per stored segment: **{min_rows}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{output_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Stored Segments",
            "",
            markdown_table(display_df),
            "",
        ]
    )


def run(args) -> None:
    output_path = Path(args.output_path)
    if not output_path.is_absolute():
        output_path = PROJECT_ROOT / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    matched_rows, model_label = load_historical_model_market_rows(
        odds_dir=Path(args.odds_dir),
        model_path=Path(args.model_path),
        holdout_start=args.holdout_start,
        include_live_odds=args.include_live_odds,
        use_current_model=args.use_current_model,
    )
    calibration_source_rows = add_common_segments(matched_rows).copy()
    calibration_source_rows["blended_probability_pct"] = pd.to_numeric(
        calibration_source_rows["blended_probability"],
        errors="coerce",
    ) * 100

    calibration_df = build_segment_calibration_map(
        calibration_source_rows,
        probability_column="blended_probability_pct",
        actual_column="actual_hit",
        min_rows=args.min_rows,
    )
    calibration_df.to_csv(output_path, index=False)

    report_path = PROJECT_ROOT / "reports" / "segment_calibration_map.md"
    latest_path = PROJECT_ROOT / "reports" / "latest_segment_calibration_map.md"
    write_report(
        build_report(calibration_df, calibration_source_rows, output_path, args.min_rows, model_label),
        report_path,
        latest_path,
    )

    print(f"Matched odds/model rows: {len(calibration_source_rows)}")
    print(f"Stored segments: {len(calibration_df)}")
    print(f"Wrote segment calibration map: {output_path}")
    print(f"Wrote report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--use-current-model", action="store_true")
    parser.add_argument(
        "--min-rows",
        type=int,
        default=500,
        help=(
            "Minimum sample size for a segment cell to be stored. Raised from "
            "75 to 500 (2026-05); cells that miss the bar are excluded so the "
            "live apply step falls back to coarser, better-supported scopes."
        ),
    )
    parser.add_argument("--output-path", default=str(DEFAULT_SEGMENT_CALIBRATION_MAP_PATH))
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
