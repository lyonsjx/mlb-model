from __future__ import annotations

import numpy as np
import pandas as pd


PARK_WEATHER_CONTEXT_COLUMNS = [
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
]

PARK_WEATHER_INTERACTION_FEATURES = [
    "park_weather_temperature_above_70",
    "park_weather_hot_weather_flag",
    "park_weather_cold_weather_flag",
    "park_weather_wind_out_speed_mph",
    "park_weather_wind_in_speed_mph",
    "park_weather_wind_cross_speed_mph",
    "park_weather_open_air_flag",
    "park_weather_pull_side_line_ft",
    "park_weather_pull_side_gap_ft",
    "park_weather_pull_side_shortness_ft",
    "park_weather_center_depth_minus_400",
    "park_weather_line_asymmetry_ft",
    "park_weather_batter_contact_xwoba",
    "park_weather_pitcher_contact_xwoba_allowed",
    "park_weather_matchup_contact_pressure",
    "park_weather_batter_power_index",
    "park_weather_pitcher_damage_allowed_index",
    "park_weather_batter_air_contact_profile",
    "park_weather_warm_x_contact_pressure",
    "park_weather_cold_x_contact_pressure",
    "park_weather_wind_out_x_air_contact",
    "park_weather_wind_in_x_air_contact",
    "park_weather_wind_out_x_pitcher_damage",
    "park_weather_elevation_x_batter_contact",
    "park_weather_pull_shortness_x_batter_power",
    "park_weather_pull_shortness_x_pitcher_damage",
    "park_weather_center_depth_x_exit_velocity",
    "park_weather_open_air_wind_out_x_power",
]

PARK_WEATHER_ENGINEERED_PREFIX = "park_weather_"
EXPECTED_STAT_DELTA_PREFIX = "expected_delta_"
LEAGUE_ADJUSTED_WOBA_PREFIX = "league_adjusted_"

PARK_WEATHER_SOURCE_FEATURE_COLUMNS = [
    *PARK_WEATHER_CONTEXT_COLUMNS,
    "batter_stand",
    "matchup_batter_stand",
    "is_lefty_batter",
    "is_righty_batter",
    "batter_last_7_games_xwoba",
    "batter_season_xwoba_before",
    "batter_split_xwoba_before",
    "batter_last_7_games_barrel_rate",
    "batter_season_barrel_rate_before",
    "batter_split_barrel_rate_before",
    "batter_last_7_games_hard_hit_rate",
    "batter_season_hard_hit_rate_before",
    "batter_split_hard_hit_rate_before",
    "batter_last_7_games_avg_exit_velocity",
    "batter_season_avg_exit_velocity_before",
    "batter_split_avg_exit_velocity_before",
    "batter_last_7_games_avg_launch_angle",
    "batter_season_avg_launch_angle_before",
    "batter_split_avg_launch_angle_before",
    "pitcher_split_xwoba_allowed_before",
    "opp_pitcher_last_3_games_xwoba_allowed",
    "opp_pitcher_season_xwoba_allowed_before",
    "pitcher_split_barrel_rate_allowed_before",
    "opp_pitcher_last_3_games_barrel_rate_allowed",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "pitcher_split_hard_hit_rate_allowed_before",
    "opp_pitcher_last_3_games_hard_hit_rate_allowed",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
]

EXPECTED_STAT_DELTA_FEATURES = [
    "expected_delta_batter_season_xba_minus_avg",
    "expected_delta_batter_season_xslg_minus_slg",
    "expected_delta_batter_season_xwoba_minus_woba",
    "expected_delta_batter_split_xba_minus_avg",
    "expected_delta_batter_split_xslg_minus_slg",
    "expected_delta_batter_split_xwoba_minus_woba",
    "expected_delta_pitcher_season_xba_allowed_minus_avg",
    "expected_delta_pitcher_season_xslg_allowed_minus_slg",
    "expected_delta_pitcher_season_xwoba_allowed_minus_woba",
    "expected_delta_pitcher_split_xba_allowed_minus_avg",
    "expected_delta_pitcher_split_xslg_allowed_minus_slg",
    "expected_delta_pitcher_split_xwoba_allowed_minus_woba",
    "expected_delta_batter_positive_regression_index",
    "expected_delta_pitcher_contact_regression_index",
    "expected_delta_matchup_regression_pressure",
]

