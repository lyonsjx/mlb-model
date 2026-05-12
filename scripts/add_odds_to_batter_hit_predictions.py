from datetime import date
from pathlib import Path
import argparse
import sys

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.project_paths import MODEL_MARKET_BLEND_MODEL_WEIGHT, PROJECT_ROOT, REPORTS_PATH
from scripts.model_feature_engineering import EXPECTED_STAT_DELTA_FEATURES
from scripts.odds_quality import add_odds_quality_flags
from scripts.segment_calibration import apply_segment_calibration

project_root = PROJECT_ROOT

TEAM_ABBR_FIXES = {
    "ARI": "ARI",
    "ARIZONA": "ARI",
    "ARIZONA DIAMONDBACKS": "ARI",
    "ATL": "ATL",
    "ATLANTA": "ATL",
    "ATLANTA BRAVES": "ATL",
    "BAL": "BAL",
    "BALTIMORE": "BAL",
    "BALTIMORE ORIOLES": "BAL",
    "BOS": "BOS",
    "BOSTON": "BOS",
    "BOSTON RED SOX": "BOS",
    "CHC": "CHC",
    "CHICAGO CUBS": "CHC",
    "CIN": "CIN",
    "CINCINNATI": "CIN",
    "CINCINNATI REDS": "CIN",
    "CLE": "CLE",
    "CLEVELAND": "CLE",
    "CLEVELAND GUARDIANS": "CLE",
    "COL": "COL",
    "COLORADO": "COL",
    "COLORADO ROCKIES": "COL",
    "CWS": "CWS",
    "CHW": "CWS",
    "CHICAGO WHITE SOX": "CWS",
    "DET": "DET",
    "DETROIT": "DET",
    "DETROIT TIGERS": "DET",
    "HOU": "HOU",
    "HOUSTON": "HOU",
    "HOUSTON ASTROS": "HOU",
    "KC": "KCR",
    "KCR": "KCR",
    "KANSAS CITY": "KCR",
    "KANSAS CITY ROYALS": "KCR",
    "LAA": "LAA",
    "ANA": "LAA",
    "LOS ANGELES ANGELS": "LAA",
    "LAD": "LAD",
    "LOS ANGELES DODGERS": "LAD",
    "MIA": "MIA",
    "MIAMI": "MIA",
    "MIAMI MARLINS": "MIA",
    "MIL": "MIL",
    "MILWAUKEE": "MIL",
    "MILWAUKEE BREWERS": "MIL",
    "MIN": "MIN",
    "MINNESOTA": "MIN",
    "MINNESOTA TWINS": "MIN",
    "NYM": "NYM",
    "NEW YORK METS": "NYM",
    "NYY": "NYY",
    "NEW YORK YANKEES": "NYY",
    "OAK": "ATH",
    "ATH": "ATH",
    "ATHLETICS": "ATH",
    "AS": "ATH",
    "A'S": "ATH",
    "PHI": "PHI",
    "PHILADELPHIA": "PHI",
    "PHILADELPHIA PHILLIES": "PHI",
    "PIT": "PIT",
    "PITTSBURGH": "PIT",
    "PITTSBURGH PIRATES": "PIT",
    "SD": "SDP",
    "SDP": "SDP",
    "SAN DIEGO": "SDP",
    "SAN DIEGO PADRES": "SDP",
    "SEA": "SEA",
    "SEATTLE": "SEA",
    "SEATTLE MARINERS": "SEA",
    "SF": "SFG",
    "SFG": "SFG",
    "SAN FRANCISCO": "SFG",
    "SAN FRANCISCO GIANTS": "SFG",
    "STL": "STL",
    "ST LOUIS": "STL",
    "ST LOUIS CARDINALS": "STL",
    "ST. LOUIS": "STL",
    "ST. LOUIS CARDINALS": "STL",
    "TB": "TBR",
    "TBR": "TBR",
    "TAMPA BAY": "TBR",
    "TAMPA BAY RAYS": "TBR",
    "TEX": "TEX",
    "TEXAS": "TEX",
    "TEXAS RANGERS": "TEX",
    "TOR": "TOR",
    "TORONTO": "TOR",
    "TORONTO BLUE JAYS": "TOR",
    "WSH": "WSH",
    "WAS": "WSH",
    "WSN": "WSH",
    "WASHINGTON": "WSH",
    "WASHINGTON NATIONALS": "WSH",
}

