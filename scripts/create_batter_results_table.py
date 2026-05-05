from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_table_sql = """
DROP TABLE IF EXISTS game_batter_results;

CREATE TABLE game_batter_results AS
WITH plate_appearance_events AS (
    SELECT
        game_date,
        game_pk,
        batter,
        CASE
            WHEN inning_topbot = 'Top' THEN away_team
            ELSE home_team
        END AS team,
        CASE
            WHEN inning_topbot = 'Top' THEN home_team
            ELSE away_team
        END AS opponent,
        events
    FROM raw_statcast
    WHERE events IS NOT NULL
      AND game_type = 'R'
),
aggregated AS (
    SELECT
        game_date,
        game_pk,
        batter,
        team,
        opponent,
        COUNT(*) AS plate_appearances,
        SUM(
            CASE
                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                THEN 1 ELSE 0
            END
        ) AS at_bats,
        SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) AS hits,
        SUM(CASE WHEN events = 'single' THEN 1 ELSE 0 END) AS singles,
        SUM(CASE WHEN events = 'double' THEN 1 ELSE 0 END) AS doubles,
        SUM(CASE WHEN events = 'triple' THEN 1 ELSE 0 END) AS triples,
        SUM(CASE WHEN events = 'home_run' THEN 1 ELSE 0 END) AS home_runs,
        SUM(CASE WHEN events IN ('walk', 'intent_walk') THEN 1 ELSE 0 END) AS walks,
        SUM(CASE WHEN events = 'strikeout' THEN 1 ELSE 0 END) AS strikeouts,
        SUM(CASE WHEN events = 'hit_by_pitch' THEN 1 ELSE 0 END) AS hit_by_pitch,
        SUM(
            CASE
                WHEN events = 'single' THEN 1
                WHEN events = 'double' THEN 2
                WHEN events = 'triple' THEN 3
                WHEN events = 'home_run' THEN 4
                ELSE 0
            END
        ) AS total_bases
    FROM plate_appearance_events
    GROUP BY
        game_date,
        game_pk,
        batter,
        team,
        opponent
)
SELECT
    game_date,
    game_pk,
    batter,
    team,
    opponent,
    plate_appearances,
    at_bats,
    hits,
    singles,
    doubles,
    triples,
    home_runs,
    walks,
    strikeouts,
    hit_by_pitch,
    total_bases,
    CASE WHEN hits >= 1 THEN 1 ELSE 0 END AS had_hit,
    CASE WHEN hits >= 2 THEN 1 ELSE 0 END AS had_2_plus_hits,
    CASE WHEN home_runs >= 1 THEN 1 ELSE 0 END AS had_home_run,
    CASE WHEN walks >= 1 THEN 1 ELSE 0 END AS had_walk,
    CASE WHEN strikeouts >= 1 THEN 1 ELSE 0 END AS had_strikeout
FROM aggregated;

CREATE INDEX IF NOT EXISTS idx_game_batter_results_date
ON game_batter_results (game_date);

CREATE INDEX IF NOT EXISTS idx_game_batter_results_batter
ON game_batter_results (batter);

CREATE INDEX IF NOT EXISTS idx_game_batter_results_game
ON game_batter_results (game_pk);
"""

with engine.begin() as conn:
    conn.execute(text(create_table_sql))

print("Created game_batter_results table.")
