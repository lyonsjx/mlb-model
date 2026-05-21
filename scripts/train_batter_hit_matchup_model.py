from pathlib import Path
import argparse
import sys
from datetime import datetime, timezone

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, classification_report, log_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine
from backend.model_artifacts import persist_production_model_artifact
from scripts.model_feature_engineering import (
    EXPECTED_STAT_DELTA_FEATURES,
    LEAGUE_ADJUSTED_WOBA_FEATURES,
    PARK_WEATHER_INTERACTION_FEATURES,
    add_expected_stat_delta_features,
    add_league_adjusted_woba_features,
    add_park_weather_interaction_features,
)
from scripts.league_baselines import add_league_woba_baselines


parser = argparse.ArgumentParser()
parser.add_argument("--start-date", default=None, help="Optional training start date in YYYY-MM-DD format.")
parser.add_argument("--end-date", default=None, help="Optional training end date in YYYY-MM-DD format.")
parser.add_argument(
    "--model-family",
    choices=["hist_gradient_boosting", "logistic_regression"],
    default="logistic_regression",
    help=(
        "Production model family. Defaults to logistic_regression as of "
        "2026-05; the shadow-candidate audit showed logistic outperforms HGB "
        "on Brier (0.23373 vs 0.23439) and ROI (+13.0 vs +9.6 ppt) on the "
        "production walk-forward window. Pass --model-family "
        "hist_gradient_boosting to restore the previous trainer."
    ),
)
parser.add_argument(
    "--calibration-method",
    choices=["isotonic", "sigmoid", "none"],
    default="isotonic",
    help=(
        "Probability calibration applied on top of the base classifier. "
        "'isotonic' (default) is a non-parametric monotonic mapping that "
        "fixes the over/underconfidence patterns seen in the granular audit "
        "(<45 pct error -30.6 pp, >75 pct error +14.6 pp). "
        "'sigmoid' (Platt scaling) is the previous default for logistic. "
        "'none' returns the raw classifier as the calibrated model."
    ),
)
parser.add_argument(
    "--model-path",
    default=None,
    help="Optional output path for the trained model bundle. Defaults to the production model path.",
)
parser.add_argument(
    "--skip-artifact-persist",
    action="store_true",
    help="Do not persist the trained model to the durable hosted artifact store.",
)
parser.add_argument(
    "--include-park-weather-interactions",
    action="store_true",
    help="Include experimental engineered park/weather interaction features in the trained model.",
)
parser.add_argument(
    "--include-expected-stat-deltas",
    action="store_true",
    help="Include expected-minus-actual regression delta features in the trained model.",
)
parser.add_argument(
    "--include-league-adjusted-woba",
    action="store_true",
    help="Include league-adjusted season wOBA/xwOBA context features in the trained model.",
)
parser.add_argument(
    "--include-contact-profile-features",
    action="store_true",
    help="Include experimental BABIP, batted-ball profile, chase, swing, and whiff features.",
)
args = parser.parse_args()

date_filters = []
query_params = {}

if args.start_date:
    date_filters.append("m.game_date >= :start_date")
    query_params["start_date"] = args.start_date

if args.end_date:
    date_filters.append("m.game_date <= :end_date")
    query_params["end_date"] = args.end_date

date_filter_sql = ""
if date_filters:
    date_filter_sql = "\nAND " + "\nAND ".join(date_filters)


models_dir = project_root / "models"
models_dir.mkdir(exist_ok=True)

