from datetime import datetime, timezone
from pathlib import Path
import json
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.dashboard_store import ensure_dashboard_artifacts_table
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


def backup_dashboard_state():
    ensure_dashboard_artifacts_table()

    backup_dir = project_root / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"dashboard_state_{timestamp}.json"

    payload = {
        "backup_created_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dashboard_artifacts": load_dashboard_artifacts(),
        "local_files": {
            "bankroll_settings_json": read_optional_text(CONFIG_PATH / "bankroll_settings.json"),
            "bet_log_csv": read_optional_text(DATA_PATH / "bet_log.csv"),
        },
    }

    backup_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Dashboard backup written: {backup_path}")
    print(f"Dashboard artifacts backed up: {len(payload['dashboard_artifacts'])}")


if __name__ == "__main__":
    backup_dashboard_state()
