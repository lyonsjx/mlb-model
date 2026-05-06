from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


TARGET_TABLE = "batter_rolling_features"
STAGING_TABLE = f"{TARGET_TABLE}__rebuild"
OLD_TABLE = f"{TARGET_TABLE}__old"

create_table_sql = """
DROP TABLE IF EXISTS batter_rolling_features;

CREATE TABLE batter_rolling_features AS
WITH batter_game_discipline AS (
    SELECT
        game_date,
        game_pk,
        batter AS player_id,
        COUNT(*) AS game_pitches_seen,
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
        ) AS game_swings,
        SUM(
            CASE
                WHEN description IN ('swinging_strike', 'swinging_strike_blocked', 'missed_bunt')
                THEN 1 ELSE 0
            END
        ) AS game_whiffs,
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
        ) AS game_chases
    FROM raw_statcast
    WHERE batter IS NOT NULL
      AND game_type = 'R'
    GROUP BY game_date, game_pk, batter
),
batter_game_advanced AS (
    SELECT
        b.game_date,
        b.game_pk,
        b.player_id,
        b.full_name,
        b.team,
        b.opponent,
        b.plate_appearances,
        b.at_bats,
        b.hits,
        b.home_runs,
        b.walks,
        b.strikeouts,
        b.total_bases,
        b.target_had_hit,

        SUM(r.woba_value) AS game_woba_numerator,
        SUM(r.woba_denom) AS game_woba_denom,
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
        END AS game_xba,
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
        END AS game_xslg,
        CASE
            WHEN SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0 END) > 0
            THEN SUM(CASE WHEN r.woba_denom > 0 THEN COALESCE(r.estimated_woba_using_speedangle, r.woba_value, 0.0) ELSE 0.0 END)::numeric
                 / SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0 END)
            ELSE NULL
        END AS game_xwoba,
        SUM(CASE WHEN r.events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS game_xstat_at_bats,
        SUM(CASE WHEN r.woba_denom > 0 THEN r.woba_denom ELSE 0 END) AS game_xwoba_denom,
        AVG(r.launch_speed) AS game_avg_exit_velocity,
        AVG(r.launch_angle) AS game_avg_launch_angle,
        SUM(CASE WHEN r.launch_speed >= 95 THEN 1 ELSE 0 END) AS game_hard_hit_balls,
        SUM(CASE WHEN r.launch_speed_angle = 6 THEN 1 ELSE 0 END) AS game_barrels,
        SUM(CASE WHEN r.bb_type = 'line_drive' THEN 1 ELSE 0 END) AS game_line_drives,
        SUM(CASE WHEN r.bb_type = 'ground_ball' THEN 1 ELSE 0 END) AS game_ground_balls,
        SUM(CASE WHEN r.bb_type = 'fly_ball' THEN 1 ELSE 0 END) AS game_fly_balls,
        SUM(CASE WHEN r.bb_type = 'popup' THEN 1 ELSE 0 END) AS game_popups,
        SUM(CASE WHEN r.events = 'sac_fly' THEN 1 ELSE 0 END) AS game_sac_flies,
        COUNT(r.launch_speed) AS game_batted_balls
    FROM batter_hit_training b
    LEFT JOIN raw_statcast r
        ON b.game_pk = r.game_pk
        AND b.player_id = r.batter
        AND r.events IS NOT NULL
        AND r.game_type = 'R'
    GROUP BY
        b.game_date,
        b.game_pk,
        b.player_id,
        b.full_name,
        b.team,
        b.opponent,
        b.plate_appearances,
        b.at_bats,
        b.hits,
        b.home_runs,
        b.walks,
        b.strikeouts,
        b.total_bases,
        b.target_had_hit
),
batter_game_features AS (
    SELECT
        a.*,
        COALESCE(d.game_pitches_seen, 0) AS game_pitches_seen,
        COALESCE(d.game_swings, 0) AS game_swings,
        COALESCE(d.game_whiffs, 0) AS game_whiffs,
        COALESCE(d.game_out_of_zone_pitches, 0) AS game_out_of_zone_pitches,
        COALESCE(d.game_chases, 0) AS game_chases
    FROM batter_game_advanced a
    LEFT JOIN batter_game_discipline d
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
        ) AS player_game_number
    FROM batter_game_features
),
rolling AS (
    SELECT
        *,

        COUNT(*) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS games_before,

        SUM(at_bats) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_at_bats_before,

        SUM(hits) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_hits_before,

        SUM(home_runs) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_home_runs_before,

        SUM(walks) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_walks_before,

        SUM(strikeouts) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_strikeouts_before,

        SUM(total_bases) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_total_bases_before,

        SUM(plate_appearances) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_plate_appearances_before,

        SUM(game_sac_flies) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_sac_flies_before,

        SUM(game_woba_numerator) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_woba_numerator_before,

        SUM(game_woba_denom) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_woba_denom_before,

        SUM(game_hard_hit_balls) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_hard_hit_balls_before,

        SUM(game_barrels) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_barrels_before,

        SUM(game_batted_balls) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_batted_balls_before,

        SUM(game_line_drives) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_line_drives_before,

        SUM(game_ground_balls) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_ground_balls_before,

        SUM(game_fly_balls) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_fly_balls_before,

        SUM(game_popups) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_popups_before,

        SUM(game_pitches_seen) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_pitches_seen_before,

        SUM(game_swings) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_swings_before,

        SUM(game_whiffs) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_whiffs_before,

        SUM(game_out_of_zone_pitches) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_out_of_zone_pitches_before,

        SUM(game_chases) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_chases_before,

        CASE
            WHEN SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xba * game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS season_xba_before,

        CASE
            WHEN SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xslg * game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS season_xslg_before,

        CASE
            WHEN SUM(game_xwoba_denom) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xwoba * game_xwoba_denom) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xwoba_denom) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS season_xwoba_before,

        AVG(game_avg_exit_velocity) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_avg_exit_velocity_before,

        AVG(game_avg_launch_angle) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_avg_launch_angle_before,

        AVG(target_had_hit::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_hit_rate,

        AVG(target_had_hit::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 14 PRECEDING AND 1 PRECEDING
        ) AS last_14_games_hit_rate,

        AVG(total_bases::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_total_bases_avg,

        AVG(strikeouts::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_strikeouts_avg,

        AVG(walks::numeric) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_walks_avg,

        CASE
            WHEN SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xba * game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_xba,

        CASE
            WHEN SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xslg * game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xstat_at_bats) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_xslg,

        CASE
            WHEN SUM(game_xwoba_denom) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_xwoba * game_xwoba_denom) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_xwoba_denom) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_xwoba,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_hard_hit_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_hard_hit_rate,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_barrels) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_barrel_rate,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_line_drives) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_line_drive_rate,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_ground_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_ground_ball_rate,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_fly_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_fly_ball_rate,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_popups) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_popup_rate,

        CASE
            WHEN SUM(plate_appearances) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(strikeouts) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(plate_appearances) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_k_rate,

        CASE
            WHEN SUM(plate_appearances) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(walks) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(plate_appearances) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_walk_rate,

        CASE
            WHEN SUM(at_bats - strikeouts - home_runs + game_sac_flies) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(hits - home_runs) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(at_bats - strikeouts - home_runs + game_sac_flies) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_babip,

        CASE
            WHEN SUM(game_out_of_zone_pitches) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_chases) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_out_of_zone_pitches) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_chase_rate,

        CASE
            WHEN SUM(game_pitches_seen) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_swings) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_pitches_seen) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_swing_rate,

        CASE
            WHEN SUM(game_swings) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_whiffs) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_swings) OVER (
                PARTITION BY player_id, season_year
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_whiff_rate,

        AVG(game_avg_exit_velocity) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_avg_exit_velocity,

        AVG(game_avg_launch_angle) OVER (
            PARTITION BY player_id, season_year
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_avg_launch_angle
    FROM ordered_games
)
SELECT
    game_date,
    game_pk,
    player_id,
    full_name,
    team,
    opponent,
    player_game_number,
    games_before,

    COALESCE(season_at_bats_before, 0) AS season_at_bats_before,
    COALESCE(season_hits_before, 0) AS season_hits_before,
    COALESCE(season_home_runs_before, 0) AS season_home_runs_before,
    COALESCE(season_walks_before, 0) AS season_walks_before,
    COALESCE(season_strikeouts_before, 0) AS season_strikeouts_before,
    COALESCE(season_total_bases_before, 0) AS season_total_bases_before,
    COALESCE(season_plate_appearances_before, 0) AS season_plate_appearances_before,
    COALESCE(season_sac_flies_before, 0) AS season_sac_flies_before,
    COALESCE(season_woba_numerator_before, 0) AS season_woba_numerator_before,
    COALESCE(season_woba_denom_before, 0) AS season_woba_denom_before,
    COALESCE(season_hard_hit_balls_before, 0) AS season_hard_hit_balls_before,
    COALESCE(season_barrels_before, 0) AS season_barrels_before,
    COALESCE(season_batted_balls_before, 0) AS season_batted_balls_before,
    COALESCE(season_line_drives_before, 0) AS season_line_drives_before,
    COALESCE(season_ground_balls_before, 0) AS season_ground_balls_before,
    COALESCE(season_fly_balls_before, 0) AS season_fly_balls_before,
    COALESCE(season_popups_before, 0) AS season_popups_before,
    COALESCE(season_pitches_seen_before, 0) AS season_pitches_seen_before,
    COALESCE(season_swings_before, 0) AS season_swings_before,
    COALESCE(season_whiffs_before, 0) AS season_whiffs_before,
    COALESCE(season_out_of_zone_pitches_before, 0) AS season_out_of_zone_pitches_before,
    COALESCE(season_chases_before, 0) AS season_chases_before,

    CASE
        WHEN season_at_bats_before > 0
        THEN season_hits_before::numeric / season_at_bats_before
        ELSE NULL
    END AS season_batting_avg_before,

    CASE
        WHEN season_woba_denom_before > 0
        THEN season_woba_numerator_before::numeric / season_woba_denom_before
        ELSE NULL
    END AS season_woba_before,

    CASE
        WHEN (season_at_bats_before - season_strikeouts_before - season_home_runs_before + season_sac_flies_before) > 0
        THEN (season_hits_before - season_home_runs_before)::numeric
             / (season_at_bats_before - season_strikeouts_before - season_home_runs_before + season_sac_flies_before)
        ELSE NULL
    END AS season_babip_before,

    CASE
        WHEN season_plate_appearances_before > 0
        THEN season_strikeouts_before::numeric / season_plate_appearances_before
        ELSE NULL
    END AS season_k_rate_before,

    CASE
        WHEN season_plate_appearances_before > 0
        THEN season_walks_before::numeric / season_plate_appearances_before
        ELSE NULL
    END AS season_walk_rate_before,

    season_xba_before,
    season_xslg_before,
    season_xwoba_before,

    CASE
        WHEN season_batted_balls_before > 0
        THEN season_hard_hit_balls_before::numeric / season_batted_balls_before
        ELSE NULL
    END AS season_hard_hit_rate_before,

    CASE
        WHEN season_batted_balls_before > 0
        THEN season_barrels_before::numeric / season_batted_balls_before
        ELSE NULL
    END AS season_barrel_rate_before,

    CASE
        WHEN season_batted_balls_before > 0
        THEN season_line_drives_before::numeric / season_batted_balls_before
        ELSE NULL
    END AS season_line_drive_rate_before,

    CASE
        WHEN season_batted_balls_before > 0
        THEN season_ground_balls_before::numeric / season_batted_balls_before
        ELSE NULL
    END AS season_ground_ball_rate_before,

    CASE
        WHEN season_batted_balls_before > 0
        THEN season_fly_balls_before::numeric / season_batted_balls_before
        ELSE NULL
    END AS season_fly_ball_rate_before,

    CASE
        WHEN season_batted_balls_before > 0
        THEN season_popups_before::numeric / season_batted_balls_before
        ELSE NULL
    END AS season_popup_rate_before,

    CASE
        WHEN season_out_of_zone_pitches_before > 0
        THEN season_chases_before::numeric / season_out_of_zone_pitches_before
        ELSE NULL
    END AS season_chase_rate_before,

    CASE
        WHEN season_pitches_seen_before > 0
        THEN season_swings_before::numeric / season_pitches_seen_before
        ELSE NULL
    END AS season_swing_rate_before,

    CASE
        WHEN season_swings_before > 0
        THEN season_whiffs_before::numeric / season_swings_before
        ELSE NULL
    END AS season_whiff_rate_before,

    season_avg_exit_velocity_before,
    season_avg_launch_angle_before,

    CASE
        WHEN games_before > 0
        THEN season_total_bases_before::numeric / games_before
        ELSE NULL
    END AS season_total_bases_per_game_before,

    CASE
        WHEN games_before > 0
        THEN season_home_runs_before::numeric / games_before
        ELSE NULL
    END AS season_home_runs_per_game_before,

    CASE
        WHEN games_before > 0
        THEN season_walks_before::numeric / games_before
        ELSE NULL
    END AS season_walks_per_game_before,

    CASE
        WHEN games_before > 0
        THEN season_strikeouts_before::numeric / games_before
        ELSE NULL
    END AS season_strikeouts_per_game_before,

    last_7_games_hit_rate,
    last_14_games_hit_rate,
    last_7_games_total_bases_avg,
    last_7_games_strikeouts_avg,
    last_7_games_walks_avg,
    last_7_games_xba,
    last_7_games_xslg,
    last_7_games_xwoba,
    last_7_games_hard_hit_rate,
    last_7_games_barrel_rate,
    last_7_games_line_drive_rate,
    last_7_games_ground_ball_rate,
    last_7_games_fly_ball_rate,
    last_7_games_popup_rate,
    last_7_games_k_rate,
    last_7_games_walk_rate,
    last_7_games_babip,
    last_7_games_chase_rate,
    last_7_games_swing_rate,
    last_7_games_whiff_rate,
    last_7_games_avg_exit_velocity,
    last_7_games_avg_launch_angle,

    target_had_hit
FROM rolling;

CREATE INDEX IF NOT EXISTS idx_batter_rolling_features_date
ON batter_rolling_features (game_date);

CREATE INDEX IF NOT EXISTS idx_batter_rolling_features_player
ON batter_rolling_features (player_id);

CREATE INDEX IF NOT EXISTS idx_batter_rolling_features_game
ON batter_rolling_features (game_pk);
"""

index_sql = """
CREATE INDEX IF NOT EXISTS idx_batter_rolling_features_date
ON batter_rolling_features (game_date);

CREATE INDEX IF NOT EXISTS idx_batter_rolling_features_player
ON batter_rolling_features (player_id);

CREATE INDEX IF NOT EXISTS idx_batter_rolling_features_game
ON batter_rolling_features (game_pk);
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

print("Created batter_rolling_features table.")
