from __future__ import annotations

from pathlib import Path
import argparse
import math
import shutil
import sys

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data"
REPORTS_PATH = PROJECT_ROOT / "reports"
MODELS_PATH = PROJECT_ROOT / "models"

sys.path.append(str(PROJECT_ROOT))

from backend.db import engine
from scripts.model_feature_engineering import (
    add_expected_stat_delta_features,
    add_league_adjusted_woba_features,
    add_park_weather_interaction_features,
    direct_database_feature_columns,
    uses_league_adjusted_woba_features,
)
from scripts.league_baselines import add_league_woba_baselines
from scripts.add_odds_to_batter_hit_predictions import normalize_name, normalize_team
from scripts.create_model_quality_audit import markdown_table


DEFAULT_ODDS_DIR = DATA_PATH / "historical_sgo_batter_hit_odds"
DEFAULT_MODEL_PATH = MODELS_PATH / "batter_hit_combined_matchup_logistic_regression.joblib"
DEFAULT_HOLDOUT_START = "2025-03-18"

MODEL_WEIGHTS = [0.0, 0.25, 0.5, 0.75, 1.0]
EDGE_THRESHOLDS = [0, 3, 6, 9, 12]
MIN_DISPLAY_BETS = 100


IDENTITY_COLUMNS = [
    "game_date",
    "game_pk",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "opposing_starting_pitcher_id",
    "opposing_starting_pitcher_name",
    "batter_stand",
    "opposing_starting_pitcher_throws",
    "target_had_hit",
]


def safe_read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def american_odds_to_profit(american_odds: float, actual_hit: int) -> float:
    if int(actual_hit) != 1:
        return -1.0

    odds = float(american_odds)
    if odds > 0:
        return odds / 100

    return 100 / abs(odds)


def safe_log_loss(probability: pd.Series, actual: pd.Series) -> float:
    clipped_probability = probability.clip(lower=1e-6, upper=1 - 1e-6)
    return -(
        actual * clipped_probability.apply(math.log)
        + (1 - actual) * (1 - clipped_probability).apply(math.log)
    ).mean()


def brier_score(probability: pd.Series, actual: pd.Series) -> float:
    return ((probability - actual) ** 2).mean()


def format_value(value, decimals=1):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def blend_column_name(model_weight: float) -> str:
    return f"blend_model_{int(model_weight * 100)}"


def blend_probability(model_probability: pd.Series, market_probability: pd.Series, model_weight: float) -> pd.Series:
    return (model_probability * model_weight) + (market_probability * (1 - model_weight))


def load_model_bundle(model_path: Path) -> dict:
    if not model_path.exists():
        raise FileNotFoundError(f"Model bundle not found: {model_path}")
    return joblib.load(model_path)


def split_feature_source(column: str) -> str:
    if column.startswith("batter_split_") or column.startswith("pitcher_split_"):
        return "s"
    return "m"


def load_matchup_rows(feature_columns: list[str]) -> pd.DataFrame:
    database_feature_columns = direct_database_feature_columns(feature_columns)
    feature_selects = [
        f"{split_feature_source(column)}.{column} AS {column}"
        for column in database_feature_columns
        if column not in IDENTITY_COLUMNS
    ]
    identity_selects = [f"m.{column} AS {column}" for column in IDENTITY_COLUMNS]

    query = f"""
    SELECT
        {",\n        ".join(identity_selects + feature_selects)}
    FROM batter_hit_matchup_training m
    LEFT JOIN batter_pitcher_split_features s
        ON m.game_pk = s.game_pk
        AND m.batter_id = s.batter_id
    WHERE m.batter_games_before >= 1;
    """

    with engine.connect() as conn:
        rows = pd.read_sql(text(query), conn)

    rows["game_date"] = pd.to_datetime(rows["game_date"], errors="coerce")
    rows["join_batter_name"] = rows["batter_name"].apply(normalize_name)
    rows["join_team"] = rows["team"].apply(normalize_team)
    rows["join_opponent"] = rows["opponent"].apply(normalize_team)
    rows["target_had_hit"] = pd.to_numeric(rows["target_had_hit"], errors="coerce")
    rows = add_expected_stat_delta_features(rows)
    if uses_league_adjusted_woba_features(feature_columns):
        rows = add_league_woba_baselines(rows, engine)
        rows = add_league_adjusted_woba_features(rows)
    rows = add_park_weather_interaction_features(rows)
    return rows.dropna(subset=["game_date", "target_had_hit"]).copy()


