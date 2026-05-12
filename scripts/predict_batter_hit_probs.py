

from datetime import date
from pathlib import Path
import argparse
import sys

import joblib
import pandas as pd
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine
from backend.project_paths import PRODUCTION_BATTER_HIT_MODEL_PATH, SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH
from scripts.model_feature_engineering import (
    EXPECTED_STAT_DELTA_FEATURES,
    LEAGUE_ADJUSTED_WOBA_FEATURES,
    add_expected_stat_delta_features,
    add_league_adjusted_woba_features,
    add_park_weather_interaction_features,
)
from scripts.lineup_bucket_models import DEFAULT_LINEUP_BUCKET_MODEL_PATH, predict_with_lineup_bucket_bundle


model_path = PRODUCTION_BATTER_HIT_MODEL_PATH

SHADOW_CANDIDATE_REPORT_COLUMNS = [
    "shadow_candidate_model_name",
    "shadow_candidate_hit_probability_pct",
    "shadow_candidate_training_max_game_date",
]

REPORT_COLUMNS = [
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
    *SHADOW_CANDIDATE_REPORT_COLUMNS,
    "calibrated_hit_probability_pct",
    "raw_hit_probability_pct",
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
    "pitcher_split_xba_allowed_before",
    "opp_pitcher_season_xslg_allowed_before",
    "opp_pitcher_last_3_games_xslg_allowed",
    "pitcher_split_xslg_allowed_before",
    "opp_pitcher_season_xwoba_allowed_before",
    "opp_pitcher_last_3_games_xwoba_allowed",
    "pitcher_split_xwoba_allowed_before",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
    "opp_pitcher_last_3_games_hard_hit_rate_allowed",
    "pitcher_split_hard_hit_rate_allowed_before",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "opp_pitcher_last_3_games_barrel_rate_allowed",
    "pitcher_split_barrel_rate_allowed_before",
    "opp_pitcher_season_line_drive_rate_allowed_before",
    "opp_pitcher_last_3_games_line_drive_rate_allowed",
    "pitcher_split_line_drive_rate_allowed_before",
    "opp_pitcher_season_ground_ball_rate_allowed_before",
    "opp_pitcher_last_3_games_ground_ball_rate_allowed",
    "pitcher_split_ground_ball_rate_allowed_before",
    "opp_pitcher_season_fly_ball_rate_allowed_before",
    "opp_pitcher_last_3_games_fly_ball_rate_allowed",
    "pitcher_split_fly_ball_rate_allowed_before",
    "opp_pitcher_season_popup_rate_allowed_before",
    "opp_pitcher_last_3_games_popup_rate_allowed",
    "pitcher_split_popup_rate_allowed_before",
    "opp_pitcher_season_chase_rate_allowed_before",
    "opp_pitcher_last_3_games_chase_rate_allowed",
    "opp_pitcher_season_swing_rate_allowed_before",
    "opp_pitcher_last_3_games_swing_rate_allowed",
    "opp_pitcher_season_whiff_rate_allowed_before",
    "opp_pitcher_last_3_games_whiff_rate_allowed",
    "opp_pitcher_season_avg_exit_velocity_allowed_before",
    "opp_pitcher_last_3_games_avg_exit_velocity_allowed",
    "pitcher_split_avg_exit_velocity_allowed_before",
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
    "pitcher_split_avg_launch_angle_allowed_before",
    *EXPECTED_STAT_DELTA_FEATURES,
    "league_season_woba_before",
    "league_season_xwoba_before",
    *LEAGUE_ADJUSTED_WOBA_FEATURES,
]


def write_empty_prediction_report(prediction_date, reason):
    output_path = project_root / "reports" / f"batter_hit_predictions_{prediction_date}.csv"
    output_path.parent.mkdir(exist_ok=True)
    pd.DataFrame(columns=REPORT_COLUMNS).to_csv(output_path, index=False)

    print(reason)
    print(f"Wrote empty prediction report with headers to: {output_path}")
    return output_path


def load_model_bundle(path):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Model file not found: {path}. Run scripts/train_batter_hit_matchup_model.py first."
        )
    return joblib.load(path)


