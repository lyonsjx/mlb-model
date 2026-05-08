from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
import sys
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from backend.recommendation_rules import (
    PORTFOLIO_MAX_OFFICIAL_PER_GAME,
    PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME,
    PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER,
    strategy_thresholds,
)
from scripts.model_lab_utils import (
    DEFAULT_HOLDOUT_START,
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    PROJECT_ROOT,
    REPORTS_PATH,
    load_historical_model_market_rows,
    markdown_table,
    write_report,
)
from scripts.tune_recommendation_thresholds import apply_rule, prepare_threshold_rows


TEAM_GAME_CAPS = [1, 2, 3, 4]
FULL_GAME_CAPS = [3, 4, 5, 6, 7]
THIRD_PLUS_STAKE_MULTIPLIERS = [0.50, 0.75, 1.00]
EDGE_SCORE_WEIGHTS = [1.0, 2.0, 3.0]


def format_value(value: Any, decimals: int = 2):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def american_odds_to_profit_units(american_odds: float, actual_hit: float) -> float:
    if not bool(actual_hit):
        return -1.0
    odds = float(american_odds)
    if odds > 0:
        return odds / 100
    return 100 / abs(odds)


def portfolio_text(value: Any) -> str:
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    return str(value).strip()


def portfolio_date_text(value: Any) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return portfolio_text(value)
    return parsed.date().isoformat()


def portfolio_team_text(value: Any) -> str:
    return portfolio_text(value).upper()


def portfolio_game_key(row: pd.Series, fallback_index: int) -> str:
    game_pk = portfolio_text(row.get("game_pk"))
    if game_pk:
        return f"pk|{game_pk}"

    game_date = portfolio_date_text(row.get("game_date"))
    team = portfolio_team_text(row.get("join_team", row.get("team")))
    opponent = portfolio_team_text(row.get("join_opponent", row.get("opponent")))
    if game_date and team and opponent:
        return f"date|{game_date}|{'@'.join(sorted([team, opponent]))}"

    return f"row|{fallback_index}"


def portfolio_team_game_key(row: pd.Series, fallback_index: int) -> str:
    game_pk = portfolio_text(row.get("game_pk"))
    team = portfolio_team_text(row.get("join_team", row.get("team")))
    if game_pk and team:
        return f"pk|{game_pk}|{team}"

    game_date = portfolio_date_text(row.get("game_date"))
    opponent = portfolio_team_text(row.get("join_opponent", row.get("opponent")))
    if game_date and team and opponent:
        return f"date|{game_date}|{team}|{opponent}"

    return f"row|{fallback_index}"


def current_threshold_rule() -> dict[str, Any]:
    thresholds = strategy_thresholds({"strategy_mode": "balanced"})
    return {
        "min_edge_pct": float(thresholds["min_edge_pct"]),
        "min_probability_pct": float(thresholds["min_probability_pct"]),
        "max_implied_pct": thresholds["max_implied_probability_pct"],
        "min_american_odds": None,
        "min_books": 1,
        "max_batting_order": None,
        "strict_lineup_slots": True,
        "require_pitcher_history": False,
    }


def prepare_portfolio_source_rows(matched_rows: pd.DataFrame) -> pd.DataFrame:
    rows = prepare_threshold_rows(matched_rows)
    selected = apply_rule(rows, **current_threshold_rule()).copy()
    if len(selected) == 0:
        return selected

    selected["game_date"] = pd.to_datetime(selected["game_date"], errors="coerce")
    selected["blended_probability_pct"] = pd.to_numeric(selected["blended_probability_pct"], errors="coerce")
    selected["blended_edge_pct"] = pd.to_numeric(selected["blended_edge_pct"], errors="coerce")
    selected["market_probability"] = pd.to_numeric(selected["market_probability"], errors="coerce")
    selected["american_odds"] = pd.to_numeric(selected["american_odds"], errors="coerce")
    selected["actual_hit"] = pd.to_numeric(selected["actual_hit"], errors="coerce").fillna(0)
    if "unit_profit" not in selected.columns or selected["unit_profit"].isna().all():
        selected["unit_profit"] = selected.apply(
            lambda row: american_odds_to_profit_units(row["american_odds"], row["actual_hit"]),
            axis=1,
        )
    else:
        selected["unit_profit"] = pd.to_numeric(selected["unit_profit"], errors="coerce")
    return selected.dropna(subset=["game_date", "blended_probability_pct", "blended_edge_pct", "american_odds"])


