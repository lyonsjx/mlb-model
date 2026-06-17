from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.project_paths import LOGS_PATH, PROJECT_ROOT, REPORTS_PATH

project_root = PROJECT_ROOT
logs_path = LOGS_PATH
reports_path = REPORTS_PATH

REQUIRED_LAUNCHD_JOBS = [
    "com.james.mlb-model.db-update",
    "com.james.mlb-model.pick-refresh",
]

LEGACY_LAUNCHD_JOBS = [
    "com.james.mlb-model.sgo-noon",
    "com.jameslyons.mlb-model.generate-picks",
    "com.jameslyons.mlb-model.morning-update",
]

REQUIRED_LATEST_FILES = [
    reports_path / "latest_daily_batter_hit_card.md",
    reports_path / "latest_sgo_odds_quality.md",
    reports_path / "latest_batter_hit_predictions_with_odds.csv",
    reports_path / "latest_recommended_batter_hit_picks.csv",
    reports_path / "latest_recommended_batter_hit_picks.md",
    reports_path / "latest_batter_hit_prediction_results.csv",
    reports_path / "latest_batter_hit_prediction_results_summary.md",
    reports_path / "latest_batter_hit_evaluation_history.csv",
    reports_path / "latest_batter_hit_evaluation_history_summary.md",
    reports_path / "latest_batter_hit_calibration_report.md",
]

LOG_FILES = [
    logs_path / "db_update.out.log",
    logs_path / "db_update.err.log",
    logs_path / "pick_refresh.out.log",
    logs_path / "pick_refresh.err.log",
]

STDERR_TO_STDOUT_LOG = {
    "db_update.err.log": logs_path / "db_update.out.log",
    "pick_refresh.err.log": logs_path / "pick_refresh.out.log",
}


checks = []


def run_command(command):
    """
    Runs a shell command and returns stdout/stderr text without raising.
    """
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        executable = command[0] if command else "command"
        return 127, "", f"command not found: {executable}"

    return result.returncode, result.stdout.strip(), result.stderr.strip()


def add_check(section, name, status, detail=""):
    """
    Records one status check.
    """
    checks.append(
        {
            "section": section,
            "name": name,
            "status": status,
            "detail": detail,
        }
    )


def format_file_age(path):
    """
    Returns a readable modified-time string for a file.
    """
    if not path.exists():
        return "missing"

    modified_time = datetime.fromtimestamp(path.stat().st_mtime)
    age = datetime.now() - modified_time
    hours = age.total_seconds() / 3600

    return f"modified {modified_time.strftime('%Y-%m-%d %H:%M:%S')} ({hours:.1f} hours ago)"


def is_railway_environment():
    """
    Returns true when this status script is running in the hosted Railway app.
    """
    return bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID"))


def command_is_available(command_name):
    return shutil.which(command_name) is not None


def check_launchd_jobs():
    """
    Checks whether the expected launchd jobs are loaded.
    """
    if is_railway_environment():
        add_check(
            "host automation",
            "launchd jobs",
            "SKIP",
            "Railway cron jobs manage hosted scheduling.",
        )
        return

    if not command_is_available("launchctl"):
        add_check(
            "launchd",
            "launchctl list",
            "SKIP",
            "launchctl is not available on this host",
        )
        return

    returncode, stdout, stderr = run_command(["launchctl", "list"])

    if returncode != 0:
        add_check(
            "launchd",
            "launchctl list",
            "WARN",
            stderr or "launchctl list failed",
        )
        return

    for job in REQUIRED_LAUNCHD_JOBS:
        if job in stdout:
            add_check("launchd", job, "PASS", "job is loaded")
        else:
            add_check("launchd", job, "WARN", "job not found in launchctl list")

    for job in LEGACY_LAUNCHD_JOBS:
        if job in stdout:
            add_check("launchd", job, "WARN", "legacy job is still loaded")


def check_wake_schedule():
    """
    Checks whether a daily wake/power-on schedule appears to be configured.
    """
    if is_railway_environment():
        add_check(
            "host automation",
            "wake schedule",
            "SKIP",
            "Railway cron jobs do not use local macOS wake schedules.",
        )
        return

    if not command_is_available("pmset"):
        add_check(
            "power",
            "wake schedule",
            "SKIP",
            "pmset is not available on this host",
        )
        return

    returncode, stdout, stderr = run_command(["pmset", "-g", "sched"])

    if returncode != 0:
        add_check(
            "power",
            "wake schedule",
            "WARN",
            stderr or "pmset -g sched failed",
        )
        return

    normalized_output = stdout.lower()

    if "wake" in normalized_output and "8:25" in normalized_output:
        add_check("power", "8:25 wake schedule", "PASS", "wake schedule found")
    elif "wake" in normalized_output:
        add_check("power", "wake schedule", "WARN", stdout)
    else:
        add_check("power", "wake schedule", "WARN", "no wake schedule found")


def check_log_files():
    """
    Checks whether expected log files exist and reports their modified times.
    """
    if is_railway_environment():
        add_check(
            "logs",
            "local launchd logs",
            "SKIP",
            "Railway stores cron logs outside the app filesystem.",
        )
        return

    for log_file in LOG_FILES:
        if log_file.exists():
            status = "PASS"
            detail = format_file_age(log_file)

            if log_file.name.endswith(".err.log") and log_file.stat().st_size > 0:
                stdout_log = STDERR_TO_STDOUT_LOG.get(log_file.name)
                err_modified_at = log_file.stat().st_mtime
                stdout_modified_at = stdout_log.stat().st_mtime if stdout_log and stdout_log.exists() else 0

                if err_modified_at >= stdout_modified_at:
                    status = "WARN"
                    detail += f", size {log_file.stat().st_size} bytes"
                else:
                    detail += ", stale stderr older than latest stdout"
        else:
            status = "WARN"
            detail = "missing"

        add_check("logs", log_file.name, status, detail)


def check_latest_files():
    """
    Checks whether latest report shortcuts exist.
    """
    for report_file in REQUIRED_LATEST_FILES:
        if report_file.exists():
            add_check("latest files", report_file.name, "PASS", format_file_age(report_file))
        else:
            add_check("latest files", report_file.name, "WARN", "missing")


def print_section(title, rows):
    """
    Prints a section of status rows.
    """
    print()
    print(title)
    print("=" * len(title))

    for row in rows:
        icon = {"PASS": "✅", "SKIP": "↷"}.get(row["status"], "⚠️")
        detail = f" — {row['detail']}" if row["detail"] else ""
        print(f"{icon} {row['name']}{detail}")


def print_summary():
    """
    Prints all checks grouped by section.
    """
    print("MLB Model Daily Pipeline Status")
    print("=" * 32)
    print(f"Checked at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Project root: {project_root}")

    sections = []
    for row in checks:
        if row["section"] not in sections:
            sections.append(row["section"])

    for section in sections:
        section_rows = [row for row in checks if row["section"] == section]
        print_section(section.title(), section_rows)

    pass_count = sum(row["status"] == "PASS" for row in checks)
    warn_count = sum(row["status"] == "WARN" for row in checks)
    skip_count = sum(row["status"] == "SKIP" for row in checks)

    print()
    print("Overall")
    print("=======")
    print(f"PASS: {pass_count}")
    print(f"WARN: {warn_count}")
    print(f"SKIP: {skip_count}")

    if warn_count == 0:
        print("Status: healthy")
    else:
        print("Status: review warnings above")


if __name__ == "__main__":
    check_launchd_jobs()
    check_wake_schedule()
    check_log_files()
    check_latest_files()
    print_summary()