query = f"""
SELECT
    m.game_date,
    m.batter_id,
    m.batter_name,
    m.team,
    m.opponent,
    m.batting_order,
    m.is_home_batter,
    m.is_day_game,
    m.is_night_game,
    m.venue_elevation_ft,
    m.venue_azimuth_angle,
    m.roof_is_open,
    m.roof_is_dome,
    m.roof_is_retractable,
    m.turf_is_grass,
    m.turf_is_artificial,
    m.left_line_ft,
    m.left_center_ft,
    m.center_ft,
    m.right_center_ft,
    m.right_line_ft,
    m.temperature_f,
    m.wind_speed_mph,
    m.wind_out_to_field,
    m.wind_in_from_field,
    m.wind_crossfield,
    m.opposing_starting_pitcher_id,
    m.opposing_starting_pitcher_name,
    m.batter_stand,
    m.matchup_batter_stand,
    m.opposing_starting_pitcher_throws,
    m.is_lefty_batter,
    m.is_righty_batter,
    m.is_lefty_pitcher,
    m.is_righty_pitcher,
    m.is_same_side_matchup,
    m.is_opposite_side_matchup,

    m.batter_games_before,
    m.batter_season_at_bats_before,
    m.batter_season_hits_before,
    m.batter_season_home_runs_before,
    m.batter_season_walks_before,
    m.batter_season_strikeouts_before,
    m.batter_season_total_bases_before,
    m.batter_season_batting_avg_before,
    m.batter_season_woba_before,
    m.batter_season_babip_before,
    m.batter_season_k_rate_before,
    m.batter_season_walk_rate_before,
    m.batter_season_xba_before,
    m.batter_season_xslg_before,
    m.batter_season_xwoba_before,
    m.batter_season_hard_hit_rate_before,
    m.batter_season_barrel_rate_before,
    m.batter_season_line_drive_rate_before,
    m.batter_season_ground_ball_rate_before,
    m.batter_season_fly_ball_rate_before,
    m.batter_season_popup_rate_before,
    m.batter_season_chase_rate_before,
    m.batter_season_swing_rate_before,
    m.batter_season_whiff_rate_before,
    m.batter_season_avg_exit_velocity_before,
    m.batter_season_avg_launch_angle_before,
    m.batter_season_total_bases_per_game_before,
    m.batter_season_home_runs_per_game_before,
    m.batter_season_walks_per_game_before,
    m.batter_season_strikeouts_per_game_before,
    m.batter_last_7_games_hit_rate,
    m.batter_last_14_games_hit_rate,
    m.batter_last_7_games_total_bases_avg,
    m.batter_last_7_games_strikeouts_avg,
    m.batter_last_7_games_walks_avg,
    m.batter_last_7_games_k_rate,
    m.batter_last_7_games_walk_rate,
    m.batter_last_7_games_babip,
    m.batter_last_7_games_xba,
    m.batter_last_7_games_xslg,
    m.batter_last_7_games_xwoba,
    m.batter_last_7_games_hard_hit_rate,
    m.batter_last_7_games_barrel_rate,
    m.batter_last_7_games_line_drive_rate,
    m.batter_last_7_games_ground_ball_rate,
    m.batter_last_7_games_fly_ball_rate,
    m.batter_last_7_games_popup_rate,
    m.batter_last_7_games_chase_rate,
    m.batter_last_7_games_swing_rate,
    m.batter_last_7_games_whiff_rate,
    m.batter_last_7_games_avg_exit_velocity,
    m.batter_last_7_games_avg_launch_angle,

    m.opp_pitcher_games_before,
    m.opp_pitcher_season_pitches_before,
    m.opp_pitcher_season_batters_faced_before,
    m.opp_pitcher_season_at_bats_against_before,
    m.opp_pitcher_season_hits_allowed_before,
    m.opp_pitcher_season_home_runs_allowed_before,
    m.opp_pitcher_season_walks_allowed_before,
    m.opp_pitcher_season_strikeouts_before,
    m.opp_pitcher_season_sac_flies_allowed_before,
    m.opp_pitcher_season_total_bases_allowed_before,
    m.opp_pitcher_season_k_rate_before,
    m.opp_pitcher_season_walk_rate_before,
    m.opp_pitcher_season_batting_avg_allowed_before,
    m.opp_pitcher_season_babip_allowed_before,
    m.opp_pitcher_season_woba_allowed_before,
    m.opp_pitcher_season_xba_allowed_before,
    m.opp_pitcher_season_xslg_allowed_before,
    m.opp_pitcher_season_xwoba_allowed_before,
    m.opp_pitcher_season_hard_hit_rate_allowed_before,
    m.opp_pitcher_season_barrel_rate_allowed_before,
    m.opp_pitcher_season_line_drive_rate_allowed_before,
    m.opp_pitcher_season_ground_ball_rate_allowed_before,
    m.opp_pitcher_season_fly_ball_rate_allowed_before,
    m.opp_pitcher_season_popup_rate_allowed_before,
    m.opp_pitcher_season_chase_rate_allowed_before,
    m.opp_pitcher_season_swing_rate_allowed_before,
    m.opp_pitcher_season_whiff_rate_allowed_before,
    m.opp_pitcher_season_avg_exit_velocity_allowed_before,
    m.opp_pitcher_season_avg_launch_angle_allowed_before,
    m.opp_pitcher_season_total_bases_allowed_per_batter_before,
    m.opp_pitcher_season_pitches_per_game_before,
    m.opp_pitcher_season_strikeouts_per_game_before,
    m.opp_pitcher_season_hits_allowed_per_game_before,
    m.opp_pitcher_season_walks_allowed_per_game_before,
    m.opp_pitcher_last_3_games_pitches_avg,
    m.opp_pitcher_last_3_games_batters_faced_avg,
    m.opp_pitcher_last_3_games_strikeouts_avg,
    m.opp_pitcher_last_3_games_walks_allowed_avg,
    m.opp_pitcher_last_3_games_hits_allowed_avg,
    m.opp_pitcher_last_5_games_strikeouts_avg,
    m.opp_pitcher_last_5_games_5_plus_k_rate,
    m.opp_pitcher_last_3_games_xba_allowed,
    m.opp_pitcher_last_3_games_xslg_allowed,
    m.opp_pitcher_last_3_games_xwoba_allowed,
    m.opp_pitcher_last_3_games_hard_hit_rate_allowed,
    m.opp_pitcher_last_3_games_barrel_rate_allowed,
    m.opp_pitcher_last_3_games_line_drive_rate_allowed,
    m.opp_pitcher_last_3_games_ground_ball_rate_allowed,
    m.opp_pitcher_last_3_games_fly_ball_rate_allowed,
    m.opp_pitcher_last_3_games_popup_rate_allowed,
    m.opp_pitcher_last_3_games_chase_rate_allowed,
    m.opp_pitcher_last_3_games_swing_rate_allowed,
    m.opp_pitcher_last_3_games_whiff_rate_allowed,
    m.opp_pitcher_last_3_games_avg_exit_velocity_allowed,
    m.opp_pitcher_last_3_games_avg_launch_angle_allowed,
    m.opp_pitcher_last_3_games_babip_allowed,
    m.opp_pitcher_last_5_games_babip_allowed,

    s.batter_split_games_before,
    s.batter_split_at_bats_before,
    s.batter_split_hits_before,
    s.batter_split_home_runs_before,
    s.batter_split_walks_before,
    s.batter_split_strikeouts_before,
    s.batter_split_total_bases_before,
    s.batter_split_woba_numerator_before,
    s.batter_split_woba_denom_before,
    s.batter_split_hard_hit_balls_before,
    s.batter_split_batted_balls_before,
    s.batter_split_batting_avg_before,
    s.batter_split_woba_before,
    s.batter_split_xba_before,
    s.batter_split_xslg_before,
    s.batter_split_xwoba_before,
    s.batter_split_hard_hit_rate_before,
    s.batter_split_barrel_rate_before,
    s.batter_split_line_drive_rate_before,
    s.batter_split_ground_ball_rate_before,
    s.batter_split_fly_ball_rate_before,
    s.batter_split_popup_rate_before,
    s.batter_split_avg_exit_velocity_before,
    s.batter_split_avg_launch_angle_before,

    s.pitcher_split_games_before,
    s.pitcher_split_batters_faced_before,
    s.pitcher_split_at_bats_against_before,
    s.pitcher_split_hits_allowed_before,
    s.pitcher_split_home_runs_allowed_before,
    s.pitcher_split_walks_allowed_before,
    s.pitcher_split_strikeouts_before,
    s.pitcher_split_sac_flies_allowed_before,
    s.pitcher_split_total_bases_allowed_before,
    s.pitcher_split_woba_allowed_numerator_before,
    s.pitcher_split_woba_allowed_denom_before,
    s.pitcher_split_hard_hit_balls_allowed_before,
    s.pitcher_split_batted_balls_allowed_before,
    s.pitcher_split_k_rate_before,
    s.pitcher_split_walk_rate_before,
    s.pitcher_split_batting_avg_allowed_before,
    s.pitcher_split_babip_allowed_before,
    s.pitcher_split_woba_allowed_before,
    s.pitcher_split_xba_allowed_before,
    s.pitcher_split_xslg_allowed_before,
    s.pitcher_split_xwoba_allowed_before,
    s.pitcher_split_hard_hit_rate_allowed_before,
    s.pitcher_split_barrel_rate_allowed_before,
    s.pitcher_split_line_drive_rate_allowed_before,
    s.pitcher_split_ground_ball_rate_allowed_before,
    s.pitcher_split_fly_ball_rate_allowed_before,
    s.pitcher_split_popup_rate_allowed_before,
    s.pitcher_split_avg_exit_velocity_allowed_before,
    s.pitcher_split_avg_launch_angle_allowed_before,

    m.target_had_hit
FROM batter_hit_matchup_training m
LEFT JOIN batter_pitcher_split_features s
    ON m.game_pk = s.game_pk
    AND m.batter_id = s.batter_id
WHERE m.batter_games_before >= 1
{date_filter_sql};
"""

