from __future__ import annotations

from pathlib import Path
import math
import sys
from typing import Iterable

import joblib
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sqlalchemy import text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data"
REPORTS_PATH = PROJECT_ROOT / "reports"
MODELS_PATH = PROJECT_ROOT / "models"

sys.path.append(str(PROJECT_ROOT))

from backend.db import engine
from backend.project_paths import MODEL_MARKET_BLEND_MODEL_WEIGHT
from scripts.add_odds_to_batter_hit_predictions import normalize_name, normalize_team
from scripts.backtest_historical_sgo_model_market import (
    DEFAULT_HOLDOUT_START,
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    american_odds_to_profit,
    join_odds_to_scored_rows,
    load_historical_odds,
    load_matchup_rows,
    load_model_bundle,
    score_matchup_rows,
)
from scripts.model_feature_engineering import (
    add_expected_stat_delta_features,
    add_league_adjusted_woba_features,
    add_park_weather_interaction_features,
    direct_database_feature_columns,
    uses_league_adjusted_woba_features,
)
from scripts.league_baselines import add_league_woba_baselines
from scripts.odds_quality import add_odds_quality_flags


PROBABILITY_BUCKETS = [0, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 1.0]
PROBABILITY_BUCKET_LABELS = ["<45", "45-50", "50-55", "55-60", "60-65", "65-70", "70-75", "75+"]


def ensure_reports_dir() -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)


def markdown_table(df: pd.DataFrame) -> str:
    if len(df) == 0:
        return "No rows found."

    display_df = df.copy().fillna("")
    lines = [
        "| " + " | ".join(display_df.columns) + " |",
        "| " + " | ".join(["---"] * len(display_df.columns)) + " |",
    ]
    for _, row in display_df.iterrows():
        lines.append("| " + " | ".join(str(row[column]).replace("|", "/") for column in display_df.columns) + " |")
    return "\n".join(lines)


def format_float(value, decimals: int = 2):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def implied_probability_from_american(american_odds: float) -> float:
    odds = float(american_odds)
    if odds > 0:
        return 100 / (odds + 100)
    return abs(odds) / (abs(odds) + 100)


def decimal_odds_from_american(american_odds: float) -> float:
    odds = float(american_odds)
    if odds > 0:
        return 1 + odds / 100
    return 1 + 100 / abs(odds)


def kelly_fraction(probability: float, american_odds: float, multiplier: float = 0.5, cap: float = 0.02) -> float:
    decimal_odds = decimal_odds_from_american(american_odds)
    b = decimal_odds - 1
    q = 1 - probability
    full_kelly = ((b * probability) - q) / b
    return max(0.0, min(cap, full_kelly * multiplier))


def blend_probability(model_probability: pd.Series, market_probability: pd.Series, model_weight: float | None = None):
    if model_weight is None:
        model_weight = MODEL_MARKET_BLEND_MODEL_WEIGHT
    return (model_probability * model_weight) + (market_probability * (1 - model_weight))


def add_blend_columns(df: pd.DataFrame, model_weight: float | None = None) -> pd.DataFrame:
    rows = df.copy()
    rows["blended_probability"] = blend_probability(rows["model_probability"], rows["market_probability"], model_weight)
    rows["blended_probability_pct"] = rows["blended_probability"] * 100
    rows["blend_edge_pct"] = (rows["blended_probability"] - rows["market_probability"]) * 100
    rows["raw_model_edge_pct"] = (rows["model_probability"] - rows["market_probability"]) * 100
    return rows


def best_edge_rows(df: pd.DataFrame, probability_column: str = "blended_probability") -> pd.DataFrame:
    rows = df.copy()
    rows["_strategy_probability"] = rows[probability_column]
    rows["_strategy_edge_pct"] = (rows["_strategy_probability"] - rows["market_probability"]) * 100
    group_columns = [
        column
        for column in [
            "game_date",
            "game_pk",
            "batter_id",
            "join_batter_name",
            "join_team",
            "join_opponent",
            "market",
            "line",
        ]
        if column in rows.columns
    ]
    return rows.sort_values("_strategy_edge_pct", ascending=False).drop_duplicates(group_columns, keep="first")


