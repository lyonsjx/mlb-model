from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_table_sql = """
DROP VIEW IF EXISTS pitcher_game_view;
DROP TABLE IF EXISTS game_pitcher_results;

CREATE TABLE game_pitcher_results AS
WITH pitch_events AS (
    SELECT
        game_date,
        game_pk,
        pitcher,
        player_name,
        CASE
            WHEN inning_topbot = 'Top' THEN home_team
            ELSE away_team
        END AS team,
        CASE
            WHEN inning_topbot = 'Top' THEN away_team
            ELSE home_team
        END AS opponent,
        events,
        pitch_number,
        inning,
        balls,
        strikes
    FROM raw_statcast
    WHERE pitcher IS NOT NULL
      AND game_type = 'R'
),
aggregated AS (
    SELECT
        game_date,
        game_pk,
        pitcher,
        player_name,
        team,
        opponent,
        COUNT(*) AS pitches_thrown,
        COUNT(DISTINCT inning) AS innings_appeared,
        SUM(CASE WHEN events IS NOT NULL THEN 1 ELSE 0 END) AS batters_faced,
        SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) AS hits_allowed,
        SUM(CASE WHEN events = 'home_run' THEN 1 ELSE 0 END) AS home_runs_allowed,
        SUM(CASE WHEN events IN ('walk', 'intent_walk') THEN 1 ELSE 0 END) AS walks_allowed,
        SUM(CASE WHEN events = 'strikeout' THEN 1 ELSE 0 END) AS strikeouts,
        SUM(CASE WHEN events = 'hit_by_pitch' THEN 1 ELSE 0 END) AS hit_batters,
        SUM(CASE WHEN events = 'sac_fly' THEN 1 ELSE 0 END) AS sac_flies_allowed,
        SUM(
            CASE
                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                     AND events IS NOT NULL
                THEN 1 ELSE 0
            END
        ) AS at_bats_against,
        SUM(
            CASE
                WHEN events = 'single' THEN 1
                WHEN events = 'double' THEN 2
                WHEN events = 'triple' THEN 3
                WHEN events = 'home_run' THEN 4
                ELSE 0
            END
        ) AS total_bases_allowed
    FROM pitch_events
    GROUP BY
        game_date,
        game_pk,
        pitcher,
        player_name,
        team,
        opponent
)
SELECT
    game_date,
    game_pk,
    pitcher,
    player_name,
    team,
    opponent,
    pitches_thrown,
    innings_appeared,
    batters_faced,
    at_bats_against,
    hits_allowed,
    home_runs_allowed,
    walks_allowed,
    strikeouts,
    hit_batters,
    sac_flies_allowed,
    total_bases_allowed,
    CASE WHEN strikeouts >= 4 THEN 1 ELSE 0 END AS had_4_plus_strikeouts,
    CASE WHEN strikeouts >= 5 THEN 1 ELSE 0 END AS had_5_plus_strikeouts,
    CASE WHEN strikeouts >= 6 THEN 1 ELSE 0 END AS had_6_plus_strikeouts,
    CASE WHEN strikeouts >= 7 THEN 1 ELSE 0 END AS had_7_plus_strikeouts
FROM aggregated;

CREATE INDEX IF NOT EXISTS idx_game_pitcher_results_date
ON game_pitcher_results (game_date);

CREATE INDEX IF NOT EXISTS idx_game_pitcher_results_pitcher
ON game_pitcher_results (pitcher);

CREATE INDEX IF NOT EXISTS idx_game_pitcher_results_game
ON game_pitcher_results (game_pk);
"""

with engine.begin() as conn:
    conn.execute(text(create_table_sql))

print("Created game_pitcher_results table.")
