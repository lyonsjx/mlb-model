from pathlib import Path

from sqlalchemy import text

from backend.db import engine


CREATE_ARTIFACTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS dashboard_artifacts (
    artifact_key TEXT PRIMARY KEY,
    artifact_type TEXT NOT NULL,
    source_path TEXT,
    content_text TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def ensure_dashboard_artifacts_table():
    """
    Creates the artifact store table used by the hosted dashboard.
    """
    with engine.begin() as conn:
        conn.execute(text(CREATE_ARTIFACTS_TABLE_SQL))


def upsert_artifact_text(artifact_key, artifact_type, content_text, source_path=None):
    """
    Saves one dashboard artifact as durable Postgres text.
    """
    ensure_dashboard_artifacts_table()

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO dashboard_artifacts (
                    artifact_key,
                    artifact_type,
                    source_path,
                    content_text,
                    size_bytes,
                    updated_at
                )
                VALUES (
                    :artifact_key,
                    :artifact_type,
                    :source_path,
                    :content_text,
                    :size_bytes,
                    NOW()
                )
                ON CONFLICT (artifact_key)
                DO UPDATE SET
                    artifact_type = EXCLUDED.artifact_type,
                    source_path = EXCLUDED.source_path,
                    content_text = EXCLUDED.content_text,
                    size_bytes = EXCLUDED.size_bytes,
                    updated_at = NOW();
                """
            ),
            {
                "artifact_key": artifact_key,
                "artifact_type": artifact_type,
                "source_path": str(source_path) if source_path else None,
                "content_text": content_text,
                "size_bytes": len(content_text.encode("utf-8")),
            },
        )


def upsert_artifact_file(artifact_key, artifact_type, path):
    """
    Saves a local artifact file into Postgres if it exists.
    """
    path = Path(path)

    if not path.exists():
        return False

    upsert_artifact_text(
        artifact_key=artifact_key,
        artifact_type=artifact_type,
        content_text=path.read_text(encoding="utf-8"),
        source_path=path,
    )
    return True


def read_artifact_text(artifact_key):
    """
    Reads one artifact body from Postgres.
    """
    ensure_dashboard_artifacts_table()

    with engine.connect() as conn:
        return conn.execute(
            text(
                """
                SELECT content_text
                FROM dashboard_artifacts
                WHERE artifact_key = :artifact_key;
                """
            ),
            {"artifact_key": artifact_key},
        ).scalar()


def get_artifact_status(artifact_key):
    """
    Returns file-status-compatible metadata for a stored artifact.
    """
    ensure_dashboard_artifacts_table()

    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT
                    artifact_key,
                    source_path,
                    size_bytes,
                    updated_at
                FROM dashboard_artifacts
                WHERE artifact_key = :artifact_key;
                """
            ),
            {"artifact_key": artifact_key},
        ).mappings().first()

    if row is None:
        return None

    return {
        "exists": True,
        "path": row["source_path"] or f"postgres://dashboard_artifacts/{row['artifact_key']}",
        "name": row["artifact_key"],
        "modified_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        "size_bytes": int(row["size_bytes"]) if row["size_bytes"] is not None else None,
        "storage": "postgres",
    }
