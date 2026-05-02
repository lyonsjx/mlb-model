from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_table_sql = """
DROP TABLE IF EXISTS batter_rolling_features;

CREATE TABLE batter_rolling_features AS
WITH batter_game_advanced AS (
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
        AVG(r.estimated_ba_using_speedangle) AS game_xba,
        AVG(r.estimated_slg_using_speedangle) AS game_xslg,
        AVG(r.estimated_woba_using_speedangle) AS game_xwoba,
        AVG(r.launch_speed) AS game_avg_exit_velocity,
        AVG(r.launch_angle) AS game_avg_launch_angle,
        SUM(CASE WHEN r.launch_speed >= 95 THEN 1 ELSE 0 END) AS game_hard_hit_balls,
        SUM(CASE WHEN r.launch_speed >= 98 AND r.launch_angle BETWEEN 26 AND 30 THEN 1 ELSE 0 END) AS game_barrels,
        COUNT(r.launch_speed) AS game_batted_balls
    FROM batter_hit_training b
    LEFT JOIN raw_statcast r
        ON b.game_pk = r.game_pk
        AND b.player_id = r.batter
        AND r.events IS NOT NULL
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
ordered_games AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
        ) AS player_game_number
    FROM batter_game_advanced
),
rolling AS (
    SELECT
        *,

        COUNT(*) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS games_before,

        SUM(at_bats) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_at_bats_before,

        SUM(hits) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_hits_before,

        SUM(home_runs) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_home_runs_before,

        SUM(walks) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_walks_before,

        SUM(strikeouts) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_strikeouts_before,

        SUM(total_bases) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_total_bases_before,

        SUM(game_woba_numerator) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_woba_numerator_before,

        SUM(game_woba_denom) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_woba_denom_before,

        SUM(game_hard_hit_balls) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_hard_hit_balls_before,

        SUM(game_barrels) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_barrels_before,

        SUM(game_batted_balls) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_batted_balls_before,

        AVG(game_xba) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_xba_before,

        AVG(game_xslg) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_xslg_before,

        AVG(game_xwoba) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_xwoba_before,

        AVG(game_avg_exit_velocity) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_avg_exit_velocity_before,

        AVG(game_avg_launch_angle) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS season_avg_launch_angle_before,

        AVG(target_had_hit::numeric) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_hit_rate,

        AVG(target_had_hit::numeric) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 14 PRECEDING AND 1 PRECEDING
        ) AS last_14_games_hit_rate,

        AVG(total_bases::numeric) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_total_bases_avg,

        AVG(strikeouts::numeric) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_strikeouts_avg,

        AVG(walks::numeric) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_walks_avg,

        AVG(game_xba) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_xba,

        AVG(game_xslg) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_xslg,

        AVG(game_xwoba) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_xwoba,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_hard_hit_balls) OVER (
                PARTITION BY player_id
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_hard_hit_rate,

        CASE
            WHEN SUM(game_batted_balls) OVER (
                PARTITION BY player_id
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) > 0
            THEN SUM(game_barrels) OVER (
                PARTITION BY player_id
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )::numeric / SUM(game_batted_balls) OVER (
                PARTITION BY player_id
                ORDER BY game_date, game_pk
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            )
            ELSE NULL
        END AS last_7_games_barrel_rate,

        AVG(game_avg_exit_velocity) OVER (
            PARTITION BY player_id
            ORDER BY game_date, game_pk
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS last_7_games_avg_exit_velocity,

        AVG(game_avg_launch_angle) OVER (
            PARTITION BY player_id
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
    COALESCE(season_woba_numerator_before, 0) AS season_woba_numerator_before,
    COALESCE(season_woba_denom_before, 0) AS season_woba_denom_before,
    COALESCE(season_hard_hit_balls_before, 0) AS season_hard_hit_balls_before,
    COALESCE(season_barrels_before, 0) AS season_barrels_before,
    COALESCE(season_batted_balls_before, 0) AS season_batted_balls_before,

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

with engine.begin() as conn:
    conn.execute(text(create_table_sql))

print("Created batter_rolling_features table.")