OUTPUT_COLUMNS = [
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "is_home_batter",
    "is_day_game",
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
    "wind_text",
    "weather_condition",
    "roof_type",
    "batting_order",
    "opposing_starting_pitcher_name",
    "batter_stand",
    "matchup_batter_stand",
    "opposing_starting_pitcher_throws",
    "prediction_model_variant",
    "lineup_bucket_model_used",
    "global_calibrated_hit_probability_pct",
    "global_raw_hit_probability_pct",
    "shadow_candidate_model_name",
    "shadow_candidate_hit_probability_pct",
    "shadow_candidate_training_max_game_date",
    "market",
    "line",
    "sportsbook",
    "american_odds",
    "sportsbook_implied_probability_pct",
    "commence_time",
    "last_update",
    "is_pregame_odds",
    "event_started",
    "event_ended",
    "available_books_count",
    "odds_quality_flag",
    "odds_quality_reason",
    "odds_minutes_before_first_pitch",
    "event_matchup_matches_prediction",
    "calibrated_hit_probability_pct",
    "blended_hit_probability_pct",
    "raw_hit_probability_pct",
    "raw_model_edge_pct",
    "model_edge_pct",
    "shadow_candidate_blended_hit_probability_pct",
    "shadow_candidate_raw_model_edge_pct",
    "shadow_candidate_model_edge_pct",
    "segment_calibrated_probability_pct",
    "segment_calibrated_edge_pct",
    "segment_calibration_adjustment_pct",
    "segment_calibration_scope",
    "segment_calibration_sample_size",
    "segment_actual_hit_rate_pct",
    "lineup_bucket",
    "probability_bucket",
    "data_quality_bucket",
    "data_quality_flag",
    "missing_batter_features",
    "missing_pitcher_features",
    "missing_pitcher_split_features",
    "join_batter_name",
    "join_team",
    "join_opponent",
    "join_home_team",
    "join_away_team",
    "same_team_match",
    "batter_season_batting_avg_before",
    "batter_season_woba_before",
    "batter_season_babip_before",
    "batter_season_k_rate_before",
    "batter_season_walk_rate_before",
    "batter_last_7_games_hit_rate",
    "batter_last_14_games_hit_rate",
    "batter_last_7_games_k_rate",
    "batter_last_7_games_walk_rate",
    "batter_last_7_games_babip",
    "batter_season_xba_before",
    "batter_last_7_games_xba",
    "batter_season_xslg_before",
    "batter_last_7_games_xslg",
    "batter_season_xwoba_before",
    "batter_last_7_games_xwoba",
    "batter_season_hard_hit_rate_before",
    "batter_last_7_games_hard_hit_rate",
    "batter_season_barrel_rate_before",
    "batter_last_7_games_barrel_rate",
    "batter_season_line_drive_rate_before",
    "batter_last_7_games_line_drive_rate",
    "batter_season_ground_ball_rate_before",
    "batter_last_7_games_ground_ball_rate",
    "batter_season_fly_ball_rate_before",
    "batter_last_7_games_fly_ball_rate",
    "batter_season_popup_rate_before",
    "batter_last_7_games_popup_rate",
    "batter_season_chase_rate_before",
    "batter_last_7_games_chase_rate",
    "batter_season_swing_rate_before",
    "batter_last_7_games_swing_rate",
    "batter_season_whiff_rate_before",
    "batter_last_7_games_whiff_rate",
    "batter_season_avg_exit_velocity_before",
    "batter_last_7_games_avg_exit_velocity",
    "batter_season_avg_launch_angle_before",
    "batter_last_7_games_avg_launch_angle",
    "opp_pitcher_season_k_rate_before",
    "opp_pitcher_season_walk_rate_before",
    "opp_pitcher_season_batting_avg_allowed_before",
    "opp_pitcher_season_woba_allowed_before",
    "opp_pitcher_season_xba_allowed_before",
    "opp_pitcher_last_3_games_xba_allowed",
    "opp_pitcher_season_xslg_allowed_before",
    "opp_pitcher_last_3_games_xslg_allowed",
    "opp_pitcher_season_xwoba_allowed_before",
    "opp_pitcher_last_3_games_xwoba_allowed",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
    "opp_pitcher_last_3_games_hard_hit_rate_allowed",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "opp_pitcher_last_3_games_barrel_rate_allowed",
    "opp_pitcher_season_line_drive_rate_allowed_before",
    "opp_pitcher_last_3_games_line_drive_rate_allowed",
    "opp_pitcher_season_ground_ball_rate_allowed_before",
    "opp_pitcher_last_3_games_ground_ball_rate_allowed",
    "opp_pitcher_season_fly_ball_rate_allowed_before",
    "opp_pitcher_last_3_games_fly_ball_rate_allowed",
    "opp_pitcher_season_popup_rate_allowed_before",
    "opp_pitcher_last_3_games_popup_rate_allowed",
    "opp_pitcher_season_chase_rate_allowed_before",
    "opp_pitcher_last_3_games_chase_rate_allowed",
    "opp_pitcher_season_swing_rate_allowed_before",
    "opp_pitcher_last_3_games_swing_rate_allowed",
    "opp_pitcher_season_whiff_rate_allowed_before",
    "opp_pitcher_last_3_games_whiff_rate_allowed",
    "opp_pitcher_season_avg_exit_velocity_allowed_before",
    "opp_pitcher_last_3_games_avg_exit_velocity_allowed",
    "opp_pitcher_season_avg_launch_angle_allowed_before",
    "opp_pitcher_last_3_games_avg_launch_angle_allowed",
    "batter_split_xba_before",
    "batter_split_xslg_before",
    "batter_split_xwoba_before",
    "batter_split_hard_hit_rate_before",
    "batter_split_barrel_rate_before",
    "batter_split_line_drive_rate_before",
    "batter_split_ground_ball_rate_before",
    "batter_split_fly_ball_rate_before",
    "batter_split_popup_rate_before",
    "batter_split_avg_exit_velocity_before",
    "batter_split_avg_launch_angle_before",
    "pitcher_split_xba_allowed_before",
    "pitcher_split_xslg_allowed_before",
    "pitcher_split_xwoba_allowed_before",
    "pitcher_split_hard_hit_rate_allowed_before",
    "pitcher_split_barrel_rate_allowed_before",
    "pitcher_split_line_drive_rate_allowed_before",
    "pitcher_split_ground_ball_rate_allowed_before",
    "pitcher_split_fly_ball_rate_allowed_before",
    "pitcher_split_popup_rate_allowed_before",
    "pitcher_split_avg_exit_velocity_allowed_before",
    "pitcher_split_avg_launch_angle_allowed_before",
    *EXPECTED_STAT_DELTA_FEATURES,
]


