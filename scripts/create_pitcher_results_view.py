from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


create_view_sql = """
DROP VIEW IF EXISTS pitcher_game_view;

CREATE VIEW pitcher_game_view AS
SELECT
    game_date,
    game_pk,
    pitcher AS player_id,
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
    had_4_plus_strikeouts,
    had_5_plus_strikeouts,
    had_6_plus_strikeouts,
    had_7_plus_strikeouts
FROM game_pitcher_results;
"""

with engine.begin() as conn:
    conn.execute(text(create_view_sql))

print("Created pitcher_game_view.")