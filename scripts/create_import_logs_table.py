
from pathlib import Path
import sys

from sqlalchemy import text

project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine

create_table_sql = """
CREATE TABLE IF NOT EXISTS import_logs (
    id SERIAL PRIMARY KEY,
    source_name TEXT NOT NULL,
    target_table TEXT NOT NULL,
    start_date DATE,
    end_date DATE,
    rows_imported INTEGER,
    status TEXT NOT NULL,
    error_message TEXT,
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

with engine.begin() as conn:
    conn.execute(text(create_table_sql))

print("Created import_logs table if it did not already exist.")