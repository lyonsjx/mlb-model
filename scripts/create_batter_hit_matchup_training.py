

from pathlib import Path
import argparse
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


parser = argparse.ArgumentParser()
parser.add_argument("--start-date", default=None, help="Optional matchup training start date in YYYY-MM-DD format.")
parser.add_argument("--end-date", default=None, help="Optional matchup training end date in YYYY-MM-DD format.")
args = parser.parse_args()

date_filters = ["gbo.batting_order IS NOT NULL"]
query_params = {}

if args.start_date:
    date_filters.append("b.game_date >= :start_date")
    query_params["start_date"] = args.start_date

if args.end_date:
    date_filters.append("b.game_date <= :end_date")
    query_params["end_date"] = args.end_date

date_filter_sql = ""
if date_filters:
    date_filter_sql = "\nWHERE " + "\nAND ".join(date_filters)


create_table_sql = f"""
DROP TABLE IF EXISTS batter_hit_matchup_training;

CREATE TABLE batter_hit_matchup_training AS
WITH pitcher_first_pitch AS (
    SELECT
        game_pk,
        CASE
            WHEN inning_topbot = 'Top' THEN home_team
            ELSE away_team
        END AS pitcher_team,
        pitcher AS starting_pitcher_id,
        player_name AS starting_pitcher_name,
        p_throws AS starting_pitcher_throws,
        ROW_NUMBER() OVER (
            PARTITION BY
                game_pk,
                CASE
                    WHEN inning_topbot = 'Top' THEN home_team
                    ELSE away_team
                END
            ORDER BY inning, at_bat_number, pitch_number
        ) AS pitcher_order
    FROM raw_statcast
    WHERE pitcher IS NOT NULL
      AND game_type = 'R'
),
starting_pitchers AS (
    SELECT
        game_pk,
        pitcher_team,
        starting_pitcher_id,
        starting_pitcher_name,
        starting_pitcher_throws
    FROM pitcher_first_pitch
    WHERE pitcher_order = 1
),
batter_starting_pitcher_stand AS (
    SELECT
        game_pk,
        batter AS batter_id,
        pitcher AS starting_pitcher_id,
        stand AS matchup_batter_stand,
        ROW_NUMBER() OVER (
            PARTITION BY game_pk, batter, pitcher
            ORDER BY inning, at_bat_number, pitch_number
        ) AS stand_order
    FROM raw_statcast
    WHERE batter IS NOT NULL
      AND pitcher IS NOT NULL
      AND stand IN ('L', 'R')
      AND game_type = 'R'
),
batter_handedness AS (
    SELECT
        game_pk,
        batter AS batter_id,
        MAX(stand) AS batter_stand
    FROM raw_statcast
    WHERE batter IS NOT NULL
      AND game_type = 'R'
    GROUP BY game_pk, batter
)
SELECT
    b.game_date,
    b.game_pk,
    b.player_id AS batter_id,
    b.full_name AS batter_name,
    b.team,
    b.opponent,
    gbo.batting_order,
    gc.away_team,
    gc.home_team,
    CASE
        WHEN gc.home_team IS NULL THEN NULL
        WHEN b.team = gc.home_team THEN 1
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

    sp.starting_pitcher_id AS opposing_starting_pitcher_id,
    sp.starting_pitcher_name AS opposing_starting_pitcher_name,
    COALESCE(bps.matchup_batter_stand, bh.batter_stand) AS batter_stand,
    COALESCE(bps.matchup_batter_stand, bh.batter_stand) AS matchup_batter_stand,
    sp.starting_pitcher_throws AS opposing_starting_pitcher_throws,
    CASE WHEN COALESCE(bps.matchup_batter_stand, bh.batter_stand) = 'L' THEN 1 ELSE 0 END AS is_lefty_batter,
    CASE WHEN COALESCE(bps.matchup_batter_stand, bh.batter_stand) = 'R' THEN 1 ELSE 0 END AS is_righty_batter,
    CASE WHEN sp.starting_pitcher_throws = 'L' THEN 1 ELSE 0 END AS is_lefty_pitcher,
    CASE WHEN sp.starting_pitcher_throws = 'R' THEN 1 ELSE 0 END AS is_righty_pitcher,
    CASE WHEN COALESCE(bps.matchup_batter_stand, bh.batter_stand) = sp.starting_pitcher_throws THEN 1 ELSE 0 END AS is_same_side_matchup,
    CASE WHEN COALESCE(bps.matchup_batter_stand, bh.batter_stand) <> sp.starting_pitcher_throws THEN 1 ELSE 0 END AS is_opposite_side_matchup,

    b.player_game_number AS batter_game_number,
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

    p.pitcher_game_number AS opp_pitcher_game_number,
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

    b.target_had_hit
FROM batter_rolling_features b
LEFT JOIN game_batting_orders gbo
    ON b.game_pk = gbo.game_pk
    AND b.player_id = gbo.player_id
    AND b.team = gbo.team
    AND gbo.is_starting_lineup = TRUE
LEFT JOIN game_context_features gc
    ON b.game_pk = gc.game_pk
LEFT JOIN starting_pitchers sp
    ON b.game_pk = sp.game_pk
    AND b.opponent = sp.pitcher_team
LEFT JOIN batter_handedness bh
    ON b.game_pk = bh.game_pk
    AND b.player_id = bh.batter_id
LEFT JOIN batter_starting_pitcher_stand bps
    ON b.game_pk = bps.game_pk
    AND b.player_id = bps.batter_id
    AND sp.starting_pitcher_id = bps.starting_pitcher_id
    AND bps.stand_order = 1
LEFT JOIN pitcher_rolling_features p
    ON sp.game_pk = p.game_pk
    AND sp.starting_pitcher_id = p.player_id
{date_filter_sql};

CREATE INDEX IF NOT EXISTS idx_batter_hit_matchup_training_date
ON batter_hit_matchup_training (game_date);

CREATE INDEX IF NOT EXISTS idx_batter_hit_matchup_training_batter
ON batter_hit_matchup_training (batter_id);

CREATE INDEX IF NOT EXISTS idx_batter_hit_matchup_training_pitcher
ON batter_hit_matchup_training (opposing_starting_pitcher_id);

CREATE INDEX IF NOT EXISTS idx_batter_hit_matchup_training_game
ON batter_hit_matchup_training (game_pk);
"""

with engine.begin() as conn:
    conn.execute(text(create_table_sql), query_params)

print("Created batter_hit_matchup_training table.")
if query_params:
    print(f"Date filters: {query_params}")
else:
    print("Date filters: all available game rows")
