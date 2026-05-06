from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_feature_engineering import (
    PARK_WEATHER_CONTEXT_COLUMNS,
    add_expected_stat_delta_features,
    add_park_weather_interaction_features,
)

DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"

DEFAULT_INPUT_PATH = REPORTS_DIR / "latest_batter_hit_prediction_results.csv"
DEFAULT_INPUT_GLOB = "batter_hit_prediction_results_*.csv"
DEFAULT_ENRICHED_INPUT_GLOB = "batter_hit_predictions_with_odds_*.csv"
DEFAULT_PREDICTION_INPUT_GLOB = "batter_hit_predictions_*.csv"
DEFAULT_OUTPUT_PATH = REPORTS_DIR / "batter_hit_feature_table_latest.csv"
DEFAULT_MARKDOWN_PATH = REPORTS_DIR / "batter_hit_feature_table_latest.md"

IDENTITY_COLUMNS = [
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "batting_order",
    "batter_stand",
    "matchup_batter_stand",
    "opposing_starting_pitcher_name",
    "opposing_starting_pitcher_throws",
]

SOURCE_FEATURE_COLUMNS = [
    *PARK_WEATHER_CONTEXT_COLUMNS,
    "batter_season_xwoba_before",
    "batter_last_7_games_xwoba",
    "batter_season_xba_before",
    "batter_last_7_games_xba",
    "batter_season_hard_hit_rate_before",
    "batter_last_7_games_hard_hit_rate",
    "batter_season_barrel_rate_before",
    "batter_last_7_games_barrel_rate",
    "batter_season_avg_exit_velocity_before",
    "batter_last_7_games_avg_exit_velocity",
    "opp_pitcher_season_xwoba_allowed_before",
    "pitcher_split_xwoba_allowed_before",
    "opp_pitcher_season_xba_allowed_before",
    "pitcher_split_xba_allowed_before",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
    "pitcher_split_hard_hit_rate_allowed_before",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "pitcher_split_barrel_rate_allowed_before",
    "opp_pitcher_season_avg_exit_velocity_allowed_before",
    "pitcher_split_avg_exit_velocity_allowed_before",
]

PREDICTION_MERGE_COLUMNS = [
    *dict.fromkeys([
        *PARK_WEATHER_CONTEXT_COLUMNS,
        "wind_text",
        "weather_condition",
        "roof_type",
        *SOURCE_FEATURE_COLUMNS,
    ]),
]

BASEBALL_ONLY_EXCLUDE_COLUMNS = {
    "sportsbook",
    "market",
    "line",
    "american_odds",
    "sportsbook_implied_probability_pct",
    "_merge",
    "join_batter_name",
    "join_team",
    "edge_bucket",
    "model_probability_bucket",
    "join_opponent",
    "join_home_team",
    "join_away_team",
    "same_team_match",
    "missing_batter_features",
    "missing_pitcher_features",
    "missing_pitcher_split_features",
}

LEAKAGE_COLUMNS = {
    "actual_hit",
    "actual_hits",
    "unit_profit",
    "model_edge_pct",
    "raw_hit_probability_pct",
    "calibrated_hit_probability_pct",
    "model_probability",
    "data_quality_flag",
    "event_matchup_matches_prediction",
    "edge_bucket",
    "model_probability_bucket",
}

TARGET_COLUMNS_TO_KEEP = [
    "actual_hit",
]


def safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    return pd.read_csv(path)



def extract_report_date(path: Path, prefix: str) -> str | None:
    name = path.name
    if not name.startswith(prefix) or not name.endswith(".csv"):
        return None
    return name[len(prefix):-4]


def merge_actual_hit_into_enriched_frame(
    enriched_df: pd.DataFrame,
    results_df: pd.DataFrame,
    source_name: str,
) -> pd.DataFrame:
    working_enriched = enriched_df.copy()
    working_results = results_df.copy()

    merge_keys = [
        "game_date",
        "batter_id",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "sportsbook",
        "market",
        "line",
        "american_odds",
    ]
    available_merge_keys = [
        column
        for column in merge_keys
        if column in working_enriched.columns and column in working_results.columns
    ]

    if "actual_hit" in working_results.columns and available_merge_keys:
        actual_hit_df = working_results[available_merge_keys + ["actual_hit"]].drop_duplicates()
        working_enriched = working_enriched.merge(
            actual_hit_df,
            how="left",
            on=available_merge_keys,
        )

    working_enriched["source_results_file"] = source_name
    return working_enriched


