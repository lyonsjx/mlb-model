from datetime import datetime, timezone
from pathlib import Path
import json
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.dashboard_store import (
    ensure_dashboard_alerts_table,
    ensure_dashboard_artifacts_table,
    ensure_pipeline_jobs_table,
)
from backend.db import engine
from backend.project_paths import CONFIG_PATH, DATA_PATH


def read_optional_text(path):
    path = Path(path)
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def load_dashboard_artifacts():
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    artifact_key,
                    artifact_type,
                    source_path,
                    content_text,
                    size_bytes,
                    updated_at
                FROM dashboard_artifacts
                ORDER BY artifact_key;
                """
            )
        ).mappings().all()

    return [
        {
            **dict(row),
            "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        }
        for row in rows
    ]


def load_pipeline_jobs():
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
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
                FROM pipeline_jobs
                ORDER BY started_at DESC
                LIMIT 100;
                """
            )
        ).mappings().all()

    return [
        {
            **dict(row),
            "started_at": row["started_at"].isoformat() if row["started_at"] else None,
            "finished_at": row["finished_at"].isoformat() if row["finished_at"] else None,
            "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        }
        for row in rows
    ]


def load_dashboard_alerts():
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    alert_id,
                    dedupe_key,
                    alert_type,
                    severity,
                    title,
                    body,
                    details_json,
                    source_job_id,
                    is_read,
                    created_at,
                    updated_at
                FROM dashboard_alerts
                ORDER BY created_at DESC
                LIMIT 200;
                """
            )
        ).mappings().all()

    return [
        {
            **dict(row),
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        }
        for row in rows
    ]


def backup_dashboard_state():
    ensure_dashboard_artifacts_table()
    ensure_pipeline_jobs_table()
    ensure_dashboard_alerts_table()

    backup_dir = project_root / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"dashboard_state_{timestamp}.json"

    payload = {
        "backup_created_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dashboard_artifacts": load_dashboard_artifacts(),
        "pipeline_jobs": load_pipeline_jobs(),
        "dashboard_alerts": load_dashboard_alerts(),
        "local_files": {
            "bankroll_settings_json": read_optional_text(CONFIG_PATH / "bankroll_settings.json"),
            "bet_log_csv": read_optional_text(DATA_PATH / "bet_log.csv"),
        },
    }

    backup_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Dashboard backup written: {backup_path}")
    print(f"Dashboard artifacts backed up: {len(payload['dashboard_artifacts'])}")
    print(f"Pipeline jobs backed up: {len(payload['pipeline_jobs'])}")
    print(f"Dashboard alerts backed up: {len(payload['dashboard_alerts'])}")


if __name__ == "__main__":
    backup_dashboard_state()