with engine.connect() as conn:
    df = pd.read_sql(text(query), conn, params=query_params)

print("Loaded combined matchup training data.")
print(f"Rows: {len(df)}")
print(f"Columns: {len(df.columns)}")
if query_params:
    print(f"Training date filters: {query_params}")
else:
    print("Training date filters: all available completed game rows")
print()

if len(df) < 50:
    print("Warning: this is a very small training dataset. Results are only a pipeline test.")
    print()

CONTACT_PROFILE_FEATURES = [
    "batter_season_babip_before",
    "batter_season_k_rate_before",
    "batter_season_walk_rate_before",
    "batter_season_line_drive_rate_before",
    "batter_season_ground_ball_rate_before",
    "batter_season_fly_ball_rate_before",
    "batter_season_popup_rate_before",
    "batter_season_chase_rate_before",
    "batter_season_swing_rate_before",
    "batter_season_whiff_rate_before",
    "batter_last_7_games_k_rate",
    "batter_last_7_games_walk_rate",
    "batter_last_7_games_babip",
    "batter_last_7_games_line_drive_rate",
    "batter_last_7_games_ground_ball_rate",
    "batter_last_7_games_fly_ball_rate",
    "batter_last_7_games_popup_rate",
    "batter_last_7_games_chase_rate",
    "batter_last_7_games_swing_rate",
    "batter_last_7_games_whiff_rate",
    "opp_pitcher_season_line_drive_rate_allowed_before",
    "opp_pitcher_season_ground_ball_rate_allowed_before",
    "opp_pitcher_season_fly_ball_rate_allowed_before",
    "opp_pitcher_season_popup_rate_allowed_before",
    "opp_pitcher_season_chase_rate_allowed_before",
    "opp_pitcher_season_swing_rate_allowed_before",
    "opp_pitcher_season_whiff_rate_allowed_before",
    "opp_pitcher_last_3_games_line_drive_rate_allowed",
    "opp_pitcher_last_3_games_ground_ball_rate_allowed",
    "opp_pitcher_last_3_games_fly_ball_rate_allowed",
    "opp_pitcher_last_3_games_popup_rate_allowed",
    "opp_pitcher_last_3_games_chase_rate_allowed",
    "opp_pitcher_last_3_games_swing_rate_allowed",
    "opp_pitcher_last_3_games_whiff_rate_allowed",
    "batter_split_line_drive_rate_before",
    "batter_split_ground_ball_rate_before",
    "batter_split_fly_ball_rate_before",
    "batter_split_popup_rate_before",
    "pitcher_split_line_drive_rate_allowed_before",
    "pitcher_split_ground_ball_rate_allowed_before",
    "pitcher_split_fly_ball_rate_allowed_before",
    "pitcher_split_popup_rate_allowed_before",
]

