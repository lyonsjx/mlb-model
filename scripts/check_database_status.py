from pathlib import Path
import sys

from sqlalchemy import text

project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine

with engine.connect() as conn:
    total_rows = conn.execute(
        text("SELECT COUNT(*) FROM raw_statcast;")
    ).scalar()

    date_summary = conn.execute(
        text("""
            SELECT
                MIN(game_date) AS first_game_date,
                MAX(game_date) AS latest_game_date,
                COUNT(DISTINCT game_date) AS total_game_dates
            FROM raw_statcast;
        """)
    ).fetchone()

    rows_by_date = conn.execute(
        text("""
            SELECT game_date, COUNT(*) AS row_count
            FROM raw_statcast
            GROUP BY game_date
            ORDER BY game_date DESC
            LIMIT 10;
        """)
    ).fetchall()

    table_counts = conn.execute(
        text("""
            SELECT 'raw_statcast' AS object_name, COUNT(*) AS row_count FROM raw_statcast
            UNION ALL
            SELECT 'game_batter_results' AS object_name, COUNT(*) AS row_count FROM game_batter_results
            UNION ALL
            SELECT 'game_pitcher_results' AS object_name, COUNT(*) AS row_count FROM game_pitcher_results
            UNION ALL
            SELECT 'player_lookup' AS object_name, COUNT(*) AS row_count FROM player_lookup
            UNION ALL
            SELECT 'batter_game_view' AS object_name, COUNT(*) AS row_count FROM batter_game_view
            UNION ALL
            SELECT 'batter_hit_training' AS object_name, COUNT(*) AS row_count FROM batter_hit_training
            UNION ALL
            SELECT 'batter_rolling_features' AS object_name, COUNT(*) AS row_count FROM batter_rolling_features
            UNION ALL
            SELECT 'pitcher_game_view' AS object_name, COUNT(*) AS row_count FROM pitcher_game_view
            UNION ALL
            SELECT 'pitcher_rolling_features' AS object_name, COUNT(*) AS row_count FROM pitcher_rolling_features
            UNION ALL
            SELECT 'import_logs' AS object_name, COUNT(*) AS row_count FROM import_logs;
        """)
    ).fetchall()

    recent_logs = conn.execute(
        text("""
            SELECT
                source_name,
                target_table,
                start_date,
                rows_imported,
                status,
                imported_at
            FROM import_logs
            ORDER BY imported_at DESC
            LIMIT 10;
        """)
    ).fetchall()

print("Database Status")
print("=" * 60)
print(f"Total raw_statcast rows: {total_rows}")
print(f"First game date: {date_summary.first_game_date}")
print(f"Latest game date: {date_summary.latest_game_date}")
print(f"Total distinct game dates: {date_summary.total_game_dates}")
print()

print("Rows by date, latest 10 dates")
print("=" * 60)
for row in rows_by_date:
    print(f"{row.game_date}: {row.row_count} rows")
print()

print("Tables and views")
print("=" * 60)
for row in table_counts:
    print(f"{row.object_name}: {row.row_count} rows")
print()

print("Recent import logs")
print("=" * 60)
for row in recent_logs:
    print(
        f"{row.imported_at} | "
        f"{row.source_name} | "
        f"{row.target_table} | "
        f"{row.start_date} | "
        f"{row.rows_imported} rows | "
        f"{row.status}"
    )