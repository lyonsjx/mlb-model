from datetime import datetime
import os

from dotenv import load_dotenv
from pybaseball import statcast
from sqlalchemy import create_engine, text


def clean_columns(df):
    """
    Standardizes column names before saving to the database.
    """
    df = df.copy()

    df.columns = (
        df.columns
        .str.lower()
        .str.strip()
        .str.replace(" ", "_")
        .str.replace("-", "_")
    )

    return df


load_dotenv()

database_url = os.getenv("DATABASE_URL")
engine = create_engine(database_url)

game_date = "2025-04-01"

print(f"Pulling Statcast data for {game_date}...")

df = statcast(start_dt=game_date, end_dt=game_date)
df = clean_columns(df)

df["imported_at"] = datetime.now()

print(f"Rows pulled: {len(df)}")

with engine.begin() as conn:
    conn.execute(
        text("DROP TABLE IF EXISTS raw_statcast_sample;")
    )

df.to_sql(
    "raw_statcast_sample",
    engine,
    if_exists="replace",
    index=False
)

print("Saved data to Postgres.")
print("Table name: raw_statcast_sample")