feature_columns = [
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

    "batter_games_before",
    "batter_season_at_bats_before",
    "batter_season_hits_before",
    "batter_season_home_runs_before",
    "batter_season_walks_before",
    "batter_season_strikeouts_before",
    "batter_season_total_bases_before",
    "batter_season_batting_avg_before",
    "batter_season_woba_before",
    "batter_season_babip_before",
    "batter_season_k_rate_before",
    "batter_season_walk_rate_before",
    "batter_season_xba_before",
    "batter_season_xslg_before",
    "batter_season_xwoba_before",
    "batter_season_hard_hit_rate_before",
    "batter_season_barrel_rate_before",
    "batter_season_line_drive_rate_before",
    "batter_season_ground_ball_rate_before",
    "batter_season_fly_ball_rate_before",
    "batter_season_popup_rate_before",
    "batter_season_chase_rate_before",
    "batter_season_swing_rate_before",
    "batter_season_whiff_rate_before",
    "batter_season_avg_exit_velocity_before",
    "batter_season_avg_launch_angle_before",
    "batter_season_total_bases_per_game_before",
    "batter_season_home_runs_per_game_before",
    "batter_season_walks_per_game_before",
    "batter_season_strikeouts_per_game_before",
    "batter_last_7_games_hit_rate",
    "batter_last_14_games_hit_rate",
    "batter_last_7_games_total_bases_avg",
    "batter_last_7_games_strikeouts_avg",
    "batter_last_7_games_walks_avg",
    "batter_last_7_games_k_rate",
    "batter_last_7_games_walk_rate",
    "batter_last_7_games_babip",
    "batter_last_7_games_xba",
    "batter_last_7_games_xslg",
    "batter_last_7_games_xwoba",
    "batter_last_7_games_hard_hit_rate",
    "batter_last_7_games_barrel_rate",
    "batter_last_7_games_line_drive_rate",
    "batter_last_7_games_ground_ball_rate",
    "batter_last_7_games_fly_ball_rate",
    "batter_last_7_games_popup_rate",
    "batter_last_7_games_chase_rate",
    "batter_last_7_games_swing_rate",
    "batter_last_7_games_whiff_rate",
    "batter_last_7_games_avg_exit_velocity",
    "batter_last_7_games_avg_launch_angle",

    "opp_pitcher_games_before",
    "opp_pitcher_season_pitches_before",
    "opp_pitcher_season_batters_faced_before",
    "opp_pitcher_season_at_bats_against_before",
    "opp_pitcher_season_hits_allowed_before",
    "opp_pitcher_season_home_runs_allowed_before",
    "opp_pitcher_season_walks_allowed_before",
    "opp_pitcher_season_strikeouts_before",
    "opp_pitcher_season_sac_flies_allowed_before",
    "opp_pitcher_season_total_bases_allowed_before",
    "opp_pitcher_season_k_rate_before",
    "opp_pitcher_season_walk_rate_before",
    "opp_pitcher_season_batting_avg_allowed_before",
    "opp_pitcher_season_babip_allowed_before",
    "opp_pitcher_season_woba_allowed_before",
    "opp_pitcher_season_xba_allowed_before",
    "opp_pitcher_season_xslg_allowed_before",
    "opp_pitcher_season_xwoba_allowed_before",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "opp_pitcher_season_line_drive_rate_allowed_before",
    "opp_pitcher_season_ground_ball_rate_allowed_before",
    "opp_pitcher_season_fly_ball_rate_allowed_before",
    "opp_pitcher_season_popup_rate_allowed_before",
    "opp_pitcher_season_chase_rate_allowed_before",
    "opp_pitcher_season_swing_rate_allowed_before",
    "opp_pitcher_season_whiff_rate_allowed_before",
    "opp_pitcher_season_avg_exit_velocity_allowed_before",
    "opp_pitcher_season_avg_launch_angle_allowed_before",
    "opp_pitcher_season_total_bases_allowed_per_batter_before",
    "opp_pitcher_season_pitches_per_game_before",
    "opp_pitcher_season_strikeouts_per_game_before",
    "opp_pitcher_season_hits_allowed_per_game_before",
    "opp_pitcher_season_walks_allowed_per_game_before",
    "opp_pitcher_last_3_games_pitches_avg",
    "opp_pitcher_last_3_games_batters_faced_avg",
    "opp_pitcher_last_3_games_strikeouts_avg",
    "opp_pitcher_last_3_games_walks_allowed_avg",
    "opp_pitcher_last_3_games_hits_allowed_avg",
    "opp_pitcher_last_5_games_strikeouts_avg",
    "opp_pitcher_last_5_games_5_plus_k_rate",
    "opp_pitcher_last_3_games_xba_allowed",
    "opp_pitcher_last_3_games_xslg_allowed",
    "opp_pitcher_last_3_games_xwoba_allowed",
    "opp_pitcher_last_3_games_hard_hit_rate_allowed",
    "opp_pitcher_last_3_games_barrel_rate_allowed",
    "opp_pitcher_last_3_games_line_drive_rate_allowed",
    "opp_pitcher_last_3_games_ground_ball_rate_allowed",
    "opp_pitcher_last_3_games_fly_ball_rate_allowed",
    "opp_pitcher_last_3_games_popup_rate_allowed",
    "opp_pitcher_last_3_games_chase_rate_allowed",
    "opp_pitcher_last_3_games_swing_rate_allowed",
    "opp_pitcher_last_3_games_whiff_rate_allowed",
    "opp_pitcher_last_3_games_avg_exit_velocity_allowed",
    "opp_pitcher_last_3_games_avg_launch_angle_allowed",
    "opp_pitcher_last_3_games_babip_allowed",
    "opp_pitcher_last_5_games_babip_allowed",

    "batter_split_games_before",
    "batter_split_at_bats_before",
    "batter_split_hits_before",
    "batter_split_home_runs_before",
    "batter_split_walks_before",
    "batter_split_strikeouts_before",
    "batter_split_total_bases_before",
    "batter_split_woba_numerator_before",
    "batter_split_woba_denom_before",
    "batter_split_hard_hit_balls_before",
    "batter_split_batted_balls_before",
    "batter_split_batting_avg_before",
    "batter_split_woba_before",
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

    "pitcher_split_games_before",
    "pitcher_split_batters_faced_before",
    "pitcher_split_at_bats_against_before",
    "pitcher_split_hits_allowed_before",
    "pitcher_split_home_runs_allowed_before",
    "pitcher_split_walks_allowed_before",
    "pitcher_split_strikeouts_before",
    "pitcher_split_sac_flies_allowed_before",
    "pitcher_split_total_bases_allowed_before",
    "pitcher_split_woba_allowed_numerator_before",
    "pitcher_split_woba_allowed_denom_before",
    "pitcher_split_hard_hit_balls_allowed_before",
    "pitcher_split_batted_balls_allowed_before",
    "pitcher_split_k_rate_before",
    "pitcher_split_walk_rate_before",
    "pitcher_split_batting_avg_allowed_before",
    "pitcher_split_babip_allowed_before",
    "pitcher_split_woba_allowed_before",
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
]

