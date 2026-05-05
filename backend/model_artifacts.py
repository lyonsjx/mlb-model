from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib

from backend.dashboard_store import read_binary_artifact, upsert_binary_artifact
from backend.project_paths import MODELS_PATH


PRODUCTION_MODEL_ARTIFACT_KEY = "production_batter_hit_model_joblib"
PRODUCTION_MODEL_PATH = MODELS_PATH / "batter_hit_combined_matchup_logistic_regression.joblib"
LINEUP_BUCKET_MODEL_ARTIFACT_KEY = "production_lineup_bucket_model_joblib"
LINEUP_BUCKET_MODEL_PATH = MODELS_PATH / "batter_hit_lineup_bucket_specialists.joblib"


def load_local_model_metadata(model_path: Path = PRODUCTION_MODEL_PATH) -> dict[str, Any]:
    if not model_path.exists():
        return {}

    try:
        bundle = joblib.load(model_path)
    except Exception:
        return {}

    if not isinstance(bundle, dict):
        return {}

    metadata = bundle.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def parse_metadata_datetime(value: Any) -> datetime | None:
    if not value:
        return None

    try:
        parsed_value = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None

    if parsed_value.tzinfo is None:
        return parsed_value.replace(tzinfo=timezone.utc)
    return parsed_value.astimezone(timezone.utc)


def metadata_sort_key(metadata: dict[str, Any]) -> tuple[datetime | None, str]:
    trained_at = parse_metadata_datetime(metadata.get("trained_at_utc"))
    max_game_date = str(metadata.get("training_max_game_date") or "")
    return trained_at, max_game_date


def durable_model_is_newer(local_metadata: dict[str, Any], durable_metadata: dict[str, Any]) -> bool:
    durable_trained_at, durable_max_date = metadata_sort_key(durable_metadata)
    local_trained_at, local_max_date = metadata_sort_key(local_metadata)

    if durable_trained_at and local_trained_at:
        return durable_trained_at > local_trained_at

    if durable_trained_at and not local_trained_at:
        return True

    if durable_max_date and durable_max_date != local_max_date:
        return durable_max_date > local_max_date

    return False


def persist_model_artifact(artifact_key: str, model_path: Path) -> dict[str, Any]:
    metadata = load_local_model_metadata(model_path)
    content_bytes = model_path.read_bytes()
    upsert_binary_artifact(
        artifact_key=artifact_key,
        artifact_type="joblib",
        content_bytes=content_bytes,
        source_path=model_path,
        metadata=metadata,
    )
    return {
        "status": "persisted",
        "artifact_key": artifact_key,
        "size_bytes": len(content_bytes),
        "metadata": metadata,
    }


def restore_model_artifact(artifact_key: str, model_path: Path) -> dict[str, Any]:
    artifact = read_binary_artifact(artifact_key)

    if artifact is None:
        return {
            "status": "missing",
            "artifact_key": artifact_key,
            "restored": False,
        }

    local_metadata = load_local_model_metadata(model_path)
    durable_metadata = artifact.get("metadata") or {}
    should_restore = (not model_path.exists()) or durable_model_is_newer(local_metadata, durable_metadata)

    if not should_restore:
        return {
            "status": "local_current",
            "artifact_key": artifact_key,
            "restored": False,
            "metadata": local_metadata,
        }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_bytes(artifact["content_bytes"])
    return {
        "status": "restored",
        "artifact_key": artifact_key,
        "restored": True,
        "metadata": durable_metadata,
        "size_bytes": artifact.get("size_bytes"),
    }


def persist_production_model_artifact(model_path: Path = PRODUCTION_MODEL_PATH) -> dict[str, Any]:
    return persist_model_artifact(PRODUCTION_MODEL_ARTIFACT_KEY, model_path)


def restore_production_model_artifact(model_path: Path = PRODUCTION_MODEL_PATH) -> dict[str, Any]:
    return restore_model_artifact(PRODUCTION_MODEL_ARTIFACT_KEY, model_path)


def persist_lineup_bucket_model_artifact(model_path: Path = LINEUP_BUCKET_MODEL_PATH) -> dict[str, Any]:
    return persist_model_artifact(LINEUP_BUCKET_MODEL_ARTIFACT_KEY, model_path)


def restore_lineup_bucket_model_artifact(model_path: Path = LINEUP_BUCKET_MODEL_PATH) -> dict[str, Any]:
    return restore_model_artifact(LINEUP_BUCKET_MODEL_ARTIFACT_KEY, model_path)
