from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.dashboard_store import (
    ensure_binary_artifacts_table,
    ensure_dashboard_alerts_table,
    ensure_dashboard_artifacts_table,
    ensure_pipeline_jobs_table,
)
from backend.db import engine


MIGRATIONS = [
    (
        "20260502_001_schema_migrations",
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            migration_id TEXT PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """,
    ),
    (
        "20260502_002_import_logs",
        """
        CREATE TABLE IF NOT EXISTS import_logs (
            id BIGSERIAL PRIMARY KEY,
            source_name TEXT NOT NULL,
            target_table TEXT NOT NULL,
            start_date DATE,
            end_date DATE,
            rows_imported INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            error_message TEXT,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """,
    ),
    (
        "20260502_003_daily_lineups_first_pitch",
        """
        CREATE TABLE IF NOT EXISTS daily_lineups (
            game_date DATE,
            game_pk BIGINT,
            game_status TEXT,
            lineup_status TEXT,
            team TEXT,
            opponent TEXT,
            batter_id BIGINT,
            batter_name TEXT,
            batting_order INTEGER,
            batter_stand TEXT,
            opposing_starting_pitcher_id BIGINT,
            opposing_starting_pitcher_name TEXT,
            opposing_starting_pitcher_throws TEXT,
            first_pitch_time_utc TEXT
        );

        ALTER TABLE daily_lineups ADD COLUMN IF NOT EXISTS first_pitch_time_utc TEXT;

        CREATE INDEX IF NOT EXISTS idx_daily_lineups_game_date
        ON daily_lineups (game_date);

        CREATE INDEX IF NOT EXISTS idx_daily_lineups_game_pk
        ON daily_lineups (game_pk);
        """,
    ),
    (
        "20260502_004_dashboard_artifacts_indexes",
        """
        CREATE INDEX IF NOT EXISTS idx_dashboard_artifacts_updated_at
        ON dashboard_artifacts (updated_at DESC);
        """,
    ),
    (
        "20260502_005_pipeline_jobs",
        """
        CREATE TABLE IF NOT EXISTS pipeline_jobs (
            job_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            status TEXT NOT NULL,
            script_path TEXT NOT NULL,
            args_json TEXT NOT NULL DEFAULT '[]',
            metadata_json TEXT NOT NULL DEFAULT '{}',
            returncode INTEGER,
            stdout TEXT NOT NULL DEFAULT '',
            stderr TEXT NOT NULL DEFAULT '',
            started_at TIMESTAMPTZ NOT NULL,
            finished_at TIMESTAMPTZ,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX IF NOT EXISTS idx_pipeline_jobs_started_at
        ON pipeline_jobs (started_at DESC);
        """,
    ),
    (
        "20260502_006_dashboard_alerts",
        """
        CREATE TABLE IF NOT EXISTS dashboard_alerts (
            alert_id TEXT PRIMARY KEY,
            dedupe_key TEXT UNIQUE NOT NULL,
            alert_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            details_json TEXT NOT NULL DEFAULT '{}',
            source_job_id TEXT,
            is_read BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX IF NOT EXISTS idx_dashboard_alerts_created_at
        ON dashboard_alerts (created_at DESC);

        CREATE INDEX IF NOT EXISTS idx_dashboard_alerts_is_read
        ON dashboard_alerts (is_read);
        """,
    ),
    (
        "20260503_001_game_context_features",
        """
        CREATE TABLE IF NOT EXISTS game_context_features (
            game_pk BIGINT PRIMARY KEY,
            game_date DATE,
            game_datetime_utc TEXT,
            day_night TEXT,
            is_day_game INTEGER,
            is_night_game INTEGER,
            away_team TEXT,
            home_team TEXT,
            venue_id BIGINT,
            venue_name TEXT,
            venue_city TEXT,
            venue_state TEXT,
            venue_latitude DOUBLE PRECISION,
            venue_longitude DOUBLE PRECISION,
            venue_elevation_ft DOUBLE PRECISION,
            venue_azimuth_angle DOUBLE PRECISION,
            roof_type TEXT,
            roof_is_open INTEGER,
            roof_is_dome INTEGER,
            roof_is_retractable INTEGER,
            turf_type TEXT,
            turf_is_grass INTEGER,
            turf_is_artificial INTEGER,
            left_line_ft DOUBLE PRECISION,
            left_center_ft DOUBLE PRECISION,
            center_ft DOUBLE PRECISION,
            right_center_ft DOUBLE PRECISION,
            right_line_ft DOUBLE PRECISION,
            weather_condition TEXT,
            temperature_f DOUBLE PRECISION,
            wind_text TEXT,
            wind_speed_mph DOUBLE PRECISION,
            wind_out_to_field INTEGER,
            wind_in_from_field INTEGER,
            wind_crossfield INTEGER,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX IF NOT EXISTS idx_game_context_features_date
        ON game_context_features (game_date);

        CREATE INDEX IF NOT EXISTS idx_game_context_features_home_team
        ON game_context_features (home_team);
        """,
    ),
    (
        "20260503_002_game_batting_orders",
        """
        CREATE TABLE IF NOT EXISTS game_batting_orders (
            game_pk BIGINT NOT NULL,
            game_date DATE,
            side TEXT NOT NULL,
            team TEXT,
            opponent TEXT,
            player_id BIGINT NOT NULL,
            batter_name TEXT,
            batting_order_raw TEXT,
            batting_order INTEGER,
            lineup_sequence INTEGER,
            is_starting_lineup BOOLEAN,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (game_pk, team, player_id, batting_order_raw)
        );

        CREATE INDEX IF NOT EXISTS idx_game_batting_orders_date
        ON game_batting_orders (game_date);

        CREATE INDEX IF NOT EXISTS idx_game_batting_orders_game
        ON game_batting_orders (game_pk);

        CREATE INDEX IF NOT EXISTS idx_game_batting_orders_player
        ON game_batting_orders (player_id);
        """,
    ),
    (
        "20260504_001_dashboard_binary_artifacts",
        """
        CREATE TABLE IF NOT EXISTS dashboard_binary_artifacts (
            artifact_key TEXT PRIMARY KEY,
            artifact_type TEXT NOT NULL,
            source_path TEXT,
            content_bytes BYTEA NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            size_bytes INTEGER NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX IF NOT EXISTS idx_dashboard_binary_artifacts_updated_at
        ON dashboard_binary_artifacts (updated_at DESC);
        """,
    ),
]


def ensure_schema_migrations_table():
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    migration_id TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
        )


def migration_has_run(conn, migration_id):
    return conn.execute(
        text("SELECT 1 FROM schema_migrations WHERE migration_id = :migration_id;"),
        {"migration_id": migration_id},
    ).scalar() is not None


def record_migration(conn, migration_id):
    conn.execute(
        text(
            """
            INSERT INTO schema_migrations (migration_id)
            VALUES (:migration_id)
            ON CONFLICT (migration_id) DO NOTHING;
            """
        ),
        {"migration_id": migration_id},
    )


def migrate_database():
    ensure_dashboard_artifacts_table()
    ensure_binary_artifacts_table()
    ensure_pipeline_jobs_table()
    ensure_dashboard_alerts_table()
    ensure_schema_migrations_table()

    applied_count = 0
    skipped_count = 0

    for migration_id, sql in MIGRATIONS:
        with engine.begin() as conn:
            if migration_has_run(conn, migration_id):
                skipped_count += 1
                print(f"Already applied: {migration_id}")
                continue

            conn.execute(text(sql))
            record_migration(conn, migration_id)
            applied_count += 1
            print(f"Applied: {migration_id}")

    print(f"Database migrations complete. Applied: {applied_count}. Skipped: {skipped_count}.")


if __name__ == "__main__":
    migrate_database()
