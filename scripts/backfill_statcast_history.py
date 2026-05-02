from __future__ import annotations

import argparse
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))


DEFAULT_SEASON_START = "03-01"
DEFAULT_SEASON_END = "11-30"
STATCAST_SOURCE_NAME = "pybaseball_statcast"
RAW_STATCAST_TABLE = "raw_statcast"
MLB_SCHEDULE_URL = "https://statsapi.mlb.com/api/v1/schedule"


@dataclass(frozen=True)
class BackfillDatePlan:
    game_date: str
    action: str
    reason: str


def parse_seasons(value: str) -> list[int]:
    seasons = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        season = int(part)
        if season < 1900 or season > 2100:
            raise ValueError(f"Invalid season: {season}")
        seasons.append(season)

    if not seasons:
        raise ValueError("At least one season is required.")

    return sorted(set(seasons))


def previous_completed_seasons(today: date, count: int = 3) -> list[int]:
    last_completed = today.year - 1
    return list(range(last_completed - count + 1, last_completed + 1))


def parse_month_day(value: str) -> tuple[int, int]:
    try:
        month_text, day_text = value.split("-", maxsplit=1)
        month = int(month_text)
        day = int(day_text)
        date(2000, month, day)
    except ValueError as error:
        raise ValueError(f"Expected month/day in MM-DD format, got {value!r}") from error

    return month, day


def season_window(
    season: int,
    today: date,
    season_start: str = DEFAULT_SEASON_START,
    season_end: str = DEFAULT_SEASON_END,
) -> tuple[str, str]:
    start_month, start_day = parse_month_day(season_start)
    end_month, end_day = parse_month_day(season_end)

    start = date(season, start_month, start_day)
    end = date(season, end_month, end_day)

    if end > today:
        end = today

    if end < start:
        raise ValueError(f"Season {season} ends before it starts after date clipping.")

    return start.isoformat(), end.isoformat()


def dates_in_range(start_date: str, end_date: str) -> list[str]:
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()

    if end < start:
        raise ValueError("End date cannot be before start date.")

    dates = []
    current = start
    while current <= end:
        dates.append(current.isoformat())
        current += timedelta(days=1)

    return dates


def dates_for_windows(windows: list[tuple[str, str]]) -> list[str]:
    dates: set[str] = set()
    for start_date, end_date in windows:
        dates.update(dates_in_range(start_date, end_date))
    return sorted(dates)


def extract_regular_season_dates(schedule_payload: dict, today: date) -> list[str]:
    dates = set()
    for date_item in schedule_payload.get("dates", []):
        game_date_text = date_item.get("date")
        if not game_date_text:
            continue

        game_date = datetime.strptime(game_date_text, "%Y-%m-%d").date()
        if game_date <= today:
            dates.add(game_date.isoformat())

    return sorted(dates)


def fetch_regular_season_dates(season: int, today: date) -> list[str]:
    response = requests.get(
        MLB_SCHEDULE_URL,
        params={
            "sportId": 1,
            "season": season,
            "gameType": "R",
        },
        timeout=30,
        headers={"User-Agent": "mlb-model/1.0 requests"},
    )
    response.raise_for_status()

    dates = extract_regular_season_dates(response.json(), today)
    if not dates:
        raise ValueError(f"No MLB regular-season dates found for {season}.")

    return dates


def fetch_regular_season_dates_for_seasons(seasons: list[int], today: date) -> list[str]:
    dates: set[str] = set()
    for season in seasons:
        season_dates = fetch_regular_season_dates(season, today)
        print(
            f"Regular-season schedule for {season}: "
            f"{len(season_dates)} dates, {season_dates[0]} to {season_dates[-1]}"
        )
        dates.update(season_dates)

    return sorted(dates)