if not args.include_contact_profile_features:
    feature_columns = [column for column in feature_columns if column not in CONTACT_PROFILE_FEATURES]

if args.include_expected_stat_deltas:
    feature_columns.extend(EXPECTED_STAT_DELTA_FEATURES)

if args.include_league_adjusted_woba:
    feature_columns.extend(LEAGUE_ADJUSTED_WOBA_FEATURES)

if args.include_park_weather_interactions:
    feature_columns.extend(PARK_WEATHER_INTERACTION_FEATURES)

feature_columns = list(dict.fromkeys(feature_columns))

target_column = "target_had_hit"

df = df.sort_values(["game_date", "batter_id"]).reset_index(drop=True)
if args.include_expected_stat_deltas:
    df = add_expected_stat_delta_features(df)
if args.include_league_adjusted_woba:
    df = add_league_woba_baselines(df, engine)
    df = add_league_adjusted_woba_features(df)
df = add_park_weather_interaction_features(df)

X = df[feature_columns]
y = df[target_column]

print("Target distribution")
print(y.value_counts(normalize=True).rename("share"))
print()

majority_class = y.mode()[0]
baseline_probability = y.mean()

print("Baseline setup")
print("=" * 60)
print(f"Majority class: {majority_class}")
print(f"Training-set hit rate used as baseline probability: {baseline_probability:.4f}")
print()