def sort_portfolio_candidates(rows: pd.DataFrame, edge_score_weight: float) -> pd.DataFrame:
    ranked = rows.copy()
    ranked["_portfolio_score"] = ranked["blended_probability_pct"] + (
        pd.to_numeric(ranked["blended_edge_pct"], errors="coerce") * edge_score_weight
    )
    ranked["_portfolio_implied"] = pd.to_numeric(ranked["market_probability"], errors="coerce").fillna(9) * 100
    return (
        ranked.sort_values(
            ["_portfolio_score", "blended_probability_pct", "blended_edge_pct", "_portfolio_implied"],
            ascending=[False, False, False, True],
        )
        .drop(columns=["_portfolio_score", "_portfolio_implied"])
        .reset_index(drop=True)
    )


def apply_portfolio_rule(
    rows: pd.DataFrame,
    max_per_team_game: int,
    max_per_game: int,
    third_plus_stake_multiplier: float,
    edge_score_weight: float,
) -> pd.DataFrame:
    if len(rows) == 0:
        return rows.copy()

    ranked = sort_portfolio_candidates(rows, edge_score_weight)
    team_game_counts: Counter[str] = Counter()
    game_counts: Counter[str] = Counter()
    kept_rows = []

    for fallback_index, row in ranked.iterrows():
        row_copy = row.copy()
        team_game_key = portfolio_team_game_key(row_copy, fallback_index)
        game_key = portfolio_game_key(row_copy, fallback_index)
        next_team_game_count = team_game_counts[team_game_key] + 1
        next_game_count = game_counts[game_key] + 1

        if next_team_game_count > max_per_team_game or next_game_count > max_per_game:
            continue

        stake_multiplier = third_plus_stake_multiplier if next_team_game_count >= 3 else 1.0
        row_copy["portfolio_team_game_pick_number"] = next_team_game_count
        row_copy["portfolio_game_pick_number"] = next_game_count
        row_copy["portfolio_stake_multiplier"] = stake_multiplier
        row_copy["portfolio_sized_unit_profit"] = float(row_copy["unit_profit"]) * stake_multiplier
        row_copy["portfolio_staked_units"] = stake_multiplier
        kept_rows.append(row_copy)
        team_game_counts[team_game_key] += 1
        game_counts[game_key] += 1

    if not kept_rows:
        return ranked.iloc[0:0].copy()

    return pd.DataFrame(kept_rows).reset_index(drop=True)


def max_drawdown_units(daily_profit: pd.Series) -> float | None:
    if len(daily_profit) == 0:
        return None
    equity = daily_profit.cumsum()
    drawdown = equity - equity.cummax().clip(lower=0)
    return format_value(abs(min(0.0, float(drawdown.min()))), 2)


def summarize_selection(source_rows: pd.DataFrame, selected_rows: pd.DataFrame) -> dict[str, Any]:
    if len(selected_rows) == 0:
        return {
            "candidate_bets": int(len(source_rows)),
            "bets": 0,
            "portfolio_excluded_bets": int(len(source_rows)),
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "avg_edge_pct": None,
            "flat_unit_profit": None,
            "flat_roi_pct": None,
            "staked_units": None,
            "sized_unit_profit": None,
            "sized_roi_pct": None,
            "max_drawdown_units": None,
            "worst_day_units": None,
            "avg_bets_per_day": None,
            "max_bets_per_day": None,
            "max_team_game_picks": None,
        }

    selected = selected_rows.copy()
    selected["portfolio_staked_units"] = pd.to_numeric(selected["portfolio_staked_units"], errors="coerce").fillna(1)
    selected["portfolio_sized_unit_profit"] = pd.to_numeric(selected["portfolio_sized_unit_profit"], errors="coerce")
    daily_profit = selected.groupby(selected["game_date"].dt.date)["portfolio_sized_unit_profit"].sum().sort_index()
    daily_counts = selected.groupby(selected["game_date"].dt.date).size()
    team_game_counts = selected.groupby(
        selected.apply(lambda row: portfolio_team_game_key(row, int(row.name)), axis=1),
        dropna=False,
    ).size()

    staked_units = selected["portfolio_staked_units"].sum()
    flat_profit = selected["unit_profit"].sum()
    sized_profit = selected["portfolio_sized_unit_profit"].sum()
    return {
        "candidate_bets": int(len(source_rows)),
        "bets": int(len(selected)),
        "portfolio_excluded_bets": int(len(source_rows) - len(selected)),
        "hit_rate_pct": format_value(selected["actual_hit"].mean() * 100, 1),
        "avg_probability_pct": format_value(selected["blended_probability_pct"].mean(), 1),
        "avg_edge_pct": format_value(selected["blended_edge_pct"].mean(), 1),
        "flat_unit_profit": format_value(flat_profit, 2),
        "flat_roi_pct": format_value(flat_profit / len(selected) * 100, 1),
        "staked_units": format_value(staked_units, 2),
        "sized_unit_profit": format_value(sized_profit, 2),
        "sized_roi_pct": format_value(sized_profit / staked_units * 100, 1) if staked_units else None,
        "max_drawdown_units": max_drawdown_units(daily_profit),
        "worst_day_units": format_value(daily_profit.min(), 2),
        "avg_bets_per_day": format_value(daily_counts.mean(), 1),
        "max_bets_per_day": int(daily_counts.max()) if len(daily_counts) else None,
        "max_team_game_picks": int(team_game_counts.max()) if len(team_game_counts) else None,
    }