def load_historical_odds(odds_dir: Path, include_live_odds: bool) -> pd.DataFrame:
    paths = sorted(odds_dir.glob("batter_hit_odds_sgo_*.csv"))
    frames = []

    for path in paths:
        df = safe_read_csv(path)
        if len(df) == 0:
            continue

        df = df.copy()
        df["source_file"] = path.name
        frames.append(df)

    if not frames:
        raise ValueError(f"No historical odds rows found in {odds_dir}")

    odds = pd.concat(frames, ignore_index=True, sort=False)
    odds["game_date"] = pd.to_datetime(odds["game_date"], errors="coerce")
    odds["join_batter_name"] = odds["batter_name"].apply(normalize_name)
    odds["join_team"] = odds["team"].apply(normalize_team)
    if "home_team" in odds.columns:
        odds["join_home_team"] = odds["home_team"].apply(normalize_team)
    else:
        odds["join_home_team"] = ""
    if "away_team" in odds.columns:
        odds["join_away_team"] = odds["away_team"].apply(normalize_team)
    else:
        odds["join_away_team"] = ""
    odds["line"] = pd.to_numeric(odds["line"], errors="coerce")
    odds["american_odds"] = pd.to_numeric(odds["american_odds"], errors="coerce")
    odds["sportsbook_implied_probability_pct"] = pd.to_numeric(
        odds["sportsbook_implied_probability_pct"],
        errors="coerce",
    )

    odds = odds[
        (odds["game_date"].notna())
        & (odds["join_batter_name"] != "")
        & (odds["line"] == 0.5)
        & (odds["american_odds"].notna())
        & (odds["sportsbook_implied_probability_pct"].notna())
    ].copy()

    if "market" in odds.columns:
        odds = odds[odds["market"].fillna("").astype(str).str.lower().eq("over_hits")].copy()

    if "side" in odds.columns:
        odds = odds[odds["side"].fillna("over").astype(str).str.lower().eq("over")].copy()

    if not include_live_odds and "is_pregame_odds" in odds.columns:
        odds = odds[odds["is_pregame_odds"].astype(str).str.lower().isin(["true", "1"])].copy()

    return odds


def train_holdout_model(train_df: pd.DataFrame, feature_columns: list[str]) -> CalibratedClassifierCV:
    base_model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    calibrated_model = CalibratedClassifierCV(
        estimator=base_model,
        method="sigmoid",
        cv=5,
    )
    calibrated_model.fit(train_df[feature_columns], train_df["target_had_hit"])
    return calibrated_model


def score_matchup_rows(
    matchup_rows: pd.DataFrame,
    feature_columns: list[str],
    holdout_start: str,
    use_current_model: bool,
    model_bundle: dict,
) -> tuple[pd.DataFrame, str]:
    holdout_start_ts = pd.Timestamp(holdout_start)

    if use_current_model:
        scoring_model = model_bundle["calibrated_model"]
        model_label = "current_saved_model_all_available_training"
        scored_rows = matchup_rows.copy()
    else:
        train_df = matchup_rows[matchup_rows["game_date"] < holdout_start_ts].copy()
        scored_rows = matchup_rows[matchup_rows["game_date"] >= holdout_start_ts].copy()

        if len(train_df) < 500:
            raise ValueError(
                f"Not enough pre-holdout rows to train a model. Rows before {holdout_start}: {len(train_df)}"
            )

        scoring_model = train_holdout_model(train_df, feature_columns)
        model_label = f"holdout_model_trained_before_{holdout_start}"

    scored_rows["model_probability"] = scoring_model.predict_proba(scored_rows[feature_columns])[:, 1]
    scored_rows["model_probability_pct"] = (scored_rows["model_probability"] * 100).round(1)
    return scored_rows, model_label


