from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from backend.recommendation_rules import (
    LINEUP_SLOT_7_MIN_EDGE,
    LINEUP_SLOT_7_MIN_PROBABILITY,
    LINEUP_SLOT_8_9_MIN_EDGE,
    LINEUP_SLOT_8_9_MIN_PROBABILITY,
)
from backend.project_paths import MODEL_MARKET_BLEND_MODEL_WEIGHT
from scripts.backtest_historical_sgo_model_market import (
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    join_odds_to_scored_rows,
    load_historical_odds,
    load_matchup_rows,
)
from scripts.model_lab_utils import REPORTS_PATH, markdown_table
from scripts.odds_quality import add_odds_quality_flags, trusted_odds_mask


MODEL_WEIGHTS = {
    "market": 0.00,
    "blend_25": 0.25,
    "blend_50": 0.50,
    "blend_75": 0.75,
    "model": 1.00,
}

GRID_PROBABILITY_SOURCES = ["blend_25", "blend_50", "blend_75", "model"]
GRID_EDGE_THRESHOLDS = [0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0]
GRID_PROBABILITY_THRESHOLDS = [50.0, 53.0, 55.0, 58.0, 60.0, 62.0]
GRID_MAX_IMPLIED_THRESHOLDS = [None, 62.0, 60.0]
GRID_MIN_AMERICAN_ODDS = [None, -200.0, -190.0, -175.0, -150.0]
GRID_MIN_BOOKS = [1, 3]
GRID_MAX_BATTING_ORDER = [None, 7, 6]
GRID_REQUIRE_PITCHER_HISTORY = [False, True]

FIXED_STRATEGIES = {
    "current_production": {
        "probability_source": "blend_75",
        "min_edge_pct": 1.5,
        "min_probability_pct": 60.0,
        "max_implied_pct": None,
        "min_american_odds": -190.0,
        "min_books": 1,
        "max_batting_order": None,
        "strict_lineup_slots": True,
        "require_pitcher_history": False,
    },
    "candidate_75_model": {
        "probability_source": "blend_75",
        "min_edge_pct": 2.0,
        "min_probability_pct": 60.0,
        "max_implied_pct": None,
        "min_american_odds": -190.0,
        "min_books": 1,
        "max_batting_order": None,
        "strict_lineup_slots": True,
        "require_pitcher_history": False,
    },
}


@dataclass(frozen=True)
class WalkForwardFold:
    fold: int
    validation_start: pd.Timestamp
    validation_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp

    @property
    def validation_range(self) -> str:
        return f"{self.validation_start.date()} to {self.validation_end.date()}"

    @property
    def test_range(self) -> str:
        return f"{self.test_start.date()} to {self.test_end.date()}"


def fmt(value: Any, decimals: int = 2):
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    return round(float(value), decimals)


def pct(value: Any, decimals: int = 1):
    return fmt(float(value) * 100, decimals) if value is not None and not pd.isna(value) else None


