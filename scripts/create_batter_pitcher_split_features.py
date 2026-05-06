

from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_table_sql = """
DROP TABLE IF EXISTS batter_pitcher_split_features;

CREATE TABLE batter_pitcher_split_features AS
WITH batter_pa AS (
    SELECT
        game_date,
        game_pk,
        batter AS batter_id,
        stand AS batter_stand,
        p_throws AS pitcher_throws,
        events,
        woba_value,
        woba_denom,
        estimated_ba_using_speedangle,
        estimated_slg_using_speedangle,
        estimated_woba_using_speedangle,
        bb_type,
        launch_speed,
        launch_angle,
        launch_speed_angle
    FROM raw_statcast
    WHERE batter IS NOT NULL
      AND events IS NOT NULL
      AND game_type = 'R'
),
batter_game_splits AS (
    SELECT
        game_date,
        game_pk,
        batter_id,
        pitcher_throws,
        MAX(batter_stand) AS batter_stand,
        COUNT(*) AS plate_appearances,
        SUM(
            CASE
                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                THEN 1 ELSE 0
            END
        ) AS at_bats,
        SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) AS hits,
        SUM(CASE WHEN events = 'home_run' THEN 1 ELSE 0 END) AS home_runs,
        SUM(CASE WHEN events IN ('walk', 'intent_walk') THEN 1 ELSE 0 END) AS walks,
        SUM(CASE WHEN events = 'strikeout' THEN 1 ELSE 0 END) AS strikeouts,
        SUM(
            CASE
                WHEN events = 'single' THEN 1
                WHEN events = 'double' THEN 2
                WHEN events = 'triple' THEN 3
                WHEN events = 'home_run' THEN 4
                ELSE 0
            END
        ) AS total_bases,
        SUM(woba_value) AS woba_numerator,
        SUM(woba_denom) AS woba_denom,
        CASE
            WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
            THEN SUM(
                CASE
                    WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                    THEN COALESCE(
                        estimated_ba_using_speedangle,
                        CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                    )
                    ELSE 0.0
                END
            )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
            ELSE NULL
        END AS xba,
        CASE
            WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
            THEN SUM(
                CASE
                    WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                    THEN COALESCE(
                        estimated_slg_using_speedangle,
                        CASE
                            WHEN events = 'single' THEN 1.0
                            WHEN events = 'double' THEN 2.0
                            WHEN events = 'triple' THEN 3.0
                            WHEN events = 'home_run' THEN 4.0
                            ELSE 0.0
                        END
                    )
                    ELSE 0.0
                END
            )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
            ELSE NULL
        END AS xslg,
        CASE
            WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
            THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                 / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
            ELSE NULL
        END AS xwoba,
        SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS xstat_at_bats,
        SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) AS xwoba_denom,
        AVG(launch_speed) AS avg_exit_velocity,
        AVG(launch_angle) AS avg_launch_angle,
        SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END) AS hard_hit_balls,
        SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END) AS barrels,
        SUM(CASE WHEN bb_type = 'line_drive' THEN 1 ELSE 0 END) AS line_drives,
        SUM(CASE WHEN bb_type = 'ground_ball' THEN 1 ELSE 0 END) AS ground_balls,
        SUM(CASE WHEN bb_type = 'fly_ball' THEN 1 ELSE 0 END) AS fly_balls,
        SUM(CASE WHEN bb_type = 'popup' THEN 1 ELSE 0 END) AS popups,
        COUNT(launch_speed) AS batted_balls
    FROM batter_pa
    GROUP BY
        game_date,
        game_pk,
        batter_id,
        pitcher_throws
),
batter_split_rolling AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_games_before,
        SUM(at_bats) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_at_bats_before,
        SUM(hits) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_hits_before,
        SUM(home_runs) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_home_runs_before,
        SUM(walks) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_walks_before,
        SUM(strikeouts) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_strikeouts_before,
        SUM(total_bases) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_total_bases_before,
        SUM(woba_numerator) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_woba_numerator_before,
        SUM(woba_denom) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_woba_denom_before,
        SUM(hard_hit_balls) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_hard_hit_balls_before,
        SUM(barrels) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_barrels_before,
        SUM(batted_balls) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_batted_balls_before,
        SUM(line_drives) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_line_drives_before,
        SUM(ground_balls) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_ground_balls_before,
        SUM(fly_balls) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_fly_balls_before,
        SUM(popups) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_popups_before,
        CASE
            WHEN SUM(xstat_at_bats) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(xba * xstat_at_bats) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(xstat_at_bats) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS batter_split_xba_before,
        CASE
            WHEN SUM(xstat_at_bats) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(xslg * xstat_at_bats) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(xstat_at_bats) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS batter_split_xslg_before,
        CASE
            WHEN SUM(xwoba_denom) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(xwoba * xwoba_denom) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(xwoba_denom) OVER (
                PARTITION BY batter_id, pitcher_throws
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS batter_split_xwoba_before,
        AVG(avg_exit_velocity) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_avg_exit_velocity_before,
        AVG(avg_launch_angle) OVER (
            PARTITION BY batter_id, pitcher_throws
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS batter_split_avg_launch_angle_before
    FROM batter_game_splits
),
pitcher_pa AS (
    SELECT
        game_date,
        game_pk,
        pitcher AS pitcher_id,
        p_throws AS pitcher_throws,
        stand AS batter_stand,
        events,
        woba_value,
        woba_denom,
        estimated_ba_using_speedangle,
        estimated_slg_using_speedangle,
        estimated_woba_using_speedangle,
        bb_type,
        launch_speed,
        launch_angle,
        launch_speed_angle
    FROM raw_statcast
    WHERE pitcher IS NOT NULL
      AND events IS NOT NULL
      AND game_type = 'R'
),
pitcher_game_splits AS (
    SELECT
        game_date,
        game_pk,
        pitcher_id,
        batter_stand,
        MAX(pitcher_throws) AS pitcher_throws,
        COUNT(*) AS batters_faced,
        SUM(
            CASE
                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                THEN 1 ELSE 0
            END
        ) AS at_bats_against,
        SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) AS hits_allowed,
        SUM(CASE WHEN events = 'home_run' THEN 1 ELSE 0 END) AS home_runs_allowed,
        SUM(CASE WHEN events IN ('walk', 'intent_walk') THEN 1 ELSE 0 END) AS walks_allowed,
        SUM(CASE WHEN events = 'strikeout' THEN 1 ELSE 0 END) AS strikeouts,
        SUM(CASE WHEN events = 'sac_fly' THEN 1 ELSE 0 END) AS sac_flies_allowed,
        SUM(
            CASE
                WHEN events = 'single' THEN 1
                WHEN events = 'double' THEN 2
                WHEN events = 'triple' THEN 3
                WHEN events = 'home_run' THEN 4
                ELSE 0
            END
        ) AS total_bases_allowed,
        SUM(woba_value) AS woba_allowed_numerator,
        SUM(woba_denom) AS woba_allowed_denom,
        CASE
            WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
            THEN SUM(
                CASE
                    WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                    THEN COALESCE(
                        estimated_ba_using_speedangle,
                        CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                    )
                    ELSE 0.0
                END
            )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
            ELSE NULL
        END AS xba_allowed,
        CASE
            WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
            THEN SUM(
                CASE
                    WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                    THEN COALESCE(
                        estimated_slg_using_speedangle,
                        CASE
                            WHEN events = 'single' THEN 1.0
                            WHEN events = 'double' THEN 2.0
                            WHEN events = 'triple' THEN 3.0
                            WHEN events = 'home_run' THEN 4.0
                            ELSE 0.0
                        END
                    )
                    ELSE 0.0
                END
            )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
            ELSE NULL
        END AS xslg_allowed,
        CASE
            WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
            THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                 / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
            ELSE NULL
        END AS xwoba_allowed,
        SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS xstat_at_bats_allowed,
        SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) AS xwoba_denom_allowed,
        AVG(launch_speed) AS avg_exit_velocity_allowed,
        AVG(launch_angle) AS avg_launch_angle_allowed,
        SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END) AS hard_hit_balls_allowed,
        SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END) AS barrels_allowed,
        SUM(CASE WHEN bb_type = 'line_drive' THEN 1 ELSE 0 END) AS line_drives_allowed,
        SUM(CASE WHEN bb_type = 'ground_ball' THEN 1 ELSE 0 END) AS ground_balls_allowed,
        SUM(CASE WHEN bb_type = 'fly_ball' THEN 1 ELSE 0 END) AS fly_balls_allowed,
        SUM(CASE WHEN bb_type = 'popup' THEN 1 ELSE 0 END) AS popups_allowed,
        COUNT(launch_speed) AS batted_balls_allowed
    FROM pitcher_pa
    GROUP BY
        game_date,
        game_pk,
        pitcher_id,
        batter_stand
),
pitcher_split_rolling AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_games_before,
        SUM(batters_faced) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_batters_faced_before,
        SUM(at_bats_against) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_at_bats_against_before,
        SUM(hits_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_hits_allowed_before,
        SUM(home_runs_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_home_runs_allowed_before,
        SUM(walks_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_walks_allowed_before,
        SUM(strikeouts) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_strikeouts_before,
        SUM(sac_flies_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_sac_flies_allowed_before,
        SUM(total_bases_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_total_bases_allowed_before,
        SUM(woba_allowed_numerator) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_woba_allowed_numerator_before,
        SUM(woba_allowed_denom) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_woba_allowed_denom_before,
        SUM(hard_hit_balls_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_hard_hit_balls_allowed_before,
        SUM(barrels_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_barrels_allowed_before,
        SUM(batted_balls_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_batted_balls_allowed_before,
        SUM(line_drives_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_line_drives_allowed_before,
        SUM(ground_balls_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_ground_balls_allowed_before,
        SUM(fly_balls_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_fly_balls_allowed_before,
        SUM(popups_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_popups_allowed_before,
        CASE
            WHEN SUM(xstat_at_bats_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(xba_allowed * xstat_at_bats_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(xstat_at_bats_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS pitcher_split_xba_allowed_before,
        CASE
            WHEN SUM(xstat_at_bats_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(xslg_allowed * xstat_at_bats_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(xstat_at_bats_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS pitcher_split_xslg_allowed_before,
        CASE
            WHEN SUM(xwoba_denom_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(xwoba_allowed * xwoba_denom_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )::numeric / SUM(xwoba_denom_allowed) OVER (
                PARTITION BY pitcher_id, batter_stand
                ORDER BY game_date, game_pk
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS pitcher_split_xwoba_allowed_before,
        AVG(avg_exit_velocity_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_avg_exit_velocity_allowed_before,
        AVG(avg_launch_angle_allowed) OVER (
            PARTITION BY pitcher_id, batter_stand
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS pitcher_split_avg_launch_angle_allowed_before
    FROM pitcher_game_splits
)
SELECT
    m.game_date,
    m.game_pk,
    m.batter_id,
    m.batter_name,
    m.team,
    m.opponent,
    m.opposing_starting_pitcher_id,
    m.opposing_starting_pitcher_name,
    m.batter_stand,
    m.matchup_batter_stand,
    m.opposing_starting_pitcher_throws,

    COALESCE(b.batter_split_games_before, 0) AS batter_split_games_before,
    COALESCE(b.batter_split_at_bats_before, 0) AS batter_split_at_bats_before,
    COALESCE(b.batter_split_hits_before, 0) AS batter_split_hits_before,
    COALESCE(b.batter_split_home_runs_before, 0) AS batter_split_home_runs_before,
    COALESCE(b.batter_split_walks_before, 0) AS batter_split_walks_before,
    COALESCE(b.batter_split_strikeouts_before, 0) AS batter_split_strikeouts_before,
    COALESCE(b.batter_split_total_bases_before, 0) AS batter_split_total_bases_before,
    COALESCE(b.batter_split_woba_numerator_before, 0) AS batter_split_woba_numerator_before,
    COALESCE(b.batter_split_woba_denom_before, 0) AS batter_split_woba_denom_before,
    COALESCE(b.batter_split_hard_hit_balls_before, 0) AS batter_split_hard_hit_balls_before,
    COALESCE(b.batter_split_barrels_before, 0) AS batter_split_barrels_before,
    COALESCE(b.batter_split_batted_balls_before, 0) AS batter_split_batted_balls_before,
    COALESCE(b.batter_split_line_drives_before, 0) AS batter_split_line_drives_before,
    COALESCE(b.batter_split_ground_balls_before, 0) AS batter_split_ground_balls_before,
    COALESCE(b.batter_split_fly_balls_before, 0) AS batter_split_fly_balls_before,
    COALESCE(b.batter_split_popups_before, 0) AS batter_split_popups_before,
    CASE
        WHEN b.batter_split_at_bats_before > 0
        THEN b.batter_split_hits_before::numeric / b.batter_split_at_bats_before
        ELSE NULL
    END AS batter_split_batting_avg_before,
    CASE
        WHEN b.batter_split_woba_denom_before > 0
        THEN b.batter_split_woba_numerator_before::numeric / b.batter_split_woba_denom_before
        ELSE NULL
    END AS batter_split_woba_before,
    b.batter_split_xba_before,
    b.batter_split_xslg_before,
    b.batter_split_xwoba_before,
    CASE
        WHEN b.batter_split_batted_balls_before > 0
        THEN b.batter_split_hard_hit_balls_before::numeric / b.batter_split_batted_balls_before
        ELSE NULL
    END AS batter_split_hard_hit_rate_before,
    CASE
        WHEN b.batter_split_batted_balls_before > 0
        THEN b.batter_split_barrels_before::numeric / b.batter_split_batted_balls_before
        ELSE NULL
    END AS batter_split_barrel_rate_before,
    CASE
        WHEN b.batter_split_batted_balls_before > 0
        THEN b.batter_split_line_drives_before::numeric / b.batter_split_batted_balls_before
        ELSE NULL
    END AS batter_split_line_drive_rate_before,
    CASE
        WHEN b.batter_split_batted_balls_before > 0
        THEN b.batter_split_ground_balls_before::numeric / b.batter_split_batted_balls_before
        ELSE NULL
    END AS batter_split_ground_ball_rate_before,
    CASE
        WHEN b.batter_split_batted_balls_before > 0
        THEN b.batter_split_fly_balls_before::numeric / b.batter_split_batted_balls_before
        ELSE NULL
    END AS batter_split_fly_ball_rate_before,
    CASE
        WHEN b.batter_split_batted_balls_before > 0
        THEN b.batter_split_popups_before::numeric / b.batter_split_batted_balls_before
        ELSE NULL
    END AS batter_split_popup_rate_before,
    b.batter_split_avg_exit_velocity_before,
    b.batter_split_avg_launch_angle_before,

    COALESCE(p.pitcher_split_games_before, 0) AS pitcher_split_games_before,
    COALESCE(p.pitcher_split_batters_faced_before, 0) AS pitcher_split_batters_faced_before,
    COALESCE(p.pitcher_split_at_bats_against_before, 0) AS pitcher_split_at_bats_against_before,
    COALESCE(p.pitcher_split_hits_allowed_before, 0) AS pitcher_split_hits_allowed_before,
    COALESCE(p.pitcher_split_home_runs_allowed_before, 0) AS pitcher_split_home_runs_allowed_before,
    COALESCE(p.pitcher_split_walks_allowed_before, 0) AS pitcher_split_walks_allowed_before,
    COALESCE(p.pitcher_split_strikeouts_before, 0) AS pitcher_split_strikeouts_before,
    COALESCE(p.pitcher_split_sac_flies_allowed_before, 0) AS pitcher_split_sac_flies_allowed_before,
    COALESCE(p.pitcher_split_total_bases_allowed_before, 0) AS pitcher_split_total_bases_allowed_before,
    COALESCE(p.pitcher_split_woba_allowed_numerator_before, 0) AS pitcher_split_woba_allowed_numerator_before,
    COALESCE(p.pitcher_split_woba_allowed_denom_before, 0) AS pitcher_split_woba_allowed_denom_before,
    COALESCE(p.pitcher_split_hard_hit_balls_allowed_before, 0) AS pitcher_split_hard_hit_balls_allowed_before,
    COALESCE(p.pitcher_split_barrels_allowed_before, 0) AS pitcher_split_barrels_allowed_before,
    COALESCE(p.pitcher_split_batted_balls_allowed_before, 0) AS pitcher_split_batted_balls_allowed_before,
    COALESCE(p.pitcher_split_line_drives_allowed_before, 0) AS pitcher_split_line_drives_allowed_before,
    COALESCE(p.pitcher_split_ground_balls_allowed_before, 0) AS pitcher_split_ground_balls_allowed_before,
    COALESCE(p.pitcher_split_fly_balls_allowed_before, 0) AS pitcher_split_fly_balls_allowed_before,
    COALESCE(p.pitcher_split_popups_allowed_before, 0) AS pitcher_split_popups_allowed_before,
    CASE
        WHEN p.pitcher_split_batters_faced_before > 0
        THEN p.pitcher_split_strikeouts_before::numeric / p.pitcher_split_batters_faced_before
        ELSE NULL
    END AS pitcher_split_k_rate_before,
    CASE
        WHEN p.pitcher_split_batters_faced_before > 0
        THEN p.pitcher_split_walks_allowed_before::numeric / p.pitcher_split_batters_faced_before
        ELSE NULL
    END AS pitcher_split_walk_rate_before,
    CASE
        WHEN p.pitcher_split_at_bats_against_before > 0
        THEN p.pitcher_split_hits_allowed_before::numeric / p.pitcher_split_at_bats_against_before
        ELSE NULL
    END AS pitcher_split_batting_avg_allowed_before,
    CASE
        WHEN (p.pitcher_split_at_bats_against_before - p.pitcher_split_strikeouts_before - p.pitcher_split_home_runs_allowed_before + p.pitcher_split_sac_flies_allowed_before) > 0
        THEN (p.pitcher_split_hits_allowed_before - p.pitcher_split_home_runs_allowed_before)::numeric
             / (p.pitcher_split_at_bats_against_before - p.pitcher_split_strikeouts_before - p.pitcher_split_home_runs_allowed_before + p.pitcher_split_sac_flies_allowed_before)
        ELSE NULL
    END AS pitcher_split_babip_allowed_before,
    CASE
        WHEN p.pitcher_split_woba_allowed_denom_before > 0
        THEN p.pitcher_split_woba_allowed_numerator_before::numeric / p.pitcher_split_woba_allowed_denom_before
        ELSE NULL
    END AS pitcher_split_woba_allowed_before,
    p.pitcher_split_xba_allowed_before,
    p.pitcher_split_xslg_allowed_before,
    p.pitcher_split_xwoba_allowed_before,
    CASE
        WHEN p.pitcher_split_batted_balls_allowed_before > 0
        THEN p.pitcher_split_hard_hit_balls_allowed_before::numeric / p.pitcher_split_batted_balls_allowed_before
        ELSE NULL
    END AS pitcher_split_hard_hit_rate_allowed_before,
    CASE
        WHEN p.pitcher_split_batted_balls_allowed_before > 0
        THEN p.pitcher_split_barrels_allowed_before::numeric / p.pitcher_split_batted_balls_allowed_before
        ELSE NULL
    END AS pitcher_split_barrel_rate_allowed_before,
    CASE
        WHEN p.pitcher_split_batted_balls_allowed_before > 0
        THEN p.pitcher_split_line_drives_allowed_before::numeric / p.pitcher_split_batted_balls_allowed_before
        ELSE NULL
    END AS pitcher_split_line_drive_rate_allowed_before,
    CASE
        WHEN p.pitcher_split_batted_balls_allowed_before > 0
        THEN p.pitcher_split_ground_balls_allowed_before::numeric / p.pitcher_split_batted_balls_allowed_before
        ELSE NULL
    END AS pitcher_split_ground_ball_rate_allowed_before,
    CASE
        WHEN p.pitcher_split_batted_balls_allowed_before > 0
        THEN p.pitcher_split_fly_balls_allowed_before::numeric / p.pitcher_split_batted_balls_allowed_before
        ELSE NULL
    END AS pitcher_split_fly_ball_rate_allowed_before,
    CASE
        WHEN p.pitcher_split_batted_balls_allowed_before > 0
        THEN p.pitcher_split_popups_allowed_before::numeric / p.pitcher_split_batted_balls_allowed_before
        ELSE NULL
    END AS pitcher_split_popup_rate_allowed_before,
    p.pitcher_split_avg_exit_velocity_allowed_before,
    p.pitcher_split_avg_launch_angle_allowed_before,

    m.target_had_hit
FROM batter_hit_matchup_training m
LEFT JOIN batter_split_rolling b
    ON m.game_pk = b.game_pk
    AND m.batter_id = b.batter_id
    AND m.matchup_batter_stand = b.batter_stand
    AND m.opposing_starting_pitcher_throws = b.pitcher_throws
LEFT JOIN pitcher_split_rolling p
    ON m.game_pk = p.game_pk
    AND m.opposing_starting_pitcher_id = p.pitcher_id
    AND m.matchup_batter_stand = p.batter_stand;

CREATE INDEX IF NOT EXISTS idx_batter_pitcher_split_features_game
ON batter_pitcher_split_features (game_pk);

CREATE INDEX IF NOT EXISTS idx_batter_pitcher_split_features_batter
ON batter_pitcher_split_features (batter_id);

CREATE INDEX IF NOT EXISTS idx_batter_pitcher_split_features_pitcher
ON batter_pitcher_split_features (opposing_starting_pitcher_id);
"""

with engine.begin() as conn:
    conn.execute(text(create_table_sql))

print("Created batter_pitcher_split_features table.")