def join_odds_to_scored_rows(odds: pd.DataFrame, scored_rows: pd.DataFrame) -> pd.DataFrame:
    joined = scored_rows.merge(
        odds,
        how="inner",
        on=["game_date", "join_batter_name"],
        suffixes=("", "_odds"),
    )

    joined["same_team_match"] = joined["join_team"] == joined["join_team_odds"]
    joined["event_matchup_matches_prediction"] = (
        joined["same_team_match"]
        | (
            (
                (joined["join_team"] == joined["join_home_team"])
                & (joined["join_opponent"] == joined["join_away_team"])
            )
            | (
                (joined["join_team"] == joined["join_away_team"])
                & (joined["join_opponent"] == joined["join_home_team"])
            )
        )
    )

    joined = joined[joined["event_matchup_matches_prediction"]].copy()
    joined["actual_hit"] = joined["target_had_hit"].astype(int)
    joined["market_probability"] = joined["sportsbook_implied_probability_pct"] / 100
    joined["model_edge_pct"] = ((joined["model_probability"] - joined["market_probability"]) * 100).round(1)
    joined["unit_profit"] = joined.apply(
        lambda row: american_odds_to_profit(row["american_odds"], row["actual_hit"]),
        axis=1,
    )

    for weight in MODEL_WEIGHTS:
        column = blend_column_name(weight)
        joined[column] = blend_probability(joined["model_probability"], joined["market_probability"], weight)
        joined[f"{column}_edge_pct"] = ((joined[column] - joined["market_probability"]) * 100).round(1)

    return joined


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


def best_edge_rows(df: pd.DataFrame, probability_column: str) -> pd.DataFrame:
    rows = df.copy()
    rows["_strategy_probability"] = rows[probability_column]
    rows["_strategy_edge_pct"] = (rows["_strategy_probability"] - rows["market_probability"]) * 100
    return (
        rows.sort_values("_strategy_edge_pct", ascending=False)
        .drop_duplicates(subset=strategy_group_columns(rows), keep="first")
        .copy()
    )


def summarize_probability(df: pd.DataFrame, probability_column: str, label: str) -> dict:
    if len(df) == 0:
        return {
            "model": label,
            "rows": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
        }

    actual = df["actual_hit"]
    probability = df[probability_column]
    hit_rate = actual.mean()
    avg_probability = probability.mean()

    return {
        "model": label,
        "rows": len(df),
        "hit_rate_pct": format_value(hit_rate * 100),
        "avg_probability_pct": format_value(avg_probability * 100),
        "calibration_error_pct": format_value((hit_rate - avg_probability) * 100),
        "brier_score": format_value(brier_score(probability, actual), 4),
        "log_loss": format_value(safe_log_loss(probability, actual), 4),
    }


def summarize_strategy(df: pd.DataFrame, probability_column: str, label: str, edge_threshold: float) -> dict:
    best_df = best_edge_rows(df, probability_column)
    selected = best_df[best_df["_strategy_edge_pct"] >= edge_threshold].copy()

    if len(selected) == 0:
        return {
            "strategy": label,
            "edge_threshold_pct": edge_threshold,
            "rows": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "avg_implied_probability_pct": None,
            "avg_edge_pct": None,
            "unit_profit": None,
            "roi_pct": None,
        }

    unit_profit = selected["unit_profit"].sum()
    return {
        "strategy": label,
        "edge_threshold_pct": edge_threshold,
        "rows": len(selected),
        "hit_rate_pct": format_value(selected["actual_hit"].mean() * 100),
        "avg_probability_pct": format_value(selected["_strategy_probability"].mean() * 100),
        "avg_implied_probability_pct": format_value(selected["market_probability"].mean() * 100),
        "avg_edge_pct": format_value(selected["_strategy_edge_pct"].mean()),
        "unit_profit": format_value(unit_profit, 2),
        "roi_pct": format_value(unit_profit / len(selected) * 100),
    }


def build_probability_summary(joined: pd.DataFrame) -> pd.DataFrame:
    rows = [
        summarize_probability(joined, "market_probability", "sportsbook_implied"),
        summarize_probability(joined, "model_probability", "model_probability"),
    ]
    for weight in MODEL_WEIGHTS:
        rows.append(
            summarize_probability(
                joined,
                blend_column_name(weight),
                f"blend_model_weight_{weight:.2f}",
            )
        )
    return pd.DataFrame(rows)


def build_betting_summary(joined: pd.DataFrame) -> pd.DataFrame:
    rows = []
    strategies = [("model_probability", "model_probability")]
    strategies.extend(
        (blend_column_name(weight), f"blend_model_weight_{weight:.2f}")
        for weight in MODEL_WEIGHTS
        if weight > 0
    )

    for probability_column, label in strategies:
        for threshold in EDGE_THRESHOLDS:
            rows.append(summarize_strategy(joined, probability_column, label, threshold))

    return pd.DataFrame(rows)


