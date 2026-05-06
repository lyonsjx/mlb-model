from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


TARGET_TABLE = "pitcher_rolling_features"
STAGING_TABLE = f"{TARGET_TABLE}__rebuild"
OLD_TABLE = f"{TARGET_TABLE}__old"

create_table_sql = """
DROP TABLE IF EXISTS pitcher_rolling_features;

CREATE TABLE pitcher_rolling_features AS
WITH pitcher_game_discipline AS (
    SELECT
        game_date,
        game_pk,
        pitcher AS player_id,
        COUNT(*) AS game_pitches_thrown,
        SUM(
            CASE
                WHEN description IN (
                    'swinging_strike',
                    'swinging_strike_blocked',
                    'foul',
                    'foul_tip',
                    'foul_bunt',
                    'hit_into_play',
                    'missed_bunt'
                )
                THEN 1 ELSE 0
            END
        ) AS game_swings_against,
        SUM(
            CASE
                WHEN description IN ('swinging_strike', 'swinging_strike_blocked', 'missed_bunt')
                THEN 1 ELSE 0
            END
        ) AS game_whiffs_induced,
        SUM(CASE WHEN zone IS NOT NULL AND zone NOT BETWEEN 1 AND 9 THEN 1 ELSE 0 END) AS game_out_of_zone_pitches,
        SUM(
            CASE
                WHEN zone IS NOT NULL
                  AND zone NOT BETWEEN 1 AND 9
                  AND description IN (
                    'swinging_strike',
                    'swinging_strike_blocked',
                    'foul',
                    'foul_tip',
                    'foul_bunt',
                    'hit_into_play',
                    'missed_bunt'
                  )
                THEN 1 ELSE 0
            END
        ) AS game_chases_induced
    FROM raw_statcast
    WHERE pitcher IS NOT NULL
      AND game_type = 'R'
    GROUP BY game_date, game_pk, pitcher
),
pitcher_game_advanced AS (
    SELECT
        p.game_date,
        p.game_pk,
        p.player_id,
        p.player_name,
        p.team,
        p.opponent,
        p.pitches_thrown,
        p.innings_appeared,
        p.batters_faced,
        p.at_bats_against,
        p.hits_allowed,
        p.home_runs_allowed,
        p.walks_allowed,
        p.strikeouts,
        p.hit_batters,
        p.sac_flies_allowed,
        p.total_bases_allowed,
        p.had_4_plus_strikeouts,
        p.had_5_plus_strikeouts,
        p.had_6_plus_strikeouts,
        p.had_7_plus_strikeouts,

        SUM(r.woba_value) AS game_woba_allowed_numerator,
        SUM(r.woba_denom) AS game_woba_allowed_denom,
        CASE
            WHEN SUM(CASE WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
            THEN SUM(
                CASE
                    WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                    THEN COALESCE(
                        r.estimated_ba_using_speedangle,
                        CASE WHEN r.events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                    )
                    ELSE 0.0
                END
            )::numeric / SUM(CASE WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
            ELSE NULL
        END AS game_xba_allowed,
        CASE
            WHEN SUM(CASE WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
            THEN SUM(
                CASE
                    WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                    THEN COALESCE(
                        r.estimated_slg_using_speedangle,
                        CASE
                            WHEN r.events = 'single' THEN 1.0
                            WHEN r.events = 'double' THEN 2.0
                            WHEN r.events = 'triple' THEN 3.0
                            WHEN r.events = 'home_run' THEN 4.0
                            ELSE 0.0
                        END
                    )
                    ELSE 0.0
                END
            )::numeric / SUM(CASE WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
            ELSE NULL
        END AS game_xslg_allowed,
        CASE
            WHEN SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0 END) > 0
            THEN SUM(CASE WHEN r.woba_denom > 0 THEN COALESCE(r.estimated_woba_using_speedangle, r.woba_value, 0.0) ELSE 0.0 END)::numeric
                 / SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0 END)
            ELSE NULL
        END AS game_xwoba_allowed,
        SUM(CASE WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS game_xstat_at_bats_allowed,
        SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0 END) AS game_xwoba_denom_allowed,
        AVG(r.launch_speed) AS game_avg_exit_velocity_allowed,
        AVG(r.launch_angle) AS game_avg_launch_angle_allowed,
        SUM(CASE WHEN r.launch_speed >= 95 THEN 1 ELSE 0 END) AS game_hard_hit_balls_allowed,
        SUM(CASE WHEN r.launch_speed_angle = 6 THEN 1 ELSE 0 END) AS game_barrels_allowed,
        SUM(CASE WHEN r.bb_type = 'line_drive' THEN 1 ELSE 0 END) AS game_line_drives_allowed,
        SUM(CASE WHEN r.bb_type = 'ground_ball' THEN 1 ELSE 0 END) AS game_ground_balls_allowed,
        SUM(CASE WHEN r.bb_type = 'fly_ball' THEN 1 ELSE 0 END) AS game_fly_balls_allowed,
        SUM(CASE WHEN r.bb_type = 'popup' THEN 1 ELSE 0 END) AS game_popups_allowed,
        COUNT(r.launch_speed) AS game_batted_balls_allowed
    FROM pitcher_game_view p
    LEFT JOIN raw_statcast r
        ON p.game_pk = r.game_pk
        AND p.player_id = r.pitcher
        AND r.events IS NOT NULL
        AND r.game_type = 'R'
    GROUP BY
        p.game_date,
        p.game_pk,
        p.player_id,
        p.player_name,
        p.team,
        p.opponent,
        p.pitches_thrown,
        p.innings_appeared,
        p.batters_faced,
        p.at_bats_against,
        p.hits_allowed,
        p.home_runs_allowed,
        p.walks_allowed,
        p.strikeouts,
        p.hit_batters,
        p.sac_flies_allowed,
        p.total_bases_allowed,
        p.had_4_plus_strikeouts,
        p.had_5_plus_strikeouts,
        p.had_6_plus_strikeouts,
        p.had_7_plus_strikeouts
),
pitcher_game_features AS (
    SELECT
        a.*,
        COALESCE(d.game_pitches_thrown, 0) AS game_pitches_tracked,
        COALESCE(d.game_swings_against, 0) AS game_swings_against,
        COALESCE(d.game_whiffs_induced, 0) AS game_whiffs_induced,
        COALESCE(d.game_out_of_zone_pitches, 0) AS game_out_of_zone_pitches,
        COALESCE(d.game_chases_induced, 0) AS game_chases_induced
    FROM pitcher_game_advanced a
    LEFT JOIN pitcher_game_discipline d
        ON a.game_pk = d.game_pk
        AND a.player_id = d.player_id
),
ordered_games AS (
    SELECT
        *,
        EXTRACT(YEAR FROM game_date::date)::int AS season_year,
        ROW_NUMBER() OVER (
            PARTITION BY player_id, EXTRACT(YEAR FROM game_date::date)::int
            ORDER BY game_date, game_pk
        ) AS pitcher_game_number
    FROM pitcher_game_features
),
rolling AS (
    SELECT
        *,

        COUNT(*) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS games_before,

        SUM(pitches_thrown) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_pitches_before,

        SUM(batters_faced) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_batters_faced_before,

        SUM(at_bats_against) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_at_bats_against_before,

        SUM(hits_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_hits_allowed_before,

        SUM(home_runs_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_home_runs_allowed_before,

        SUM(walks_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_walks_allowed_before,

        SUM(strikeouts) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_strikeouts_before,

        SUM(sac_flies_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_sac_flies_allowed_before,

        SUM(total_bases_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_total_bases_allowed_before,

        SUM(game_woba_allowed_numerator) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_woba_allowed_numerator_before,

        SUM(game_woba_allowed_denom) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_woba_allowed_denom_before,

        SUM(game_hard_hit_balls_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_hard_hit_balls_allowed_before,

        SUM(game_barrels_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_barrels_allowed_before,

        SUM(game_batted_balls_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_batted_balls_allowed_before,

        SUM(game_line_drives_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_line_drives_allowed_before,

        SUM(game_ground_balls_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_ground_balls_allowed_before,

        SUM(game_fly_balls_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_fly_balls_allowed_before,

        SUM(game_popups_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_popups_allowed_before,

        SUM(game_pitches_tracked) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_pitches_tracked_before,

        SUM(game_swings_against) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_swings_against_before,

        SUM(game_whiffs_induced) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_whiffs_induced_before,

        SUM(game_out_of_zone_pitches) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_out_of_zone_pitches_before,

        SUM(game_chases_induced) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_chases_induced_before,

        CASE
            WHEN SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xba_allowed * game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS season_xba_allowed_before,

        CASE
            WHEN SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xslg_allowed * game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS season_xslg_allowed_before,

        CASE
            WHEN SUM(game_xwoba_denom_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xwoba_allowed * game_xwoba_denom_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xwoba_denom_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS season_xwoba_allowed_before,

        AVG(game_avg_exit_velocity_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_avg_exit_velocity_allowed_before,

        AVG(game_avg_launch_angle_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_avg_launch_angle_allowed_before,

        AVG(pitches_thrown::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_pitches_avg,

        AVG(batters_faced::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_batters_faced_avg,

        AVG(strikeouts::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_strikeouts_avg,

        AVG(walks_allowed::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_walks_allowed_avg,

        AVG(hits_allowed::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_hits_allowed_avg,

        AVG(strikeouts::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING
        ) AS last_5_games_strikeouts_avg,

        AVG(had_5_plus_strikeouts::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING
        ) AS last_5_games_5_plus_k_rate,

        CASE
            WHEN SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xba_allowed * game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_xba_allowed,

        CASE
            WHEN SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xslg_allowed * game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_xslg_allowed,

        CASE
            WHEN SUM(game_xwoba_denom_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xwoba_allowed * game_xwoba_denom_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xwoba_denom_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_xwoba_allowed,

        CASE
            WHEN SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_hard_hit_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_hard_hit_rate_allowed,

        CASE
            WHEN SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_barrels_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_barrel_rate_allowed,

        CASE
            WHEN SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_line_drives_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_line_drive_rate_allowed,

        CASE
            WHEN SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_ground_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_ground_ball_rate_allowed,

        CASE
            WHEN SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_fly_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_fly_ball_rate_allowed,

        CASE
            WHEN SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_popups_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls_allowed) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_popup_rate_allowed,

        CASE
            WHEN SUM(game_out_of_zone_pitches) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_chases_induced) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_out_of_zone_pitches) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_chase_rate_allowed,

        CASE
            WHEN SUM(game_pitches_tracked) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_swings_against) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_pitches_tracked) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_swing_rate_allowed,

        CASE
            WHEN SUM(game_swings_against) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_whiffs_induced) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_swings_against) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_3_games_whiff_rate_allowed,

        AVG(game_avg_exit_velocity_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_avg_exit_velocity_allowed,

        AVG(game_avg_launch_angle_allowed) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_avg_launch_angle_allowed,

        AVG(
            CASE
                WHEN (at_bats_against - strikeouts - home_runs_allowed + sac_flies_allowed) > 0
                THEN (hits_allowed - home_runs_allowed)::numeric
                     / (at_bats_against - strikeouts - home_runs_allowed + sac_flies_allowed)
                ELSE NULL
            END
        ) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING
        ) AS last_3_games_babip_allowed,

        AVG(
            CASE
                WHEN (at_bats_against - strikeouts - home_runs_allowed + sac_flies_allowed) > 0
                THEN (hits_allowed - home_runs_allowed)::numeric
                     / (at_bats_against - strikeouts - home_runs_allowed + sac_flies_allowed)
                ELSE NULL
            END
        ) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING
        ) AS last_5_games_babip_allowed
    FROM ordered_games
)
SELECT
    game_date,
    game_pk,
    player_id,
    player_name,
    team,
    opponent,
    pitcher_game_number,
    games_before,

    COALESCE(season_pitches_before, 0) AS season_pitches_before,
    COALESCE(season_batters_faced_before, 0) AS season_batters_faced_before,
    COALESCE(season_at_bats_against_before, 0) AS season_at_bats_against_before,
    COALESCE(season_hits_allowed_before, 0) AS season_hits_allowed_before,
    COALESCE(season_home_runs_allowed_before, 0) AS season_home_runs_allowed_before,
    COALESCE(season_walks_allowed_before, 0) AS season_walks_allowed_before,
    COALESCE(season_strikeouts_before, 0) AS season_strikeouts_before,
    COALESCE(season_sac_flies_allowed_before, 0) AS season_sac_flies_allowed_before,
    COALESCE(season_total_bases_allowed_before, 0) AS season_total_bases_allowed_before,
    COALESCE(season_woba_allowed_numerator_before, 0) AS season_woba_allowed_numerator_before,
    COALESCE(season_woba_allowed_denom_before, 0) AS season_woba_allowed_denom_before,
    COALESCE(season_hard_hit_balls_allowed_before, 0) AS season_hard_hit_balls_allowed_before,
    COALESCE(season_barrels_allowed_before, 0) AS season_barrels_allowed_before,
    COALESCE(season_batted_balls_allowed_before, 0) AS season_batted_balls_allowed_before,
    COALESCE(season_line_drives_allowed_before, 0) AS season_line_drives_allowed_before,
    COALESCE(season_ground_balls_allowed_before, 0) AS season_ground_balls_allowed_before,
    COALESCE(season_fly_balls_allowed_before, 0) AS season_fly_balls_allowed_before,
    COALESCE(season_popups_allowed_before, 0) AS season_popups_allowed_before,
    COALESCE(season_pitches_tracked_before, 0) AS season_pitches_tracked_before,
    COALESCE(season_swings_against_before, 0) AS season_swings_against_before,
    COALESCE(season_whiffs_induced_before, 0) AS season_whiffs_induced_before,
    COALESCE(season_out_of_zone_pitches_before, 0) AS season_out_of_zone_pitches_before,
    COALESCE(season_chases_induced_before, 0) AS season_chases_induced_before,

    CASE
        WHEN season_batters_faced_before > 0
        THEN season_strikeouts_before::numeric / season_batters_faced_before
        ELSE NULL
    END AS season_k_rate_before,

    CASE
        WHEN season_batters_faced_before > 0
        THEN season_walks_allowed_before::numeric / season_batters_faced_before
        ELSE NULL
    END AS season_walk_rate_before,

    CASE
        WHEN season_at_bats_against_before > 0
        THEN season_hits_allowed_before::numeric / season_at_bats_against_before
        ELSE NULL
    END AS season_batting_avg_allowed_before,

    CASE
        WHEN (season_at_bats_against_before - season_strikeouts_before - season_home_runs_allowed_before + season_sac_flies_allowed_before) > 0
        THEN (season_hits_allowed_before - season_home_runs_allowed_before)::numeric
             / (season_at_bats_against_before - season_strikeouts_before - season_home_runs_allowed_before + season_sac_flies_allowed_before)
        ELSE NULL
    END AS season_babip_allowed_before,

    CASE
        WHEN season_woba_allowed_denom_before > 0
        THEN season_woba_allowed_numerator_before::numeric / season_woba_allowed_denom_before
        ELSE NULL
    END AS season_woba_allowed_before,

    season_xba_allowed_before,
    season_xslg_allowed_before,
    season_xwoba_allowed_before,

    CASE
        WHEN season_batted_balls_allowed_before > 0
        THEN season_hard_hit_balls_allowed_before::numeric / season_batted_balls_allowed_before
        ELSE NULL
    END AS season_hard_hit_rate_allowed_before,

    CASE
        WHEN season_batted_balls_allowed_before > 0
        THEN season_barrels_allowed_before::numeric / season_batted_balls_allowed_before
        ELSE NULL
    END AS season_barrel_rate_allowed_before,

    CASE
        WHEN season_batted_balls_allowed_before > 0
        THEN season_line_drives_allowed_before::numeric / season_batted_balls_allowed_before
        ELSE NULL
    END AS season_line_drive_rate_allowed_before,

    CASE
        WHEN season_batted_balls_allowed_before > 0
        THEN season_ground_balls_allowed_before::numeric / season_batted_balls_allowed_before
        ELSE NULL
    END AS season_ground_ball_rate_allowed_before,

    CASE
        WHEN season_batted_balls_allowed_before > 0
        THEN season_fly_balls_allowed_before::numeric / season_batted_balls_allowed_before
        ELSE NULL
    END AS season_fly_ball_rate_allowed_before,

    CASE
        WHEN season_batted_balls_allowed_before > 0
        THEN season_popups_allowed_before::numeric / season_batted_balls_allowed_before
        ELSE NULL
    END AS season_popup_rate_allowed_before,

    CASE
        WHEN season_out_of_zone_pitches_before > 0
        THEN season_chases_induced_before::numeric / season_out_of_zone_pitches_before
        ELSE NULL
    END AS season_chase_rate_allowed_before,

    CASE
        WHEN season_pitches_tracked_before > 0
        THEN season_swings_against_before::numeric / season_pitches_tracked_before
        ELSE NULL
    END AS season_swing_rate_allowed_before,

    CASE
        WHEN season_swings_against_before > 0
        THEN season_whiffs_induced_before::numeric / season_swings_against_before
        ELSE NULL
    END AS season_whiff_rate_allowed_before,

    season_avg_exit_velocity_allowed_before,
    season_avg_launch_angle_allowed_before,

    CASE
        WHEN season_batters_faced_before > 0
        THEN season_total_bases_allowed_before::numeric / season_batters_faced_before
        ELSE NULL
    END AS season_total_bases_allowed_per_batter_before,

    CASE
        WHEN games_before > 0
        THEN season_pitches_before::numeric / games_before
        ELSE NULL
    END AS season_pitches_per_game_before,

    CASE
        WHEN games_before > 0
        THEN season_strikeouts_before::numeric / games_before
        ELSE NULL
    END AS season_strikeouts_per_game_before,

    CASE
        WHEN games_before > 0
        THEN season_hits_allowed_before::numeric / games_before
        ELSE NULL
    END AS season_hits_allowed_per_game_before,

    CASE
        WHEN games_before > 0
        THEN season_walks_allowed_before::numeric / games_before
        ELSE NULL
    END AS season_walks_allowed_per_game_before,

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
    last_5_games_babip_allowed,

    strikeouts AS target_strikeouts,
    had_4_plus_strikeouts AS target_had_4_plus_strikeouts,
    had_5_plus_strikeouts AS target_had_5_plus_strikeouts,
    had_6_plus_strikeouts AS target_had_6_plus_strikeouts,
    had_7_plus_strikeouts AS target_had_7_plus_strikeouts
FROM rolling;

CREATE INDEX IF NOT EXISTS idx_pitcher_rolling_features_date
ON pitcher_rolling_features (game_date);

CREATE INDEX IF NOT EXISTS idx_pitcher_rolling_features_player
ON pitcher_rolling_features (player_id);

CREATE INDEX IF NOT EXISTS idx_pitcher_rolling_features_game
ON pitcher_rolling_features (game_pk);
"""

