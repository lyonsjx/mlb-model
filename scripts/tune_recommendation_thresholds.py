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
    best_edge_rows,
    kelly_fraction,
    load_historical_model_market_rows,
    markdown_table,
    write_report,
)
from scripts.odds_quality import trusted_odds_mask
from backend.project_paths import (
    DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
    DEFAULT_MIN_EDGE,
    DEFAULT_MIN_RECOMMENDED_PROBABILITY,
)
from backend.recommendation_rules import (
    LINEUP_SLOT_7_MIN_EDGE,
    LINEUP_SLOT_7_MIN_PROBABILITY,
    LINEUP_SLOT_8_9_MIN_EDGE,
    LINEUP_SLOT_8_9_MIN_PROBABILITY,
)


EDGE_THRESHOLDS = [0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8]
PROBABILITY_THRESHOLDS = [50, 52, 55, 58, 60, 62, 65]
MAX_IMPLIED_THRESHOLDS = [None, 65, 62]
MIN_AMERICAN_ODDS = [None, -225, -200, -175]
MIN_BOOKS = [1, 3, 5]
MAX_BATTING_ORDER = [None, 7, 6]
STRICT_LINEUP_SLOTS = [True]
REQUIRE_PITCHER_HISTORY = [False, True]


def format_value(value, decimals: int = 1):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def strategy_group_columns(df: pd.DataFrame) -> list[str]:
    columns = [
        "game_date",
        "game_pk",
        "batter_id",
        "join_batter_name",
        "join_team",
        "join_opponent",
        "market",
        "line",
    ]
    return [column for column in columns if column in df.columns]