def build_bucket_summary(joined: pd.DataFrame) -> pd.DataFrame:
    rows = joined.copy()
    rows["model_probability_bucket"] = pd.cut(
        rows["model_probability"] * 100,
        bins=[0, 45, 50, 55, 60, 65, 70, 75, 100],
        labels=["<45", "45-50", "50-55", "55-60", "60-65", "65-70", "70-75", "75+"],
        include_lowest=True,
    )
    rows["model_edge_bucket"] = pd.cut(
        rows["model_edge_pct"],
        bins=[-100, -10, 0, 3, 6, 9, 12, 100],
        labels=["<-10", "-10-0", "0-3", "3-6", "6-9", "9-12", "12+"],
        include_lowest=True,
    )

    summaries = []
    for bucket_column in ["model_probability_bucket", "model_edge_bucket"]:
        grouped = (
            rows.groupby(bucket_column, observed=False)
            .agg(
                rows=("actual_hit", "size"),
                hit_rate_pct=("actual_hit", lambda value: value.mean() * 100),
                avg_model_probability_pct=("model_probability", lambda value: value.mean() * 100),
                avg_implied_probability_pct=("market_probability", lambda value: value.mean() * 100),
                avg_edge_pct=("model_edge_pct", "mean"),
                unit_profit=("unit_profit", "sum"),
            )
            .reset_index()
            .rename(columns={bucket_column: "bucket"})
        )
        grouped["section"] = bucket_column
        grouped["calibration_error_pct"] = grouped["hit_rate_pct"] - grouped["avg_model_probability_pct"]
        grouped["roi_pct"] = grouped["unit_profit"] / grouped["rows"] * 100
        summaries.append(grouped)

    summary = pd.concat(summaries, ignore_index=True, sort=False)
    for column in [
        "hit_rate_pct",
        "avg_model_probability_pct",
        "avg_implied_probability_pct",
        "avg_edge_pct",
        "calibration_error_pct",
        "unit_profit",
        "roi_pct",
    ]:
        summary[column] = summary[column].apply(lambda value: format_value(value, 2 if column == "unit_profit" else 1))

    return summary[
        [
            "section",
            "bucket",
            "rows",
            "hit_rate_pct",
            "avg_model_probability_pct",
            "avg_implied_probability_pct",
            "calibration_error_pct",
            "avg_edge_pct",
            "unit_profit",
            "roi_pct",
        ]
    ]


def build_report(
    joined: pd.DataFrame,
    probability_df: pd.DataFrame,
    betting_df: pd.DataFrame,
    bucket_df: pd.DataFrame,
    model_label: str,
    holdout_start: str,
    include_live_odds: bool,
    output_rows_path: Path,
) -> str:
    probability_display = probability_df.sort_values("brier_score").copy()
    betting_display = betting_df[betting_df["rows"] >= MIN_DISPLAY_BETS].sort_values(
        ["roi_pct", "rows"],
        ascending=[False, False],
    )
    dates = sorted(joined["game_date"].dt.date.unique())
    best_probability = probability_display.iloc[0] if len(probability_display) else None
    best_betting = betting_display.iloc[0] if len(betting_display) else None

    lines = [
        "# Historical SGO Model vs Market Backtest",
        "",
        "This report joins historical SportsGameOdds batter-hit odds to settled Statcast batter outcomes and model probabilities.",
        "",
        "## Executive Read",
        "",
        (
            f"- Best probability score: **{best_probability['model']}** "
            f"with Brier **{best_probability['brier_score']}**."
            if best_probability is not None
            else "- Best probability score: **N/A**."
        ),
        (
            f"- Best positive-edge ROI row: **{best_betting['strategy']}** at edge >= "
            f"**{best_betting['edge_threshold_pct']}%**, with **{best_betting['rows']}** bets "
            f"and **{best_betting['roi_pct']}%** ROI."
            if best_betting is not None
            else f"- Best positive-edge ROI row: **N/A** with at least {MIN_DISPLAY_BETS} bets."
        ),
        "- ROI is directional, not a promise; this is a historical screening backtest.",
        "",
        "## Data Scanned",
        "",
        f"- Model mode: **{model_label}**",
        f"- Holdout start: **{holdout_start}**",
        f"- Live/in-game odds included: **{include_live_odds}**",
        f"- Matched odds rows: **{len(joined)}**",
        f"- Unique batter/game/market rows: **{len(best_edge_rows(joined, 'model_probability'))}**",
        f"- Dates: **{len(dates)}**",
        f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
        f"- Matched row sample: `{output_rows_path.relative_to(PROJECT_ROOT)}`",
        "",
        "## Probability Accuracy",
        "",
        markdown_table(probability_display),
        "",
        f"## Betting Thresholds ({MIN_DISPLAY_BETS}+ Bets)",
        "",
        markdown_table(betting_display.head(25)),
        "",
        "## Calibration Buckets",
        "",
        markdown_table(bucket_df),
        "",
        "## Notes",
        "",
        "- `sportsbook_implied` is the raw one-sided implied probability before removing vig.",
        "- Strategy rows dedupe to the best available model edge per batter/game/market before applying thresholds.",
        "- The default mode trains on rows before the holdout date and tests later rows, which is safer than using the all-history deployed model.",
        "",
    ]
    return "\n".join(lines)


