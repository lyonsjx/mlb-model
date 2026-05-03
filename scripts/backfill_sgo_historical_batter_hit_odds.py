from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import sys
import time

import pandas as pd


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from scripts.backfill_statcast_history import fetch_regular_season_dates_for_seasons, parse_seasons, previous_completed_seasons
from scripts.import_batter_hit_odds_sgo import (
    DEFAULT_LEAGUE,
    DEFAULT_ODD_ID,
    api_key_fingerprint,
    get_all_events,
    get_api_key,
    parse_batter_hit_odds_from_events,
)


OUTPUT_COLUMNS = [
    "game_date",
    "batter_name",
    "sgo_player_id",
    "team",
    "market",
    "line",
    "american_odds",
    "sportsbook",
    "home_team",
    "away_team",
    "event_id",
    "commence_time",
    "last_update",
    "is_pregame_odds",
    "event_started",
    "event_ended",
    "side",
    "sportsbook_implied_probability_pct",
]


def one_day_window(game_date: str) -> tuple[str, str]:
    start = datetime.strptime(game_date, "%Y-%m-%d").date()
    end = start + timedelta(days=1)
    return start.isoformat(), end.isoformat()


def output_path_for_date(output_dir: Path, game_date: str) -> Path:
    return output_dir / f"batter_hit_odds_sgo_{game_date}.csv"


def empty_odds_df() -> pd.DataFrame:
    return pd.DataFrame(columns=OUTPUT_COLUMNS)


def parse_events_for_date(events: list[dict], game_date: str, require_pregame_odds: bool) -> pd.DataFrame:
    events_for_date = [
        event for event in events
        if str((event.get("status") or {}).get("startsAt", ""))[:10] == str(game_date)
    ]

    rows = parse_batter_hit_odds_from_events(
        events=events_for_date,
        prediction_date=game_date,
        require_pregame_odds=require_pregame_odds,
        include_unavailable_bookmakers=True,
    )

    if not rows:
        return empty_odds_df()

    odds_df = pd.DataFrame(rows)
    return odds_df[OUTPUT_COLUMNS].sort_values(["game_date", "event_id", "batter_name", "sportsbook"])


def fetch_historical_events_for_date(
    api_key: str,
    game_date: str,
    league: str,
    odd_id: str,
    limit: int,
    max_pages: int,
    page_sleep_seconds: float,
) -> tuple[list[dict], list[str]]:
    starts_after, starts_before = one_day_window(game_date)
    return get_all_events(
        api_key=api_key,
        league=league,
        odd_id=odd_id,
        limit=limit,
        max_pages=max_pages,
        sleep_seconds=page_sleep_seconds,
        finalized="true",
        odds_available="false",
        starts_after=starts_after,
        starts_before=starts_before,
    )