def write_empty_odds_report(prediction_date, reason):
    output_path = REPORTS_PATH / f"batter_hit_predictions_with_odds_{prediction_date}.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(columns=OUTPUT_COLUMNS).to_csv(output_path, index=False)

    print(reason)
    print(f"Wrote empty odds edge report with headers to: {output_path}")
    return output_path


def american_odds_to_implied_probability(american_odds):
    """
    Converts American odds into implied probability before vig adjustment.
    Examples:
    -250 -> 0.7143
    +150 -> 0.4000
    """
    odds = float(american_odds)

    if odds < 0:
        return abs(odds) / (abs(odds) + 100)

    return 100 / (odds + 100)


def blended_probability_pct(model_probability_pct, market_probability_pct):
    """
    Blends the model with sportsbook implied probability to shrink overconfident edges.
    """
    return (
        float(model_probability_pct) * MODEL_MARKET_BLEND_MODEL_WEIGHT
        + float(market_probability_pct) * (1 - MODEL_MARKET_BLEND_MODEL_WEIGHT)
    )


def normalize_name(name):
    """
    Normalizes player names for a simple CSV join.
    """
    if pd.isna(name):
        return None

    return (
        str(name)
        .strip()
        .lower()
        .replace(".", "")
        .replace("'", "")
        .replace("’", "")
    )