def run_backtest(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)

    model_bundle = load_model_bundle(Path(args.model_path))
    feature_columns = model_bundle["feature_columns"]

    matchup_rows = load_matchup_rows(feature_columns)
    odds = load_historical_odds(Path(args.odds_dir), include_live_odds=args.include_live_odds)
    scored_rows, model_label = score_matchup_rows(
        matchup_rows=matchup_rows,
        feature_columns=feature_columns,
        holdout_start=args.holdout_start,
        use_current_model=args.use_current_model,
        model_bundle=model_bundle,
    )

    joined = join_odds_to_scored_rows(odds, scored_rows)
    if len(joined) == 0:
        raise ValueError("No historical odds rows matched scored model rows.")

    probability_df = build_probability_summary(joined)
    betting_df = build_betting_summary(joined)
    bucket_df = build_bucket_summary(joined)

    rows_path = REPORTS_PATH / "historical_sgo_model_market_rows.csv"
    summary_csv_path = REPORTS_PATH / "historical_sgo_model_market_backtest.csv"
    report_path = REPORTS_PATH / "historical_sgo_model_market_backtest.md"
    latest_report_path = REPORTS_PATH / "latest_historical_sgo_model_market_backtest.md"

    output_columns = [
        "game_date",
        "game_pk",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "sportsbook",
        "american_odds",
        "sportsbook_implied_probability_pct",
        "model_probability_pct",
        "model_edge_pct",
        "actual_hit",
        "unit_profit",
        "market",
        "line",
        "home_team",
        "away_team",
        "commence_time",
        "last_update",
        "is_pregame_odds",
    ]
    available_output_columns = [column for column in output_columns if column in joined.columns]
    joined[available_output_columns].sort_values(["game_date", "game_pk", "batter_name"]).to_csv(
        rows_path,
        index=False,
    )

    combined_summary = pd.concat(
        [
            probability_df.assign(summary_type="probability_accuracy"),
            betting_df.assign(summary_type="betting_threshold"),
            bucket_df.assign(summary_type="bucket"),
        ],
        ignore_index=True,
        sort=False,
    )
    combined_summary.to_csv(summary_csv_path, index=False)

    report = build_report(
        joined=joined,
        probability_df=probability_df,
        betting_df=betting_df,
        bucket_df=bucket_df,
        model_label=model_label,
        holdout_start=args.holdout_start,
        include_live_odds=args.include_live_odds,
        output_rows_path=rows_path,
    )
    report_path.write_text(report, encoding="utf-8")
    shutil.copy2(report_path, latest_report_path)

    print(f"Loaded matchup rows: {len(matchup_rows)}")
    print(f"Loaded historical odds rows after filters: {len(odds)}")
    print(f"Matched odds/model rows: {len(joined)}")
    print(f"Model mode: {model_label}")
    print(f"Wrote matched rows: {rows_path}")
    print(f"Wrote summary CSV: {summary_csv_path}")
    print(f"Wrote report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument(
        "--include-live-odds",
        action="store_true",
        help="Include odds captured after game start. Default keeps pregame odds only.",
    )
    parser.add_argument(
        "--use-current-model",
        action="store_true",
        help="Score with the saved all-history model instead of training a pre-holdout model.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    run_backtest(parse_args())
