from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine  # noqa: E402


def dashboard_yesterday(timezone_name: str) -> str:
    dashboard_today = datetime.now(ZoneInfo(timezone_name)).date()
    return (dashboard_today - timedelta(days=1)).isoformat()


def table_exists(table_name: str) -> bool:
    with engine.connect() as conn:
        return bool(
            conn.execute(
                text(
                    """
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables
                        WHERE table_schema = 'public'
                          AND table_name = :table_name
                    );
                    """
                ),
                {"table_name": table_name},
            ).scalar()
        )


def dated_row_count(table_name: str, game_date: str) -> int:
    if not table_exists(table_name):
        return 0

    with engine.connect() as conn:
        return int(
            conn.execute(
                text(
                    f"""
                    SELECT COUNT(*)
                    FROM {table_name}
                    WHERE CAST(game_date AS date) = CAST(:game_date AS date);
                    """
                ),
                {"game_date": game_date},
            ).scalar()
            or 0
        )


def run_step(label: str, command: list[str], required: bool = True) -> subprocess.CompletedProcess[str]:
    print("=" * 80)
    print(label)
    print("=" * 80)
    print(" ".join(command))

    result = subprocess.run(
        command,
        cwd=project_root,
        text=True,
        capture_output=True,
    )

    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)

    if required and result.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {result.returncode}")

    if result.returncode != 0:
        print(f"Optional step skipped after exit code {result.returncode}: {label}")

    return result


def python_command(script_args: list[str]) -> list[str]:
    return [sys.executable, str(project_root / script_args[0]), *script_args[1:]]


def catch_up_missing_results(game_date: str, only_if_missing_results: bool = False) -> int:
    print("=" * 80)
    print(f"Completed-result catch-up for {game_date}")
    print("=" * 80)

    existing_result_rows = dated_row_count("game_batter_results", game_date)
    existing_raw_rows = dated_row_count("raw_statcast", game_date)
    print(f"Existing raw_statcast rows: {existing_raw_rows}")
    print(f"Existing game_batter_results rows: {existing_result_rows}")

    if only_if_missing_results and existing_result_rows > 0:
        print("Completed batter results already exist. Catch-up is not needed.")
        return 0

    if existing_result_rows == 0:
        run_step(
            f"Importing Statcast rows for {game_date}",
            python_command(["scripts/import_statcast_by_date.py", "--date", game_date]),
        )

        imported_raw_rows = dated_row_count("raw_statcast", game_date)
        print(f"Post-import raw_statcast rows: {imported_raw_rows}")
        if imported_raw_rows == 0:
            print("Statcast still has no rows for this completed date. Leaving bet logs untouched.")
            return 0

        run_step(
            "Rebuilding derived result and feature tables",
            python_command(["scripts/rebuild_derived_tables.py"]),
        )

    refreshed_result_rows = dated_row_count("game_batter_results", game_date)
    print(f"Post-rebuild game_batter_results rows: {refreshed_result_rows}")
    if refreshed_result_rows == 0:
        print("No batter result rows are available after catch-up. Leaving bet logs untouched.")
        return 0

    edge_report_path = project_root / "reports" / f"batter_hit_predictions_with_odds_{game_date}.csv"
    if edge_report_path.exists():
        run_step(
            f"Evaluating batter-hit predictions for {game_date}",
            python_command(["scripts/evaluate_batter_hit_predictions.py", "--date", game_date]),
            required=False,
        )
    else:
        print(f"No saved odds edge report for {game_date}; settlement will use direct batter results fallback.")

    run_step(
        "Settling dashboard user bet logs",
        python_command(["scripts/settle_dashboard_user_bet_logs.py"]),
    )

    run_step(
        "Syncing dashboard artifacts",
        python_command(["scripts/sync_dashboard_artifacts.py"]),
        required=False,
    )

    print("=" * 80)
    print("Completed-result catch-up finished.")
    print("=" * 80)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Catch up a completed game date when morning Statcast returned no rows too early."
    )
    parser.add_argument("--date", default=None, help="Game date to catch up. Defaults to dashboard yesterday.")
    parser.add_argument(
        "--timezone",
        default="America/Toronto",
        help="Dashboard timezone used to choose yesterday when --date is omitted.",
    )
    parser.add_argument(
        "--only-if-missing-results",
        action="store_true",
        help="Exit after a cheap check when batter result rows already exist for the date.",
    )
    args = parser.parse_args()

    target_date = args.date or dashboard_yesterday(args.timezone)
    return catch_up_missing_results(target_date, only_if_missing_results=args.only_if_missing_results)


if __name__ == "__main__":
    raise SystemExit(main())