def build_backfill_plan(
    dates: list[str],
    loaded_dates: set[str],
    no_data_dates: set[str],
    force: bool,
) -> list[BackfillDatePlan]:
    plan = []
    for game_date in dates:
        if not force and game_date in loaded_dates:
            plan.append(BackfillDatePlan(game_date, "skip", "raw_statcast already has rows"))
        elif not force and game_date in no_data_dates:
            plan.append(BackfillDatePlan(game_date, "skip", "previous import found no data"))
        else:
            plan.append(BackfillDatePlan(game_date, "import", "not loaded"))

    return plan


def table_exists(conn, table_name: str) -> bool:
    return bool(
        conn.execute(
            text("SELECT to_regclass(:table_name) IS NOT NULL;"),
            {"table_name": f"public.{table_name}"},
        ).scalar()
    )


def loaded_raw_statcast_dates(engine, start_date: str, end_date: str) -> set[str]:
    with engine.connect() as conn:
        if not table_exists(conn, RAW_STATCAST_TABLE):
            return set()

        rows = conn.execute(
            text(
                """
                SELECT game_date::date::text AS game_date
                FROM raw_statcast
                WHERE game_date::date BETWEEN :start_date AND :end_date
                GROUP BY game_date::date
                HAVING COUNT(*) > 0;
                """
            ),
            {"start_date": start_date, "end_date": end_date},
        ).fetchall()

    return {row.game_date for row in rows}


def logged_no_data_dates(engine, start_date: str, end_date: str) -> set[str]:
    with engine.connect() as conn:
        if not table_exists(conn, "import_logs"):
            return set()

        rows = conn.execute(
            text(
                """
                SELECT start_date::date::text AS game_date
                FROM import_logs
                WHERE source_name = :source_name
                  AND target_table = :target_table
                  AND status = 'no_data'
                  AND start_date::date BETWEEN :start_date AND :end_date;
                """
            ),
            {
                "source_name": STATCAST_SOURCE_NAME,
                "target_table": RAW_STATCAST_TABLE,
                "start_date": start_date,
                "end_date": end_date,
            },
        ).fetchall()

    return {row.game_date for row in rows}


def run_project_script(script_path: str) -> None:
    full_path = project_root / script_path
    print("=" * 80)
    print(f"Running {script_path}")
    print("=" * 80)
    subprocess.run([sys.executable, str(full_path)], cwd=project_root, check=True)


