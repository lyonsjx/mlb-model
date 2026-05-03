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
    betting_profit_summary,
    kelly_fraction,
    load_historical_model_market_rows,
    markdown_table,
    write_report,
)


EDGE_THRESHOLDS = [0, 2, 3, 4, 5, 6, 8, 10, 12]
PROBABILITY_THRESHOLDS = [50, 53, 55, 57, 60, 62, 65]
MAX_IMPLIED_THRESHOLDS = [None, 65, 62, 60, 58]
MIN_AMERICAN_ODDS = [None, -250, -200, -175, -150, -125]
MIN_BETS_FOR_LEADERBOARD = 100


def apply_strategy_filters(
    rows: pd.DataFrame,
    min_edge: float,
    min_probability: float,
    max_implied: float | None,
    min_american_odds: float | None,
) -> pd.DataFrame:
    selected = rows[
        (rows["_strategy_edge_pct"] >= min_edge)
        & (rows["_strategy_probability"] * 100 >= min_probability)
    ].copy()

    if max_implied is not None:
        selected = selected[selected["market_probability"] * 100 <= max_implied].copy()

    if min_american_odds is not None:
        selected = selected[pd.to_numeric(selected["american_odds"], errors="coerce") >= min_american_odds].copy()

    return selected


def summarize_strategy(
    best_df: pd.DataFrame,
    probability_column: str,
    strategy_label: str,
    min_edge: float,
    min_probability: float,
    max_implied: float | None,
    min_american_odds: float | None,
) -> dict:
    selected = apply_strategy_filters(
        best_df,
        min_edge=min_edge,
        min_probability=min_probability,
        max_implied=max_implied,
        min_american_odds=min_american_odds,
    )

    if len(selected):
        selected["half_kelly_units"] = selected.apply(
            lambda row: kelly_fraction(
                row["_strategy_probability"],
                row["american_odds"],
                multiplier=0.5,
                cap=0.02,
            )
            * 100,
            axis=1,
        )
        avg_probability_pct = selected["_strategy_probability"].mean() * 100
        avg_implied_pct = selected["market_probability"].mean() * 100
        avg_edge_pct = selected["_strategy_edge_pct"].mean()
    else:
        selected["half_kelly_units"] = []
        avg_probability_pct = None
        avg_implied_pct = None
        avg_edge_pct = None

    profit = betting_profit_summary(selected, stake_column="half_kelly_units")
    return {
        "strategy": strategy_label,
        "min_edge_pct": min_edge,
        "min_probability_pct": min_probability,
        "max_implied_pct": max_implied,
        "min_american_odds": min_american_odds,
        "bets": profit["bets"],
        "hit_rate_pct": profit["hit_rate_pct"],
        "avg_probability_pct": round(avg_probability_pct, 1) if avg_probability_pct is not None else None,
        "avg_implied_probability_pct": round(avg_implied_pct, 1) if avg_implied_pct is not None else None,
        "avg_edge_pct": round(avg_edge_pct, 1) if avg_edge_pct is not None else None,
        "flat_unit_profit": profit["flat_unit_profit"],
        "flat_roi_pct": profit["flat_roi_pct"],
        "half_kelly_staked_units": profit["staked_units"],
        "half_kelly_unit_profit": profit["sized_unit_profit"],
        "half_kelly_roi_pct": profit["sized_roi_pct"],
    }


def build_strategy_grid(source_df: pd.DataFrame) -> pd.DataFrame:
    strategies = [
        ("blend_75_model_25_market", "blended_probability"),
        ("raw_model_probability", "model_probability"),
        ("sportsbook_implied_probability", "market_probability"),
    ]
    rows = []
    for strategy_label, probability_column in strategies:
        strategy_best_df = best_edge_rows(source_df, probability_column)
        for min_edge in EDGE_THRESHOLDS:
            for min_probability in PROBABILITY_THRESHOLDS:
                for max_implied in MAX_IMPLIED_THRESHOLDS:
                    for min_american_odds in MIN_AMERICAN_ODDS:
                        rows.append(
                            summarize_strategy(
                                best_df=strategy_best_df,
                                probability_column=probability_column,
                                strategy_label=strategy_label,
                                min_edge=min_edge,
                                min_probability=min_probability,
                                max_implied=max_implied,
                                min_american_odds=min_american_odds,
                            )
                        )
    return pd.DataFrame(rows)


def build_report(summary_df: pd.DataFrame, matched_rows: pd.DataFrame, model_label: str, output_csv_path: Path) -> str:
    viable = summary_df[summary_df["bets"] >= MIN_BETS_FOR_LEADERBOARD].copy()
    best_flat = viable.sort_values(["flat_roi_pct", "bets"], ascending=[False, False]).head(20)
    best_sized = viable.sort_values(["half_kelly_roi_pct", "bets"], ascending=[False, False]).head(20)
    best_volume = viable.sort_values(["flat_unit_profit", "bets"], ascending=[False, False]).head(20)

    top_row = best_flat.iloc[0] if len(best_flat) else None
    dates = sorted(pd.to_datetime(matched_rows["game_date"]).dt.date.unique())
    return "\n".join(
        [
            "# Historical Betting Strategy Optimizer",
            "",
            "This report tests recommendation rules against historical SportsGameOdds hit-prop odds and settled Statcast results.",
            "",
            "## Executive Read",
            "",
            (
                f"- Best flat ROI strategy with at least {MIN_BETS_FOR_LEADERBOARD} bets: "
                f"**{top_row['strategy']}**, edge >= **{top_row['min_edge_pct']}%**, probability >= "
                f"**{top_row['min_probability_pct']}%**, ROI **{top_row['flat_roi_pct']}%** across "
                f"**{int(top_row['bets'])}** bets."
                if top_row is not None
                else f"- No strategy reached {MIN_BETS_FOR_LEADERBOARD} bets."
            ),
            "- Rows are deduped to the best available price per batter/game before applying filters.",
            "- ROI is historical and directional; use it to tune thresholds, not as a guarantee.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Matched odds/model rows: **{len(matched_rows)}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{output_csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            f"## Best Flat 1u ROI ({MIN_BETS_FOR_LEADERBOARD}+ Bets)",
            "",
            markdown_table(best_flat),
            "",
            f"## Best Half-Kelly ROI ({MIN_BETS_FOR_LEADERBOARD}+ Bets)",
            "",
            markdown_table(best_sized),
            "",
            f"## Best Total Flat Profit ({MIN_BETS_FOR_LEADERBOARD}+ Bets)",
            "",
            markdown_table(best_volume),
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
    summary_df = build_strategy_grid(matched_rows)

    csv_path = REPORTS_PATH / "historical_betting_strategy_optimizer.csv"
    report_path = REPORTS_PATH / "historical_betting_strategy_optimizer.md"
    latest_path = REPORTS_PATH / "latest_historical_betting_strategy_optimizer.md"
    summary_df.to_csv(csv_path, index=False)
    write_report(build_report(summary_df, matched_rows, model_label, csv_path), report_path, latest_path)

    print(f"Matched historical rows: {len(matched_rows)}")
    print(f"Wrote strategy CSV: {csv_path}")
    print(f"Wrote strategy report: {report_path}")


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