split_index = int(len(df) * 0.75)

train_df = df.iloc[:split_index].copy()
test_df = df.iloc[split_index:].copy()

X_train = train_df[feature_columns]
y_train = train_df[target_column]

X_test = test_df[feature_columns]
y_test = test_df[target_column]

print("Time-based split")
print("=" * 60)
print(f"Training rows: {len(train_df)}")
print(f"Testing rows: {len(test_df)}")
print(f"Training date range: {train_df['game_date'].min()} to {train_df['game_date'].max()}")
print(f"Testing date range: {test_df['game_date'].min()} to {test_df['game_date'].max()}")
print()

def build_model(model_family):
    if model_family == "hist_gradient_boosting":
        return Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "classifier",
                    HistGradientBoostingClassifier(
                        max_iter=150,
                        learning_rate=0.04,
                        random_state=42,
                    ),
                ),
            ]
        )

    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )


model = build_model(args.model_family)

model.fit(X_train, y_train)

predictions = model.predict(X_test)
predicted_probabilities = model.predict_proba(X_test)[:, 1]

if args.calibration_method == "none":
    calibrated_model = model
elif args.calibration_method in {"isotonic", "sigmoid"}:
    calibrated_model = CalibratedClassifierCV(
        estimator=model,
        method=args.calibration_method,
        cv=5,
    )
    calibrated_model.fit(X_train, y_train)