def probability_metrics(df: pd.DataFrame, probability_column: str, actual_column: str = "actual_hit") -> dict:
    if len(df) == 0:
        return {
            "rows": 0,
            "actual_hit_rate_pct": None,
            "avg_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
            "roc_auc": None,
        }

    actual = pd.to_numeric(df[actual_column], errors="coerce")
    probability = pd.to_numeric(df[probability_column], errors="coerce")
    clean_df = pd.DataFrame({"actual": actual, "probability": probability}).dropna()
    if len(clean_df) == 0:
        return probability_metrics(pd.DataFrame(), probability_column)

    auc = None
    if clean_df["actual"].nunique() > 1:
        auc = roc_auc_score(clean_df["actual"], clean_df["probability"])

    return {
        "rows": len(clean_df),
        "actual_hit_rate_pct": format_float(clean_df["actual"].mean() * 100, 1),
        "avg_probability_pct": format_float(clean_df["probability"].mean() * 100, 1),
        "calibration_error_pct": format_float((clean_df["actual"].mean() - clean_df["probability"].mean()) * 100, 1),
        "brier_score": format_float(brier_score_loss(clean_df["actual"], clean_df["probability"]), 4),
        "log_loss": format_float(log_loss(clean_df["actual"], clean_df["probability"], labels=[0, 1]), 4),
        "roc_auc": format_float(auc, 4),
    }


def betting_profit_summary(df: pd.DataFrame, stake_column: str | None = None) -> dict:
    if len(df) == 0:
        return {
            "bets": 0,
            "hit_rate_pct": None,
            "flat_unit_profit": None,
            "flat_roi_pct": None,
            "staked_units": None,
            "sized_unit_profit": None,
            "sized_roi_pct": None,
        }

    rows = df.copy()
    rows["flat_unit_profit"] = rows.apply(lambda row: american_odds_to_profit(row["american_odds"], row["actual_hit"]), axis=1)
    flat_profit = rows["flat_unit_profit"].sum()

    if stake_column and stake_column in rows.columns:
        rows["_stake_units"] = pd.to_numeric(rows[stake_column], errors="coerce").fillna(0)
    else:
        rows["_stake_units"] = 1.0

    rows["sized_profit"] = rows["flat_unit_profit"] * rows["_stake_units"]
    staked_units = rows["_stake_units"].sum()
    sized_profit = rows["sized_profit"].sum()

    return {
        "bets": len(rows),
        "hit_rate_pct": format_float(rows["actual_hit"].mean() * 100, 1),
        "flat_unit_profit": format_float(flat_profit, 2),
        "flat_roi_pct": format_float(flat_profit / len(rows) * 100, 1),
        "staked_units": format_float(staked_units, 2),
        "sized_unit_profit": format_float(sized_profit, 2),
        "sized_roi_pct": format_float(sized_profit / staked_units * 100, 1) if staked_units else None,
    }


def load_historical_model_market_rows(
    odds_dir: Path = DEFAULT_ODDS_DIR,
    model_path: Path = DEFAULT_MODEL_PATH,
    holdout_start: str = DEFAULT_HOLDOUT_START,
    include_live_odds: bool = False,
    use_current_model: bool = False,
) -> tuple[pd.DataFrame, str]:
    model_bundle = load_model_bundle(Path(model_path))
    feature_columns = model_bundle["feature_columns"]
    matchup_rows = load_matchup_rows(feature_columns)
    odds = load_historical_odds(Path(odds_dir), include_live_odds=include_live_odds)
    scored_rows, model_label = score_matchup_rows(
        matchup_rows=matchup_rows,
        feature_columns=feature_columns,
        holdout_start=holdout_start,
        use_current_model=use_current_model,
        model_bundle=model_bundle,
    )
    joined = join_odds_to_scored_rows(odds, scored_rows)
    joined = add_odds_quality_flags(joined)
    joined = add_blend_columns(joined)
    return joined, model_label