def normalize_team(team):
    """
    Normalizes team abbreviations across prediction and odds sources.
    """
    if pd.isna(team):
        return ""

    normalized_team = str(team).strip().upper().replace(".", "")
    return TEAM_ABBR_FIXES.get(normalized_team, normalized_team)


def add_odds_to_predictions(prediction_date, odds_file):
    predictions_path = REPORTS_PATH / f"batter_hit_predictions_{prediction_date}.csv"

    if not predictions_path.exists():
        raise FileNotFoundError(
            f"Prediction report not found: {predictions_path}. Run scripts/run_daily_predictions.py first."
        )

    odds_path = Path(odds_file)

    if not odds_path.is_absolute():
        odds_path = project_root / odds_path

    if not odds_path.exists():
        raise FileNotFoundError(
            f"Odds file not found: {odds_path}. Create a CSV with columns: "
            "game_date,batter_name,team,market,line,american_odds,sportsbook"
        )

    predictions_df = pd.read_csv(predictions_path)
    odds_df = pd.read_csv(odds_path)

    # Defragment loaded frames once before adding many derived columns.
    predictions_df = predictions_df.copy()
    odds_df = odds_df.copy()

    required_odds_columns = [
        "game_date",
        "batter_name",
        "team",
        "market",
        "line",
        "american_odds",
        "sportsbook",
    ]

    missing_columns = [
        column for column in required_odds_columns
        if column not in odds_df.columns
    ]

    if missing_columns:
        raise ValueError(f"Odds file is missing required columns: {missing_columns}")

    predictions_df["join_batter_name"] = predictions_df["batter_name"].apply(normalize_name)
    predictions_df["join_team"] = predictions_df["team"].apply(normalize_team)
    predictions_df["join_opponent"] = predictions_df["opponent"].apply(normalize_team)
    predictions_df["game_date"] = predictions_df["game_date"].astype(str)

    odds_df["join_batter_name"] = odds_df["batter_name"].apply(normalize_name)
    odds_df["join_team"] = odds_df["team"].apply(normalize_team)
    odds_df["game_date"] = odds_df["game_date"].astype(str)

    if "home_team" in odds_df.columns and "away_team" in odds_df.columns:
        odds_df["join_home_team"] = odds_df["home_team"].apply(normalize_team)
        odds_df["join_away_team"] = odds_df["away_team"].apply(normalize_team)
    else:
        odds_df["join_home_team"] = ""
        odds_df["join_away_team"] = ""

    odds_rows_before_line_filter = len(odds_df)
    odds_df["line"] = pd.to_numeric(odds_df["line"], errors="coerce")
    odds_df = odds_df[odds_df["line"] == 0.5].copy()
    odds_rows_removed_by_line_filter = odds_rows_before_line_filter - len(odds_df)

    if len(odds_df) == 0:
        write_empty_odds_report(
            prediction_date,
            "No odds rows remain after filtering to line == 0.5. "
            "The current model only supports hit/no-hit, which corresponds to over 0.5 hits.",
        )
        return

    odds_df["sportsbook_implied_probability"] = odds_df["american_odds"].apply(
        american_odds_to_implied_probability
    )

    odds_df["sportsbook_implied_probability_pct"] = (
        odds_df["sportsbook_implied_probability"] * 100
    ).round(1)

    joined_df = predictions_df.merge(
        odds_df,
        how="inner",
        on=["game_date", "join_batter_name"],
        suffixes=("", "_odds"),
    )
    joined_df = joined_df.copy()

    matched_rows_before_event_filter = len(joined_df)

    joined_df["same_team_match"] = joined_df["join_team"] == joined_df["join_team_odds"]

    joined_df["event_matchup_matches_prediction"] = (
        joined_df["same_team_match"]
        | (
            (
                (joined_df["join_team"] == joined_df["join_home_team"])
                & (joined_df["join_opponent"] == joined_df["join_away_team"])
            )
            | (
                (joined_df["join_team"] == joined_df["join_away_team"])
                & (joined_df["join_opponent"] == joined_df["join_home_team"])
            )
        )
    )

    joined_df = joined_df[joined_df["event_matchup_matches_prediction"]].copy()
    matched_rows_removed_by_event_filter = matched_rows_before_event_filter - len(joined_df)

    joined_df = add_odds_quality_flags(joined_df)

    rows_before_deduplication = len(joined_df)
    dedupe_keys = [
        "game_date",
        "batter_id",
        "sportsbook",
        "market",
        "line",
        "american_odds",
    ]
    available_dedupe_keys = [column for column in dedupe_keys if column in joined_df.columns]

    if available_dedupe_keys:
        joined_df = joined_df.drop_duplicates(subset=available_dedupe_keys).copy()

    duplicate_rows_removed = rows_before_deduplication - len(joined_df)

    if len(joined_df) == 0:
        write_empty_odds_report(
            prediction_date,
            "No prediction rows matched the odds file after event matchup validation. "
            "This can happen before lineups are posted or when odds are unavailable for predicted players.",
        )
        return

    joined_df["raw_model_edge_pct"] = (
        joined_df["calibrated_hit_probability_pct"]
        - joined_df["sportsbook_implied_probability_pct"]
    ).round(1)
    joined_df["blended_hit_probability_pct"] = joined_df.apply(
        lambda row: blended_probability_pct(
            row["calibrated_hit_probability_pct"],
            row["sportsbook_implied_probability_pct"],
        ),
        axis=1,
    ).round(1)
    joined_df["model_edge_pct"] = (
        joined_df["blended_hit_probability_pct"]
        - joined_df["sportsbook_implied_probability_pct"]
    ).round(1)

    if "shadow_candidate_hit_probability_pct" in joined_df.columns:
        shadow_probability = pd.to_numeric(
            joined_df["shadow_candidate_hit_probability_pct"],
            errors="coerce",
        )
        joined_df["shadow_candidate_raw_model_edge_pct"] = (
            shadow_probability
            - joined_df["sportsbook_implied_probability_pct"]
        ).round(1)
        joined_df["shadow_candidate_blended_hit_probability_pct"] = (
            shadow_probability * MODEL_MARKET_BLEND_MODEL_WEIGHT
            + joined_df["sportsbook_implied_probability_pct"] * (1 - MODEL_MARKET_BLEND_MODEL_WEIGHT)
        ).round(1)
        joined_df["shadow_candidate_model_edge_pct"] = (
            joined_df["shadow_candidate_blended_hit_probability_pct"]
            - joined_df["sportsbook_implied_probability_pct"]
        ).round(1)

    joined_df["missing_batter_features"] = joined_df[
        [
            "batter_season_xba_before",
            "batter_last_7_games_xba",
            "batter_season_xwoba_before",
            "batter_last_7_games_xwoba",
            "batter_season_hard_hit_rate_before",
            "batter_last_7_games_hard_hit_rate",
            "batter_season_barrel_rate_before",
            "batter_last_7_games_barrel_rate",
            "batter_season_avg_exit_velocity_before",
            "batter_last_7_games_avg_exit_velocity",
        ]
    ].isna().any(axis=1)

    joined_df["missing_pitcher_features"] = joined_df[
        [
            "opp_pitcher_season_xba_allowed_before",
            "opp_pitcher_season_xwoba_allowed_before",
            "opp_pitcher_season_hard_hit_rate_allowed_before",
            "opp_pitcher_season_barrel_rate_allowed_before",
            "opp_pitcher_season_avg_exit_velocity_allowed_before",
        ]
    ].isna().any(axis=1)

    joined_df["missing_pitcher_split_features"] = joined_df[
        [
            "pitcher_split_xba_allowed_before",
            "pitcher_split_xwoba_allowed_before",
            "pitcher_split_hard_hit_rate_allowed_before",
            "pitcher_split_barrel_rate_allowed_before",
            "pitcher_split_avg_exit_velocity_allowed_before",
        ]
    ].isna().any(axis=1)

    joined_df["data_quality_flag"] = "complete_matchup"

    joined_df.loc[
        joined_df["missing_batter_features"],
        "data_quality_flag",
    ] = "missing_batter_history"

    joined_df.loc[
        joined_df["missing_pitcher_features"],
        "data_quality_flag",
    ] = "missing_pitcher_history"

    joined_df.loc[
        joined_df["missing_pitcher_split_features"],
        "data_quality_flag",
    ] = "missing_pitcher_split"

    joined_df.loc[
        joined_df["missing_pitcher_features"] & joined_df["missing_pitcher_split_features"],
        "data_quality_flag",
    ] = "missing_pitcher_history_and_split"

    joined_df = apply_segment_calibration(joined_df)
    joined_df["segment_calibrated_edge_pct"] = (
        joined_df["segment_calibrated_probability_pct"]
        - joined_df["sportsbook_implied_probability_pct"]
    ).round(1)

    available_output_columns = [column for column in OUTPUT_COLUMNS if column in joined_df.columns]
    missing_output_columns = [column for column in OUTPUT_COLUMNS if column not in joined_df.columns]

    if missing_output_columns:
        print("Warning: these expected output columns were not present and were skipped:")
        for column in missing_output_columns:
            print(f"  - {column}")
        print()

    output_df = (
        joined_df[available_output_columns]
        .sort_values("model_edge_pct", ascending=False)
        .reset_index(drop=True)
    )

    output_path = REPORTS_PATH / f"batter_hit_predictions_with_odds_{prediction_date}.csv"
    output_df.to_csv(output_path, index=False)

    print("Matched prediction rows to odds.")
    print(f"Prediction rows: {len(predictions_df)}")
    print(f"Odds rows after 0.5-hit filter: {len(odds_df)}")
    print(f"Odds rows removed because line was not 0.5: {odds_rows_removed_by_line_filter}")
    print(f"Matched rows before event matchup filter: {matched_rows_before_event_filter}")
    print(f"Matched rows removed by event matchup filter: {matched_rows_removed_by_event_filter}")
    print(f"Duplicate matched rows removed: {duplicate_rows_removed}")
    print(f"Matched rows: {len(output_df)}")
    print()

    print("Top blended model/market edges")
    print("=" * 120)
    print(output_df.head(30).to_string(index=False))
    print()

    complete_matchup_df = output_df[output_df["data_quality_flag"] == "complete_matchup"]

    print("Top complete-matchup blended model/market edges")
    print("=" * 120)

    if len(complete_matchup_df) == 0:
        print("No complete-matchup rows found.")
    else:
        print(complete_matchup_df.head(30).to_string(index=False))

    print()

    print(f"Saved odds report to: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Prediction date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--odds-file",
        default="data/batter_hit_odds.csv",
        help="Path to odds CSV. Defaults to data/batter_hit_odds.csv.",
    )
    args = parser.parse_args()

    add_odds_to_predictions(args.date, args.odds_file)
