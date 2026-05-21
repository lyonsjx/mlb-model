"""
End-to-end driver: backfill historical Statcast seasons on Railway, then
rebuild derived tables, then retrain the production model. Logs progress to
stdout and a local log file.

Run this on your Mac (it just makes HTTP calls). Credentials come from
DASHBOARD_USERNAME / DASHBOARD_PASSWORD env vars or the .env file.

Usage:
    python scripts/driver_railway_backfill_and_retrain.py
    python scripts/driver_railway_backfill_and_retrain.py --seasons 2024,2023
    python scripts/driver_railway_backfill_and_retrain.py --skip-backfill --only-retrain
    python scripts/driver_railway_backfill_and_retrain.py --base-url https://mlb-model.up.railway.app

Default sequence:
    1. Auth via /api/auth/login
    2. For each season in --seasons (default: 2025,2024,2023):
       Trigger /api/pipeline/backfill-statcast-seasons, poll until done.
    3. Trigger /api/pipeline/run-weekly-model-retrain?force=true
       (this rebuilds derived tables internally before training).
    4. Print the resulting retrain report.

Any failed step stops the chain by default (use --keep-going to override).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def now_local() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str, log_path: Path | None = None) -> None:
    line = f"[{now_local()}] {msg}"
    print(line, flush=True)
    if log_path is not None:
        with log_path.open("a") as f:
            f.write(line + "\n")


def load_dotenv_dict() -> dict[str, str]:
    """Best-effort .env reader; returns {} if .env missing."""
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


def authenticate(session: requests.Session, base_url: str, username: str, password: str) -> None:
    resp = session.post(
        f"{base_url}/api/auth/login",
        json={"username": username, "password": password},
        timeout=30,
    )
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("status") != "authenticated":
        raise RuntimeError(f"Auth failed: {payload}")


def trigger_job(
    session: requests.Session,
    base_url: str,
    method: str,
    path: str,
    *,
    params: dict | None = None,
) -> dict:
    url = f"{base_url}{path}"
    if params:
        url = url + ("?" + urllib.parse.urlencode(params))
    if method.upper() == "POST":
        resp = session.post(url, timeout=60)
    else:
        resp = session.get(url, timeout=60)
    resp.raise_for_status()
    return resp.json()


def poll_job(
    session: requests.Session,
    base_url: str,
    job_id: str,
    *,
    label: str,
    poll_seconds: int,
    log_path: Path | None,
    max_minutes: int,
) -> dict:
    deadline = time.time() + max_minutes * 60
    last_stdout_lines = 0
    last_status: str | None = None
    while True:
        resp = session.get(f"{base_url}/api/pipeline/jobs/{job_id}", timeout=30)
        resp.raise_for_status()
        j = resp.json()
        status = (j.get("status") or "").lower()
        rc = j.get("returncode")
        stdout = j.get("stdout") or ""
        lines = stdout.splitlines()
        # Show new stdout content as it streams
        if len(lines) > last_stdout_lines:
            for line in lines[last_stdout_lines:]:
                log(f"    [{label}] {line}", log_path)
            last_stdout_lines = len(lines)
        if status != last_status:
            log(f"{label} status={status} rc={rc}", log_path)
            last_status = status
        if status in {"complete", "completed", "failed"}:
            return j
        if time.time() > deadline:
            log(f"{label} TIMEOUT after {max_minutes} minutes; bailing.", log_path)
            return j
        time.sleep(poll_seconds)


def fetch_report(session: requests.Session, base_url: str, name: str) -> str:
    resp = session.get(f"{base_url}/api/reports/{name}", timeout=30)
    if resp.status_code == 200:
        return resp.json().get("markdown", "") or ""
    return f"(could not fetch report {name}: HTTP {resp.status_code})"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.environ.get("MLB_DASHBOARD_URL", "https://mlb-model.up.railway.app"),
    )
    parser.add_argument(
        "--username",
        default=os.environ.get("DASHBOARD_USERNAME"),
        help="Dashboard username. Default: env DASHBOARD_USERNAME or .env value.",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("DASHBOARD_PASSWORD"),
        help="Dashboard password. Default: env DASHBOARD_PASSWORD or .env value.",
    )
    parser.add_argument(
        "--seasons",
        default="2025,2024,2023",
        help="Comma-separated seasons to backfill, in execution order.",
    )
    parser.add_argument("--sleep-seconds", type=float, default=2.0)
    parser.add_argument(
        "--max-minutes-per-season",
        type=int,
        default=180,
        help="Max wall time for a single season's backfill job before we abort.",
    )
    parser.add_argument(
        "--max-minutes-retrain",
        type=int,
        default=120,
        help="Max wall time for the final retrain job.",
    )
    parser.add_argument("--poll-seconds", type=int, default=60)
    parser.add_argument(
        "--skip-backfill",
        action="store_true",
        help="Skip the per-season backfill steps and go straight to retrain.",
    )
    parser.add_argument(
        "--only-retrain",
        action="store_true",
        help="Alias for --skip-backfill.",
    )
    parser.add_argument(
        "--keep-going",
        action="store_true",
        help="Continue to next season even if the previous one failed.",
    )
    parser.add_argument(
        "--log-file",
        default=str(PROJECT_ROOT / "logs" / f"driver_railway_backfill_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    seasons = [s.strip() for s in args.seasons.split(",") if s.strip()]
    log_path = Path(args.log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    env = load_dotenv_dict()
    username = args.username or env.get("DASHBOARD_USERNAME")
    password = args.password or env.get("DASHBOARD_PASSWORD")
    if not username or not password:
        print("ERROR: dashboard credentials missing. Pass --username/--password, set env vars, or put them in .env.", file=sys.stderr)
        return 1

    session = requests.Session()
    log(f"Driver starting. base_url={args.base_url}", log_path)
    log(f"Seasons to backfill: {seasons}", log_path)
    log(f"Log file: {log_path}", log_path)

    try:
        authenticate(session, args.base_url, username, password)
        log("Authenticated.", log_path)
    except Exception as exc:  # noqa: BLE001
        log(f"FATAL: authentication failed: {exc}", log_path)
        return 1

    # Step 0: baseline statcast row count
    try:
        health = session.get(f"{args.base_url}/api/data/statcast-history-health", timeout=30).json()
        log(f"Baseline raw_statcast: {health.get('total_rows')} rows, "
            f"{health.get('first_game_date')} → {health.get('latest_game_date')}", log_path)
    except Exception as exc:  # noqa: BLE001
        log(f"WARN: could not fetch statcast health: {exc}", log_path)

    failures: list[str] = []

    if not (args.skip_backfill or args.only_retrain):
        for season in seasons:
            log(f"=== Backfill season {season} ===", log_path)
            try:
                resp = trigger_job(
                    session,
                    args.base_url,
                    "POST",
                    "/api/pipeline/backfill-statcast-seasons",
                    params={
                        "seasons": season,
                        "sleep_seconds": args.sleep_seconds,
                        "rebuild_derived": "false",
                    },
                )
            except Exception as exc:  # noqa: BLE001
                log(f"FAILED to trigger {season}: {exc}", log_path)
                failures.append(season)
                if args.keep_going:
                    continue
                return 1
            job_id = resp["job"]["job_id"]
            log(f"Triggered job {job_id} for season {season}", log_path)

            result = poll_job(
                session,
                args.base_url,
                job_id,
                label=f"backfill {season}",
                poll_seconds=args.poll_seconds,
                log_path=log_path,
                max_minutes=args.max_minutes_per_season,
            )
            if (result.get("status") or "").lower() not in {"complete", "completed"} or result.get("returncode") not in (0, None):
                log(f"Season {season} ended with status={result.get('status')} rc={result.get('returncode')}", log_path)
                failures.append(season)
                if not args.keep_going:
                    log("Stopping chain. Use --keep-going to continue past failures.", log_path)
                    return 1

            # Update health snapshot after each season
            try:
                health = session.get(f"{args.base_url}/api/data/statcast-history-health", timeout=30).json()
                log(f"After {season} backfill, raw_statcast = {health.get('total_rows')} rows "
                    f"({health.get('first_game_date')} → {health.get('latest_game_date')})", log_path)
            except Exception:
                pass

    # Retrain — uses run_weekly_model_retrain which internally rebuilds derived tables
    log("=== Retrain (will rebuild derived tables, then train) ===", log_path)
    try:
        resp = trigger_job(
            session,
            args.base_url,
            "POST",
            "/api/pipeline/run-weekly-model-retrain",
            params={"force": "true"},
        )
    except Exception as exc:  # noqa: BLE001
        log(f"FAILED to trigger retrain: {exc}", log_path)
        return 1
    job_id = resp["job"]["job_id"]
    log(f"Retrain job {job_id} started", log_path)

    result = poll_job(
        session,
        args.base_url,
        job_id,
        label="retrain",
        poll_seconds=args.poll_seconds,
        log_path=log_path,
        max_minutes=args.max_minutes_retrain,
    )
    log(f"Retrain final status={result.get('status')} rc={result.get('returncode')}", log_path)

    # Final report dump
    log("=== Final weekly_model_retrain report ===", log_path)
    md = fetch_report(session, args.base_url, "weekly-model-retrain")
    for line in md.splitlines():
        log("    " + line, log_path)

    if failures:
        log(f"Done with failures: {failures}", log_path)
        return 2
    log("All steps complete. Log file: " + str(log_path), log_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
