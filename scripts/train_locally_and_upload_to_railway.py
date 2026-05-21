"""
Train the batter-hit model on this Mac (which has the full multi-year
history), then upload the resulting joblibs to Railway via the
/api/pipeline/upload-model endpoint.

This bridges the architectural mismatch where Mac has 135k+ rows of
training data but Railway only has a few months. Mac trains, Railway
serves.

Usage:
    python scripts/train_locally_and_upload_to_railway.py
    python scripts/train_locally_and_upload_to_railway.py --skip-train
    python scripts/train_locally_and_upload_to_railway.py --skip-derived-rebuild

Requires DASHBOARD_USERNAME and DASHBOARD_PASSWORD in env or .env.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE_URL = os.environ.get("MLB_DASHBOARD_URL", "https://mlb-model.up.railway.app")
PRODUCTION_MODEL_PATH = PROJECT_ROOT / "models" / "batter_hit_combined_matchup_logistic_regression.joblib"
LINEUP_BUCKET_MODEL_PATH = PROJECT_ROOT / "models" / "batter_hit_lineup_bucket_specialists.joblib"
VENV_PYTHON = PROJECT_ROOT / ".venv" / "bin" / "python"


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    print(f"[{now()}] {msg}", flush=True)


def load_dotenv() -> dict[str, str]:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return {}
    out: dict[str, str] = {}
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip("'").strip('"')
    return out


def run_local_step(label: str, args: list[str]) -> None:
    log(f"=== {label} ===")
    cmd = [str(VENV_PYTHON), *args]
    log("  " + " ".join(cmd))
    result = subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=False)
    if result.returncode != 0:
        raise SystemExit(f"Step failed: {label} (rc={result.returncode})")


def authenticate(session: requests.Session, base_url: str, username: str, password: str) -> None:
    resp = session.post(
        f"{base_url}/api/auth/login",
        json={"username": username, "password": password},
        timeout=30,
    )
    resp.raise_for_status()
    if resp.json().get("status") != "authenticated":
        raise RuntimeError(f"Auth failed: {resp.json()}")


def upload_model(session: requests.Session, base_url: str, kind: str, path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Expected model at {path}")
    log(f"Uploading {kind} model ({path.stat().st_size:,} bytes) from {path.name}…")
    with path.open("rb") as f:
        files = {"file": (path.name, f, "application/octet-stream")}
        data = {"kind": kind}
        resp = session.post(
            f"{base_url}/api/pipeline/upload-model",
            files=files,
            data=data,
            timeout=300,
        )
    resp.raise_for_status()
    return resp.json()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--username", default=os.environ.get("DASHBOARD_USERNAME"))
    parser.add_argument("--password", default=os.environ.get("DASHBOARD_PASSWORD"))
    parser.add_argument("--skip-train", action="store_true",
                        help="Use the joblibs already on disk; don't retrain.")
    parser.add_argument("--skip-derived-rebuild", action="store_true",
                        help="Pass through to the retrain script; useful if derived tables are already current.")
    parser.add_argument("--model-family", default="logistic_regression",
                        choices=["logistic_regression", "hist_gradient_boosting"])
    parser.add_argument("--calibration-method", default="isotonic",
                        choices=["isotonic", "sigmoid", "none"])
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    env = load_dotenv()
    username = args.username or env.get("DASHBOARD_USERNAME")
    password = args.password or env.get("DASHBOARD_PASSWORD")
    if not username or not password:
        print("ERROR: dashboard credentials missing. Pass --username/--password or set env vars.", file=sys.stderr)
        return 1

    if not args.skip_train:
        # 1. Train the matchup model on Mac (uses local Postgres + full history).
        train_args = ["scripts/train_batter_hit_matchup_model.py",
                      "--model-family", args.model_family,
                      "--calibration-method", args.calibration_method]
        run_local_step("Train matchup model", train_args)

        # 2. Train the lineup-bucket specialists.
        bucket_args = ["scripts/train_lineup_bucket_models.py",
                       "--model-family", args.model_family,
                       "--calibration-method", args.calibration_method]
        run_local_step("Train lineup-bucket specialists", bucket_args)

    # 3. Upload both joblibs to Railway.
    log(f"=== Uploading to {args.base_url} ===")
    session = requests.Session()
    authenticate(session, args.base_url, username, password)
    log("Authenticated.")

    prod_result = upload_model(session, args.base_url, "production", PRODUCTION_MODEL_PATH)
    log(f"  production: {prod_result.get('status')}")
    md = prod_result.get("metadata") or {}
    log(f"    model_family={md.get('model_family')}  calibration={md.get('calibration_method')}")
    log(f"    training_rows={md.get('training_row_count')}  through={md.get('training_max_game_date')}")
    log(f"    holdout_brier={md.get('holdout_brier_score')}  accuracy={md.get('holdout_accuracy')}")
    persist = prod_result.get("persist_to_binary_artifacts") or {}
    log(f"    persist_status={persist.get('status') or persist.get('persist_status')}")

    bucket_result = upload_model(session, args.base_url, "lineup_bucket", LINEUP_BUCKET_MODEL_PATH)
    log(f"  lineup_bucket: {bucket_result.get('status')}")
    md = bucket_result.get("metadata") or {}
    log(f"    model_family={md.get('model_family')}  calibration={md.get('calibration_method')}")
    persist = bucket_result.get("persist_to_binary_artifacts") or {}
    log(f"    persist_status={persist.get('status') or persist.get('persist_status')}")

    log("Done. The next pick-refresh tick on Railway will use the new model.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
