

from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_view_sql = """
DROP VIEW IF EXISTS batter_game_view;

CREATE VIEW batter_game_view AS
SELECT
    g.game_date,
    g.game_pk,
    g.batter AS player_id,
    p.full_name,
    g.team,
    g.opponent,
    g.plate_appearances,
    g.at_bats,
    g.hits,
    g.singles,
    g.doubles,
    g.triples,
    g.home_runs,
    g.walks,
    g.strikeouts,
    g.hit_by_pitch,
    g.total_bases,
    g.had_hit,
    g.had_2_plus_hits,
    g.had_home_run,
    g.had_walk,
    g.had_strikeout
FROM game_batter_results g
LEFT JOIN player_lookup p
    ON g.batter = p.player_id;
"""

with engine.begin() as conn:
    conn.execute(text(create_view_sql))

print("Created batter_game_view.")