def summarize_outputs(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(
            columns=[
                "game_date",
                "events_returned",
                "odds_rows",
                "books",
                "players",
                "status",
                "output_file",
                "notice",
                "error",
            ]
        )
    return pd.DataFrame(rows).sort_values("game_date")


def historical_dates_from_args(args) -> list[str]:
    if args.date:
        return [args.date]

    if args.start or args.end:
        if not args.start or not args.end:
            raise SystemExit("--start and --end must be supplied together.")
        start = datetime.strptime(args.start, "%Y-%m-%d").date()
        end = datetime.strptime(args.end, "%Y-%m-%d").date()
        dates = []
        current = start
        while current <= end:
            dates.append(current.isoformat())
            current += timedelta(days=1)
        return dates

    today = datetime.now().date()
    seasons = parse_seasons(args.seasons) if args.seasons else previous_completed_seasons(today)
    return fetch_regular_season_dates_for_seasons(seasons, today)


def backfill_historical_sgo_odds(args) -> pd.DataFrame:
    api_key = get_api_key()
    output_dir = project_root / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = project_root / args.summary_file
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    dates = historical_dates_from_args(args)
    if args.max_dates:
        dates = dates[:args.max_dates]

    summary_rows = []
    consecutive_rate_limits = 0
    print("SportsGameOdds historical batter-hit odds backfill")
    print("=" * 80)
    print(f"Dates requested: {len(dates)}")
    if dates:
        print(f"Date span: {dates[0]} to {dates[-1]}")
    print(f"Output dir: {output_dir}")
    print(f"Dry run: {args.dry_run}")
    print(f"API key fingerprint: {api_key_fingerprint(api_key)}")
    print()

    for game_date in dates:
        output_path = output_path_for_date(output_dir, game_date)

        if output_path.exists() and not args.force:
            try:
                existing_df = pd.read_csv(output_path)
                odds_rows = len(existing_df)
                books = existing_df["sportsbook"].nunique() if "sportsbook" in existing_df.columns else 0
                players = existing_df["sgo_player_id"].nunique() if "sgo_player_id" in existing_df.columns else 0
            except pd.errors.EmptyDataError:
                odds_rows = 0
                books = 0
                players = 0

            print(f"Skipping {game_date}: existing file has {odds_rows} rows")
            summary_rows.append(
                {
                    "game_date": game_date,
                    "events_returned": None,
                    "odds_rows": odds_rows,
                    "books": books,
                    "players": players,
                    "status": "skipped_existing_file",
                    "output_file": str(output_path.relative_to(project_root)),
                    "notice": None,
                    "error": None,
                }
            )
            continue

        print("=" * 80)
        print(f"Fetching historical SGO odds for {game_date}")
        print("=" * 80)

        if args.dry_run:
            summary_rows.append(
                {
                    "game_date": game_date,
                    "events_returned": None,
                    "odds_rows": None,
                    "books": None,
                    "players": None,
                    "status": "dry_run",
                    "output_file": str(output_path.relative_to(project_root)),
                    "notice": None,
                    "error": None,
                }
            )
            continue

        try:
            events, notices = fetch_historical_events_for_date(
                api_key=api_key,
                game_date=game_date,
                league=args.league,
                odd_id=args.odd_id,
                limit=args.limit,
                max_pages=args.max_pages,
                page_sleep_seconds=args.page_sleep_seconds,
            )
            odds_df = parse_events_for_date(
                events=events,
                game_date=game_date,
                require_pregame_odds=not args.include_live_odds,
            )
            odds_df.to_csv(output_path, index=False)

            books = odds_df["sportsbook"].nunique() if len(odds_df) else 0
            players = odds_df["sgo_player_id"].nunique() if len(odds_df) else 0
            print(f"Events returned: {len(events)}")
            print(f"Odds rows saved: {len(odds_df)}")
            print(f"Books: {books}")
            print(f"Players: {players}")
            if notices:
                print("Notices:")
                for notice in sorted(set(notices)):
                    print(f"- {notice}")

            summary_rows.append(
                {
                    "game_date": game_date,
                    "events_returned": len(events),
                    "odds_rows": len(odds_df),
                    "books": books,
                    "players": players,
                    "status": "success",
                    "output_file": str(output_path.relative_to(project_root)),
                    "notice": " | ".join(sorted(set(notices))) if notices else None,
                    "error": None,
                }
            )
        except Exception as error:
            print(f"Failed {game_date}: {error}")
            error_text = str(error)
            is_rate_limited = "429" in error_text or "Rate limit" in error_text
            if is_rate_limited:
                consecutive_rate_limits += 1
            else:
                consecutive_rate_limits = 0

            summary_rows.append(
                {
                    "game_date": game_date,
                    "events_returned": None,
                    "odds_rows": None,
                    "books": None,
                    "players": None,
                    "status": "rate_limited" if is_rate_limited else "failed",
                    "output_file": str(output_path.relative_to(project_root)),
                    "notice": None,
                    "error": error_text,
                }
            )

            if is_rate_limited and consecutive_rate_limits >= args.max_consecutive_rate_limits:
                print(
                    "Stopping after "
                    f"{consecutive_rate_limits} consecutive rate-limit responses. "
                    "Rerun later; existing files will be skipped."
                )
                break

            if is_rate_limited and args.rate_limit_sleep_seconds > 0:
                print(f"Sleeping {args.rate_limit_sleep_seconds} seconds after rate limit.")
                time.sleep(args.rate_limit_sleep_seconds)

            if args.stop_on_error:
                raise

        if args.sleep_seconds > 0:
            time.sleep(args.sleep_seconds)

    summary_df = summarize_outputs(summary_rows)
    summary_df.to_csv(summary_path, index=False)
    print("=" * 80)
    print("Historical SGO odds backfill complete")
    print("=" * 80)
    print(f"Summary saved to: {summary_path}")
    if len(summary_df) > 0:
        print(summary_df["status"].value_counts(dropna=False).to_string())
        numeric_rows = pd.to_numeric(summary_df["odds_rows"], errors="coerce").fillna(0)
        print(f"Total odds rows found/saved: {int(numeric_rows.sum())}")

    return summary_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=None, help="Single historical date to fetch in YYYY-MM-DD format.")
    parser.add_argument("--start", default=None, help="Start date in YYYY-MM-DD format.")
    parser.add_argument("--end", default=None, help="End date in YYYY-MM-DD format.")
    parser.add_argument(
        "--seasons",
        default=None,
        help="Comma-separated MLB seasons to fetch. Defaults to the previous three completed seasons.",
    )
    parser.add_argument("--league", default=DEFAULT_LEAGUE)
    parser.add_argument("--odd-id", default=DEFAULT_ODD_ID)
    parser.add_argument("--output-dir", default="data/historical_sgo_batter_hit_odds")
    parser.add_argument("--summary-file", default="reports/historical_sgo_batter_hit_odds_summary.csv")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=10)
    parser.add_argument("--max-dates", type=int, default=None)
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=7.0,
        help="Pause between date requests. Defaults to 7 seconds for the SGO free-plan 10 requests/minute limit.",
    )
    parser.add_argument("--page-sleep-seconds", type=float, default=0.2)
    parser.add_argument("--rate-limit-sleep-seconds", type=float, default=60.0)
    parser.add_argument("--max-consecutive-rate-limits", type=int, default=1)
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--stop-on-error", action="store_true")
    args = parser.parse_args()

    backfill_historical_sgo_odds(args)
