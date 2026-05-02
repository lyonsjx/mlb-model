from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine

with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS raw_statcast_sample;"))

print("Dropped raw_statcast_sample table if it existed.")