def load_training_rows(feature_columns: Iterable[str] | None = None, start_date: str | None = None, end_date: str | None = None) -> pd.DataFrame:
    if feature_columns is None:
        model_bundle = joblib.load(DEFAULT_MODEL_PATH)
        feature_columns = model_bundle["feature_columns"]

    selected_aliases = {
        "game_date",
        "game_pk",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "actual_batting_order",
        "opposing_starting_pitcher_id",
        "opposing_starting_pitcher_name",
        "batter_stand",
        "opposing_starting_pitcher_throws",
        "target_had_hit",
        "plate_appearances",
        "at_bats",
        "hits",
    }
    feature_columns = list(feature_columns)
    database_feature_columns = direct_database_feature_columns(feature_columns)
    feature_selects = []
    for column in database_feature_columns:
        if column in selected_aliases:
            continue
        source = "s" if column.startswith(("batter_split_", "pitcher_split_")) else "m"
        feature_selects.append(f"{source}.{column} AS {column}")
        selected_aliases.add(column)

    filters = ["m.batter_games_before >= 1"]
    params = {}
    if start_date:
        filters.append("m.game_date >= :start_date")
        params["start_date"] = start_date
    if end_date:
        filters.append("m.game_date <= :end_date")
        params["end_date"] = end_date

    query = f"""
    SELECT
        m.game_date,
        m.game_pk,
        m.batter_id,
        m.batter_name,
        m.team,
        m.opponent,
        gbo.batting_order AS actual_batting_order,
        m.opposing_starting_pitcher_id,
        m.opposing_starting_pitcher_name,
        m.batter_stand,
        m.opposing_starting_pitcher_throws,
        m.target_had_hit,
        bg.plate_appearances,
        bg.at_bats,
        bg.hits,
        {",\n        ".join(feature_selects)}
    FROM batter_hit_matchup_training m
    LEFT JOIN batter_pitcher_split_features s
        ON m.game_pk = s.game_pk
        AND m.batter_id = s.batter_id
    LEFT JOIN batter_game_view bg
        ON m.game_pk = bg.game_pk
        AND m.batter_id = bg.player_id
    LEFT JOIN game_batting_orders gbo
        ON m.game_pk = gbo.game_pk
        AND m.batter_id = gbo.player_id
        AND m.team = gbo.team
        AND gbo.is_starting_lineup = TRUE
    WHERE {" AND ".join(filters)};
    """

    with engine.connect() as conn:
        df = pd.read_sql(text(query), conn, params=params)

    if "batting_order" not in df.columns and "actual_batting_order" in df.columns:
        df["batting_order"] = df["actual_batting_order"]

    df = add_expected_stat_delta_features(df)
    if uses_league_adjusted_woba_features(feature_columns):
        df = add_league_woba_baselines(df, engine)
        df = add_league_adjusted_woba_features(df)
    df = add_park_weather_interaction_features(df)
    df["game_date"] = pd.to_datetime(df["game_date"], errors="coerce")
    df["target_had_hit"] = pd.to_numeric(df["target_had_hit"], errors="coerce")
    return df.dropna(subset=["game_date", "target_had_hit"]).sort_values(["game_date", "game_pk", "batter_id"]).reset_index(drop=True)


def add_common_segments(df: pd.DataFrame) -> pd.DataFrame:
    rows = df.copy()
    rows["probability_bucket"] = pd.cut(
        rows["blended_probability"],
        bins=PROBABILITY_BUCKETS,
        labels=PROBABILITY_BUCKET_LABELS,
        include_lowest=True,
    )
    rows["edge_bucket"] = pd.cut(
        rows["blend_edge_pct"],
        bins=[-100, -10, 0, 3, 6, 9, 12, 100],
        labels=["<-10", "-10-0", "0-3", "3-6", "6-9", "9-12", "12+"],
        include_lowest=True,
    )
    rows["odds_bucket"] = pd.cut(
        pd.to_numeric(rows["american_odds"], errors="coerce"),
        bins=[-10000, -250, -200, -150, -120, 100, 150, 200, 10000],
        labels=["<-250", "-250/-200", "-200/-150", "-150/-120", "-120/+100", "+100/+150", "+150/+200", "200+"],
        include_lowest=True,
    )
    rows["matchup_side"] = rows.apply(
        lambda row: "same_side" if row.get("batter_stand") == row.get("opposing_starting_pitcher_throws") else "opposite_side",
        axis=1,
    )
    rows["batter_experience_bucket"] = pd.cut(
        pd.to_numeric(rows.get("batter_games_before"), errors="coerce"),
        bins=[-1, 10, 40, 100, 10000],
        labels=["0-10", "11-40", "41-100", "100+"],
    )
    return rows


def write_report(markdown: str, report_path: Path, latest_path: Path | None = None) -> None:
    ensure_reports_dir()
    report_path.write_text(markdown, encoding="utf-8")
    if latest_path:
        latest_path.write_text(markdown, encoding="utf-8")