def print_plan_summary(plan: list[BackfillDatePlan]) -> None:
    import_count = sum(item.action == "import" for item in plan)
    skip_count = len(plan) - import_count

    print(f"Planned dates: {len(plan)}")
    print(f"Dates to import: {import_count}")
    print(f"Dates to skip: {skip_count}")

    if plan:
        print(f"Date span: {plan[0].game_date} to {plan[-1].game_date}")

    imports = [item.game_date for item in plan if item.action == "import"]
    if imports:
        preview = imports[:8]
        suffix = imports[-8:] if len(imports) > 8 else []
        print(f"First import dates: {', '.join(preview)}")
        if suffix:
            print(f"Last import dates: {', '.join(suffix)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Backfill historical Statcast into raw_statcast one day at a time, "
            "skipping dates that are already loaded unless --force is used."
        )
    )
    parser.add_argument(
        "--seasons",
        default=None,
        help="Comma-separated seasons to import, for example 2023,2024,2025. Defaults to the previous three completed seasons.",
    )
    parser.add_argument("--start", default=None, help="Explicit start date in YYYY-MM-DD format.")
    parser.add_argument("--end", default=None, help="Explicit end date in YYYY-MM-DD format.")
    parser.add_argument(
        "--calendar-window",
        action="store_true",
        help="Use broad calendar windows instead of MLB regular-season schedule dates.",
    )
    parser.add_argument(
        "--season-start",
        default=DEFAULT_SEASON_START,
        help="Month/day season window start when --calendar-window is used, default 03-01.",
    )
    parser.add_argument(
        "--season-end",
        default=DEFAULT_SEASON_END,
        help="Month/day season window end when --calendar-window is used, default 11-30.",
    )
    parser.add_argument("--include-current-season", action="store_true", help="Also include the current season-to-date.")
    parser.add_argument("--force", action="store_true", help="Re-import dates even if raw_statcast already has rows.")
    parser.add_argument("--dry-run", action="store_true", help="Print the import plan without importing anything.")
    parser.add_argument("--max-dates", type=int, default=None, help="Import at most this many unloaded dates.")
    parser.add_argument("--sleep-seconds", type=float, default=1.0, help="Pause between pybaseball requests.")
    parser.add_argument("--stop-on-error", action="store_true", help="Stop immediately on the first failed date.")
    parser.add_argument("--rebuild-derived", action="store_true", help="Rebuild derived tables after the backfill finishes.")
    parser.add_argument("--retrain-model", action="store_true", help="Retrain the production batter-hit matchup model after rebuilding.")
    args = parser.parse_args()

    today = date.today()

    if args.start or args.end:
        if not args.start or not args.end:
            raise SystemExit("--start and --end must be supplied together.")
        windows = [(args.start, args.end)]
        all_dates = dates_for_windows(windows)
    else:
        seasons = parse_seasons(args.seasons) if args.seasons else previous_completed_seasons(today)
        if args.include_current_season and today.year not in seasons:
            seasons.append(today.year)
            seasons = sorted(seasons)

        if args.calendar_window:
            windows = [
                season_window(season, today, args.season_start, args.season_end)
                for season in seasons
            ]
            all_dates = dates_for_windows(windows)
        else:
            windows = []
            all_dates = fetch_regular_season_dates_for_seasons(seasons, today)

    if not all_dates:
        raise SystemExit("No dates matched the requested backfill range.")

    start_date = all_dates[0]
    end_date = all_dates[-1]

    from backend.db import engine
    from scripts.import_statcast_by_date import import_statcast_for_date

    loaded_dates = loaded_raw_statcast_dates(engine, start_date, end_date)
    no_data_dates = logged_no_data_dates(engine, start_date, end_date)
    plan = build_backfill_plan(all_dates, loaded_dates, no_data_dates, args.force)

    if args.max_dates is not None:
        imports_seen = 0
        capped_plan = []
        for item in plan:
            if item.action == "import":
                if imports_seen >= args.max_dates:
                    capped_plan.append(BackfillDatePlan(item.game_date, "skip", "max-dates cap"))
                    continue
                imports_seen += 1
            capped_plan.append(item)
        plan = capped_plan

    print("Statcast historical backfill")
    print("=" * 80)
    if windows:
        for start, end in windows:
            print(f"Window: {start} to {end}")
    else:
        print("Date source: MLB regular-season schedule only")
    print_plan_summary(plan)
    print()

    if args.dry_run:
        print("Dry run only. No imports were performed.")
        return

    failed_dates = []
    imported_count = 0
    skipped_count = 0

    for item in plan:
        if item.action == "skip":
            skipped_count += 1
            print(f"Skipping {item.game_date}: {item.reason}")
            continue

        print("=" * 80)
        print(f"Importing {item.game_date}")
        print("=" * 80)
        try:
            import_statcast_for_date(item.game_date)
            imported_count += 1
        except Exception as error:
            failed_dates.append(item.game_date)
            print(f"Failed {item.game_date}: {error}")
            if args.stop_on_error:
                raise

        if args.sleep_seconds > 0:
            time.sleep(args.sleep_seconds)

    print("=" * 80)
    print("Backfill complete")
    print("=" * 80)
    print(f"Imported dates: {imported_count}")
    print(f"Skipped dates: {skipped_count}")
    print(f"Failed dates: {len(failed_dates)}")
    if failed_dates:
        print("Failed date list:")
        print(", ".join(failed_dates))

    if failed_dates and not args.stop_on_error:
        print()
        print("Some dates failed. Rerun the same command later; loaded dates will be skipped.")

    if args.rebuild_derived:
        run_project_script("scripts/rebuild_derived_tables.py")

    if args.retrain_model:
        if not args.rebuild_derived:
            print("Warning: retraining without --rebuild-derived uses whatever derived tables already exist.")
        run_project_script("scripts/train_batter_hit_matchup_model.py")


if __name__ == "__main__":
    main()