def add_available_books_count(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    output = output.drop(columns=["available_books_count"], errors="ignore")
    group_columns = strategy_group_columns(output)
    if not group_columns or "sportsbook" not in output.columns:
        output["available_books_count"] = 1
        return output

    book_counts = (
        output.groupby(group_columns, dropna=False)["sportsbook"]
        .nunique()
        .reset_index(name="available_books_count")
    )
    return output.merge(book_counts, how="left", on=group_columns)


def add_threshold_columns(rows: pd.DataFrame) -> pd.DataFrame:
    output = add_available_books_count(rows)
    output["batting_order_numeric"] = pd.to_numeric(output.get("batting_order"), errors="coerce")
    output["american_odds_numeric"] = pd.to_numeric(output["american_odds"], errors="coerce")
    output["blended_probability_pct"] = pd.to_numeric(output["blended_probability"], errors="coerce") * 100
    output["blended_edge_pct"] = (output["blended_probability"] - output["market_probability"]) * 100
    output["unit_profit"] = pd.to_numeric(output["unit_profit"], errors="coerce")

    if "opp_pitcher_games_before" in output.columns:
        output["has_pitcher_history"] = pd.to_numeric(output["opp_pitcher_games_before"], errors="coerce").fillna(0) >= 1
    else:
        output["has_pitcher_history"] = True

    output["half_kelly_units"] = output.apply(
        lambda row: kelly_fraction(
            row["blended_probability"],
            row["american_odds"],
            multiplier=0.5,
            cap=0.02,
        )
        * 100,
        axis=1,
    )

    return output


def apply_lineup_slot_rules(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    batting_order = output["batting_order_numeric"]
    edge = output["blended_edge_pct"]
    probability = output["blended_probability_pct"]

    allowed = batting_order.isna() | (batting_order <= 6)
    allowed = allowed | (
        (batting_order == 7)
        & (edge >= LINEUP_SLOT_7_MIN_EDGE)
        & (probability >= LINEUP_SLOT_7_MIN_PROBABILITY)
    )
    allowed = allowed | (
        batting_order.isin([8, 9])
        & (edge >= LINEUP_SLOT_8_9_MIN_EDGE)
        & (probability >= LINEUP_SLOT_8_9_MIN_PROBABILITY)
    )
    return output[allowed].copy()


def apply_rule(
    rows: pd.DataFrame,
    min_edge_pct: float,
    min_probability_pct: float,
    max_implied_pct: float | None,
    min_american_odds: float | None,
    min_books: int,
    max_batting_order: int | None,
    strict_lineup_slots: bool,
    require_pitcher_history: bool,
) -> pd.DataFrame:
    selected = rows[
        (rows["blended_edge_pct"] >= min_edge_pct)
        & (rows["blended_probability_pct"] >= min_probability_pct)
        & (rows["available_books_count"] >= min_books)
    ].copy()

    if max_implied_pct is not None:
        selected = selected[selected["market_probability"] * 100 <= max_implied_pct].copy()

    if min_american_odds is not None:
        selected = selected[selected["american_odds_numeric"] >= min_american_odds].copy()

    if max_batting_order is not None:
        selected = selected[
            selected["batting_order_numeric"].isna()
            | (selected["batting_order_numeric"] <= max_batting_order)
        ].copy()

    if strict_lineup_slots:
        selected = apply_lineup_slot_rules(selected)

    if require_pitcher_history:
        selected = selected[selected["has_pitcher_history"]].copy()

    return selected


def summarize_selection(rows: pd.DataFrame) -> dict:
    if len(rows) == 0:
        return {
            "bets": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "avg_implied_probability_pct": None,
            "avg_edge_pct": None,
            "flat_unit_profit": None,
            "flat_roi_pct": None,
            "half_kelly_staked_units": None,
            "half_kelly_unit_profit": None,
            "half_kelly_roi_pct": None,
        }

    selected = rows.copy()
    flat_profit = selected["unit_profit"].sum()
    staked_units = selected["half_kelly_units"].sum()
    sized_profit = (selected["unit_profit"] * selected["half_kelly_units"]).sum()
    return {
        "bets": len(selected),
        "hit_rate_pct": format_value(selected["actual_hit"].mean() * 100, 1),
        "avg_probability_pct": format_value(selected["blended_probability_pct"].mean(), 1),
        "avg_implied_probability_pct": format_value((selected["market_probability"] * 100).mean(), 1),
        "avg_edge_pct": format_value(selected["blended_edge_pct"].mean(), 1),
        "flat_unit_profit": format_value(flat_profit, 2),
        "flat_roi_pct": format_value(flat_profit / len(selected) * 100, 1),
        "half_kelly_staked_units": format_value(staked_units, 2),
        "half_kelly_unit_profit": format_value(sized_profit, 2),
        "half_kelly_roi_pct": format_value(sized_profit / staked_units * 100, 1) if staked_units else None,
    }


def summarize_rule(rule: dict, train_rows: pd.DataFrame, validation_rows: pd.DataFrame) -> dict:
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


def build_rule_grid(train_rows: pd.DataFrame, validation_rows: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for min_edge_pct in EDGE_THRESHOLDS:
        for min_probability_pct in PROBABILITY_THRESHOLDS:
            for max_implied_pct in MAX_IMPLIED_THRESHOLDS:
                for min_american_odds in MIN_AMERICAN_ODDS:
                    for min_books in MIN_BOOKS:
                        for max_batting_order in MAX_BATTING_ORDER:
                            for strict_lineup_slots in STRICT_LINEUP_SLOTS:
                                for require_pitcher_history in REQUIRE_PITCHER_HISTORY:
                                    rows.append(
                                        summarize_rule(
                                            {
                                                "min_edge_pct": min_edge_pct,
                                                "min_probability_pct": min_probability_pct,
                                                "max_implied_pct": max_implied_pct,
                                                "min_american_odds": min_american_odds,
                                                "min_books": min_books,
                                                "max_batting_order": max_batting_order,
                                                "strict_lineup_slots": strict_lineup_slots,
                                                "require_pitcher_history": require_pitcher_history,
                                            },
                                            train_rows=train_rows,
                                            validation_rows=validation_rows,
                                        )
                                    )
    return pd.DataFrame(rows)


def prepare_threshold_rows(matched_rows: pd.DataFrame) -> pd.DataFrame:
    rows = add_threshold_columns(matched_rows)
    if "odds_quality_flag" in rows.columns:
        rows = rows[trusted_odds_mask(rows)].copy()
    best_rows = best_edge_rows(rows, "blended_probability")
    return add_threshold_columns(best_rows)


def viable_rules(summary_df: pd.DataFrame, min_train_bets: int, min_validation_bets: int) -> pd.DataFrame:
    return summary_df[
        (summary_df["train_bets"] >= min_train_bets)
        & (summary_df["validation_bets"] >= min_validation_bets)
    ].copy()


def build_report(
    summary_df: pd.DataFrame,
    source_df: pd.DataFrame,
    validation_start: str,
    model_label: str,
    csv_path: Path,
    min_train_bets: int,
    min_validation_bets: int,
) -> str:
    viable = viable_rules(summary_df, min_train_bets, min_validation_bets)
    best_validation_roi = viable.sort_values(
        ["validation_flat_roi_pct", "validation_bets", "train_flat_roi_pct"],
        ascending=[False, False, False],
    ).head(20)
    best_validation_profit = viable.sort_values(
        ["validation_flat_unit_profit", "validation_flat_roi_pct", "validation_bets"],
        ascending=[False, False, False],
    ).head(20)
    stable = viable[
        (viable["train_flat_roi_pct"] > 0)
        & (viable["validation_flat_roi_pct"] > 0)
    ].copy()
    stable_display = stable.sort_values(
        ["validation_flat_roi_pct", "train_flat_roi_pct", "validation_bets"],
        ascending=[False, False, False],
    ).head(20)

    current_rule = summary_df[
        (summary_df["min_edge_pct"] == DEFAULT_MIN_EDGE)
        & (summary_df["min_probability_pct"] == DEFAULT_MIN_RECOMMENDED_PROBABILITY)
        & (summary_df["max_implied_pct"] == DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY)
        & (summary_df["min_american_odds"].isna())
        & (summary_df["min_books"] == 1)
        & (summary_df["max_batting_order"].isna())
        & (summary_df["strict_lineup_slots"] == True)
        & (summary_df["require_pitcher_history"] == False)
    ].head(1)

    top_row = best_validation_roi.iloc[0] if len(best_validation_roi) else None
    dates = sorted(pd.to_datetime(source_df["game_date"]).dt.date.unique()) if len(source_df) else []

    if top_row is not None:
        executive_note = (
            f"- Best validation ROI rule: edge >= **{top_row['min_edge_pct']}%**, "
            f"probability >= **{top_row['min_probability_pct']}%**, min books **{top_row['min_books']}**, "
            f"validation ROI **{top_row['validation_flat_roi_pct']}%** over **{int(top_row['validation_bets'])}** bets."
        )
    else:
        executive_note = f"- No rule met the {min_train_bets}/{min_validation_bets} train/validation bet minimums."

    return "\n".join(
        [
            "# Recommendation Threshold Tuning",
            "",
            "This report searches stricter recommendation rules using best-price historical SportsGameOdds rows and a train/validation split.",
            "",
            "## Executive Read",
            "",
            executive_note,
            "- Ranking is based on validation performance, not just in-sample historical ROI.",
            "- These rows tune screening rules; they do not guarantee future betting profit.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Best-price source rows: **{len(source_df)}**",
            "- Odds quality filter: **fresh_pregame only**",
            f"- Validation start: **{validation_start}**",
            f"- Minimum train bets: **{min_train_bets}**",
            f"- Minimum validation bets: **{min_validation_bets}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Current Rule Approximation",
            "",
            markdown_table(current_rule),
            "",
            "## Best Validation ROI",
            "",
            markdown_table(best_validation_roi),
            "",
            "## Best Validation Profit",
            "",
            markdown_table(best_validation_profit),
            "",
            "## Positive Train And Validation ROI",
            "",
            markdown_table(stable_display),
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
    source_rows = prepare_threshold_rows(matched_rows)
    validation_start = pd.Timestamp(args.validation_start)
    train_rows = source_rows[pd.to_datetime(source_rows["game_date"]) < validation_start].copy()
    validation_rows = source_rows[pd.to_datetime(source_rows["game_date"]) >= validation_start].copy()
    summary_df = build_rule_grid(train_rows, validation_rows)

    csv_path = REPORTS_PATH / "recommendation_threshold_tuning.csv"
    report_path = REPORTS_PATH / "recommendation_threshold_tuning.md"
    latest_path = REPORTS_PATH / "latest_recommendation_threshold_tuning.md"
    summary_df.to_csv(csv_path, index=False)
    write_report(
        build_report(
            summary_df=summary_df,
            source_df=source_rows,
            validation_start=args.validation_start,
            model_label=model_label,
            csv_path=csv_path,
            min_train_bets=args.min_train_bets,
            min_validation_bets=args.min_validation_bets,
        ),
        report_path,
        latest_path,
    )

    print(f"Matched rows: {len(matched_rows)}")
    print(f"Best-price source rows: {len(source_rows)}")
    print(f"Wrote threshold tuning CSV: {csv_path}")
    print(f"Wrote threshold tuning report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument("--validation-start", default="2026-03-18")
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--use-current-model", action="store_true")
    parser.add_argument("--min-train-bets", type=int, default=100)
    parser.add_argument("--min-validation-bets", type=int, default=30)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