else:  # pragma: no cover - argparse already restricts choices
    raise ValueError(f"Unsupported --calibration-method: {args.calibration_method}")

calibrated_predictions = calibrated_model.predict(X_test)
calibrated_probabilities = calibrated_model.predict_proba(X_test)[:, 1]

baseline_predictions = [majority_class] * len(y_test)
baseline_probabilities = [baseline_probability] * len(y_test)

accuracy = accuracy_score(y_test, predictions)
brier = brier_score_loss(y_test, predicted_probabilities)
loss = log_loss(y_test, predicted_probabilities)

calibrated_accuracy = accuracy_score(y_test, calibrated_predictions)
calibrated_brier = brier_score_loss(y_test, calibrated_probabilities)
calibrated_loss = log_loss(y_test, calibrated_probabilities)

baseline_accuracy = accuracy_score(y_test, baseline_predictions)
baseline_brier = brier_score_loss(y_test, baseline_probabilities)
baseline_loss = log_loss(y_test, baseline_probabilities)

print("Baseline evaluation")
print("=" * 60)
print(f"Baseline accuracy: {baseline_accuracy:.4f}")
print(f"Baseline Brier score: {baseline_brier:.4f}")
print(f"Baseline log loss: {baseline_loss:.4f}")
print()

print("Combined matchup model evaluation")
print("=" * 60)
print(f"Model family: {args.model_family}")
print(f"Model accuracy: {accuracy:.4f}")
print(f"Model Brier score: {brier:.4f}")
print(f"Model log loss: {loss:.4f}")
print()

print("Calibrated combined matchup model evaluation")
print("=" * 60)
print(f"Calibrated accuracy: {calibrated_accuracy:.4f}")
print(f"Calibrated Brier score: {calibrated_brier:.4f}")
print(f"Calibrated log loss: {calibrated_loss:.4f}")
print()

print("Model minus baseline")
print("=" * 60)
print(f"Accuracy lift: {accuracy - baseline_accuracy:.4f}")
print(f"Brier improvement: {baseline_brier - brier:.4f}")
print(f"Log loss improvement: {baseline_loss - loss:.4f}")
print()

print("Calibrated model minus baseline")
print("=" * 60)
print(f"Calibrated accuracy lift: {calibrated_accuracy - baseline_accuracy:.4f}")
print(f"Calibrated Brier improvement: {baseline_brier - calibrated_brier:.4f}")
print(f"Calibrated log loss improvement: {baseline_loss - calibrated_loss:.4f}")
print()

print("Calibration effect")
print("=" * 60)
print(f"Accuracy change: {calibrated_accuracy - accuracy:.4f}")
print(f"Brier change: {brier - calibrated_brier:.4f}")
print(f"Log loss change: {loss - calibrated_loss:.4f}")
print()

calibration_df = pd.DataFrame(
    {
        "actual": y_test.values,
        "predicted_probability": predicted_probabilities,
        "calibrated_probability": calibrated_probabilities,
    }
)

calibration_df["probability_bucket"] = pd.cut(
    calibration_df["predicted_probability"],
    bins=[0.0, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 1.0],
    include_lowest=True,
)

calibration_summary = (
    calibration_df
    .groupby("probability_bucket", observed=False)
    .agg(
        prediction_count=("actual", "size"),
        avg_predicted_probability=("predicted_probability", "mean"),
        actual_hit_rate=("actual", "mean"),
    )
    .reset_index()
)