def merge_prediction_features_into_frame(
    frame: pd.DataFrame,
    prediction_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Backfills context columns from the pre-odds prediction report when the odds report omitted them.
    """
    working_frame = frame.copy()
    working_predictions = prediction_df.copy()

    merge_keys = [
        "game_date",
        "batter_id",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
    ]
    available_merge_keys = [
        column
        for column in merge_keys
        if column in working_frame.columns and column in working_predictions.columns
    ]

    columns_to_merge = [
        column
        for column in dict.fromkeys(PREDICTION_MERGE_COLUMNS)
        if column in working_predictions.columns and column not in working_frame.columns
    ]

    if not available_merge_keys or not columns_to_merge:
        return working_frame

    prediction_features = (
        working_predictions[available_merge_keys + columns_to_merge]
        .drop_duplicates(subset=available_merge_keys)
        .copy()
    )
    return working_frame.merge(prediction_features, how="left", on=available_merge_keys)


def load_input_dataset(input_path: Path, include_history: bool, input_glob: str) -> pd.DataFrame:
    if not include_history:
        return safe_read_csv(input_path)

    results_paths = sorted(REPORTS_DIR.glob(input_glob))
    enriched_paths = sorted(REPORTS_DIR.glob(DEFAULT_ENRICHED_INPUT_GLOB))
    prediction_paths = [
        path
        for path in sorted(REPORTS_DIR.glob(DEFAULT_PREDICTION_INPUT_GLOB))
        if not path.name.startswith("batter_hit_predictions_with_odds_")
    ]

    if not results_paths and not enriched_paths:
        raise FileNotFoundError(
            f"No historical input files found in {REPORTS_DIR} matching patterns: {input_glob} or {DEFAULT_ENRICHED_INPUT_GLOB}"
        )

    results_by_date: dict[str, Path] = {}
    for path in results_paths:
        report_date = extract_report_date(path, "batter_hit_prediction_results_")
        if report_date:
            results_by_date[report_date] = path

    enriched_by_date: dict[str, Path] = {}
    for path in enriched_paths:
        report_date = extract_report_date(path, "batter_hit_predictions_with_odds_")
        if report_date:
            enriched_by_date[report_date] = path

    predictions_by_date: dict[str, Path] = {}
    for path in prediction_paths:
        report_date = extract_report_date(path, "batter_hit_predictions_")
        if report_date:
            predictions_by_date[report_date] = path

    all_dates = sorted(set(results_by_date.keys()) | set(enriched_by_date.keys()) | set(predictions_by_date.keys()))
    frames: list[pd.DataFrame] = []

    for report_date in all_dates:
        results_path = results_by_date.get(report_date)
        enriched_path = enriched_by_date.get(report_date)
        prediction_path = predictions_by_date.get(report_date)

        if enriched_path is not None:
            enriched_df = safe_read_csv(enriched_path)
            if results_path is not None:
                results_df = safe_read_csv(results_path)
                frame = merge_actual_hit_into_enriched_frame(
                    enriched_df=enriched_df,
                    results_df=results_df,
                    source_name=enriched_path.name,
                )
            else:
                frame = enriched_df.copy()
                frame["source_results_file"] = enriched_path.name
            if prediction_path is not None:
                frame = merge_prediction_features_into_frame(frame, safe_read_csv(prediction_path))
            frames.append(frame)
            continue

        if results_path is not None:
            frame = safe_read_csv(results_path)
            frame["source_results_file"] = results_path.name
            if prediction_path is not None:
                frame = merge_prediction_features_into_frame(frame, safe_read_csv(prediction_path))
            frames.append(frame)

    if not frames:
        raise FileNotFoundError("No usable historical frames were assembled.")

    frames = [frame.loc[:, ~frame.columns.duplicated()].copy() for frame in frames]
    combined_df = pd.concat(frames, ignore_index=True)
    return combined_df


def normalize_dataset(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()

    for column in ["game_date"]:
        if column in normalized.columns:
            normalized[column] = pd.to_datetime(normalized[column], errors="coerce")

    string_columns = [
        "batter_name",
        "team",
        "opponent",
        "sportsbook",
        "market",
        "batter_stand",
        "matchup_batter_stand",
        "opposing_starting_pitcher_name",
        "opposing_starting_pitcher_throws",
    ]
    for column in string_columns:
        if column in normalized.columns:
            normalized[column] = normalized[column].fillna("").astype(str).str.strip()

    numeric_candidates = [
        "batter_id",
        "batting_order",
        "line",
        "american_odds",
        "sportsbook_implied_probability_pct",
        *PARK_WEATHER_CONTEXT_COLUMNS,
        "batter_season_xwoba_before",
        "batter_last_7_games_xwoba",
        "batter_season_xba_before",
        "batter_last_7_games_xba",
        "batter_season_hard_hit_rate_before",
        "batter_last_7_games_hard_hit_rate",
        "batter_season_barrel_rate_before",
        "batter_last_7_games_barrel_rate",
        "batter_season_avg_exit_velocity_before",
        "batter_last_7_games_avg_exit_velocity",
        "opp_pitcher_season_xwoba_allowed_before",
        "pitcher_split_xwoba_allowed_before",
        "opp_pitcher_season_xba_allowed_before",
        "pitcher_split_xba_allowed_before",
        "opp_pitcher_season_hard_hit_rate_allowed_before",
        "pitcher_split_hard_hit_rate_allowed_before",
        "opp_pitcher_season_barrel_rate_allowed_before",
        "pitcher_split_barrel_rate_allowed_before",
        "opp_pitcher_season_avg_exit_velocity_allowed_before",
        "pitcher_split_avg_exit_velocity_allowed_before",
    ]
    for column in numeric_candidates:
        if column in normalized.columns:
            normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

    bool_candidates = [
        "missing_batter_features",
        "missing_pitcher_features",
        "missing_pitcher_split_features",
    ]
    for column in bool_candidates:
        if column in normalized.columns:
            if normalized[column].dtype == bool:
                normalized[column] = normalized[column].astype(int)
            else:
                normalized[column] = (
                    normalized[column]
                    .astype(str)
                    .str.strip()
                    .str.lower()
                    .map({"true": 1, "false": 0, "1": 1, "0": 0})
                )

    return normalized


def deduplicate_rows(df: pd.DataFrame) -> pd.DataFrame:
    dedupe_keys = [
        "game_date",
        "batter_id",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
    ]
    available_keys = [column for column in dedupe_keys if column in df.columns]
    if not available_keys:
        return df.copy()

    working = df.copy()

    sort_columns = []
    if "sportsbook_implied_probability_pct" in working.columns:
        sort_columns.append("sportsbook_implied_probability_pct")
    elif "american_odds" in working.columns:
        sort_columns.append("american_odds")

    if "source_results_file" in working.columns:
        sort_columns.append("source_results_file")

    if sort_columns:
        ascending = [False] * len(sort_columns)
        working = working.sort_values(sort_columns, ascending=ascending)

    return working.drop_duplicates(subset=available_keys, keep="first").copy()


def add_grouped_rolling_features(
    df: pd.DataFrame,
    group_col: str,
    source_col: str,
    output_prefix: str,
) -> pd.DataFrame:
    if group_col not in df.columns or source_col not in df.columns:
        return df

    working = df.copy()
    group = working.groupby(group_col, group_keys=False)

    working[f"{output_prefix}_3game_avg"] = group[source_col].transform(
        lambda s: s.rolling(3, min_periods=1).mean()
    )
    working[f"{output_prefix}_5game_avg"] = group[source_col].transform(
        lambda s: s.rolling(5, min_periods=1).mean()
    )
    working[f"{output_prefix}_10game_avg"] = group[source_col].transform(
        lambda s: s.rolling(10, min_periods=1).mean()
    )
    working[f"{output_prefix}_3game_std"] = group[source_col].transform(
        lambda s: s.rolling(3, min_periods=2).std()
    )
    working[f"{output_prefix}_5game_std"] = group[source_col].transform(
        lambda s: s.rolling(5, min_periods=2).std()
    )
    working[f"{output_prefix}_trend_3_vs_10"] = (
        working[f"{output_prefix}_3game_avg"] - working[f"{output_prefix}_10game_avg"]
    )

    return working


def add_recent_vs_season_gap(
    df: pd.DataFrame,
    recent_col: str,
    season_col: str,
    output_col: str,
    weighted_output_col: str,
) -> pd.DataFrame:
    if recent_col not in df.columns or season_col not in df.columns:
        return df

    working = df.copy()
    working[output_col] = working[recent_col] - working[season_col]
    working[weighted_output_col] = 0.65 * working[recent_col] + 0.35 * working[season_col]
    return working


def add_matchup_delta_and_interaction_features(
    df: pd.DataFrame,
    batter_col: str,
    pitcher_col: str,
    output_prefix: str,
) -> pd.DataFrame:
    if batter_col not in df.columns or pitcher_col not in df.columns:
        return df

    working = df.copy()
    working[f"{output_prefix}_minus"] = working[batter_col] - working[pitcher_col]
    working[f"{output_prefix}_plus"] = working[batter_col] + working[pitcher_col]
    working[f"{output_prefix}_times"] = working[batter_col] * working[pitcher_col]
    return working


def add_batter_rolling_features(df: pd.DataFrame) -> pd.DataFrame:
    if "batter_id" not in df.columns or "game_date" not in df.columns:
        return df

    working = df.sort_values(["batter_id", "game_date"]).copy()

    feature_specs = [
        (
            "batter_season_xwoba_before",
            "batter_last_7_games_xwoba",
            "batter_season_xwoba",
            "batter_recent_xwoba",
            "batter_recent_vs_season_xwoba_gap",
            "batter_recent_weighted_xwoba",
        ),
        (
            "batter_season_xba_before",
            "batter_last_7_games_xba",
            "batter_season_xba",
            "batter_recent_xba",
            "batter_recent_vs_season_xba_gap",
            "batter_recent_weighted_xba",
        ),
        (
            "batter_season_hard_hit_rate_before",
            "batter_last_7_games_hard_hit_rate",
            "batter_season_hard_hit_rate",
            "batter_recent_hard_hit_rate",
            "batter_recent_vs_season_hard_hit_rate_gap",
            "batter_recent_weighted_hard_hit_rate",
        ),
        (
            "batter_season_barrel_rate_before",
            "batter_last_7_games_barrel_rate",
            "batter_season_barrel_rate",
            "batter_recent_barrel_rate",
            "batter_recent_vs_season_barrel_rate_gap",
            "batter_recent_weighted_barrel_rate",
        ),
        (
            "batter_season_avg_exit_velocity_before",
            "batter_last_7_games_avg_exit_velocity",
            "batter_season_avg_exit_velocity",
            "batter_recent_avg_exit_velocity",
            "batter_recent_vs_season_avg_exit_velocity_gap",
            "batter_recent_weighted_avg_exit_velocity",
        ),
    ]

    for season_col, recent_col, season_prefix, recent_prefix, gap_col, weighted_col in feature_specs:
        if season_col in working.columns:
            working = add_grouped_rolling_features(
                working,
                group_col="batter_id",
                source_col=season_col,
                output_prefix=season_prefix,
            )

        if recent_col in working.columns:
            working = add_grouped_rolling_features(
                working,
                group_col="batter_id",
                source_col=recent_col,
                output_prefix=recent_prefix,
            )

        working = add_recent_vs_season_gap(
            working,
            recent_col=recent_col,
            season_col=season_col,
            output_col=gap_col,
            weighted_output_col=weighted_col,
        )

    return working


def add_pitcher_features(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()

    pitcher_specs = [
        (
            "opp_pitcher_season_xwoba_allowed_before",
            "pitcher_split_xwoba_allowed_before",
            "pitcher_xwoba_allowed",
        ),
        (
            "opp_pitcher_season_xba_allowed_before",
            "pitcher_split_xba_allowed_before",
            "pitcher_xba_allowed",
        ),
        (
            "opp_pitcher_season_hard_hit_rate_allowed_before",
            "pitcher_split_hard_hit_rate_allowed_before",
            "pitcher_hard_hit_rate_allowed",
        ),
        (
            "opp_pitcher_season_barrel_rate_allowed_before",
            "pitcher_split_barrel_rate_allowed_before",
            "pitcher_barrel_rate_allowed",
        ),
        (
            "opp_pitcher_season_avg_exit_velocity_allowed_before",
            "pitcher_split_avg_exit_velocity_allowed_before",
            "pitcher_avg_exit_velocity_allowed",
        ),
    ]

    for season_col, split_col, prefix in pitcher_specs:
        if season_col in working.columns and split_col in working.columns:
            working[f"{prefix}_split_minus_season"] = working[split_col] - working[season_col]
            working[f"{prefix}_weighted"] = 0.6 * working[split_col] + 0.4 * working[season_col]

    if "opp_pitcher_season_xwoba_allowed_before" in working.columns:
        working["pitcher_is_contact_friendly"] = (
            working["opp_pitcher_season_xwoba_allowed_before"] >= 0.320
        ).astype(float)
        working["pitcher_is_contact_suppressor"] = (
            working["opp_pitcher_season_xwoba_allowed_before"] <= 0.290
        ).astype(float)

    if "pitcher_split_xwoba_allowed_before" in working.columns:
        working["pitcher_split_is_contact_friendly"] = (
            working["pitcher_split_xwoba_allowed_before"] >= 0.320
        ).astype(float)
        working["pitcher_split_is_contact_suppressor"] = (
            working["pitcher_split_xwoba_allowed_before"] <= 0.290
        ).astype(float)

    return working


def add_matchup_interaction_features(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()

    matchup_specs = [
        (
            "batter_season_xwoba_before",
            "opp_pitcher_season_xwoba_allowed_before",
            "matchup_batter_season_vs_pitcher_season_xwoba",
        ),
        (
            "batter_season_xwoba_before",
            "pitcher_split_xwoba_allowed_before",
            "matchup_batter_season_vs_pitcher_split_xwoba",
        ),
        (
            "batter_last_7_games_xwoba",
            "opp_pitcher_season_xwoba_allowed_before",
            "matchup_batter_recent_vs_pitcher_season_xwoba",
        ),
        (
            "batter_last_7_games_xwoba",
            "pitcher_split_xwoba_allowed_before",
            "matchup_batter_recent_vs_pitcher_split_xwoba",
        ),
        (
            "batter_season_xba_before",
            "opp_pitcher_season_xba_allowed_before",
            "matchup_batter_season_vs_pitcher_season_xba",
        ),
        (
            "batter_season_xba_before",
            "pitcher_split_xba_allowed_before",
            "matchup_batter_season_vs_pitcher_split_xba",
        ),
        (
            "batter_last_7_games_xba",
            "opp_pitcher_season_xba_allowed_before",
            "matchup_batter_recent_vs_pitcher_season_xba",
        ),
        (
            "batter_last_7_games_xba",
            "pitcher_split_xba_allowed_before",
            "matchup_batter_recent_vs_pitcher_split_xba",
        ),
        (
            "batter_last_7_games_hard_hit_rate",
            "pitcher_split_hard_hit_rate_allowed_before",
            "matchup_batter_recent_vs_pitcher_split_hard_hit_rate",
        ),
        (
            "batter_last_7_games_barrel_rate",
            "pitcher_split_barrel_rate_allowed_before",
            "matchup_batter_recent_vs_pitcher_split_barrel_rate",
        ),
        (
            "batter_last_7_games_avg_exit_velocity",
            "pitcher_split_avg_exit_velocity_allowed_before",
            "matchup_batter_recent_vs_pitcher_split_avg_exit_velocity",
        ),
    ]

    for batter_col, pitcher_col, prefix in matchup_specs:
        working = add_matchup_delta_and_interaction_features(
            working,
            batter_col=batter_col,
            pitcher_col=pitcher_col,
            output_prefix=prefix,
        )

    return working


def add_context_features(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()

    if "batting_order" in working.columns:
        working["is_top_3_batter"] = working["batting_order"].between(1, 3, inclusive="both").astype(float)
        working["is_top_5_batter"] = working["batting_order"].between(1, 5, inclusive="both").astype(float)
        working["is_bottom_4_batter"] = working["batting_order"].between(6, 9, inclusive="both").astype(float)

    if "batter_stand" in working.columns and "opposing_starting_pitcher_throws" in working.columns:
        batter_side = working["batter_stand"].fillna("").astype(str)
        pitcher_side = working["opposing_starting_pitcher_throws"].fillna("").astype(str)
        if "matchup_batter_stand" in working.columns:
            matchup_side = working["matchup_batter_stand"].fillna("").astype(str)
            batter_side = matchup_side.where(matchup_side != "", batter_side)

        working["same_hand_matchup"] = (
            batter_side == pitcher_side
        ).astype(float)
        working["platoon_advantage"] = (
            batter_side != ""
        ) & (
            pitcher_side != ""
        ) & (batter_side != pitcher_side)
        working["platoon_advantage"] = working["platoon_advantage"].astype(float)

    return working


def drop_non_baseball_columns(df: pd.DataFrame) -> pd.DataFrame:
    columns_to_drop = [
        column
        for column in df.columns
        if (column in BASEBALL_ONLY_EXCLUDE_COLUMNS or column in LEAKAGE_COLUMNS)
        and column not in TARGET_COLUMNS_TO_KEEP
    ]
    return df.drop(columns=columns_to_drop, errors="ignore").copy()


def select_output_columns(df: pd.DataFrame) -> pd.DataFrame:
    identity_columns = [column for column in IDENTITY_COLUMNS if column in df.columns]
    if "source_results_file" in df.columns:
        identity_columns = identity_columns + ["source_results_file"]
    source_feature_columns = [column for column in SOURCE_FEATURE_COLUMNS if column in df.columns]
    target_columns = [column for column in TARGET_COLUMNS_TO_KEEP if column in df.columns]

    derived_columns = [
        column
        for column in df.columns
        if column not in identity_columns
        and column not in source_feature_columns
        and column not in target_columns
        and column not in BASEBALL_ONLY_EXCLUDE_COLUMNS
        and column not in LEAKAGE_COLUMNS
    ]

    ordered_columns = identity_columns + source_feature_columns + sorted(derived_columns) + target_columns
    ordered_columns = [column for column in ordered_columns if column in df.columns]
    return df[ordered_columns].copy()


def write_markdown_summary(df: pd.DataFrame, markdown_path: Path, input_path: Path) -> None:
    lines: list[str] = []
    lines.append("# Batter Hit Feature Table")
    lines.append("")
    lines.append(f"Source file: `{input_path}`")
    lines.append("")
    lines.append(f"Rows: {len(df)}")
    lines.append(f"Columns: {len(df.columns)}")
    lines.append("")

    identity_columns = [column for column in IDENTITY_COLUMNS if column in df.columns]
    source_feature_columns = [column for column in SOURCE_FEATURE_COLUMNS if column in df.columns]
    target_columns = [column for column in TARGET_COLUMNS_TO_KEEP if column in df.columns]
    derived_columns = [
        column
        for column in df.columns
        if column not in identity_columns and column not in source_feature_columns and column not in target_columns
    ]

    lines.append("## Identity / Context Columns")
    lines.append("")
    for column in identity_columns:
        lines.append(f"- `{column}`")
    lines.append("")

    lines.append("## Base Source Feature Columns")
    lines.append("")
    for column in source_feature_columns:
        lines.append(f"- `{column}`")
    lines.append("")

    lines.append("## Target Columns")
    lines.append("")
    for column in target_columns:
        lines.append(f"- `{column}`")
    lines.append("")

    lines.append("## Derived Feature Columns")
    lines.append("")
    for column in derived_columns:
        lines.append(f"- `{column}`")
    lines.append("")

    markdown_path.write_text("\n".join(lines))


def build_feature_table(input_path: Path, include_history: bool, input_glob: str) -> pd.DataFrame:
    raw_df = load_input_dataset(input_path=input_path, include_history=include_history, input_glob=input_glob)
    normalized_df = normalize_dataset(raw_df)
    deduped_df = deduplicate_rows(normalized_df)

    feature_df = add_batter_rolling_features(deduped_df)
    feature_df = add_pitcher_features(feature_df)
    feature_df = add_matchup_interaction_features(feature_df)
    feature_df = add_context_features(feature_df)
    feature_df = add_expected_stat_delta_features(feature_df)
    feature_df = add_park_weather_interaction_features(feature_df)
    feature_df = drop_non_baseball_columns(feature_df)
    feature_df = select_output_columns(feature_df)

    return feature_df


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a wide one-row-per-batter-game pregame baseball feature table from historical Statcast-derived inputs."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="CSV file containing historical evaluated batter-hit rows or prediction rows.",
    )
    parser.add_argument(
        "--all-history",
        action="store_true",
        help="Build the feature table from all historical dated result files in reports/ instead of only one input file.",
    )
    parser.add_argument(
        "--input-glob",
        type=str,
        default=DEFAULT_INPUT_GLOB,
        help="Glob pattern used inside reports/ when --all-history is enabled.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Where to save the wide feature table CSV.",
    )
    parser.add_argument(
        "--markdown",
        type=Path,
        default=DEFAULT_MARKDOWN_PATH,
        help="Where to save the markdown summary of the feature table.",
    )
    args = parser.parse_args()

    feature_df = build_feature_table(
        input_path=args.input,
        include_history=args.all_history,
        input_glob=args.input_glob,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    feature_df.to_csv(args.output, index=False)
    write_markdown_summary(feature_df, args.markdown, args.input)

    print(f"Saved feature table CSV to: {args.output}")
    print(f"Saved feature table markdown to: {args.markdown}")
    print(f"Rows: {len(feature_df)}")
    print(f"Columns: {len(feature_df.columns)}")
    print(f"Built from all history: {args.all_history}")
    print("\nPreview of columns:")
    print(feature_df.columns.to_list())


if __name__ == "__main__":
    main()
