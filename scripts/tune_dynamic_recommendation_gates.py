from __future__ import annotations

from pathlib import Path
import argparse
import shutil
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import (
    DEFAULT_HOLDOUT_START,
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    REPORTS_PATH,
    load_historical_model_market_rows,
    markdown_table,
)
from scripts.tune_recommendation_thresholds import apply_rule, prepare_threshold_rows, summarize_selection


EDGE_THRESHOLDS = [0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
PROBABILITY_THRESHOLDS = [55, 58, 60, 62, 65]
MAX_IMPLIED_THRESHOLDS = [None, 62]
MIN_AMERICAN_ODDS = [None, -200, -190, -175]
MIN_BOOKS = [1, 3]
REQUIRE_PITCHER_HISTORY = [False, True]


def column_series(rows: pd.DataFrame, column: str, default=None) -> pd.Series:
    if column in rows.columns:
        return rows[column]
    return pd.Series([default] * len(rows), index=rows.index)


def home_away_label(value) -> str:
    normalized = str(value).strip().lower()
    if value is True or value == 1 or normalized == "true":
        return "home"
    if value is False or value == 0 or normalized == "false":
        return "away"
    return "unknown"


def add_segments(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    batting_order = pd.to_numeric(column_series(output, "batting_order"), errors="coerce")
    output["lineup_segment"] = pd.cut(
        batting_order,
        bins=[0, 3, 6, 9],
        labels=["top_1_3", "middle_4_6", "bottom_7_9"],
        include_lowest=True,
    ).astype(object).where(batting_order.notna(), "unknown")
    output["price_segment"] = pd.cut(
        pd.to_numeric(column_series(output, "american_odds"), errors="coerce"),
        bins=[-10000, -200, -175, -150, -125, -100, 10000],
        labels=["below_-200", "-200_to_-175", "-175_to_-150", "-150_to_-125", "-125_to_-100", "plus_or_even"],
        include_lowest=True,
    )
    output["edge_segment"] = pd.cut(
        pd.to_numeric(column_series(output, "blended_edge_pct"), errors="coerce"),
        bins=[-100, 1.5, 3, 5, 100],
        labels=["below_1_5", "1_5_to_3", "3_to_5", "5_plus"],
        include_lowest=True,
    )
    output["pitcher_history_segment"] = column_series(output, "has_pitcher_history", True).map(
        {True: "pitcher_history", False: "no_pitcher_history"}
    )
    output["home_away_segment"] = column_series(output, "is_home_batter").apply(home_away_label)
    if "data_quality_flag" in output.columns:
        output["data_quality_flag"] = output["data_quality_flag"].replace("", pd.NA).fillna("unknown")
    return output


def rule_grid() -> list[dict[str, object]]:
    rules = []
    for min_edge_pct in EDGE_THRESHOLDS:
        for min_probability_pct in PROBABILITY_THRESHOLDS:
            for max_implied_pct in MAX_IMPLIED_THRESHOLDS:
                for min_american_odds in MIN_AMERICAN_ODDS:
                    for min_books in MIN_BOOKS:
                        for require_pitcher_history in REQUIRE_PITCHER_HISTORY:
                            rules.append(
                                {
                                    "min_edge_pct": min_edge_pct,
                                    "min_probability_pct": min_probability_pct,
                                    "max_implied_pct": max_implied_pct,
                                    "min_american_odds": min_american_odds,
                                    "min_books": min_books,
                                    "max_batting_order": None,
                                    "strict_lineup_slots": True,
                                    "require_pitcher_history": require_pitcher_history,
                                }
                            )
    return rules


def summarize_rule_for_segment(rule: dict[str, object], train_rows: pd.DataFrame, validation_rows: pd.DataFrame) -> dict[str, object]:
    train_selected = apply_rule(train_rows, **rule)
    validation_selected = apply_rule(validation_rows, **rule)
    train_summary = summarize_selection(train_selected)
    validation_summary = summarize_selection(validation_selected)
    output = {**rule}
    for key, value in train_summary.items():
        output[f"train_{key}"] = value
    for key, value in validation_summary.items():
        output[f"validation_{key}"] = value
    return output


def tune_segment(
    rows: pd.DataFrame,
    segment_dimension: str,
    segment_value: object,
    validation_start: pd.Timestamp,
    min_train_bets: int,
    min_validation_bets: int,
) -> dict[str, object] | None:
    segment_rows = rows[rows[segment_dimension].astype(str) == str(segment_value)].copy()
    train_rows = segment_rows[pd.to_datetime(segment_rows["game_date"]) < validation_start].copy()
    validation_rows = segment_rows[pd.to_datetime(segment_rows["game_date"]) >= validation_start].copy()
    if len(train_rows) < min_train_bets or len(validation_rows) < min_validation_bets:
        return None

    summaries = [
        summarize_rule_for_segment(rule, train_rows=train_rows, validation_rows=validation_rows)
        for rule in rule_grid()
    ]
    summary_df = pd.DataFrame(summaries)
    viable = summary_df[
        (summary_df["train_bets"] >= min_train_bets)
        & (summary_df["validation_bets"] >= min_validation_bets)
        & (summary_df["train_flat_roi_pct"] > 0)
    ].copy()
    if len(viable) == 0:
        viable = summary_df[
            (summary_df["train_bets"] >= min_train_bets)
            & (summary_df["validation_bets"] >= min_validation_bets)
        ].copy()
    if len(viable) == 0:
        return None

    best = viable.sort_values(
        ["validation_flat_roi_pct", "validation_bets", "train_flat_roi_pct"],
        ascending=[False, False, False],
    ).iloc[0].to_dict()
    best["segment_dimension"] = segment_dimension
    best["segment_value"] = segment_value
    best["source_rows"] = len(segment_rows)
    return best


def tune_dynamic_gates(
    rows: pd.DataFrame,
    validation_start: str,
    min_train_bets: int,
    min_validation_bets: int,
) -> pd.DataFrame:
    validation_timestamp = pd.Timestamp(validation_start)
    tuned_rows = []
    for segment_dimension in [
        "lineup_segment",
        "price_segment",
        "pitcher_history_segment",
        "home_away_segment",
        "data_quality_flag",
    ]:
        if segment_dimension not in rows.columns:
            continue
        for segment_value in sorted(rows[segment_dimension].dropna().astype(str).unique()):
            result = tune_segment(
                rows=rows,
                segment_dimension=segment_dimension,
                segment_value=segment_value,
                validation_start=validation_timestamp,
                min_train_bets=min_train_bets,
                min_validation_bets=min_validation_bets,
            )
            if result:
                tuned_rows.append(result)
    output = pd.DataFrame(tuned_rows)
    if len(output) == 0:
        return output
    return output.sort_values(["validation_flat_roi_pct", "validation_bets"], ascending=[False, False]).reset_index(drop=True)


def build_report(tuned_df: pd.DataFrame, source_rows: pd.DataFrame, model_label: str, validation_start: str, files: dict[str, Path]) -> str:
    top = tuned_df.head(20) if len(tuned_df) else pd.DataFrame()
    executive = [
        f"- Tuned segments found: **{len(tuned_df)}**",
        f"- Source rows: **{len(source_rows)}**",
        f"- Validation start: **{validation_start}**",
        "- These are candidate gates, not automatic production config changes.",
    ]
    if len(top):
        first = top.iloc[0]
        executive.append(
            f"- Best segment: **{first['segment_dimension']}={first['segment_value']}**, "
            f"edge >= **{first['min_edge_pct']}%**, probability >= **{first['min_probability_pct']}%**, "
            f"validation ROI **{first['validation_flat_roi_pct']}%**."
        )
    return "\n".join(
        [
            "# Dynamic Recommendation Gates",
            "",
            "Tunes recommendation thresholds by slate segment so the board can eventually use different gates for different risk profiles.",
            "",
            "## Executive Read",
            "",
            *executive,
            "",
            "## Top Candidate Segment Gates",
            "",
            markdown_table(top),
            "",
            "## All Tuned Segments",
            "",
            markdown_table(tuned_df),
            "",
            "## Method",
            "",
            f"- Model mode: **{model_label}**",
            "- Odds quality: best-price rows after trusted pregame filtering from the existing threshold tuner.",
            "- Ranking: validation ROI first, then validation bet count, with positive train ROI preferred.",
            "",
            "## Output Files",
            "",
            *[f"- `{path.relative_to(PROJECT_ROOT)}`" for path in files.values()],
            "",
        ]
    )


def run(args: argparse.Namespace) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    matched_rows, model_label = load_historical_model_market_rows(
        odds_dir=Path(args.odds_dir),
        model_path=Path(args.model_path),
        holdout_start=args.holdout_start,
        include_live_odds=args.include_live_odds,
        use_current_model=args.use_current_model,
    )
    source_rows = add_segments(prepare_threshold_rows(matched_rows))
    tuned_df = tune_dynamic_gates(
        source_rows,
        validation_start=args.validation_start,
        min_train_bets=args.min_train_bets,
        min_validation_bets=args.min_validation_bets,
    )

    files = {
        "csv": REPORTS_PATH / "dynamic_recommendation_gates.csv",
        "report": REPORTS_PATH / "dynamic_recommendation_gates.md",
        "latest_report": REPORTS_PATH / "latest_dynamic_recommendation_gates.md",
    }
    tuned_df.to_csv(files["csv"], index=False)
    files["report"].write_text(
        build_report(tuned_df, source_rows, model_label, args.validation_start, files),
        encoding="utf-8",
    )
    shutil.copy2(files["report"], files["latest_report"])

    print(f"Source rows: {len(source_rows)}")
    print(f"Tuned segments: {len(tuned_df)}")
    print(f"Wrote report: {files['latest_report']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument("--validation-start", default="2026-03-18")
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--use-current-model", action="store_true")
    parser.add_argument("--min-train-bets", type=int, default=75)
    parser.add_argument("--min-validation-bets", type=int, default=20)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
