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
    betting_profit_summary,
    best_edge_rows,
    load_historical_model_market_rows,
    markdown_table,
    probability_metrics,
    write_report,
)


PROBABILITY_SOURCES = [
    ("model_probability", "model"),
    ("blended_probability", "model_market_blend"),
    ("market_probability", "sportsbook_implied"),
]
HIGH_CONFIDENCE_BINS = [0, 0.55, 0.60, 0.65, 0.70, 0.75, 1.0]
HIGH_CONFIDENCE_LABELS = ["<55", "55-60", "60-65", "65-70", "70-75", "75+"]
CUMULATIVE_THRESHOLDS = [0.55, 0.60, 0.65, 0.70, 0.75]


def format_value(value, decimals: int = 1):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def add_lineup_bucket(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    if "batting_order" not in output.columns:
        output["lineup_bucket"] = "unknown"
        return output

    batting_order = pd.to_numeric(output["batting_order"], errors="coerce")
    output["lineup_bucket"] = pd.cut(
        batting_order,
        bins=[0, 3, 6, 9],
        labels=["top_1_3", "middle_4_6", "lower_7_9"],
        include_lowest=True,
    ).astype("object")
    output["lineup_bucket"] = output["lineup_bucket"].fillna("unknown")
    return output


def summarize_rows(rows: pd.DataFrame, probability_column: str, source_label: str, section: str, value: str) -> dict:
    summary = probability_metrics(rows, probability_column)
    edge_column = f"{probability_column}_edge_pct"
    source_rows = rows.copy()
    source_rows[edge_column] = (source_rows[probability_column] - source_rows["market_probability"]) * 100
    positive_edge_rows = source_rows[source_rows[edge_column] >= 3].copy()
    profit = betting_profit_summary(positive_edge_rows)

    return {
        "source": source_label,
        "section": section,
        "value": value,
        **summary,
        "edge_3_plus_bets": profit["bets"],
        "edge_3_plus_hit_rate_pct": profit["hit_rate_pct"],
        "edge_3_plus_unit_profit": profit["flat_unit_profit"],
        "edge_3_plus_roi_pct": profit["flat_roi_pct"],
    }


def build_bucket_summary(source_rows: pd.DataFrame, probability_column: str, source_label: str) -> pd.DataFrame:
    rows = source_rows.copy()
    rows["probability_bucket"] = pd.cut(
        rows[probability_column],
        bins=HIGH_CONFIDENCE_BINS,
        labels=HIGH_CONFIDENCE_LABELS,
        include_lowest=True,
    )

    summary_rows = []
    for bucket, bucket_df in rows.groupby("probability_bucket", observed=False, dropna=False):
        if len(bucket_df) == 0:
            continue
        summary_rows.append(
            summarize_rows(
                bucket_df,
                probability_column=probability_column,
                source_label=source_label,
                section="probability_bucket",
                value=str(bucket),
            )
        )
    return pd.DataFrame(summary_rows)


def build_cumulative_summary(source_rows: pd.DataFrame, probability_column: str, source_label: str) -> pd.DataFrame:
    summary_rows = []
    for threshold in CUMULATIVE_THRESHOLDS:
        threshold_rows = source_rows[source_rows[probability_column] >= threshold].copy()
        summary_rows.append(
            summarize_rows(
                threshold_rows,
                probability_column=probability_column,
                source_label=source_label,
                section="cumulative_threshold",
                value=f">={threshold * 100:.0f}%",
            )
        )
    return pd.DataFrame(summary_rows)


def build_lineup_summary(source_rows: pd.DataFrame, probability_column: str, source_label: str) -> pd.DataFrame:
    rows = add_lineup_bucket(source_rows)
    rows = rows[rows[probability_column] >= 0.60].copy()

    summary_rows = []
    for bucket, bucket_df in rows.groupby("lineup_bucket", observed=False, dropna=False):
        if len(bucket_df) == 0:
            continue
        summary_rows.append(
            summarize_rows(
                bucket_df,
                probability_column=probability_column,
                source_label=source_label,
                section="lineup_bucket_at_60_plus",
                value=str(bucket),
            )
        )
    return pd.DataFrame(summary_rows)


def build_high_confidence_calibration(matched_rows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary_frames = []
    detail_frames = []

    for probability_column, source_label in PROBABILITY_SOURCES:
        source_rows = best_edge_rows(matched_rows, probability_column).copy()
        source_rows["probability_source"] = source_label
        detail_frames.append(source_rows)
        summary_frames.extend(
            [
                build_bucket_summary(source_rows, probability_column, source_label),
                build_cumulative_summary(source_rows, probability_column, source_label),
                build_lineup_summary(source_rows, probability_column, source_label),
            ]
        )

    summary_df = pd.concat([frame for frame in summary_frames if len(frame)], ignore_index=True, sort=False)
    detail_df = pd.concat(detail_frames, ignore_index=True, sort=False)
    return summary_df, detail_df


def build_report(summary_df: pd.DataFrame, detail_df: pd.DataFrame, model_label: str, csv_path: Path) -> str:
    high_confidence = summary_df[
        (summary_df["section"] == "cumulative_threshold")
        & (summary_df["source"].isin(["model", "model_market_blend"]))
        & (summary_df["value"].isin([">=65%", ">=70%", ">=75%"]))
    ].copy()
    overconfident = (
        summary_df[summary_df["rows"] >= 100]
        .sort_values(["calibration_error_pct", "rows"], ascending=[True, False])
        .head(15)
    )
    best_edge_roi = (
        summary_df[summary_df["edge_3_plus_bets"] >= 50]
        .sort_values(["edge_3_plus_roi_pct", "edge_3_plus_bets"], ascending=[False, False])
        .head(15)
    )
    dates = sorted(pd.to_datetime(detail_df["game_date"]).dt.date.unique()) if len(detail_df) else []

    blend_65 = high_confidence[
        (high_confidence["source"] == "model_market_blend")
        & (high_confidence["value"] == ">=65%")
    ]
    blend_note = ""
    if len(blend_65):
        row = blend_65.iloc[0]
        blend_note = (
            f"- Model/market blend at 65%+ has **{row['rows']}** rows, actual hit rate "
            f"**{row['actual_hit_rate_pct']}%**, average probability **{row['avg_probability_pct']}%**, "
            f"calibration error **{row['calibration_error_pct']} pts**."
        )

    return "\n".join(
        [
            "# High-Confidence Calibration Report",
            "",
            "This report checks whether high-probability batter-hit rows are actually converting at the rates implied by the model, market, and model/market blend.",
            "",
            "## Executive Read",
            "",
            "- Negative calibration error means the probability source is overconfident.",
            "- Positive calibration error means the probability source is underconfident.",
            blend_note or "- No 65%+ blend rows were available.",
            "- Use this before raising pick volume; strong edges are only useful when the probability bucket is honest.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Best-price detail rows across sources: **{len(detail_df)}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## High-Confidence Thresholds",
            "",
            markdown_table(high_confidence),
            "",
            "## Most Overconfident Segments",
            "",
            markdown_table(overconfident),
            "",
            "## Best Positive-Edge Segments",
            "",
            markdown_table(best_edge_roi),
            "",
            "## All Calibration Rows",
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
    summary_df, detail_df = build_high_confidence_calibration(matched_rows)

    csv_path = REPORTS_PATH / "high_confidence_calibration.csv"
    report_path = REPORTS_PATH / "high_confidence_calibration.md"
    latest_path = REPORTS_PATH / "latest_high_confidence_calibration.md"
    summary_df.to_csv(csv_path, index=False)
    write_report(build_report(summary_df, detail_df, model_label, csv_path), report_path, latest_path)

    print(f"Matched rows: {len(matched_rows)}")
    print(f"Wrote high-confidence calibration CSV: {csv_path}")
    print(f"Wrote high-confidence calibration report: {report_path}")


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