def predict_batter_hit_probabilities(
    prediction_date,
    model_path=model_path,
    use_lineup_bucket_models=False,
    lineup_bucket_model_path=DEFAULT_LINEUP_BUCKET_MODEL_PATH,
    include_shadow_candidate=False,
    shadow_candidate_model_path=SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH,
):
    model_bundle = load_model_bundle(model_path)
    model = model_bundle["model"]
    calibrated_model = model_bundle["calibrated_model"]
    feature_columns = model_bundle["feature_columns"]
    model_family = model_bundle.get("model_family", "unknown")

    query = """
    WITH latest_batter_features AS (
        SELECT DISTINCT ON (player_id)
            player_id,
            full_name,
            player_game_number,
            games_before,
            season_at_bats_before,
            season_hits_before,
            season_home_runs_before,
            season_walks_before,
            season_strikeouts_before,
            season_total_bases_before,
            season_batting_avg_before,
            season_woba_before,
            season_babip_before,
            season_k_rate_before,
            season_walk_rate_before,
            season_xba_before,
            season_xslg_before,
            season_xwoba_before,
            season_hard_hit_rate_before,
            season_barrel_rate_before,
            season_line_drive_rate_before,
            season_ground_ball_rate_before,
            season_fly_ball_rate_before,
            season_popup_rate_before,
            season_chase_rate_before,
            season_swing_rate_before,
            season_whiff_rate_before,
            season_avg_exit_velocity_before,
            season_avg_launch_angle_before,
            season_total_bases_per_game_before,
            season_home_runs_per_game_before,
            season_walks_per_game_before,
            season_strikeouts_per_game_before,
            last_7_games_hit_rate,
            last_14_games_hit_rate,
            last_7_games_total_bases_avg,
            last_7_games_strikeouts_avg,
            last_7_games_walks_avg,
            last_7_games_k_rate,
            last_7_games_walk_rate,
            last_7_games_babip,
            last_7_games_xba,
            last_7_games_xslg,
            last_7_games_xwoba,
            last_7_games_hard_hit_rate,
            last_7_games_barrel_rate,
            last_7_games_line_drive_rate,
            last_7_games_ground_ball_rate,
            last_7_games_fly_ball_rate,
            last_7_games_popup_rate,
            last_7_games_chase_rate,
            last_7_games_swing_rate,
            last_7_games_whiff_rate,
            last_7_games_avg_exit_velocity,
            last_7_games_avg_launch_angle
        FROM batter_rolling_features
        WHERE game_date <= :prediction_date
        ORDER BY player_id, game_date DESC, game_pk DESC
    ),
    latest_pitcher_features AS (
        SELECT DISTINCT ON (player_id)
            player_id,
            player_name,
            pitcher_game_number,
            games_before,
            season_pitches_before,
            season_batters_faced_before,
            season_at_bats_against_before,
            season_hits_allowed_before,
            season_home_runs_allowed_before,
            season_walks_allowed_before,
            season_strikeouts_before,
            season_sac_flies_allowed_before,
            season_total_bases_allowed_before,
            season_k_rate_before,
            season_walk_rate_before,
            season_batting_avg_allowed_before,
            season_babip_allowed_before,
            season_woba_allowed_before,
            season_xba_allowed_before,
            season_xslg_allowed_before,
            season_xwoba_allowed_before,
            season_hard_hit_rate_allowed_before,
            season_barrel_rate_allowed_before,
            season_line_drive_rate_allowed_before,
            season_ground_ball_rate_allowed_before,
            season_fly_ball_rate_allowed_before,
            season_popup_rate_allowed_before,
            season_chase_rate_allowed_before,
            season_swing_rate_allowed_before,
            season_whiff_rate_allowed_before,
            season_avg_exit_velocity_allowed_before,
            season_avg_launch_angle_allowed_before,
            season_total_bases_allowed_per_batter_before,
            season_pitches_per_game_before,
            season_strikeouts_per_game_before,
            season_hits_allowed_per_game_before,
            season_walks_allowed_per_game_before,
            last_3_games_pitches_avg,
            last_3_games_batters_faced_avg,
            last_3_games_strikeouts_avg,
            last_3_games_walks_allowed_avg,
            last_3_games_hits_allowed_avg,
            last_5_games_strikeouts_avg,
            last_5_games_5_plus_k_rate,
            last_3_games_xba_allowed,
            last_3_games_xslg_allowed,
            last_3_games_xwoba_allowed,
            last_3_games_hard_hit_rate_allowed,
            last_3_games_barrel_rate_allowed,
            last_3_games_line_drive_rate_allowed,
            last_3_games_ground_ball_rate_allowed,
            last_3_games_fly_ball_rate_allowed,
            last_3_games_popup_rate_allowed,
            last_3_games_chase_rate_allowed,
            last_3_games_swing_rate_allowed,
            last_3_games_whiff_rate_allowed,
            last_3_games_avg_exit_velocity_allowed,
            last_3_games_avg_launch_angle_allowed,
            last_3_games_babip_allowed,
            last_5_games_babip_allowed
        FROM pitcher_rolling_features
        WHERE game_date <= :prediction_date
        ORDER BY player_id, game_date DESC, game_pk DESC
    ),
    latest_batter_split_features AS (
        SELECT DISTINCT ON (batter_id, opposing_starting_pitcher_throws)
            batter_id,
            opposing_starting_pitcher_throws AS pitcher_throws,
            batter_split_games_before,
            batter_split_at_bats_before,
            batter_split_hits_before,
            batter_split_home_runs_before,
            batter_split_walks_before,
            batter_split_strikeouts_before,
            batter_split_total_bases_before,
            batter_split_woba_numerator_before,
            batter_split_woba_denom_before,
            batter_split_hard_hit_balls_before,
            batter_split_batted_balls_before,
            batter_split_batting_avg_before,
            batter_split_woba_before,
            batter_split_xba_before,
            batter_split_xslg_before,
            batter_split_xwoba_before,
            batter_split_hard_hit_rate_before,
            batter_split_barrel_rate_before,
            batter_split_line_drive_rate_before,
            batter_split_ground_ball_rate_before,
            batter_split_fly_ball_rate_before,
            batter_split_popup_rate_before,
            batter_split_avg_exit_velocity_before,
            batter_split_avg_launch_angle_before
        FROM batter_pitcher_split_features
        WHERE game_date <= :prediction_date
        ORDER BY batter_id, opposing_starting_pitcher_throws, game_date DESC, game_pk DESC
    ),
    latest_pitcher_split_features AS (
        SELECT DISTINCT ON (opposing_starting_pitcher_id, batter_stand)
            opposing_starting_pitcher_id,
            batter_stand,
            pitcher_split_games_before,
            pitcher_split_batters_faced_before,
            pitcher_split_at_bats_against_before,
            pitcher_split_hits_allowed_before,
            pitcher_split_home_runs_allowed_before,
            pitcher_split_walks_allowed_before,
            pitcher_split_strikeouts_before,
            pitcher_split_sac_flies_allowed_before,
            pitcher_split_total_bases_allowed_before,
            pitcher_split_woba_allowed_numerator_before,
            pitcher_split_woba_allowed_denom_before,
            pitcher_split_hard_hit_balls_allowed_before,
            pitcher_split_batted_balls_allowed_before,
            pitcher_split_k_rate_before,
            pitcher_split_walk_rate_before,
            pitcher_split_batting_avg_allowed_before,
            pitcher_split_babip_allowed_before,
            pitcher_split_woba_allowed_before,
            pitcher_split_xba_allowed_before,
            pitcher_split_xslg_allowed_before,
            pitcher_split_xwoba_allowed_before,
            pitcher_split_hard_hit_rate_allowed_before,
            pitcher_split_barrel_rate_allowed_before,
            pitcher_split_line_drive_rate_allowed_before,
            pitcher_split_ground_ball_rate_allowed_before,
            pitcher_split_fly_ball_rate_allowed_before,
            pitcher_split_popup_rate_allowed_before,
            pitcher_split_avg_exit_velocity_allowed_before,
            pitcher_split_avg_launch_angle_allowed_before
        FROM batter_pitcher_split_features
        WHERE game_date <= :prediction_date
        ORDER BY opposing_starting_pitcher_id, batter_stand, game_date DESC, game_pk DESC
    ),
    league_context AS (
        SELECT
            CASE
                WHEN SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0.0 END) > 0
                THEN
                    SUM(CASE WHEN r.woba_denom > 0 THEN COALESCE(r.woba_value, 0.0) ELSE 0.0 END)
                    / SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0.0 END)
            END AS league_season_woba_before,
            CASE
                WHEN SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0.0 END) > 0
                THEN
                    SUM(
                        CASE
                            WHEN r.woba_denom > 0
                            THEN COALESCE(r.estimated_woba_using_speedangle, r.woba_value, 0.0)
                            ELSE 0.0
                        END
                    )
                    / SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0.0 END)
            END AS league_season_xwoba_before
        FROM raw_statcast r
        WHERE r.game_date::date >= date_trunc('year', CAST(:prediction_date AS date))::date
          AND r.game_date::date < CAST(:prediction_date AS date)
          AND r.game_type = 'R'
    )
    SELECT
        d.game_date,
        d.game_pk,
        d.game_status,
        d.lineup_status,
        d.team,
        d.opponent,
        CASE
            WHEN gc.home_team IS NULL THEN NULL
            WHEN d.team = gc.home_team THEN 1
            ELSE 0
        END AS is_home_batter,
        gc.is_day_game,
        gc.is_night_game,
        gc.venue_elevation_ft,
        gc.venue_azimuth_angle,
        gc.roof_is_open,
        gc.roof_is_dome,
        gc.roof_is_retractable,
        gc.turf_is_grass,
        gc.turf_is_artificial,
        gc.left_line_ft,
        gc.left_center_ft,
        gc.center_ft,
        gc.right_center_ft,
        gc.right_line_ft,
        gc.temperature_f,
        gc.wind_speed_mph,
        gc.wind_out_to_field,
        gc.wind_in_from_field,
        gc.wind_crossfield,
        gc.wind_text,
        gc.weather_condition,
        gc.roof_type,
        d.batter_id,
        d.batter_name,
        d.batting_order,
        d.batter_stand,
        CASE
            WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'R' THEN 'L'
            WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'L' THEN 'R'
            ELSE d.batter_stand
        END AS matchup_batter_stand,
        d.opposing_starting_pitcher_id,
        d.opposing_starting_pitcher_name,
        d.opposing_starting_pitcher_throws,

        CASE
            WHEN (
                CASE
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'R' THEN 'L'
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'L' THEN 'R'
                    ELSE d.batter_stand
                END
            ) = 'L' THEN 1 ELSE 0
        END AS is_lefty_batter,
        CASE
            WHEN (
                CASE
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'R' THEN 'L'
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'L' THEN 'R'
                    ELSE d.batter_stand
                END
            ) = 'R' THEN 1 ELSE 0
        END AS is_righty_batter,
        CASE WHEN d.opposing_starting_pitcher_throws = 'L' THEN 1 ELSE 0 END AS is_lefty_pitcher,
        CASE WHEN d.opposing_starting_pitcher_throws = 'R' THEN 1 ELSE 0 END AS is_righty_pitcher,
        CASE
            WHEN (
                CASE
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'R' THEN 'L'
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'L' THEN 'R'
                    ELSE d.batter_stand
                END
            ) = d.opposing_starting_pitcher_throws THEN 1 ELSE 0
        END AS is_same_side_matchup,
        CASE
            WHEN (
                CASE
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'R' THEN 'L'
                    WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'L' THEN 'R'
                    ELSE d.batter_stand
                END
            ) <> d.opposing_starting_pitcher_throws THEN 1 ELSE 0
        END AS is_opposite_side_matchup,

        b.games_before AS batter_games_before,
        b.season_at_bats_before AS batter_season_at_bats_before,
        b.season_hits_before AS batter_season_hits_before,
        b.season_home_runs_before AS batter_season_home_runs_before,
        b.season_walks_before AS batter_season_walks_before,
        b.season_strikeouts_before AS batter_season_strikeouts_before,
        b.season_total_bases_before AS batter_season_total_bases_before,
        b.season_batting_avg_before AS batter_season_batting_avg_before,
        b.season_woba_before AS batter_season_woba_before,
        b.season_babip_before AS batter_season_babip_before,
        b.season_k_rate_before AS batter_season_k_rate_before,
        b.season_walk_rate_before AS batter_season_walk_rate_before,
        b.season_xba_before AS batter_season_xba_before,
        b.season_xslg_before AS batter_season_xslg_before,
        b.season_xwoba_before AS batter_season_xwoba_before,
        b.season_hard_hit_rate_before AS batter_season_hard_hit_rate_before,
        b.season_barrel_rate_before AS batter_season_barrel_rate_before,
        b.season_line_drive_rate_before AS batter_season_line_drive_rate_before,
        b.season_ground_ball_rate_before AS batter_season_ground_ball_rate_before,
        b.season_fly_ball_rate_before AS batter_season_fly_ball_rate_before,
        b.season_popup_rate_before AS batter_season_popup_rate_before,
        b.season_chase_rate_before AS batter_season_chase_rate_before,
        b.season_swing_rate_before AS batter_season_swing_rate_before,
        b.season_whiff_rate_before AS batter_season_whiff_rate_before,
        b.season_avg_exit_velocity_before AS batter_season_avg_exit_velocity_before,
        b.season_avg_launch_angle_before AS batter_season_avg_launch_angle_before,
        b.season_total_bases_per_game_before AS batter_season_total_bases_per_game_before,
        b.season_home_runs_per_game_before AS batter_season_home_runs_per_game_before,
        b.season_walks_per_game_before AS batter_season_walks_per_game_before,
        b.season_strikeouts_per_game_before AS batter_season_strikeouts_per_game_before,
        b.last_7_games_hit_rate AS batter_last_7_games_hit_rate,
        b.last_14_games_hit_rate AS batter_last_14_games_hit_rate,
        b.last_7_games_total_bases_avg AS batter_last_7_games_total_bases_avg,
        b.last_7_games_strikeouts_avg AS batter_last_7_games_strikeouts_avg,
        b.last_7_games_walks_avg AS batter_last_7_games_walks_avg,
        b.last_7_games_k_rate AS batter_last_7_games_k_rate,
        b.last_7_games_walk_rate AS batter_last_7_games_walk_rate,
        b.last_7_games_babip AS batter_last_7_games_babip,
        b.last_7_games_xba AS batter_last_7_games_xba,
        b.last_7_games_xslg AS batter_last_7_games_xslg,
        b.last_7_games_xwoba AS batter_last_7_games_xwoba,
        b.last_7_games_hard_hit_rate AS batter_last_7_games_hard_hit_rate,
        b.last_7_games_barrel_rate AS batter_last_7_games_barrel_rate,
        b.last_7_games_line_drive_rate AS batter_last_7_games_line_drive_rate,
        b.last_7_games_ground_ball_rate AS batter_last_7_games_ground_ball_rate,
        b.last_7_games_fly_ball_rate AS batter_last_7_games_fly_ball_rate,
        b.last_7_games_popup_rate AS batter_last_7_games_popup_rate,
        b.last_7_games_chase_rate AS batter_last_7_games_chase_rate,
        b.last_7_games_swing_rate AS batter_last_7_games_swing_rate,
        b.last_7_games_whiff_rate AS batter_last_7_games_whiff_rate,
        b.last_7_games_avg_exit_velocity AS batter_last_7_games_avg_exit_velocity,
        b.last_7_games_avg_launch_angle AS batter_last_7_games_avg_launch_angle,

        p.games_before AS opp_pitcher_games_before,
        p.season_pitches_before AS opp_pitcher_season_pitches_before,
        p.season_batters_faced_before AS opp_pitcher_season_batters_faced_before,
        p.season_at_bats_against_before AS opp_pitcher_season_at_bats_against_before,
        p.season_hits_allowed_before AS opp_pitcher_season_hits_allowed_before,
        p.season_home_runs_allowed_before AS opp_pitcher_season_home_runs_allowed_before,
        p.season_walks_allowed_before AS opp_pitcher_season_walks_allowed_before,
        p.season_strikeouts_before AS opp_pitcher_season_strikeouts_before,
        p.season_sac_flies_allowed_before AS opp_pitcher_season_sac_flies_allowed_before,
        p.season_total_bases_allowed_before AS opp_pitcher_season_total_bases_allowed_before,
        p.season_k_rate_before AS opp_pitcher_season_k_rate_before,
        p.season_walk_rate_before AS opp_pitcher_season_walk_rate_before,
        p.season_batting_avg_allowed_before AS opp_pitcher_season_batting_avg_allowed_before,
        p.season_babip_allowed_before AS opp_pitcher_season_babip_allowed_before,
        p.season_woba_allowed_before AS opp_pitcher_season_woba_allowed_before,
        p.season_xba_allowed_before AS opp_pitcher_season_xba_allowed_before,
        p.season_xslg_allowed_before AS opp_pitcher_season_xslg_allowed_before,
        p.season_xwoba_allowed_before AS opp_pitcher_season_xwoba_allowed_before,
        p.season_hard_hit_rate_allowed_before AS opp_pitcher_season_hard_hit_rate_allowed_before,
        p.season_barrel_rate_allowed_before AS opp_pitcher_season_barrel_rate_allowed_before,
        p.season_line_drive_rate_allowed_before AS opp_pitcher_season_line_drive_rate_allowed_before,
        p.season_ground_ball_rate_allowed_before AS opp_pitcher_season_ground_ball_rate_allowed_before,
        p.season_fly_ball_rate_allowed_before AS opp_pitcher_season_fly_ball_rate_allowed_before,
        p.season_popup_rate_allowed_before AS opp_pitcher_season_popup_rate_allowed_before,
        p.season_chase_rate_allowed_before AS opp_pitcher_season_chase_rate_allowed_before,
        p.season_swing_rate_allowed_before AS opp_pitcher_season_swing_rate_allowed_before,
        p.season_whiff_rate_allowed_before AS opp_pitcher_season_whiff_rate_allowed_before,
        p.season_avg_exit_velocity_allowed_before AS opp_pitcher_season_avg_exit_velocity_allowed_before,
        p.season_avg_launch_angle_allowed_before AS opp_pitcher_season_avg_launch_angle_allowed_before,
        p.season_total_bases_allowed_per_batter_before AS opp_pitcher_season_total_bases_allowed_per_batter_before,
        p.season_pitches_per_game_before AS opp_pitcher_season_pitches_per_game_before,
        p.season_strikeouts_per_game_before AS opp_pitcher_season_strikeouts_per_game_before,
        p.season_hits_allowed_per_game_before AS opp_pitcher_season_hits_allowed_per_game_before,
        p.season_walks_allowed_per_game_before AS opp_pitcher_season_walks_allowed_per_game_before,
        p.last_3_games_pitches_avg AS opp_pitcher_last_3_games_pitches_avg,
        p.last_3_games_batters_faced_avg AS opp_pitcher_last_3_games_batters_faced_avg,
        p.last_3_games_strikeouts_avg AS opp_pitcher_last_3_games_strikeouts_avg,
        p.last_3_games_walks_allowed_avg AS opp_pitcher_last_3_games_walks_allowed_avg,
        p.last_3_games_hits_allowed_avg AS opp_pitcher_last_3_games_hits_allowed_avg,
        p.last_5_games_strikeouts_avg AS opp_pitcher_last_5_games_strikeouts_avg,
        p.last_5_games_5_plus_k_rate AS opp_pitcher_last_5_games_5_plus_k_rate,
        p.last_3_games_xba_allowed AS opp_pitcher_last_3_games_xba_allowed,
        p.last_3_games_xslg_allowed AS opp_pitcher_last_3_games_xslg_allowed,
        p.last_3_games_xwoba_allowed AS opp_pitcher_last_3_games_xwoba_allowed,
        p.last_3_games_hard_hit_rate_allowed AS opp_pitcher_last_3_games_hard_hit_rate_allowed,
        p.last_3_games_barrel_rate_allowed AS opp_pitcher_last_3_games_barrel_rate_allowed,
        p.last_3_games_line_drive_rate_allowed AS opp_pitcher_last_3_games_line_drive_rate_allowed,
        p.last_3_games_ground_ball_rate_allowed AS opp_pitcher_last_3_games_ground_ball_rate_allowed,
        p.last_3_games_fly_ball_rate_allowed AS opp_pitcher_last_3_games_fly_ball_rate_allowed,
        p.last_3_games_popup_rate_allowed AS opp_pitcher_last_3_games_popup_rate_allowed,
        p.last_3_games_chase_rate_allowed AS opp_pitcher_last_3_games_chase_rate_allowed,
        p.last_3_games_swing_rate_allowed AS opp_pitcher_last_3_games_swing_rate_allowed,
        p.last_3_games_whiff_rate_allowed AS opp_pitcher_last_3_games_whiff_rate_allowed,
        p.last_3_games_avg_exit_velocity_allowed AS opp_pitcher_last_3_games_avg_exit_velocity_allowed,
        p.last_3_games_avg_launch_angle_allowed AS opp_pitcher_last_3_games_avg_launch_angle_allowed,
        p.last_3_games_babip_allowed AS opp_pitcher_last_3_games_babip_allowed,
        p.last_5_games_babip_allowed AS opp_pitcher_last_5_games_babip_allowed,

        bs.batter_split_games_before,
        bs.batter_split_at_bats_before,
        bs.batter_split_hits_before,
        bs.batter_split_home_runs_before,
        bs.batter_split_walks_before,
        bs.batter_split_strikeouts_before,
        bs.batter_split_total_bases_before,
        bs.batter_split_woba_numerator_before,
        bs.batter_split_woba_denom_before,
        bs.batter_split_hard_hit_balls_before,
        bs.batter_split_batted_balls_before,
        bs.batter_split_batting_avg_before,
        bs.batter_split_woba_before,
        bs.batter_split_xba_before,
        bs.batter_split_xslg_before,
        bs.batter_split_xwoba_before,
        bs.batter_split_hard_hit_rate_before,
        bs.batter_split_barrel_rate_before,
        bs.batter_split_line_drive_rate_before,
        bs.batter_split_ground_ball_rate_before,
        bs.batter_split_fly_ball_rate_before,
        bs.batter_split_popup_rate_before,
        bs.batter_split_avg_exit_velocity_before,
        bs.batter_split_avg_launch_angle_before,

        ps.pitcher_split_games_before,
        ps.pitcher_split_batters_faced_before,
        ps.pitcher_split_at_bats_against_before,
        ps.pitcher_split_hits_allowed_before,
        ps.pitcher_split_home_runs_allowed_before,
        ps.pitcher_split_walks_allowed_before,
        ps.pitcher_split_strikeouts_before,
        ps.pitcher_split_sac_flies_allowed_before,
        ps.pitcher_split_total_bases_allowed_before,
        ps.pitcher_split_woba_allowed_numerator_before,
        ps.pitcher_split_woba_allowed_denom_before,
        ps.pitcher_split_hard_hit_balls_allowed_before,
        ps.pitcher_split_batted_balls_allowed_before,
        ps.pitcher_split_k_rate_before,
        ps.pitcher_split_walk_rate_before,
        ps.pitcher_split_batting_avg_allowed_before,
        ps.pitcher_split_babip_allowed_before,
        ps.pitcher_split_woba_allowed_before,
        ps.pitcher_split_xba_allowed_before,
        ps.pitcher_split_xslg_allowed_before,
        ps.pitcher_split_xwoba_allowed_before,
        ps.pitcher_split_hard_hit_rate_allowed_before,
        ps.pitcher_split_barrel_rate_allowed_before,
        ps.pitcher_split_line_drive_rate_allowed_before,
        ps.pitcher_split_ground_ball_rate_allowed_before,
        ps.pitcher_split_fly_ball_rate_allowed_before,
        ps.pitcher_split_popup_rate_allowed_before,
        ps.pitcher_split_avg_exit_velocity_allowed_before,
        ps.pitcher_split_avg_launch_angle_allowed_before,
        lc.league_season_woba_before,
        lc.league_season_xwoba_before
    FROM daily_lineups d
    CROSS JOIN league_context lc
    LEFT JOIN game_context_features gc
        ON d.game_pk = gc.game_pk
    LEFT JOIN latest_batter_features b
        ON d.batter_id = b.player_id
    LEFT JOIN latest_pitcher_features p
        ON d.opposing_starting_pitcher_id = p.player_id
    LEFT JOIN latest_batter_split_features bs
        ON d.batter_id = bs.batter_id
        AND d.opposing_starting_pitcher_throws = bs.pitcher_throws
    LEFT JOIN latest_pitcher_split_features ps
        ON d.opposing_starting_pitcher_id = ps.opposing_starting_pitcher_id
        AND CASE
            WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'R' THEN 'L'
            WHEN d.batter_stand = 'S' AND d.opposing_starting_pitcher_throws = 'L' THEN 'R'
            ELSE d.batter_stand
        END = ps.batter_stand
    WHERE d.game_date = :prediction_date
    ORDER BY d.game_pk, d.team, d.batting_order;
    """

    with engine.connect() as conn:
        df = pd.read_sql(text(query), conn, params={"prediction_date": prediction_date})

    print("Loaded prediction rows from daily_lineups.")
    print(f"Prediction date: {prediction_date}")
    print(f"Model family: {model_family}")
    print(f"Lineup bucket specialists: {'enabled' if use_lineup_bucket_models else 'disabled'}")
    print(f"Rows: {len(df)}")
    print()

    if len(df) == 0:
        write_empty_prediction_report(
            prediction_date,
            "No prediction rows found. Lineups may not be posted yet.",
        )
        return

    df = add_expected_stat_delta_features(df)
    df = add_league_adjusted_woba_features(df)
    df = add_park_weather_interaction_features(df)

    missing_columns = [column for column in feature_columns if column not in df.columns]

    if missing_columns:
        raise ValueError(f"Missing model feature columns: {missing_columns}")

    X = df[feature_columns]

    df["raw_hit_probability"] = model.predict_proba(X)[:, 1]
    df["calibrated_hit_probability"] = calibrated_model.predict_proba(X)[:, 1]
    df["global_raw_hit_probability"] = df["raw_hit_probability"]
    df["global_calibrated_hit_probability"] = df["calibrated_hit_probability"]
    df["prediction_model_variant"] = "global"
    df["lineup_bucket_model_used"] = "global"
    for column in SHADOW_CANDIDATE_REPORT_COLUMNS:
        df[column] = pd.NA

    if use_lineup_bucket_models:
        lineup_bucket_model_path = Path(lineup_bucket_model_path)
        if not lineup_bucket_model_path.exists():
            raise FileNotFoundError(
                f"Lineup bucket model file not found: {lineup_bucket_model_path}. "
                "Run scripts/train_lineup_bucket_models.py first."
            )

        lineup_bundle = joblib.load(lineup_bucket_model_path)
        if lineup_bundle.get("feature_columns") != feature_columns:
            raise ValueError("Lineup bucket model feature columns do not match the production model feature columns.")

        lineup_predictions = predict_with_lineup_bucket_bundle(df, lineup_bundle, feature_columns)
        df["calibrated_hit_probability"] = lineup_predictions["lineup_bucket_probability"]
        df["prediction_model_variant"] = "lineup_bucket_specialists"
        df["lineup_bucket_model_used"] = lineup_predictions["lineup_bucket_model_used"]

    if include_shadow_candidate:
        shadow_candidate_model_path = Path(shadow_candidate_model_path)
        if not shadow_candidate_model_path.exists():
            raise FileNotFoundError(
                f"Shadow candidate model file not found: {shadow_candidate_model_path}. "
                "Run scripts/train_batter_hit_shadow_candidate.py first."
            )

        shadow_bundle = joblib.load(shadow_candidate_model_path)
        if shadow_bundle.get("feature_columns") != feature_columns:
            raise ValueError("Shadow candidate feature columns do not match the production model feature columns.")

        shadow_model = shadow_bundle.get("model")
        if shadow_model is None:
            shadow_model = shadow_bundle.get("calibrated_model")
        if shadow_model is None:
            raise ValueError("Shadow candidate bundle is missing a model with predict_proba.")

        shadow_metadata = shadow_bundle.get("metadata", {})
        shadow_name = shadow_bundle.get("candidate_name") or shadow_metadata.get("candidate_name") or "shadow_candidate"
        df["shadow_candidate_hit_probability"] = shadow_model.predict_proba(X)[:, 1]
        df["shadow_candidate_hit_probability_pct"] = (
            df["shadow_candidate_hit_probability"] * 100
        ).round(1)
        df["shadow_candidate_model_name"] = shadow_name
        df["shadow_candidate_training_max_game_date"] = shadow_metadata.get("training_max_game_date")

    df["calibrated_hit_probability_pct"] = (
        df["calibrated_hit_probability"] * 100
    ).round(1)

    df["raw_hit_probability_pct"] = (
        df["raw_hit_probability"] * 100
    ).round(1)

    df["global_calibrated_hit_probability_pct"] = (
        df["global_calibrated_hit_probability"] * 100
    ).round(1)

    df["global_raw_hit_probability_pct"] = (
        df["global_raw_hit_probability"] * 100
    ).round(1)

    report_df = (
        df[REPORT_COLUMNS]
        .sort_values("calibrated_hit_probability_pct", ascending=False)
        .reset_index(drop=True)
    )

    print_df = report_df.head(30)

    print("Top calibrated batter hit probabilities")
    print("=" * 100)
    print(print_df.to_string(index=False))
    print()

    output_path = project_root / "reports" / f"batter_hit_predictions_{prediction_date}.csv"
    output_path.parent.mkdir(exist_ok=True)
    report_df.to_csv(output_path, index=False)

    print(f"Saved all {len(report_df)} prediction rows to: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Prediction date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--model-path",
        default=str(model_path),
        help="Path to the global model bundle.",
    )
    parser.add_argument(
        "--lineup-bucket-model-path",
        default=str(DEFAULT_LINEUP_BUCKET_MODEL_PATH),
        help="Path to the optional lineup bucket specialist model bundle.",
    )
    parser.add_argument(
        "--use-lineup-bucket-models",
        action="store_true",
        help="Use top/middle/bottom lineup specialist probabilities instead of global calibrated probabilities.",
    )
    parser.add_argument(
        "--include-shadow-candidate",
        action="store_true",
        help="Score the current shadow candidate model alongside production probabilities.",
    )
    parser.add_argument(
        "--shadow-candidate-model-path",
        default=str(SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH),
        help="Path to the optional shadow candidate model bundle.",
    )
    args = parser.parse_args()

    predict_batter_hit_probabilities(
        args.date,
        model_path=args.model_path,
        use_lineup_bucket_models=args.use_lineup_bucket_models,
        lineup_bucket_model_path=args.lineup_bucket_model_path,
        include_shadow_candidate=args.include_shadow_candidate,
        shadow_candidate_model_path=args.shadow_candidate_model_path,
    )
