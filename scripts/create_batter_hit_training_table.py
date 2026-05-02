

from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_table_sql = """
DROP TABLE IF EXISTS batter_hit_training;

CREATE TABLE batter_hit_training AS
SELECT
    game_date,
    game_pk,
    player_id,
    full_name,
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
    had_hit AS target_had_hit,
    had_2_plus_hits AS target_had_2_plus_hits,
    had_home_run AS target_had_home_run,
    had_walk AS target_had_walk,
    had_strikeout AS target_had_strikeout
FROM batter_game_view
WHERE full_name IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_batter_hit_training_date
ON batter_hit_training (game_date);

CREATE INDEX IF NOT EXISTS idx_batter_hit_training_player
ON batter_hit_training (player_id);

CREATE INDEX IF NOT EXISTS idx_batter_hit_training_game
ON batter_hit_training (game_pk);
"""

with engine.begin() as conn:
    conn.execute(text(create_table_sql))

print("Created batter_hit_training table.")