index_sql = """
CREATE INDEX IF NOT EXISTS idx_pitcher_rolling_features_date
ON pitcher_rolling_features (game_date);

CREATE INDEX IF NOT EXISTS idx_pitcher_rolling_features_player
ON pitcher_rolling_features (player_id);

CREATE INDEX IF NOT EXISTS idx_pitcher_rolling_features_game
ON pitcher_rolling_features (game_pk);
"""


def staged_create_sql() -> str:
    index_marker = f"CREATE INDEX IF NOT EXISTS idx_{TARGET_TABLE}_date"
    table_sql, marker, _ = create_table_sql.partition(index_marker)
    if not marker:
        raise RuntimeError(f"Could not split index SQL for {TARGET_TABLE}.")
    return (
        table_sql
        .replace(f"DROP TABLE IF EXISTS {TARGET_TABLE};", f"DROP TABLE IF EXISTS {STAGING_TABLE};")
        .replace(f"CREATE TABLE {TARGET_TABLE} AS", f"CREATE TABLE {STAGING_TABLE} AS")
    )


swap_sql = f"""
DROP TABLE IF EXISTS {OLD_TABLE};
ALTER TABLE IF EXISTS {TARGET_TABLE} RENAME TO {OLD_TABLE};
ALTER TABLE {STAGING_TABLE} RENAME TO {TARGET_TABLE};
DROP TABLE IF EXISTS {OLD_TABLE};
"""


with engine.begin() as conn:
    conn.execute(text(staged_create_sql()))
    conn.execute(text(swap_sql))
    conn.execute(text(index_sql))

print("Created pitcher_rolling_features table.")