def summarize_rule(rule: dict[str, Any], train_rows: pd.DataFrame, validation_rows: pd.DataFrame) -> dict[str, Any]:
    train_selected = apply_portfolio_rule(train_rows, **rule)
    validation_selected = apply_portfolio_rule(validation_rows, **rule)
    output = {**rule}
    output["is_current_rule"] = (
        int(rule["max_per_team_game"]) == PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME
        and int(rule["max_per_game"]) == PORTFOLIO_MAX_OFFICIAL_PER_GAME
        and float(rule["third_plus_stake_multiplier"]) == PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER
        and float(rule["edge_score_weight"]) == 2.0
    )
    for key, value in summarize_selection(train_rows, train_selected).items():
        output[f"train_{key}"] = value
    for key, value in summarize_selection(validation_rows, validation_selected).items():
        output[f"validation_{key}"] = value
    return output


def build_rule_grid(train_rows: pd.DataFrame, validation_rows: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for max_per_team_game in TEAM_GAME_CAPS:
        for max_per_game in FULL_GAME_CAPS:
            for third_plus_stake_multiplier in THIRD_PLUS_STAKE_MULTIPLIERS:
                for edge_score_weight in EDGE_SCORE_WEIGHTS:
                    if max_per_game < max_per_team_game:
                        continue
                    rows.append(
                        summarize_rule(
                            {
                                "max_per_team_game": max_per_team_game,
                                "max_per_game": max_per_game,
                                "third_plus_stake_multiplier": third_plus_stake_multiplier,
                                "edge_score_weight": edge_score_weight,
                            },
                            train_rows=train_rows,
                            validation_rows=validation_rows,
                        )
                    )
    return pd.DataFrame(rows)


def viable_rules(summary_df: pd.DataFrame, min_train_bets: int, min_validation_bets: int) -> pd.DataFrame:
    return summary_df[
        (summary_df["train_bets"] >= min_train_bets)
        & (summary_df["validation_bets"] >= min_validation_bets)
        & (summary_df["train_sized_roi_pct"] > 0)
        & (summary_df["validation_sized_roi_pct"] > 0)
    ].copy()


def current_rule_row(summary_df: pd.DataFrame) -> pd.DataFrame:
    current = summary_df[summary_df["is_current_rule"] == True].copy()
    if len(current):
        return current.head(1)
    return pd.DataFrame()


def choose_recommended_rule(
    summary_df: pd.DataFrame,
    min_train_bets: int,
    min_validation_bets: int,
    min_roi_improvement_pct: float,
    max_drawdown_worse_multiplier: float,
    max_train_roi_drop_pct: float,
) -> dict[str, Any]:
    current_df = current_rule_row(summary_df)
    current = current_df.iloc[0].to_dict() if len(current_df) else None
    viable = viable_rules(summary_df, min_train_bets, min_validation_bets)
    if len(viable) == 0:
        return {
            "action": "keep_current",
            "reason": "No candidate met train/validation volume and positive ROI guardrails.",
            "current_rule": current,
            "recommended_rule": current,
        }

    ranked = viable.sort_values(
        ["validation_sized_roi_pct", "validation_sized_unit_profit", "validation_bets"],
        ascending=[False, False, False],
    )
    best = ranked.iloc[0].to_dict()
    if current is None:
        return {
            "action": "review_candidate",
            "reason": "Current rule row was not present in the grid.",
            "current_rule": None,
            "recommended_rule": best,
        }

    current_roi = float(current.get("validation_sized_roi_pct") or 0)
    current_train_roi = float(current.get("train_sized_roi_pct") or 0)
    best_roi = float(best.get("validation_sized_roi_pct") or 0)
    best_train_roi = float(best.get("train_sized_roi_pct") or 0)
    current_drawdown = float(current.get("validation_max_drawdown_units") or 0)
    best_drawdown = float(best.get("validation_max_drawdown_units") or 0)
    drawdown_limit = current_drawdown * max_drawdown_worse_multiplier if current_drawdown > 0 else None

    if best.get("is_current_rule"):
        action = "keep_current"
        reason = "The current portfolio rule is already the top guarded candidate."
    elif best_roi < current_roi + min_roi_improvement_pct:
        action = "keep_current"
        reason = (
            f"Best candidate improved validation ROI by {best_roi - current_roi:.1f} pts, "
            f"below the {min_roi_improvement_pct:.1f} pt promotion guardrail."
        )
    elif best_train_roi < current_train_roi - max_train_roi_drop_pct:
        action = "keep_current"
        reason = (
            f"Best candidate train ROI was {best_train_roi:.1f}% vs current {current_train_roi:.1f}%, "
            f"below the allowed {max_train_roi_drop_pct:.1f} pt train-stability guardrail."
        )
    elif drawdown_limit is not None and best_drawdown > drawdown_limit:
        action = "keep_current"
        reason = (
            f"Best candidate validation drawdown was {best_drawdown:.2f}u, "
            f"above the {drawdown_limit:.2f}u guardrail."
        )
    else:
        action = "promote_candidate"
        reason = (
            f"Candidate cleared guardrails: validation ROI {best_roi:.1f}% vs current {current_roi:.1f}%, "
            f"drawdown {best_drawdown:.2f}u."
        )

    return {
        "action": action,
        "reason": reason,
        "current_rule": current,
        "recommended_rule": best if action == "promote_candidate" else current,
        "best_candidate": best,
    }


def compact_rule_columns(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "max_per_team_game",
        "max_per_game",
        "third_plus_stake_multiplier",
        "edge_score_weight",
        "is_current_rule",
        "validation_bets",
        "validation_portfolio_excluded_bets",
        "validation_hit_rate_pct",
        "validation_avg_probability_pct",
        "validation_avg_edge_pct",
        "validation_sized_unit_profit",
        "validation_sized_roi_pct",
        "validation_max_drawdown_units",
        "validation_worst_day_units",
        "train_bets",
        "train_sized_roi_pct",
    ]
    return df[[column for column in columns if column in df.columns]].copy()


def build_report(
    summary_df: pd.DataFrame,
    source_rows: pd.DataFrame,
    train_rows: pd.DataFrame,
    validation_rows: pd.DataFrame,
    validation_start: str,
    model_label: str,
    csv_path: Path,
    recommendation_path: Path,
    recommendation: dict[str, Any],
    min_train_bets: int,
    min_validation_bets: int,
) -> str:
    viable = viable_rules(summary_df, min_train_bets, min_validation_bets)
    current = compact_rule_columns(current_rule_row(summary_df))
    best_roi = compact_rule_columns(
        viable.sort_values(
            ["validation_sized_roi_pct", "validation_sized_unit_profit", "validation_bets"],
            ascending=[False, False, False],
        ).head(20)
    )
    best_profit = compact_rule_columns(
        viable.sort_values(
            ["validation_sized_unit_profit", "validation_sized_roi_pct", "validation_bets"],
            ascending=[False, False, False],
        ).head(20)
    )
    lowest_drawdown = compact_rule_columns(
        viable.sort_values(
            ["validation_max_drawdown_units", "validation_sized_roi_pct", "validation_bets"],
            ascending=[True, False, False],
        ).head(20)
    )

    dates = sorted(pd.to_datetime(source_rows["game_date"]).dt.date.unique()) if len(source_rows) else []
    recommended_rule = recommendation.get("recommended_rule") or {}
    executive_note = (
        f"- Action: **{recommendation['action']}**. {recommendation['reason']}"
    )
    recommended_note = (
        f"- Recommended portfolio settings: team/game cap **{recommended_rule.get('max_per_team_game')}**, "
        f"full-game cap **{recommended_rule.get('max_per_game')}**, "
        f"3rd+ stake multiplier **{recommended_rule.get('third_plus_stake_multiplier')}**, "
        f"score edge weight **{recommended_rule.get('edge_score_weight')}**."
        if recommended_rule
        else "- Recommended portfolio settings: **N/A**"
    )

    return "\n".join(
        [
            "# Portfolio Rule Tuning",
            "",
            "This report tests same-team/game concentration controls on top of the current balanced recommendation rules.",
            "",
            "## Executive Read",
            "",
            executive_note,
            recommended_note,
            "- Ranking is based on validation performance with train/validation volume and drawdown guardrails.",
            "- This report recommends rules; production constants still require an explicit code change before promotion.",
            "",
            "## Data Scanned",
            "",
            f"- Model mode: **{model_label}**",
            f"- Current-rule candidate rows: **{len(source_rows)}**",
            f"- Train rows: **{len(train_rows)}**",
            f"- Validation rows: **{len(validation_rows)}**",
            f"- Validation start: **{validation_start}**",
            f"- Minimum train bets: **{min_train_bets}**",
            f"- Minimum validation bets: **{min_validation_bets}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            f"- Recommendation JSON: `{recommendation_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Current Production Rule",
            "",
            markdown_table(current),
            "",
            "## Best Validation ROI",
            "",
            markdown_table(best_roi),
            "",
            "## Best Validation Profit",
            "",
            markdown_table(best_profit),
            "",
            "## Lowest Validation Drawdown",
            "",
            markdown_table(lowest_drawdown),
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
    source_rows = prepare_portfolio_source_rows(matched_rows)
    validation_start = pd.Timestamp(args.validation_start)
    train_rows = source_rows[pd.to_datetime(source_rows["game_date"]) < validation_start].copy()
    validation_rows = source_rows[pd.to_datetime(source_rows["game_date"]) >= validation_start].copy()
    summary_df = build_rule_grid(train_rows, validation_rows)
    recommendation = choose_recommended_rule(
        summary_df=summary_df,
        min_train_bets=args.min_train_bets,
        min_validation_bets=args.min_validation_bets,
        min_roi_improvement_pct=args.min_roi_improvement_pct,
        max_drawdown_worse_multiplier=args.max_drawdown_worse_multiplier,
        max_train_roi_drop_pct=args.max_train_roi_drop_pct,
    )

    csv_path = REPORTS_PATH / "portfolio_rule_tuning.csv"
    report_path = REPORTS_PATH / "portfolio_rule_tuning.md"
    latest_report_path = REPORTS_PATH / "latest_portfolio_rule_tuning.md"
    recommendation_path = REPORTS_PATH / "portfolio_rule_recommendation.json"
    latest_recommendation_path = REPORTS_PATH / "latest_portfolio_rule_recommendation.json"
    summary_df.to_csv(csv_path, index=False)
    recommendation_payload = {
        "generated_at": pd.Timestamp.now("UTC").isoformat(),
        "validation_start": args.validation_start,
        "model_label": model_label,
        **recommendation,
    }
    recommendation_path.write_text(json.dumps(recommendation_payload, indent=2, default=str), encoding="utf-8")
    latest_recommendation_path.write_text(json.dumps(recommendation_payload, indent=2, default=str), encoding="utf-8")
    write_report(
        build_report(
            summary_df=summary_df,
            source_rows=source_rows,
            train_rows=train_rows,
            validation_rows=validation_rows,
            validation_start=args.validation_start,
            model_label=model_label,
            csv_path=csv_path,
            recommendation_path=recommendation_path,
            recommendation=recommendation,
            min_train_bets=args.min_train_bets,
            min_validation_bets=args.min_validation_bets,
        ),
        report_path,
        latest_report_path,
    )

    print(f"Matched rows: {len(matched_rows)}")
    print(f"Current-rule source rows: {len(source_rows)}")
    print(f"Wrote portfolio tuning CSV: {csv_path}")
    print(f"Wrote portfolio tuning report: {report_path}")
    print(f"Recommendation action: {recommendation['action']}")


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
    parser.add_argument("--min-roi-improvement-pct", type=float, default=2.5)
    parser.add_argument("--max-drawdown-worse-multiplier", type=float, default=1.25)
    parser.add_argument("--max-train-roi-drop-pct", type=float, default=0.5)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
