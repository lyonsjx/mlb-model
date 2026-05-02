from pathlib import Path
import json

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

CREATE_PIPELINE_JOBS_TABLE_SQL = """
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
"""


def ensure_dashboard_artifacts_table():
    """
    Creates the artifact store table used by the hosted dashboard.
    """
    with engine.begin() as conn:
        conn.execute(text(CREATE_ARTIFACTS_TABLE_SQL))


def ensure_pipeline_jobs_table():
    """
    Creates the durable pipeline job history table.
    """
    with engine.begin() as conn:
        conn.execute(text(CREATE_PIPELINE_JOBS_TABLE_SQL))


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


def normalize_pipeline_job_row(row):
    return {
        "job_id": row["job_id"],
        "name": row["name"],
        "status": row["status"],
        "script_path": row["script_path"],
        "args": json.loads(row["args_json"] or "[]"),
        "metadata": json.loads(row["metadata_json"] or "{}"),
        "returncode": row["returncode"],
        "stdout": row["stdout"] or "",
        "stderr": row["stderr"] or "",
        "started_at_utc": row["started_at"].isoformat() if row["started_at"] else None,
        "finished_at_utc": row["finished_at"].isoformat() if row["finished_at"] else None,
    }


def upsert_pipeline_job(job):
    """
    Persists one pipeline job snapshot.
    """
    ensure_pipeline_jobs_table()

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO pipeline_jobs (
                    job_id,
                    name,
                    status,
                    script_path,
                    args_json,
                    metadata_json,
                    returncode,
                    stdout,
                    stderr,
                    started_at,
                    finished_at,
                    updated_at
                )
                VALUES (
                    :job_id,
                    :name,
                    :status,
                    :script_path,
                    :args_json,
                    :metadata_json,
                    :returncode,
                    :stdout,
                    :stderr,
                    :started_at,
                    :finished_at,
                    NOW()
                )
                ON CONFLICT (job_id)
                DO UPDATE SET
                    name = EXCLUDED.name,
                    status = EXCLUDED.status,
                    script_path = EXCLUDED.script_path,
                    args_json = EXCLUDED.args_json,
                    metadata_json = EXCLUDED.metadata_json,
                    returncode = EXCLUDED.returncode,
                    stdout = EXCLUDED.stdout,
                    stderr = EXCLUDED.stderr,
                    started_at = EXCLUDED.started_at,
                    finished_at = EXCLUDED.finished_at,
                    updated_at = NOW();
                """
            ),
            {
                "job_id": job["job_id"],
                "name": job["name"],
                "status": job["status"],
                "script_path": job["script_path"],
                "args_json": json.dumps(job.get("args", [])),
                "metadata_json": json.dumps(job.get("metadata", {})),
                "returncode": job.get("returncode"),
                "stdout": job.get("stdout") or "",
                "stderr": job.get("stderr") or "",
                "started_at": job.get("started_at_utc"),
                "finished_at": job.get("finished_at_utc"),
            },
        )


def read_pipeline_job(job_id):
    """
    Reads one persisted pipeline job.
    """
    ensure_pipeline_jobs_table()

    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT *
                FROM pipeline_jobs
                WHERE job_id = :job_id;
                """
            ),
            {"job_id": job_id},
        ).mappings().first()

    return normalize_pipeline_job_row(row) if row else None


def list_pipeline_job_history(limit=10):
    """
    Returns recent persisted pipeline jobs.
    """
    ensure_pipeline_jobs_table()

    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT *
                FROM pipeline_jobs
                ORDER BY started_at DESC
                LIMIT :limit;
                """
            ),
            {"limit": limit},
        ).mappings().all()

    return [normalize_pipeline_job_row(row) for row in rows]


def mark_running_pipeline_jobs_interrupted():
    """
    Marks jobs left running by a previous process as failed.
    """
    ensure_pipeline_jobs_table()

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE pipeline_jobs
                SET
                    status = 'failed',
                    stderr = CASE
                        WHEN stderr = '' THEN 'Service restarted before this job finished.'
                        ELSE stderr
                    END,
                    finished_at = NOW(),
                    updated_at = NOW()
                WHERE status = 'running';
                """
            )
        )