def normalize_date_series(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.normalize()


def make_walk_forward_folds(
    odds_dates: list[pd.Timestamp],
    validation_days: int,
    test_days: int,
    max_folds: int | None,
) -> list[WalkForwardFold]:
    folds: list[WalkForwardFold] = []
    cursor = 0
    fold_number = 1
    while cursor + validation_days + test_days <= len(odds_dates):
        validation_dates = odds_dates[cursor : cursor + validation_days]
        test_dates = odds_dates[cursor + validation_days : cursor + validation_days + test_days]
        folds.append(
            WalkForwardFold(
                fold=fold_number,
                validation_start=validation_dates[0],
                validation_end=validation_dates[-1],
                test_start=test_dates[0],
                test_end=test_dates[-1],
            )
        )
        fold_number += 1
        cursor += test_days
        if max_folds is not None and len(folds) >= max_folds:
            break
    return folds


def score_with_model(model, rows: pd.DataFrame, feature_columns: list[str]) -> pd.DataFrame:
    scored = rows.copy()
    probability = model.predict_proba(scored[feature_columns])[:, 1]
    scored["model_probability"] = np.clip(probability.astype(float), 1e-6, 1 - 1e-6)
    scored["model_probability_pct"] = scored["model_probability"] * 100
    return scored


def add_probability_sources(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    output["market_probability"] = pd.to_numeric(output["market_probability"], errors="coerce")
    output["model_probability"] = pd.to_numeric(output["model_probability"], errors="coerce")
    for source, weight in MODEL_WEIGHTS.items():
        column = f"prob_{source}"
        output[column] = output["model_probability"] * weight + output["market_probability"] * (1 - weight)
        output[f"{source}_edge_pct"] = (output[column] - output["market_probability"]) * 100
    return output


def strategy_group_columns(rows: pd.DataFrame) -> list[str]:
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
    return [column for column in columns if column in rows.columns]


def prepare_strategy_universe(
    rows: pd.DataFrame,
    probability_source: str,
    require_trusted_odds: bool = True,
    min_minutes_before_first_pitch: float | None = None,
    first_available_only: bool = False,
) -> pd.DataFrame:
    probability_column = f"prob_{probability_source}"
    if probability_column not in rows.columns:
        raise ValueError(f"Missing probability source: {probability_source}")

    output = rows.copy()
    if require_trusted_odds and "odds_quality_flag" in output.columns:
        output = output[trusted_odds_mask(output)].copy()

    if min_minutes_before_first_pitch is not None and "odds_minutes_before_first_pitch" in output.columns:
        output = output[
            pd.to_numeric(output["odds_minutes_before_first_pitch"], errors="coerce") >= min_minutes_before_first_pitch
        ].copy()

    group_columns = strategy_group_columns(output)
    if first_available_only and group_columns and "odds_minutes_before_first_pitch" in output.columns:
        sort_columns = [*group_columns, "sportsbook", "odds_minutes_before_first_pitch"]
        available_sort_columns = [column for column in sort_columns if column in output.columns]
        output = (
            output.sort_values(available_sort_columns, ascending=[True] * (len(available_sort_columns) - 1) + [False])
            .drop_duplicates([column for column in [*group_columns, "sportsbook"] if column in output.columns], keep="first")
            .copy()
        )

    output["_strategy_probability"] = pd.to_numeric(output[probability_column], errors="coerce")
    output["_strategy_edge_pct"] = (output["_strategy_probability"] - output["market_probability"]) * 100
    output["batting_order_numeric"] = pd.to_numeric(output.get("batting_order"), errors="coerce")
    output["american_odds_numeric"] = pd.to_numeric(output["american_odds"], errors="coerce")
    output["available_books_count_numeric"] = pd.to_numeric(output.get("available_books_count", 1), errors="coerce").fillna(1)
    output["has_pitcher_history"] = (
        pd.to_numeric(output.get("opp_pitcher_games_before", pd.Series(1, index=output.index)), errors="coerce")
        .fillna(0)
        .ge(1)
    )
    output = output.dropna(subset=["_strategy_probability", "_strategy_edge_pct", "american_odds_numeric"])
    if not group_columns:
        return output.copy()
    return output.sort_values("_strategy_edge_pct", ascending=False).drop_duplicates(group_columns, keep="first").copy()


def apply_lineup_slot_rules(rows: pd.DataFrame) -> pd.DataFrame:
    if len(rows) == 0:
        return rows.copy()
    batting_order = rows["batting_order_numeric"]
    edge = rows["_strategy_edge_pct"]
    probability = rows["_strategy_probability"] * 100
    allowed = batting_order.isna() | batting_order.le(6)
    allowed = allowed | (
        batting_order.eq(7)
        & (edge >= LINEUP_SLOT_7_MIN_EDGE)
        & (probability >= LINEUP_SLOT_7_MIN_PROBABILITY)
    )
    allowed = allowed | (
        batting_order.isin([8, 9])
        & (edge >= LINEUP_SLOT_8_9_MIN_EDGE)
        & (probability >= LINEUP_SLOT_8_9_MIN_PROBABILITY)
    )
    return rows[allowed].copy()


def apply_strategy_rule(rows: pd.DataFrame, rule: dict[str, Any]) -> pd.DataFrame:
    selected = rows[
        (rows["_strategy_edge_pct"] >= float(rule["min_edge_pct"]))
        & (rows["_strategy_probability"] * 100 >= float(rule["min_probability_pct"]))
        & (rows["available_books_count_numeric"] >= int(rule.get("min_books") or 1))
    ].copy()

    max_implied = rule.get("max_implied_pct")
    if max_implied is not None:
        selected = selected[selected["market_probability"] * 100 <= float(max_implied)].copy()

    min_american_odds = rule.get("min_american_odds")
    if min_american_odds is not None:
        selected = selected[selected["american_odds_numeric"] >= float(min_american_odds)].copy()

    max_batting_order = rule.get("max_batting_order")
    if max_batting_order is not None:
        selected = selected[
            selected["batting_order_numeric"].isna()
            | selected["batting_order_numeric"].le(float(max_batting_order))
        ].copy()

    if rule.get("strict_lineup_slots", True):
        selected = apply_lineup_slot_rules(selected)

    if rule.get("require_pitcher_history", False):
        selected = selected[selected["has_pitcher_history"]].copy()

    return selected.copy()


def summarize_selection(rows: pd.DataFrame) -> dict[str, Any]:
    if len(rows) == 0:
        return {
            "bets": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "avg_implied_probability_pct": None,
            "avg_edge_pct": None,
            "unit_profit": 0.0,
            "roi_pct": None,
            "max_drawdown_units": None,
            "worst_day_units": None,
            "avg_bets_per_day": None,
        }
    output = rows.copy()
    output["unit_profit"] = pd.to_numeric(output["unit_profit"], errors="coerce").fillna(0)
    daily_profit = output.groupby(output["game_date"].dt.date)["unit_profit"].sum().sort_index()
    daily_counts = output.groupby(output["game_date"].dt.date).size()
    equity = daily_profit.cumsum()
    drawdown = equity - equity.cummax().clip(lower=0)
    profit = output["unit_profit"].sum()
    return {
        "bets": int(len(output)),
        "hit_rate_pct": pct(output["actual_hit"].mean()),
        "avg_probability_pct": pct(output["_strategy_probability"].mean()),
        "avg_implied_probability_pct": pct(output["market_probability"].mean()),
        "avg_edge_pct": fmt(output["_strategy_edge_pct"].mean(), 1),
        "unit_profit": fmt(profit, 2),
        "roi_pct": fmt(profit / len(output) * 100, 1),
        "max_drawdown_units": fmt(abs(min(0.0, float(drawdown.min()))), 2) if len(drawdown) else None,
        "worst_day_units": fmt(daily_profit.min(), 2) if len(daily_profit) else None,
        "avg_bets_per_day": fmt(daily_counts.mean(), 1) if len(daily_counts) else None,
    }


def probability_metrics(rows: pd.DataFrame) -> dict[str, Any]:
    if len(rows) == 0:
        return {
            "rows": 0,
            "actual_hit_rate_pct": None,
            "avg_model_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
            "roc_auc": None,
        }
    actual = pd.to_numeric(rows["actual_hit"], errors="coerce")
    probability = pd.to_numeric(rows["model_probability"], errors="coerce")
    clean = pd.DataFrame({"actual": actual, "probability": probability}).dropna()
    if len(clean) == 0:
        return probability_metrics(clean)
    auc = roc_auc_score(clean["actual"], clean["probability"]) if clean["actual"].nunique() > 1 else None
    return {
        "rows": int(len(clean)),
        "actual_hit_rate_pct": pct(clean["actual"].mean()),
        "avg_model_probability_pct": pct(clean["probability"].mean()),
        "calibration_error_pct": fmt((clean["actual"].mean() - clean["probability"].mean()) * 100, 2),
        "brier_score": fmt(brier_score_loss(clean["actual"], clean["probability"]), 5),
        "log_loss": fmt(log_loss(clean["actual"], clean["probability"], labels=[0, 1]), 5),
        "roc_auc": fmt(auc, 5) if auc is not None else None,
    }


def build_strategy_grid() -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []
    for probability_source in GRID_PROBABILITY_SOURCES:
        for min_edge_pct in GRID_EDGE_THRESHOLDS:
            for min_probability_pct in GRID_PROBABILITY_THRESHOLDS:
                for max_implied_pct in GRID_MAX_IMPLIED_THRESHOLDS:
                    for min_american_odds in GRID_MIN_AMERICAN_ODDS:
                        for min_books in GRID_MIN_BOOKS:
                            for max_batting_order in GRID_MAX_BATTING_ORDER:
                                for require_pitcher_history in GRID_REQUIRE_PITCHER_HISTORY:
                                    rules.append(
                                        {
                                            "probability_source": probability_source,
                                            "min_edge_pct": min_edge_pct,
                                            "min_probability_pct": min_probability_pct,
                                            "max_implied_pct": max_implied_pct,
                                            "min_american_odds": min_american_odds,
                                            "min_books": min_books,
                                            "max_batting_order": max_batting_order,
                                            "strict_lineup_slots": True,
                                            "require_pitcher_history": require_pitcher_history,
                                        }
                                    )
    return rules


def clean_rule_value(value: Any):
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    return value


def clean_rule(rule: dict[str, Any]) -> dict[str, Any]:
    return {key: clean_rule_value(value) for key, value in rule.items()}


def evaluate_rule(rows: pd.DataFrame, rule: dict[str, Any], require_trusted_odds: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]:
    rule = clean_rule(rule)
    universe = prepare_strategy_universe(
        rows,
        rule["probability_source"],
        require_trusted_odds=require_trusted_odds,
    )
    selected = apply_strategy_rule(universe, rule)
    return selected, summarize_selection(selected)


def tune_nested_rule(
    validation_rows: pd.DataFrame,
    rule_grid: list[dict[str, Any]],
    min_validation_bets: int,
) -> tuple[dict[str, Any], pd.DataFrame]:
    summaries = []
    universe_cache: dict[str, pd.DataFrame] = {}
    for rule in rule_grid:
        probability_source = rule["probability_source"]
        if probability_source not in universe_cache:
            universe_cache[probability_source] = prepare_strategy_universe(validation_rows, probability_source)
        selected = apply_strategy_rule(universe_cache[probability_source], rule)
        summary = summarize_selection(selected)
        summaries.append({**rule, **{f"validation_{key}": value for key, value in summary.items()}})
    summary_df = pd.DataFrame(summaries)
    viable = summary_df[summary_df["validation_bets"] >= min_validation_bets].copy()
    if len(viable) == 0:
        fallback = FIXED_STRATEGIES["current_production"].copy()
        return fallback, summary_df
    viable = viable.sort_values(
        ["validation_roi_pct", "validation_unit_profit", "validation_bets"],
        ascending=[False, False, False],
    )
    selected_rule = {
        key: viable.iloc[0][key]
        for key in [
            "probability_source",
            "min_edge_pct",
            "min_probability_pct",
            "max_implied_pct",
            "min_american_odds",
            "min_books",
            "max_batting_order",
            "strict_lineup_slots",
            "require_pitcher_history",
        ]
    }
    return clean_rule(selected_rule), summary_df


def add_price_bucket(rows: pd.DataFrame) -> pd.Series:
    odds = pd.to_numeric(rows["american_odds"], errors="coerce")
    return pd.cut(
        odds,
        bins=[-10000, -250, -200, -175, -150, -125, -100, 0, 10000],
        labels=["<=-250", "-249/-200", "-199/-175", "-174/-150", "-149/-125", "-124/-100", "-99/0", "plus-money"],
        include_lowest=True,
    ).astype(str)


def top_market_baseline(test_rows: pd.DataFrame, reference_rows: pd.DataFrame, label: str) -> pd.DataFrame:
    if len(reference_rows) == 0:
        return reference_rows.copy()
    universe = prepare_strategy_universe(test_rows, "market", require_trusted_odds=True)
    selected_frames = []
    for game_date, reference_group in reference_rows.groupby(reference_rows["game_date"].dt.date):
        day_universe = universe[universe["game_date"].dt.date == game_date].copy()
        if len(day_universe) == 0:
            continue
        selected_frames.append(day_universe.sort_values("market_probability", ascending=False).head(len(reference_group)))
    if not selected_frames:
        return reference_rows.iloc[0:0].copy()
    selected = pd.concat(selected_frames, ignore_index=True)
    selected["baseline_label"] = label
    return selected


def random_price_matched_baseline(
    test_rows: pd.DataFrame,
    reference_rows: pd.DataFrame,
    label: str,
    seed: int,
) -> pd.DataFrame:
    if len(reference_rows) == 0:
        return reference_rows.copy()
    rng = np.random.default_rng(seed)
    universe = prepare_strategy_universe(test_rows, "market", require_trusted_odds=True)
    universe = universe.copy()
    universe["price_bucket"] = add_price_bucket(universe)
    reference = reference_rows.copy()
    reference["price_bucket"] = add_price_bucket(reference)
    sampled_rows = []
    for _, row in reference.iterrows():
        same_day = universe[universe["game_date"].dt.date == row["game_date"].date()]
        pool = same_day[same_day["price_bucket"].eq(row["price_bucket"])]
        if len(pool) == 0:
            pool = same_day
        if len(pool) == 0:
            continue
        sampled_rows.append(pool.iloc[int(rng.integers(0, len(pool)))])
    if not sampled_rows:
        return reference_rows.iloc[0:0].copy()
    sampled = pd.DataFrame(sampled_rows).reset_index(drop=True)
    sampled["baseline_label"] = label
    return sampled


def bootstrap_cluster_risk(rows: pd.DataFrame, label: str, iterations: int, seed: int) -> dict[str, Any]:
    if len(rows) == 0:
        return {
            "strategy": label,
            "bets": 0,
            "roi_pct": None,
            "roi_p05_pct": None,
            "roi_p95_pct": None,
            "profit_units": None,
            "profit_p05_units": None,
            "profit_p95_units": None,
            "max_drawdown_units": None,
            "probability_negative_period_pct": None,
            "observed_7_day_loss_rate_pct": None,
            "observed_14_day_loss_rate_pct": None,
            "observed_30_day_loss_rate_pct": None,
        }
    rng = np.random.default_rng(seed)
    selected = rows.copy()
    selected["unit_profit"] = pd.to_numeric(selected["unit_profit"], errors="coerce").fillna(0)
    daily = selected.groupby(selected["game_date"].dt.date)["unit_profit"].sum().sort_index()
    dates = np.array(daily.index)
    profits = daily.to_numpy(dtype=float)
    boot_roi = []
    boot_profit = []
    boot_drawdown = []
    for _ in range(iterations):
        indices = rng.integers(0, len(dates), size=len(dates))
        sampled = profits[indices]
        profit = float(sampled.sum())
        bets = max(1, int(selected.groupby(selected["game_date"].dt.date).size().reindex(dates).fillna(0).to_numpy()[indices].sum()))
        equity = pd.Series(sampled).cumsum()
        drawdown = equity - equity.cummax().clip(lower=0)
        boot_profit.append(profit)
        boot_roi.append(profit / bets * 100)
        boot_drawdown.append(abs(min(0.0, float(drawdown.min()))))

    def rolling_loss_rate(window: int):
        if len(daily) < window:
            return None
        return fmt(daily.rolling(window).sum().dropna().lt(0).mean() * 100, 1)

    summary = summarize_selection(selected)
    return {
        "strategy": label,
        "bets": summary["bets"],
        "roi_pct": summary["roi_pct"],
        "roi_p05_pct": fmt(np.quantile(boot_roi, 0.05), 1),
        "roi_p95_pct": fmt(np.quantile(boot_roi, 0.95), 1),
        "profit_units": summary["unit_profit"],
        "profit_p05_units": fmt(np.quantile(boot_profit, 0.05), 2),
        "profit_p95_units": fmt(np.quantile(boot_profit, 0.95), 2),
        "max_drawdown_units": summary["max_drawdown_units"],
        "drawdown_p95_units": fmt(np.quantile(boot_drawdown, 0.95), 2),
        "probability_negative_period_pct": fmt(np.mean(np.array(boot_profit) < 0) * 100, 1),
        "observed_7_day_loss_rate_pct": rolling_loss_rate(7),
        "observed_14_day_loss_rate_pct": rolling_loss_rate(14),
        "observed_30_day_loss_rate_pct": rolling_loss_rate(30),
    }


def timing_strategy_summary(rows: pd.DataFrame, strategies: dict[str, dict[str, Any]]) -> pd.DataFrame:
    timing_specs = [
        ("first_available", None, True),
        ("6h_before_first_pitch", 360.0, False),
        ("2h_before_first_pitch", 120.0, False),
        ("30m_before_first_pitch", 30.0, False),
        ("latest_pregame", None, False),
    ]
    summaries = []
    for timing_label, cutoff, first_available in timing_specs:
        for label, rule in strategies.items():
            universe = prepare_strategy_universe(
                rows,
                rule["probability_source"],
                require_trusted_odds=False,
                min_minutes_before_first_pitch=cutoff,
                first_available_only=first_available,
            )
            if "odds_quality_flag" in universe.columns:
                universe = universe[~universe["odds_quality_flag"].astype(str).eq("possible_live")].copy()
            selected = apply_strategy_rule(universe, rule)
            summaries.append(
                {
                    "timing": timing_label,
                    "strategy": label,
                    **summarize_selection(selected),
                }
            )
    return pd.DataFrame(summaries)


def segment_bucket_values(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    output["lineup_bucket"] = pd.cut(
        pd.to_numeric(output.get("batting_order"), errors="coerce"),
        bins=[0, 3, 6, 9],
        labels=["top_1_3", "middle_4_6", "bottom_7_9"],
        include_lowest=True,
    ).astype(str).replace("nan", "unknown")
    output["price_bucket"] = add_price_bucket(output)
    output["probability_bucket"] = pd.cut(
        output["_strategy_probability"] * 100,
        bins=[0, 50, 55, 60, 65, 70, 100],
        labels=["<50", "50_55", "55_60", "60_65", "65_70", "70_plus"],
        include_lowest=True,
    ).astype(str)
    output["edge_bucket"] = pd.cut(
        output["_strategy_edge_pct"],
        bins=[-100, 0, 1, 2, 4, 8, 100],
        labels=["negative", "0_1", "1_2", "2_4", "4_8", "8_plus"],
        include_lowest=True,
    ).astype(str)
    output["books_bucket"] = pd.cut(
        pd.to_numeric(output.get("available_books_count"), errors="coerce").fillna(1),
        bins=[0, 1, 3, 5, 100],
        labels=["1", "2_3", "4_5", "6_plus"],
        include_lowest=True,
    ).astype(str)
    return output


def segment_diagnostics(selections: dict[str, pd.DataFrame], min_bets: int) -> pd.DataFrame:
    rows = []
    segment_columns = [
        "lineup_bucket",
        "price_bucket",
        "probability_bucket",
        "edge_bucket",
        "sportsbook",
        "opposing_starting_pitcher_throws",
        "odds_quality_flag",
        "books_bucket",
    ]
    for strategy, selected in selections.items():
        if len(selected) == 0:
            continue
        enriched = segment_bucket_values(selected)
        for segment in segment_columns:
            if segment not in enriched.columns:
                continue
            for value, group in enriched.groupby(segment, dropna=False, observed=False):
                if len(group) < min_bets:
                    continue
                rows.append(
                    {
                        "strategy": strategy,
                        "segment": segment,
                        "value": str(value),
                        **summarize_selection(group),
                    }
                )
    return pd.DataFrame(rows)


def leakage_audit(feature_columns: list[str]) -> tuple[pd.DataFrame, dict[str, Any]]:
    banned_exact = {
        "target_had_hit",
        "actual_hit",
        "unit_profit",
        "american_odds",
        "sportsbook_implied_probability_pct",
        "market_probability",
        "model_edge_pct",
        "game_date",
        "game_pk",
    }
    banned_tokens = ["odds", "sportsbook", "profit", "result", "outcome", "target", "actual"]
    pregame_prefixes = (
        "batter_season_",
        "batter_last_",
        "opp_pitcher_",
        "batter_split_",
        "pitcher_split_",
        "expected_delta_",
        "park_weather_",
    )
    known_pregame = {
        "batting_order",
        "is_home_batter",
        "is_day_game",
        "is_night_game",
        "venue_elevation_ft",
        "venue_azimuth_angle",
        "roof_is_open",
        "roof_is_dome",
        "roof_is_retractable",
        "turf_is_grass",
        "turf_is_artificial",
        "left_line_ft",
        "left_center_ft",
        "center_ft",
        "right_center_ft",
        "right_line_ft",
        "temperature_f",
        "wind_speed_mph",
        "wind_out_to_field",
        "wind_in_from_field",
        "wind_crossfield",
        "is_lefty_batter",
        "is_righty_batter",
        "is_lefty_pitcher",
        "is_righty_pitcher",
        "is_same_side_matchup",
        "is_opposite_side_matchup",
    }
    rows = []
    for column in feature_columns:
        if column in banned_exact or any(token in column for token in banned_tokens):
            status = "fail"
            reason = "Feature name overlaps with target, result, odds, or profit data."
        elif column in known_pregame:
            status = "pass"
            reason = "Known pregame lineup, venue, weather, or handedness input."
        elif column.startswith(pregame_prefixes):
            status = "pass"
            reason = "Historical rolling/split/season feature expected to be pregame-only."
        else:
            status = "review"
            reason = "Feature is not obviously unsafe, but naming is not in the pregame whitelist."
        rows.append({"feature": column, "status": status, "reason": reason})
    audit_df = pd.DataFrame(rows)
    summary = {
        "feature_count": int(len(feature_columns)),
        "fails": int((audit_df["status"] == "fail").sum()),
        "reviews": int((audit_df["status"] == "review").sum()),
        "passes": int((audit_df["status"] == "pass").sum()),
    }
    return audit_df, summary


def shadow_mode_summary(current_rows: pd.DataFrame, candidate_rows: pd.DataFrame) -> pd.DataFrame:
    def pick_key(rows: pd.DataFrame) -> pd.Series:
        columns = [column for column in ["game_date", "game_pk", "batter_id", "market", "line"] if column in rows.columns]
        if not columns:
            return pd.Series([], dtype=str)
        return rows[columns].astype(str).agg("|".join, axis=1)

    current = current_rows.copy()
    candidate = candidate_rows.copy()
    current["_pick_key"] = pick_key(current)
    candidate["_pick_key"] = pick_key(candidate)
    current_keys = set(current["_pick_key"])
    candidate_keys = set(candidate["_pick_key"])
    buckets = {
        "current_all": current,
        "candidate_all": candidate,
        "overlap": candidate[candidate["_pick_key"].isin(current_keys)],
        "candidate_only": candidate[~candidate["_pick_key"].isin(current_keys)],
        "current_only": current[~current["_pick_key"].isin(candidate_keys)],
    }
    return pd.DataFrame([{"shadow_bucket": label, **summarize_selection(rows)} for label, rows in buckets.items()])


def compact_rule(rule: dict[str, Any]) -> dict[str, Any]:
    rule = clean_rule(rule)
    return {
        "probability_source": rule.get("probability_source"),
        "min_edge_pct": rule.get("min_edge_pct"),
        "min_probability_pct": rule.get("min_probability_pct"),
        "max_implied_pct": rule.get("max_implied_pct"),
        "min_american_odds": rule.get("min_american_odds"),
        "min_books": rule.get("min_books"),
        "max_batting_order": rule.get("max_batting_order"),
        "require_pitcher_history": rule.get("require_pitcher_history"),
    }


def build_report(
    fold_metrics: pd.DataFrame,
    fixed_strategy_summary: pd.DataFrame,
    nested_fold_summary: pd.DataFrame,
    baseline_summary: pd.DataFrame,
    risk_summary: pd.DataFrame,
    timing_summary: pd.DataFrame,
    segment_summary: pd.DataFrame,
    leakage_summary: dict[str, Any],
    leakage_df: pd.DataFrame,
    shadow_summary: pd.DataFrame,
    files: dict[str, Path],
) -> str:
    best_nested = nested_fold_summary.sort_values("test_roi_pct", ascending=False).head(10)
    worst_segments = (
        segment_summary[segment_summary["bets"] >= 30].sort_values("roi_pct", ascending=True).head(20)
        if len(segment_summary)
        else pd.DataFrame()
    )
    best_segments = (
        segment_summary[segment_summary["bets"] >= 30].sort_values("roi_pct", ascending=False).head(20)
        if len(segment_summary)
        else pd.DataFrame()
    )
    leak_status = "PASS" if leakage_summary["fails"] == 0 else "FAIL"
    return "\n".join(
        [
            "# Walk-Forward Strategy Backtest",
            "",
            "This report tests the hit-prop model and pick strategy with walk-forward folds, nested rule selection, market baselines, clustered risk, timing slices, segment diagnostics, leakage checks, and current-vs-candidate shadow mode.",
            "",
            "## Executive Read",
            "",
            f"- Walk-forward folds: **{fold_metrics['fold'].nunique() if len(fold_metrics) else 0}**",
            f"- Fixed strategy summary file: `{files['fixed_strategy_summary'].relative_to(PROJECT_ROOT)}`",
            f"- Nested strategy summary file: `{files['nested_fold_summary'].relative_to(PROJECT_ROOT)}`",
            f"- Leakage audit status: **{leak_status}** ({leakage_summary['fails']} fail, {leakage_summary['reviews']} review, {leakage_summary['passes']} pass).",
            "",
            "## 1. Walk-Forward Model Validation",
            "",
            markdown_table(fold_metrics),
            "",
            "## 2. Nested Strategy Tuning",
            "",
            markdown_table(best_nested),
            "",
            "## 3. Clustered Risk / Drawdown",
            "",
            markdown_table(risk_summary),
            "",
            "## 4. Market Baselines",
            "",
            markdown_table(baseline_summary),
            "",
            "## 5. Timing-Sensitive Odds Tests",
            "",
            markdown_table(timing_summary),
            "",
            "## 6. Segment Diagnostics - Worst Segments",
            "",
            markdown_table(worst_segments),
            "",
            "## 6. Segment Diagnostics - Best Segments",
            "",
            markdown_table(best_segments),
            "",
            "## 7. Leakage Audit",
            "",
            markdown_table(leakage_df.head(80)),
            "",
            "## 8. Shadow Mode",
            "",
            markdown_table(shadow_summary),
            "",
            "## Output Files",
            "",
            *[f"- `{path.relative_to(PROJECT_ROOT)}`" for path in files.values()],
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    feature_columns = list(model_bundle["feature_columns"])
    model_template = model_bundle.get("model") or model_bundle.get("calibrated_model")
    if model_template is None:
        raise ValueError(f"Model bundle does not contain model/calibrated_model: {args.model_path}")

    matchup_rows = load_matchup_rows(feature_columns)
    matchup_rows["game_date"] = pd.to_datetime(matchup_rows["game_date"], errors="coerce")
    odds = load_historical_odds(Path(args.odds_dir), include_live_odds=args.include_live_odds)
    odds["game_date"] = pd.to_datetime(odds["game_date"], errors="coerce")
    if args.start_date:
        odds = odds[odds["game_date"] >= pd.Timestamp(args.start_date)].copy()
    if args.end_date:
        odds = odds[odds["game_date"] <= pd.Timestamp(args.end_date)].copy()

    odds_dates = sorted(normalize_date_series(odds["game_date"]).dropna().unique())
    folds = make_walk_forward_folds(
        odds_dates=[pd.Timestamp(value) for value in odds_dates],
        validation_days=args.validation_days,
        test_days=args.test_days,
        max_folds=args.max_folds,
    )
    if not folds:
        raise ValueError("No walk-forward folds could be created from the historical odds dates.")

    rule_grid = build_strategy_grid()
    fold_metric_rows = []
    nested_rows = []
    nested_rule_rows = []
    selection_frames: dict[str, list[pd.DataFrame]] = {
        "current_production": [],
        "candidate_75_model": [],
        "nested_selected": [],
        "top_market_current_volume": [],
        "random_price_matched_current_volume": [],
        "top_market_candidate_volume": [],
        "random_price_matched_candidate_volume": [],
    }
    test_joined_frames = []

    for fold in folds:
        train_df = matchup_rows[matchup_rows["game_date"] < fold.validation_start].copy()
        score_window = matchup_rows[
            (matchup_rows["game_date"] >= fold.validation_start)
            & (matchup_rows["game_date"] <= fold.test_end)
        ].copy()
        if len(train_df) < args.min_train_rows or len(score_window) == 0:
            continue

        model = clone(model_template)
        model.fit(train_df[feature_columns], train_df["target_had_hit"].astype(int))
        scored_rows = score_with_model(model, score_window, feature_columns)
        fold_odds = odds[
            (odds["game_date"] >= fold.validation_start)
            & (odds["game_date"] <= fold.test_end)
        ].copy()
        joined = join_odds_to_scored_rows(fold_odds, scored_rows)
        if len(joined) == 0:
            continue
        joined = add_odds_quality_flags(joined)
        joined = add_probability_sources(joined)
        joined["fold"] = fold.fold
        joined["game_date"] = pd.to_datetime(joined["game_date"], errors="coerce")

        validation_rows = joined[
            (joined["game_date"] >= fold.validation_start)
            & (joined["game_date"] <= fold.validation_end)
        ].copy()
        test_rows = joined[
            (joined["game_date"] >= fold.test_start)
            & (joined["game_date"] <= fold.test_end)
        ].copy()
        if len(validation_rows) == 0 or len(test_rows) == 0:
            continue

        fold_metric_rows.append(
            {
                "fold": fold.fold,
                "train_rows": len(train_df),
                "validation_range": fold.validation_range,
                "test_range": fold.test_range,
                "validation_joined_rows": len(validation_rows),
                "test_joined_rows": len(test_rows),
                **{f"validation_{key}": value for key, value in probability_metrics(validation_rows).items()},
                **{f"test_{key}": value for key, value in probability_metrics(test_rows).items()},
            }
        )

        nested_rule, nested_grid_summary = tune_nested_rule(
            validation_rows,
            rule_grid=rule_grid,
            min_validation_bets=args.min_validation_bets,
        )
        nested_rule_rows.append(
            {
                "fold": fold.fold,
                "validation_range": fold.validation_range,
                "test_range": fold.test_range,
                **compact_rule(nested_rule),
            }
        )
        nested_grid_summary["fold"] = fold.fold

        current_selected, current_summary = evaluate_rule(test_rows, FIXED_STRATEGIES["current_production"])
        candidate_selected, candidate_summary = evaluate_rule(test_rows, FIXED_STRATEGIES["candidate_75_model"])
        nested_selected, nested_summary = evaluate_rule(test_rows, nested_rule)

        for label, selected in [
            ("current_production", current_selected),
            ("candidate_75_model", candidate_selected),
            ("nested_selected", nested_selected),
        ]:
            if len(selected):
                enriched = selected.copy()
                enriched["strategy"] = label
                enriched["fold"] = fold.fold
                selection_frames[label].append(enriched)

        market_current = top_market_baseline(test_rows, current_selected, "top_market_current_volume")
        random_current = random_price_matched_baseline(
            test_rows,
            current_selected,
            "random_price_matched_current_volume",
            seed=args.random_seed + fold.fold,
        )
        market_candidate = top_market_baseline(test_rows, candidate_selected, "top_market_candidate_volume")
        random_candidate = random_price_matched_baseline(
            test_rows,
            candidate_selected,
            "random_price_matched_candidate_volume",
            seed=args.random_seed + 1000 + fold.fold,
        )
        for label, selected in [
            ("top_market_current_volume", market_current),
            ("random_price_matched_current_volume", random_current),
            ("top_market_candidate_volume", market_candidate),
            ("random_price_matched_candidate_volume", random_candidate),
        ]:
            if len(selected):
                selected = selected.copy()
                selected["strategy"] = label
                selected["fold"] = fold.fold
                selection_frames[label].append(selected)

        nested_rows.append(
            {
                "fold": fold.fold,
                "validation_range": fold.validation_range,
                "test_range": fold.test_range,
                **{f"current_{key}": value for key, value in current_summary.items()},
                **{f"candidate_{key}": value for key, value in candidate_summary.items()},
                **{f"test_{key}": value for key, value in nested_summary.items()},
                **{f"rule_{key}": value for key, value in compact_rule(nested_rule).items()},
            }
        )
        test_joined_frames.append(test_rows)

    if not test_joined_frames:
        raise ValueError("No test rows were scored during walk-forward backtest.")

    test_joined = pd.concat(test_joined_frames, ignore_index=True, sort=False)
    all_selections = {
        label: pd.concat(frames, ignore_index=True, sort=False) if frames else test_joined.iloc[0:0].copy()
        for label, frames in selection_frames.items()
    }

    fold_metrics = pd.DataFrame(fold_metric_rows)
    nested_fold_summary = pd.DataFrame(nested_rows)
    nested_rule_summary = pd.DataFrame(nested_rule_rows)
    fixed_strategy_summary = pd.DataFrame(
        [
            {"strategy": label, **summarize_selection(rows)}
            for label, rows in {
                "current_production": all_selections["current_production"],
                "candidate_75_model": all_selections["candidate_75_model"],
                "nested_selected": all_selections["nested_selected"],
            }.items()
        ]
    )
    baseline_summary = pd.DataFrame(
        [
            {"strategy": label, **summarize_selection(rows)}
            for label, rows in all_selections.items()
            if label not in {"current_production", "candidate_75_model", "nested_selected"}
        ]
    )
    risk_summary = pd.DataFrame(
        [
            bootstrap_cluster_risk(all_selections[label], label, args.bootstrap_iterations, args.random_seed)
            for label in ["current_production", "candidate_75_model", "nested_selected"]
        ]
    )
    timing_summary = timing_strategy_summary(
        test_joined,
        {
            "current_production": FIXED_STRATEGIES["current_production"],
            "candidate_75_model": FIXED_STRATEGIES["candidate_75_model"],
        },
    )
    segment_summary = segment_diagnostics(
        {
            "current_production": all_selections["current_production"],
            "candidate_75_model": all_selections["candidate_75_model"],
            "nested_selected": all_selections["nested_selected"],
        },
        min_bets=args.segment_min_bets,
    )
    leakage_df, leakage_summary = leakage_audit(feature_columns)
    shadow_summary = shadow_mode_summary(
        all_selections["current_production"],
        all_selections["candidate_75_model"],
    )

    files = {
        "fold_metrics": REPORTS_PATH / "walk_forward_fold_metrics.csv",
        "fixed_strategy_summary": REPORTS_PATH / "walk_forward_fixed_strategy_summary.csv",
        "nested_fold_summary": REPORTS_PATH / "walk_forward_nested_strategy_summary.csv",
        "nested_rule_summary": REPORTS_PATH / "walk_forward_nested_rules.csv",
        "baseline_summary": REPORTS_PATH / "walk_forward_market_baselines.csv",
        "risk_summary": REPORTS_PATH / "walk_forward_clustered_risk.csv",
        "timing_summary": REPORTS_PATH / "walk_forward_timing_sensitivity.csv",
        "segment_summary": REPORTS_PATH / "walk_forward_segment_diagnostics.csv",
        "leakage_audit": REPORTS_PATH / "walk_forward_leakage_audit.csv",
        "shadow_summary": REPORTS_PATH / "walk_forward_shadow_mode.csv",
        "test_rows": REPORTS_PATH / "walk_forward_test_rows.csv",
        "report": REPORTS_PATH / "walk_forward_strategy_backtest.md",
        "latest_report": REPORTS_PATH / "latest_walk_forward_strategy_backtest.md",
        "summary_json": REPORTS_PATH / "walk_forward_strategy_backtest_summary.json",
    }

    fold_metrics.to_csv(files["fold_metrics"], index=False)
    fixed_strategy_summary.to_csv(files["fixed_strategy_summary"], index=False)
    nested_fold_summary.to_csv(files["nested_fold_summary"], index=False)
    nested_rule_summary.to_csv(files["nested_rule_summary"], index=False)
    baseline_summary.to_csv(files["baseline_summary"], index=False)
    risk_summary.to_csv(files["risk_summary"], index=False)
    timing_summary.to_csv(files["timing_summary"], index=False)
    segment_summary.to_csv(files["segment_summary"], index=False)
    leakage_df.to_csv(files["leakage_audit"], index=False)
    shadow_summary.to_csv(files["shadow_summary"], index=False)
    test_joined.to_csv(files["test_rows"], index=False)

    report = build_report(
        fold_metrics=fold_metrics,
        fixed_strategy_summary=fixed_strategy_summary,
        nested_fold_summary=nested_fold_summary,
        baseline_summary=baseline_summary,
        risk_summary=risk_summary,
        timing_summary=timing_summary,
        segment_summary=segment_summary,
        leakage_summary=leakage_summary,
        leakage_df=leakage_df,
        shadow_summary=shadow_summary,
        files=files,
    )
    files["report"].write_text(report, encoding="utf-8")
    shutil.copy2(files["report"], files["latest_report"])
    files["summary_json"].write_text(
        json.dumps(
            {
                "folds": int(fold_metrics["fold"].nunique()) if len(fold_metrics) else 0,
                "test_rows": int(len(test_joined)),
                "fixed_strategy_summary": fixed_strategy_summary.to_dict(orient="records"),
                "risk_summary": risk_summary.to_dict(orient="records"),
                "leakage_summary": leakage_summary,
                "model_market_blend_model_weight": MODEL_MARKET_BLEND_MODEL_WEIGHT,
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    print(f"Walk-forward folds completed: {fold_metrics['fold'].nunique() if len(fold_metrics) else 0}")
    print(f"Joined test rows: {len(test_joined)}")
    print(f"Wrote report: {files['latest_report']}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--start-date", default="2025-03-18")
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--validation-days", type=int, default=28)
    parser.add_argument("--test-days", type=int, default=28)
    parser.add_argument("--max-folds", type=int, default=6)
    parser.add_argument("--min-train-rows", type=int, default=500)
    parser.add_argument("--min-validation-bets", type=int, default=20)
    parser.add_argument("--segment-min-bets", type=int, default=30)
    parser.add_argument("--bootstrap-iterations", type=int, default=1000)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--include-live-odds", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
