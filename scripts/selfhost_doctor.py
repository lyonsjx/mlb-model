from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_REPO_ROOT = Path(os.getenv("REPO_ROOT", "/srv/apps/mlb/app"))
DEFAULT_ENV_FILE = Path(os.getenv("ENV_FILE", str(DEFAULT_REPO_ROOT / ".env.selfhost")))
DEFAULT_COMPOSE_FILE = Path(os.getenv("COMPOSE_FILE", str(DEFAULT_REPO_ROOT / "docker-compose.yml")))


@dataclass
class Check:
    status: str
    name: str
    detail: str


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        values[key.strip()] = value
    return values


def env_bool(values: dict[str, str], key: str, default: bool = False) -> bool:
    value = values.get(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def run_command(command: list[str], cwd: Path | None = None, timeout: int = 30) -> tuple[int, str, str]:
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return completed.returncode, completed.stdout.strip(), completed.stderr.strip()
    except FileNotFoundError as error:
        return 127, "", str(error)
    except subprocess.TimeoutExpired as error:
        return 124, error.stdout or "", f"Command timed out after {timeout}s"


def compose_command(env_file: Path, compose_file: Path, *args: str) -> list[str]:
    return [
        "docker",
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        str(compose_file),
        "-p",
        os.getenv("COMPOSE_PROJECT_NAME", "mlb-model"),
        *args,
    ]


def parse_compose_ps(stdout: str) -> list[dict[str, Any]]:
    if not stdout:
        return []

    try:
        parsed = json.loads(stdout)
        return parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        records = []
        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                records.append(parsed)
        return records


def basic_auth_header(env: dict[str, str]) -> dict[str, str]:
    username = env.get("DASHBOARD_USERNAME", "admin")
    password = env.get("DASHBOARD_PASSWORD", "")
    users_json = env.get("DASHBOARD_USERS_JSON", "").strip()

    if not password and users_json:
        try:
            users = json.loads(users_json)
            if isinstance(users, dict) and users:
                username, password = next(iter((str(k), str(v)) for k, v in users.items()))
        except json.JSONDecodeError:
            pass

    if not password:
        return {}

    encoded = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {encoded}"}


def fetch_json(url: str, headers: dict[str, str], timeout: float) -> tuple[int, dict[str, Any] | None, str, float]:
    started = time.monotonic()
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            elapsed = time.monotonic() - started
            body = response.read().decode("utf-8")
            try:
                return response.status, json.loads(body), "", elapsed
            except json.JSONDecodeError:
                return response.status, None, "response was not JSON", elapsed
    except urllib.error.HTTPError as error:
        elapsed = time.monotonic() - started
        detail = error.read().decode("utf-8", errors="replace")[:300]
        return error.code, None, detail or str(error), elapsed
    except (urllib.error.URLError, TimeoutError) as error:
        elapsed = time.monotonic() - started
        return 0, None, str(error), elapsed


def latest_backup_dump(backup_root: Path) -> Path | None:
    if not backup_root.exists():
        return None
    dumps = sorted(backup_root.glob("*/mlb_model_*.dump"))
    return dumps[-1] if dumps else None


def check_environment(repo_root: Path, env_file: Path, env: dict[str, str]) -> list[Check]:
    checks: list[Check] = []

    checks.append(Check("PASS" if env_file.exists() else "FAIL", "env file", str(env_file)))

    storage = Path(env.get("MLB_APP_STORAGE", "/srv/apps/mlb/runtime"))
    backup_root = Path(env.get("MLB_BACKUP_ROOT", "/srv/apps/backups/mlb"))
    durable = env_bool(env, "REQUIRE_DURABLE_ARTIFACT_STORAGE")
    self_hosted = env.get("SELF_HOSTED", "").lower() == "true"

    checks.append(Check("PASS" if self_hosted else "FAIL", "self-host mode", f"SELF_HOSTED={env.get('SELF_HOSTED', '')}"))
    checks.append(
        Check(
            "PASS" if durable else "FAIL",
            "durable artifact storage",
            f"REQUIRE_DURABLE_ARTIFACT_STORAGE={env.get('REQUIRE_DURABLE_ARTIFACT_STORAGE', '')}",
        )
    )
    checks.append(Check("PASS" if storage.exists() else "FAIL", "runtime storage", str(storage)))
    checks.append(Check("PASS" if backup_root.exists() else "FAIL", "backup root", str(backup_root)))

    scheduler_keys = [
        "ENABLE_APP_SCHEDULERS",
        "ENABLE_LINEUP_SCHEDULER",
        "ENABLE_RESULTS_CATCHUP_SCHEDULER",
        "ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER",
    ]
    scheduler_values = {key: env_bool(env, key) for key in scheduler_keys}
    if all(scheduler_values.values()):
        scheduler_status = "PASS"
        scheduler_detail = "all self-host scheduler flags are enabled"
    elif not any(scheduler_values.values()):
        scheduler_status = "WARN"
        scheduler_detail = "all scheduler flags are disabled; fine for shadow mode, not final cutover"
    else:
        scheduler_status = "FAIL"
        scheduler_detail = ", ".join(f"{key}={str(value).lower()}" for key, value in scheduler_values.items())
    checks.append(Check(scheduler_status, "scheduler flags", scheduler_detail))

    rc, branch, _ = run_command(["git", "branch", "--show-current"], cwd=repo_root)
    if rc == 0:
        checks.append(Check("PASS", "git branch", branch or "detached"))
    else:
        checks.append(Check("WARN", "git branch", "could not read branch"))

    rc, dirty, _ = run_command(["git", "status", "--short"], cwd=repo_root)
    if rc == 0:
        checks.append(Check("PASS" if not dirty else "WARN", "git worktree", "clean" if not dirty else "local changes present"))

    return checks


def check_compose(env_file: Path, compose_file: Path) -> list[Check]:
    checks: list[Check] = []
    rc, stdout, stderr = run_command(compose_command(env_file, compose_file, "ps", "--format", "json"), timeout=30)
    if rc != 0:
        return [Check("FAIL", "docker compose ps", stderr or stdout or f"exit {rc}")]

    records = parse_compose_ps(stdout)
    by_service = {str(record.get("Service") or record.get("Name") or ""): record for record in records}
    for service in ("postgres", "app"):
        record = by_service.get(service)
        if not record:
            checks.append(Check("FAIL", f"{service} container", "not listed by docker compose"))
            continue

        state = str(record.get("State") or record.get("Status") or "")
        health = str(record.get("Health") or "")
        ok = "running" in state.lower() or "up" in state.lower()
        detail = f"state={state or 'unknown'}"
        if health:
            detail += f", health={health}"
            if health.lower() == "starting" and ok:
                checks.append(Check("WARN", f"{service} container", detail))
                continue
            ok = ok and health.lower() in {"healthy", ""}
        checks.append(Check("PASS" if ok else "FAIL", f"{service} container", detail))

    return checks


def check_disk(paths: list[Path]) -> list[Check]:
    checks: list[Check] = []
    seen: set[Path] = set()
    for path in paths:
        existing = path if path.exists() else path.parent
        if existing in seen or not existing.exists():
            continue
        seen.add(existing)
        usage = shutil.disk_usage(existing)
        free_pct = usage.free / usage.total if usage.total else 0.0
        free_gb = usage.free / (1024 ** 3)
        if free_pct < 0.10 or free_gb < 2:
            status = "FAIL"
        elif free_pct < 0.20 or free_gb < 5:
            status = "WARN"
        else:
            status = "PASS"
        checks.append(Check(status, f"disk space {existing}", f"{free_gb:.1f} GB free ({free_pct:.0%})"))
    return checks


def check_outbound_dns(env_file: Path, compose_file: Path) -> list[Check]:
    hosts = [
        "github.com",
        "statsapi.mlb.com",
        "api.sportsgameodds.com",
        "api.the-odds-api.com",
    ]
    checks: list[Check] = []

    host_results: list[str] = []
    host_failed = False
    for host in hosts:
        try:
            host_results.append(f"{host}={socket.gethostbyname(host)}")
        except OSError as error:
            host_failed = True
            host_results.append(f"{host}=ERROR:{error}")
    checks.append(Check("FAIL" if host_failed else "PASS", "host outbound DNS", "; ".join(host_results)))

    python_script = (
        "import socket\n"
        f"hosts = {hosts!r}\n"
        "failed = False\n"
        "for host in hosts:\n"
        "    try:\n"
        "        print(f'{host}={socket.gethostbyname(host)}')\n"
        "    except OSError as exc:\n"
        "        failed = True\n"
        "        print(f'{host}=ERROR:{exc}')\n"
        "raise SystemExit(1 if failed else 0)\n"
    )
    rc, stdout, stderr = run_command(
        compose_command(env_file, compose_file, "exec", "-T", "app", "python", "-c", python_script),
        timeout=20,
    )
    detail = "; ".join(line.strip() for line in stdout.splitlines() if line.strip()) or stderr or f"exit {rc}"
    checks.append(Check("PASS" if rc == 0 else "FAIL", "app outbound DNS", detail))
    return checks


def check_backup(backup_root: Path, max_age_hours: float) -> list[Check]:
    dump = latest_backup_dump(backup_root)
    if dump is None:
        return [Check("FAIL", "latest backup", f"no mlb_model_*.dump found under {backup_root}")]

    age_hours = (time.time() - dump.stat().st_mtime) / 3600
    status = "PASS" if age_hours <= max_age_hours else "WARN"
    checks = [Check(status, "latest backup", f"{dump} ({age_hours:.1f}h old)")]

    list_file = dump.with_suffix(dump.suffix + ".list")
    checks.append(Check("PASS" if list_file.exists() else "WARN", "backup catalog", str(list_file)))

    checksum_file = dump.parent / "SHA256SUMS"
    checks.append(Check("PASS" if checksum_file.exists() else "WARN", "backup checksums", str(checksum_file)))
    return checks


def check_api(env: dict[str, str], quick: bool, max_api_seconds: float) -> list[Check]:
    checks: list[Check] = []
    host_port = env.get("APP_HOST_PORT", "8081")
    base_url = f"http://127.0.0.1:{host_port}"
    auth_headers = basic_auth_header(env)
    endpoints = [
        ("health", "/api/health", {}),
        ("auth status", "/api/auth/status", {}),
        ("bet log", "/api/bet-log", auth_headers),
        ("recommended picks", "/api/recommended-picks", auth_headers),
        ("automation status", "/api/automation/status", auth_headers),
        ("pipeline status", "/api/pipeline/status", auth_headers),
    ]
    if not quick:
        endpoints.append(("performance", "/api/performance", auth_headers))

    for name, path, headers in endpoints:
        status_code, payload, error, elapsed = fetch_json(f"{base_url}{path}", headers, timeout=max_api_seconds)
        if status_code == 200 and payload is not None:
            status = "PASS" if elapsed <= max_api_seconds else "WARN"
            detail = f"{elapsed:.2f}s"
            if name == "health":
                deployment = payload.get("deployment", {})
                git_sha = deployment.get("git_commit_sha") if isinstance(deployment, dict) else None
                if not git_sha or git_sha == "selfhost":
                    status = "WARN"
                    detail = f"{detail}, git_commit_sha={git_sha or 'missing'}"
            checks.append(Check(status, f"api {name}", detail))
        else:
            checks.append(Check("FAIL", f"api {name}", f"HTTP {status_code or 'n/a'} {error}".strip()))

    return checks


def write_report(checks: list[Check], json_output: bool) -> int:
    fail_count = sum(1 for check in checks if check.status == "FAIL")
    warn_count = sum(1 for check in checks if check.status == "WARN")
    overall = "FAIL" if fail_count else "WARN" if warn_count else "PASS"

    if json_output:
        print(
            json.dumps(
                {
                    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                    "overall": overall.lower(),
                    "failures": fail_count,
                    "warnings": warn_count,
                    "checks": [check.__dict__ for check in checks],
                },
                indent=2,
            )
        )
    else:
        print("MLB self-host doctor")
        print("====================")
        for check in checks:
            print(f"[{check.status:4}] {check.name}: {check.detail}")
        print()
        print(f"Overall: {overall} ({fail_count} failure(s), {warn_count} warning(s))")

    return 2 if fail_count else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Check MLB self-host app health, storage, backups, and scheduler readiness.")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    parser.add_argument("--compose-file", type=Path, default=DEFAULT_COMPOSE_FILE)
    parser.add_argument("--quick", action="store_true", help="Skip slower API probes such as /api/performance.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    parser.add_argument("--max-api-seconds", type=float, default=float(os.getenv("SELFHOST_DOCTOR_MAX_API_SECONDS", "15")))
    parser.add_argument("--backup-max-age-hours", type=float, default=float(os.getenv("SELFHOST_BACKUP_MAX_AGE_HOURS", "30")))
    args = parser.parse_args()

    env = parse_env_file(args.env_file)
    storage = Path(env.get("MLB_APP_STORAGE", "/srv/apps/mlb/runtime"))
    backup_root = Path(env.get("MLB_BACKUP_ROOT", "/srv/apps/backups/mlb"))

    checks: list[Check] = []
    checks.extend(check_environment(args.repo_root, args.env_file, env))
    checks.extend(check_compose(args.env_file, args.compose_file))
    checks.extend(check_disk([storage, backup_root]))
    checks.extend(check_outbound_dns(args.env_file, args.compose_file))
    checks.extend(check_backup(backup_root, args.backup_max_age_hours))
    checks.extend(check_api(env, quick=args.quick, max_api_seconds=args.max_api_seconds))

    return write_report(checks, json_output=args.json)


if __name__ == "__main__":
    raise SystemExit(main())