EXPECTED_STAT_DELTA_SOURCE_FEATURE_COLUMNS = [
    "batter_season_at_bats_before",
    "batter_season_hits_before",
    "batter_season_total_bases_before",
    "batter_season_batting_avg_before",
    "batter_season_woba_before",
    "batter_season_xba_before",
    "batter_season_xslg_before",
    "batter_season_xwoba_before",
    "batter_split_at_bats_before",
    "batter_split_hits_before",
    "batter_split_total_bases_before",
    "batter_split_batting_avg_before",
    "batter_split_woba_before",
    "batter_split_xba_before",
    "batter_split_xslg_before",
    "batter_split_xwoba_before",
    "opp_pitcher_season_at_bats_against_before",
    "opp_pitcher_season_hits_allowed_before",
    "opp_pitcher_season_total_bases_allowed_before",
    "opp_pitcher_season_batting_avg_allowed_before",
    "opp_pitcher_season_woba_allowed_before",
    "opp_pitcher_season_xba_allowed_before",
    "opp_pitcher_season_xslg_allowed_before",
    "opp_pitcher_season_xwoba_allowed_before",
    "pitcher_split_at_bats_against_before",
    "pitcher_split_hits_allowed_before",
    "pitcher_split_total_bases_allowed_before",
    "pitcher_split_batting_avg_allowed_before",
    "pitcher_split_woba_allowed_before",
    "pitcher_split_xba_allowed_before",
    "pitcher_split_xslg_allowed_before",
    "pitcher_split_xwoba_allowed_before",
]

LEAGUE_ADJUSTED_WOBA_FEATURES = [
    "league_adjusted_batter_season_woba",
    "league_adjusted_batter_season_xwoba",
    "league_adjusted_batter_season_xwoba_minus_woba",
    "league_adjusted_pitcher_season_woba_allowed",
    "league_adjusted_pitcher_season_xwoba_allowed",
    "league_adjusted_pitcher_season_xwoba_allowed_minus_woba",
    "league_adjusted_matchup_woba_pressure",
    "league_adjusted_matchup_xwoba_pressure",
    "league_adjusted_matchup_regression_pressure",
]

LEAGUE_ADJUSTED_WOBA_SOURCE_FEATURE_COLUMNS = [
    "batter_season_woba_before",
    "batter_season_xwoba_before",
    "opp_pitcher_season_woba_allowed_before",
    "opp_pitcher_season_xwoba_allowed_before",
    "league_season_woba_before",
    "league_season_xwoba_before",
]


def uses_league_adjusted_woba_features(feature_columns: list[str]) -> bool:
    return any(column.startswith(LEAGUE_ADJUSTED_WOBA_PREFIX) for column in feature_columns)


def direct_database_feature_columns(feature_columns: list[str]) -> list[str]:
    """
    Returns the DB-backed columns needed to produce a requested model feature frame.

    Park/weather interaction columns are engineered in Python after the raw matchup rows are
    loaded, so SQL loaders need their source columns instead of selecting park_weather_* directly.
    """
    requested = list(dict.fromkeys(feature_columns))
    has_engineered_park_weather = any(
        column.startswith(PARK_WEATHER_ENGINEERED_PREFIX)
        for column in requested
    )
    if has_engineered_park_weather:
        requested = list(dict.fromkeys([*requested, *PARK_WEATHER_SOURCE_FEATURE_COLUMNS]))

    has_expected_stat_delta = any(
        column.startswith(EXPECTED_STAT_DELTA_PREFIX)
        for column in requested
    )
    if has_expected_stat_delta:
        requested = list(dict.fromkeys([*requested, *EXPECTED_STAT_DELTA_SOURCE_FEATURE_COLUMNS]))

    if uses_league_adjusted_woba_features(requested):
        requested = list(dict.fromkeys([*requested, *LEAGUE_ADJUSTED_WOBA_SOURCE_FEATURE_COLUMNS]))

    return [
        column
        for column in requested
        if not column.startswith(PARK_WEATHER_ENGINEERED_PREFIX)
        and not column.startswith(EXPECTED_STAT_DELTA_PREFIX)
        and not column.startswith(LEAGUE_ADJUSTED_WOBA_PREFIX)
        and not column.startswith("league_season_")
    ]


def _numeric(df: pd.DataFrame, column: str, default=np.nan) -> pd.Series:
    if column not in df.columns:
        return pd.Series(default, index=df.index, dtype="float64")
    return pd.to_numeric(df[column], errors="coerce")


