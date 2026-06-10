from datetime import datetime
from pathlib import Path
import argparse
import sys

from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_float_dtype,
    is_integer_dtype,
)
from pybaseball import statcast
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


CREATE_IMPORT_LOGS_TABLE_SQL = """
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


def quote_identifier(identifier):
    """
    Safely quote a PostgreSQL identifier for schema-sync DDL.
    """
    return f'"{identifier.replace(chr(34), chr(34) + chr(34))}"'


def sql_type_for_series(series):
    """
    Pick a conservative PostgreSQL type for a newly returned Statcast column.
    """
    if is_bool_dtype(series):
        return "BOOLEAN"
    if is_integer_dtype(series):
        return "BIGINT"
    if is_float_dtype(series):
        return "DOUBLE PRECISION"
    if is_datetime64_any_dtype(series):
        return "TIMESTAMP"
    return "TEXT"


def existing_columns(conn, table_name):
    rows = conn.execute(
        text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = :table_name
            ORDER BY ordinal_position;
        """),
        {"table_name": table_name},
    ).fetchall()

    return {row[0] for row in rows}


def ensure_table_has_columns(conn, table_name, df):
    """
    Add any newly returned Statcast columns before appending rows.

    pybaseball/Statcast occasionally adds fields. Existing production tables
    should absorb those columns instead of crashing the daily update.
    """
    current_columns = existing_columns(conn, table_name)
    missing_columns = [column for column in df.columns if column not in current_columns]

    for column in missing_columns:
        column_type = sql_type_for_series(df[column])
        conn.execute(
            text(
                f"ALTER TABLE {quote_identifier(table_name)} "
                f"ADD COLUMN {quote_identifier(column)} {column_type};"
            )
        )
        print(f"Added {table_name} column: {column} {column_type}")


def log_import(engine, source_name, target_table, start_date, end_date, rows_imported, status, error_message=None):
    """
    Writes one row to the import_logs table.
    """
    with engine.begin() as conn:
        conn.execute(text(CREATE_IMPORT_LOGS_TABLE_SQL))
        conn.execute(
            text("""
                INSERT INTO import_logs (
                    source_name,
                    target_table,
                    start_date,
                    end_date,
                    rows_imported,
                    status,
                    error_message
                )
                VALUES (
                    :source_name,
                    :target_table,
                    :start_date,
                    :end_date,
                    :rows_imported,
                    :status,
                    :error_message
                );
            """),
            {
                "source_name": source_name,
                "target_table": target_table,
                "start_date": start_date,
                "end_date": end_date,
                "rows_imported": rows_imported,
                "status": status,
                "error_message": error_message,
            }
        )


def import_statcast_for_date(game_date):
    """
    Pulls Statcast data for one date and saves it to raw_statcast.
    If that date already exists in the table, it deletes it first.
    """

    print(f"Pulling Statcast data for {game_date}...")

    try:
        df = statcast(start_dt=game_date, end_dt=game_date)
        df = clean_columns(df)

        df["imported_at"] = datetime.now()

        rows_imported = len(df)
        print(f"Rows pulled: {rows_imported}")

        if rows_imported == 0:
            print("No rows found. Nothing saved.")
            log_import(
                engine=engine,
                source_name="pybaseball_statcast",
                target_table="raw_statcast",
                start_date=game_date,
                end_date=game_date,
                rows_imported=0,
                status="no_data",
            )
            return

        with engine.begin() as conn:
            table_exists = conn.execute(
                text("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables
                        WHERE table_schema = current_schema()
                          AND table_name = 'raw_statcast'
                    );
                """)
            ).scalar()

            if table_exists:
                ensure_table_has_columns(conn, "raw_statcast", df)
                conn.execute(
                    text("DELETE FROM raw_statcast WHERE game_date = :game_date"),
                    {"game_date": game_date}
                )

            df.to_sql(
                "raw_statcast",
                conn,
                if_exists="append",
                index=False
            )

        log_import(
            engine=engine,
            source_name="pybaseball_statcast",
            target_table="raw_statcast",
            start_date=game_date,
            end_date=game_date,
            rows_imported=rows_imported,
            status="success",
        )

        print("Saved data to Postgres.")
        print("Table name: raw_statcast")
        print("Import logged in import_logs.")

    except Exception as error:
        log_import(
            engine=engine,
            source_name="pybaseball_statcast",
            target_table="raw_statcast",
            start_date=game_date,
            end_date=game_date,
            rows_imported=0,
            status="failed",
            error_message=str(error),
        )
        print("Import failed. Error was logged in import_logs.")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True, help="Game date in YYYY-MM-DD format")
    args = parser.parse_args()

    import_statcast_for_date(args.date)
