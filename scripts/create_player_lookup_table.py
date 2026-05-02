

from pathlib import Path
import sys

import pandas as pd
from pybaseball import playerid_reverse_lookup
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


with engine.connect() as conn:
    player_ids = conn.execute(
        text("""
            SELECT DISTINCT batter AS player_id
            FROM game_batter_results
            WHERE batter IS NOT NULL
            ORDER BY batter;
        """)
    ).scalars().all()

print(f"Found {len(player_ids)} unique batter IDs.")

if len(player_ids) == 0:
    print("No player IDs found. Nothing to save.")
    sys.exit()

players_df = playerid_reverse_lookup(player_ids, key_type="mlbam")

players_df = players_df.rename(
    columns={
        "key_mlbam": "player_id",
        "name_first": "first_name",
        "name_last": "last_name",
    }
)

players_df["full_name"] = players_df["first_name"] + " " + players_df["last_name"]

columns_to_keep = [
    "player_id",
    "first_name",
    "last_name",
    "full_name",
    "key_fangraphs",
    "key_bbref",
]

players_df = players_df[columns_to_keep]

with engine.begin() as conn:
    conn.execute(text("DROP VIEW IF EXISTS batter_game_view;"))
    conn.execute(text("DROP TABLE IF EXISTS player_lookup;"))

players_df.to_sql(
    "player_lookup",
    engine,
    if_exists="replace",
    index=False,
)

with engine.begin() as conn:
    conn.execute(
        text("""
            CREATE INDEX IF NOT EXISTS idx_player_lookup_player_id
            ON player_lookup (player_id);
        """)
    )

print("Created player_lookup table.")
print(f"Rows saved: {len(players_df)}")
print(players_df.head(10))