def _first_available_numeric(df: pd.DataFrame, columns: list[str]) -> pd.Series:
    output = pd.Series(np.nan, index=df.index, dtype="float64")
    for column in columns:
        if column not in df.columns:
            continue
        output = output.combine_first(pd.to_numeric(df[column], errors="coerce"))
    return output


def _string_lower(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series("", index=df.index, dtype="object")
    return df[column].fillna("").astype(str).str.lower()


def _flag_from_string(df: pd.DataFrame, column: str, pattern: str) -> pd.Series:
    return _string_lower(df, column).str.contains(pattern, regex=True).astype(float)


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    numerator = pd.to_numeric(numerator, errors="coerce")
    denominator = pd.to_numeric(denominator, errors="coerce")
    return numerator.where(denominator > 0) / denominator.where(denominator > 0)


def _rate_or_fallback(df: pd.DataFrame, numerator_col: str, denominator_col: str, fallback_col: str) -> pd.Series:
    computed_rate = _safe_divide(_numeric(df, numerator_col), _numeric(df, denominator_col))
    return computed_rate.combine_first(_numeric(df, fallback_col))


def _positive_part(value: pd.Series) -> pd.Series:
    return pd.to_numeric(value, errors="coerce").clip(lower=0)


def add_expected_stat_delta_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds expected-minus-actual deltas that capture possible regression pressure.

    Positive batter deltas mean the hitter's expected contact quality is better than the
    actual results so far. Positive pitcher deltas mean the pitcher has allowed more
    expected damage than actual damage, which can be a vulnerability signal.
    """
    working = df.copy()

    batter_season_avg = _rate_or_fallback(
        working,
        "batter_season_hits_before",
        "batter_season_at_bats_before",
        "batter_season_batting_avg_before",
    )
    batter_season_slg = _safe_divide(
        _numeric(working, "batter_season_total_bases_before"),
        _numeric(working, "batter_season_at_bats_before"),
    )
    batter_split_avg = _rate_or_fallback(
        working,
        "batter_split_hits_before",
        "batter_split_at_bats_before",
        "batter_split_batting_avg_before",
    )
    batter_split_slg = _safe_divide(
        _numeric(working, "batter_split_total_bases_before"),
        _numeric(working, "batter_split_at_bats_before"),
    )

    pitcher_season_avg_allowed = _rate_or_fallback(
        working,
        "opp_pitcher_season_hits_allowed_before",
        "opp_pitcher_season_at_bats_against_before",
        "opp_pitcher_season_batting_avg_allowed_before",
    )
    pitcher_season_slg_allowed = _safe_divide(
        _numeric(working, "opp_pitcher_season_total_bases_allowed_before"),
        _numeric(working, "opp_pitcher_season_at_bats_against_before"),
    )
    pitcher_split_avg_allowed = _rate_or_fallback(
        working,
        "pitcher_split_hits_allowed_before",
        "pitcher_split_at_bats_against_before",
        "pitcher_split_batting_avg_allowed_before",
    )
    pitcher_split_slg_allowed = _safe_divide(
        _numeric(working, "pitcher_split_total_bases_allowed_before"),
        _numeric(working, "pitcher_split_at_bats_against_before"),
    )

    working["expected_delta_batter_season_xba_minus_avg"] = (
        _numeric(working, "batter_season_xba_before") - batter_season_avg
    )
    working["expected_delta_batter_season_xslg_minus_slg"] = (
        _numeric(working, "batter_season_xslg_before") - batter_season_slg
    )
    working["expected_delta_batter_season_xwoba_minus_woba"] = (
        _numeric(working, "batter_season_xwoba_before") - _numeric(working, "batter_season_woba_before")
    )
    working["expected_delta_batter_split_xba_minus_avg"] = (
        _numeric(working, "batter_split_xba_before") - batter_split_avg
    )
    working["expected_delta_batter_split_xslg_minus_slg"] = (
        _numeric(working, "batter_split_xslg_before") - batter_split_slg
    )
    working["expected_delta_batter_split_xwoba_minus_woba"] = (
        _numeric(working, "batter_split_xwoba_before") - _numeric(working, "batter_split_woba_before")
    )

    working["expected_delta_pitcher_season_xba_allowed_minus_avg"] = (
        _numeric(working, "opp_pitcher_season_xba_allowed_before") - pitcher_season_avg_allowed
    )
    working["expected_delta_pitcher_season_xslg_allowed_minus_slg"] = (
        _numeric(working, "opp_pitcher_season_xslg_allowed_before") - pitcher_season_slg_allowed
    )
    working["expected_delta_pitcher_season_xwoba_allowed_minus_woba"] = (
        _numeric(working, "opp_pitcher_season_xwoba_allowed_before") - _numeric(working, "opp_pitcher_season_woba_allowed_before")
    )
    working["expected_delta_pitcher_split_xba_allowed_minus_avg"] = (
        _numeric(working, "pitcher_split_xba_allowed_before") - pitcher_split_avg_allowed
    )
    working["expected_delta_pitcher_split_xslg_allowed_minus_slg"] = (
        _numeric(working, "pitcher_split_xslg_allowed_before") - pitcher_split_slg_allowed
    )
    working["expected_delta_pitcher_split_xwoba_allowed_minus_woba"] = (
        _numeric(working, "pitcher_split_xwoba_allowed_before") - _numeric(working, "pitcher_split_woba_allowed_before")
    )

    batter_xba_gap = _first_available_numeric(
        working,
        ["expected_delta_batter_split_xba_minus_avg", "expected_delta_batter_season_xba_minus_avg"],
    )
    batter_xslg_gap = _first_available_numeric(
        working,
        ["expected_delta_batter_split_xslg_minus_slg", "expected_delta_batter_season_xslg_minus_slg"],
    )
    batter_xwoba_gap = _first_available_numeric(
        working,
        ["expected_delta_batter_split_xwoba_minus_woba", "expected_delta_batter_season_xwoba_minus_woba"],
    )
    pitcher_xba_gap = _first_available_numeric(
        working,
        ["expected_delta_pitcher_split_xba_allowed_minus_avg", "expected_delta_pitcher_season_xba_allowed_minus_avg"],
    )
    pitcher_xslg_gap = _first_available_numeric(
        working,
        ["expected_delta_pitcher_split_xslg_allowed_minus_slg", "expected_delta_pitcher_season_xslg_allowed_minus_slg"],
    )
    pitcher_xwoba_gap = _first_available_numeric(
        working,
        ["expected_delta_pitcher_split_xwoba_allowed_minus_woba", "expected_delta_pitcher_season_xwoba_allowed_minus_woba"],
    )

    working["expected_delta_batter_positive_regression_index"] = (
        _positive_part(batter_xba_gap)
        + _positive_part(batter_xwoba_gap)
        + (0.35 * _positive_part(batter_xslg_gap))
    )
    working["expected_delta_pitcher_contact_regression_index"] = (
        _positive_part(pitcher_xba_gap)
        + _positive_part(pitcher_xwoba_gap)
        + (0.35 * _positive_part(pitcher_xslg_gap))
    )
    working["expected_delta_matchup_regression_pressure"] = (
        working["expected_delta_batter_positive_regression_index"]
        + working["expected_delta_pitcher_contact_regression_index"]
    )

    return working


def add_league_adjusted_woba_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds leak-free league-context features for season wOBA/xwOBA.

    League baselines are expected to be pregame season-to-date values. Positive batter
    values mean the hitter is above league average. Positive pitcher values mean the
    pitcher has allowed above-average damage, so they are vulnerability signals.
    """
    working = df.copy()

    league_woba = _numeric(working, "league_season_woba_before")
    league_xwoba = _numeric(working, "league_season_xwoba_before")

    batter_woba_vs_lg = _numeric(working, "batter_season_woba_before") - league_woba
    batter_xwoba_vs_lg = _numeric(working, "batter_season_xwoba_before") - league_xwoba
    pitcher_woba_allowed_vs_lg = _numeric(working, "opp_pitcher_season_woba_allowed_before") - league_woba
    pitcher_xwoba_allowed_vs_lg = _numeric(working, "opp_pitcher_season_xwoba_allowed_before") - league_xwoba

    working["league_adjusted_batter_season_woba"] = batter_woba_vs_lg
    working["league_adjusted_batter_season_xwoba"] = batter_xwoba_vs_lg
    working["league_adjusted_batter_season_xwoba_minus_woba"] = batter_xwoba_vs_lg - batter_woba_vs_lg
    working["league_adjusted_pitcher_season_woba_allowed"] = pitcher_woba_allowed_vs_lg
    working["league_adjusted_pitcher_season_xwoba_allowed"] = pitcher_xwoba_allowed_vs_lg
    working["league_adjusted_pitcher_season_xwoba_allowed_minus_woba"] = (
        pitcher_xwoba_allowed_vs_lg - pitcher_woba_allowed_vs_lg
    )
    working["league_adjusted_matchup_woba_pressure"] = batter_woba_vs_lg + pitcher_woba_allowed_vs_lg
    working["league_adjusted_matchup_xwoba_pressure"] = batter_xwoba_vs_lg + pitcher_xwoba_allowed_vs_lg
    working["league_adjusted_matchup_regression_pressure"] = (
        _positive_part(working["league_adjusted_batter_season_xwoba_minus_woba"])
        + _positive_part(working["league_adjusted_pitcher_season_xwoba_allowed_minus_woba"])
    )

    return working


def _ensure_roof_flags(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()

    if "roof_is_open" not in working.columns:
        roof_type = _string_lower(working, "roof_type")
        working["roof_is_open"] = (
            roof_type.str.contains("open")
            | roof_type.str.contains("outdoor")
            | roof_type.str.contains("none")
        ).astype(float)

    if "roof_is_dome" not in working.columns:
        working["roof_is_dome"] = _flag_from_string(working, "roof_type", "dome|closed")

    if "roof_is_retractable" not in working.columns:
        working["roof_is_retractable"] = _flag_from_string(working, "roof_type", "retract")

    return working


def _ensure_hand_flags(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()

    if "is_lefty_batter" not in working.columns:
        batter_stand = _string_lower(working, "matchup_batter_stand")
        if batter_stand.eq("").all():
            batter_stand = _string_lower(working, "batter_stand")
        working["is_lefty_batter"] = batter_stand.eq("l").astype(float)

    if "is_righty_batter" not in working.columns:
        batter_stand = _string_lower(working, "matchup_batter_stand")
        if batter_stand.eq("").all():
            batter_stand = _string_lower(working, "batter_stand")
        working["is_righty_batter"] = batter_stand.eq("r").astype(float)

    return working


def add_park_weather_interaction_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds pregame park/weather interaction features using only information known before first pitch.

    The raw context columns are intentionally allowed to be missing; each derived feature is still
    created so a trained model and live prediction job share the same feature contract.
    """
    working = _ensure_hand_flags(_ensure_roof_flags(df))

    temperature = _numeric(working, "temperature_f")
    wind_speed = _numeric(working, "wind_speed_mph")
    wind_out = _numeric(working, "wind_out_to_field").fillna(0)
    wind_in = _numeric(working, "wind_in_from_field").fillna(0)
    wind_cross = _numeric(working, "wind_crossfield").fillna(0)
    elevation = _numeric(working, "venue_elevation_ft")

    batter_xwoba = _first_available_numeric(
        working,
        ["batter_last_7_games_xwoba", "batter_season_xwoba_before", "batter_split_xwoba_before"],
    )
    batter_barrel = _first_available_numeric(
        working,
        ["batter_last_7_games_barrel_rate", "batter_season_barrel_rate_before", "batter_split_barrel_rate_before"],
    )
    batter_hard_hit = _first_available_numeric(
        working,
        ["batter_last_7_games_hard_hit_rate", "batter_season_hard_hit_rate_before", "batter_split_hard_hit_rate_before"],
    )
    batter_exit_velocity = _first_available_numeric(
        working,
        ["batter_last_7_games_avg_exit_velocity", "batter_season_avg_exit_velocity_before", "batter_split_avg_exit_velocity_before"],
    )
    batter_launch_angle = _first_available_numeric(
        working,
        ["batter_last_7_games_avg_launch_angle", "batter_season_avg_launch_angle_before", "batter_split_avg_launch_angle_before"],
    )
    pitcher_xwoba_allowed = _first_available_numeric(
        working,
        ["pitcher_split_xwoba_allowed_before", "opp_pitcher_last_3_games_xwoba_allowed", "opp_pitcher_season_xwoba_allowed_before"],
    )
    pitcher_barrel_allowed = _first_available_numeric(
        working,
        ["pitcher_split_barrel_rate_allowed_before", "opp_pitcher_last_3_games_barrel_rate_allowed", "opp_pitcher_season_barrel_rate_allowed_before"],
    )
    pitcher_hard_hit_allowed = _first_available_numeric(
        working,
        ["pitcher_split_hard_hit_rate_allowed_before", "opp_pitcher_last_3_games_hard_hit_rate_allowed", "opp_pitcher_season_hard_hit_rate_allowed_before"],
    )

    batter_power_index = batter_xwoba + batter_barrel + (0.25 * batter_hard_hit)
    pitcher_damage_allowed = pitcher_xwoba_allowed + pitcher_barrel_allowed + (0.25 * pitcher_hard_hit_allowed)
    air_contact_profile = batter_barrel + (batter_launch_angle / 100)
    contact_pressure = batter_xwoba + pitcher_xwoba_allowed

    left_line = _numeric(working, "left_line_ft")
    left_center = _numeric(working, "left_center_ft")
    center = _numeric(working, "center_ft")
    right_center = _numeric(working, "right_center_ft")
    right_line = _numeric(working, "right_line_ft")
    is_lefty = _numeric(working, "is_lefty_batter").fillna(0)
    is_righty = _numeric(working, "is_righty_batter").fillna(0)

    pull_line = np.where(is_lefty == 1, right_line, np.where(is_righty == 1, left_line, (left_line + right_line) / 2))
    pull_gap = np.where(is_lefty == 1, right_center, np.where(is_righty == 1, left_center, (left_center + right_center) / 2))
    pull_line = pd.Series(pull_line, index=working.index, dtype="float64")
    pull_gap = pd.Series(pull_gap, index=working.index, dtype="float64")

    open_air = (
        1
        - _numeric(working, "roof_is_dome").fillna(0).clip(0, 1)
    ).clip(0, 1)

    working["park_weather_temperature_above_70"] = temperature - 70
    working["park_weather_hot_weather_flag"] = (temperature >= 75).astype(float)
    working["park_weather_cold_weather_flag"] = (temperature <= 55).astype(float)
    working["park_weather_wind_out_speed_mph"] = wind_speed * wind_out
    working["park_weather_wind_in_speed_mph"] = wind_speed * wind_in
    working["park_weather_wind_cross_speed_mph"] = wind_speed * wind_cross
    working["park_weather_open_air_flag"] = open_air
    working["park_weather_pull_side_line_ft"] = pull_line
    working["park_weather_pull_side_gap_ft"] = pull_gap
    working["park_weather_pull_side_shortness_ft"] = 330 - pull_line
    working["park_weather_center_depth_minus_400"] = center - 400
    working["park_weather_line_asymmetry_ft"] = left_line - right_line
    working["park_weather_batter_contact_xwoba"] = batter_xwoba
    working["park_weather_pitcher_contact_xwoba_allowed"] = pitcher_xwoba_allowed
    working["park_weather_matchup_contact_pressure"] = contact_pressure
    working["park_weather_batter_power_index"] = batter_power_index
    working["park_weather_pitcher_damage_allowed_index"] = pitcher_damage_allowed
    working["park_weather_batter_air_contact_profile"] = air_contact_profile
    working["park_weather_warm_x_contact_pressure"] = working["park_weather_temperature_above_70"] * contact_pressure
    working["park_weather_cold_x_contact_pressure"] = working["park_weather_cold_weather_flag"] * contact_pressure
    working["park_weather_wind_out_x_air_contact"] = working["park_weather_wind_out_speed_mph"] * air_contact_profile
    working["park_weather_wind_in_x_air_contact"] = working["park_weather_wind_in_speed_mph"] * air_contact_profile
    working["park_weather_wind_out_x_pitcher_damage"] = working["park_weather_wind_out_speed_mph"] * pitcher_damage_allowed
    working["park_weather_elevation_x_batter_contact"] = (elevation / 1000) * batter_xwoba
    working["park_weather_pull_shortness_x_batter_power"] = working["park_weather_pull_side_shortness_ft"] * batter_power_index
    working["park_weather_pull_shortness_x_pitcher_damage"] = working["park_weather_pull_side_shortness_ft"] * pitcher_damage_allowed
    working["park_weather_center_depth_x_exit_velocity"] = working["park_weather_center_depth_minus_400"] * batter_exit_velocity
    working["park_weather_open_air_wind_out_x_power"] = open_air * working["park_weather_wind_out_speed_mph"] * batter_power_index

    return working