calibration_summary["actual_minus_predicted"] = (
    calibration_summary["actual_hit_rate"]
    - calibration_summary["avg_predicted_probability"]
)

print("Probability calibration by bucket")
print("=" * 60)
print(calibration_summary.to_string(index=False))
print()

calibration_df["calibrated_probability_bucket"] = pd.cut(
    calibration_df["calibrated_probability"],
    bins=[0.0, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 1.0],
    include_lowest=True,
)

calibrated_summary = (
    calibration_df
    .groupby("calibrated_probability_bucket", observed=False)
    .agg(
        prediction_count=("actual", "size"),
        avg_predicted_probability=("calibrated_probability", "mean"),
        actual_hit_rate=("actual", "mean"),
    )
    .reset_index()
)

calibrated_summary["actual_minus_predicted"] = (
    calibrated_summary["actual_hit_rate"]
    - calibrated_summary["avg_predicted_probability"]
)

print("Calibrated probability calibration by bucket")
print("=" * 60)
print(calibrated_summary.to_string(index=False))
print()

print("Classification report")
print("=" * 60)
print(classification_report(y_test, predictions))

print("Calibrated classification report")
print("=" * 60)
print(classification_report(y_test, calibrated_predictions))

print("Training production model on all available completed rows")
print("=" * 60)
production_model = build_model(args.model_family)
production_model.fit(X, y)

if args.calibration_method == "none":
    production_calibrated_model = production_model
elif args.calibration_method in {"isotonic", "sigmoid"}:
    production_calibrated_model = CalibratedClassifierCV(
        estimator=build_model(args.model_family),
        method=args.calibration_method,
        cv=5,
    )
    production_calibrated_model.fit(X, y)
else:  # pragma: no cover - argparse already restricts choices
    raise ValueError(f"Unsupported --calibration-method: {args.calibration_method}")

print(f"Production training rows: {len(df)}")
print(f"Production training date range: {df['game_date'].min()} to {df['game_date'].max()}")
print()

output_path = Path(args.model_path) if args.model_path else models_dir / "batter_hit_combined_matchup_logistic_regression.joblib"
output_path.parent.mkdir(parents=True, exist_ok=True)
default_output_path = models_dir / "batter_hit_combined_matchup_logistic_regression.joblib"

metadata = {
    "trained_at_utc": datetime.now(timezone.utc).isoformat(),
    "model_family": args.model_family,
    "calibration_method": args.calibration_method,
    "training_row_count": int(len(df)),
    "training_min_game_date": str(df["game_date"].min()),
    "training_max_game_date": str(df["game_date"].max()),
    "holdout_row_count": int(len(test_df)),
    "holdout_min_game_date": str(test_df["game_date"].min()),
    "holdout_max_game_date": str(test_df["game_date"].max()),
    "baseline_accuracy": float(baseline_accuracy),
    "baseline_brier_score": float(baseline_brier),
    "baseline_log_loss": float(baseline_loss),
    "holdout_accuracy": float(accuracy),
    "holdout_brier_score": float(brier),
    "holdout_log_loss": float(loss),
    "holdout_calibrated_accuracy": float(calibrated_accuracy),
    "holdout_calibrated_brier_score": float(calibrated_brier),
    "holdout_calibrated_log_loss": float(calibrated_loss),
}

joblib.dump(
    {
        "model": production_model,
        "calibrated_model": production_calibrated_model,
        "feature_columns": feature_columns,
        "target_column": target_column,
        "model_family": args.model_family,
        "metadata": metadata,
    },
    output_path,
)

print(f"Saved model to: {output_path}")

should_persist_artifact = (
    not args.skip_artifact_persist
    and output_path.resolve() == default_output_path.resolve()
)

if should_persist_artifact:
    try:
        artifact_result = persist_production_model_artifact(output_path)
        print(
            "Persisted production model artifact: "
            f"{artifact_result['artifact_key']} ({artifact_result['size_bytes']} bytes)"
        )
    except Exception as error:
        print(f"Production model artifact persistence skipped: {error}")
else:
    print("Production model artifact persistence skipped for non-production output path.")
