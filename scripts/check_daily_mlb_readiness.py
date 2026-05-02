

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import argparse
import json
import os
import urllib.parse
import urllib.request

import pandas as pd


project_root = Path(__file__).resolve().parents[1]

MLB_API_BASE_URL = "https://statsapi.mlb.com/api/v1"
ODDS_API_BASE_URL = "https://api.the-odds-api.com/v4"
ODDS_API_SPORT = "baseball_mlb"
ODDS_API_MARKET = "batter_hits"
ODDS_API_REGIONS = "us"

LOCAL_TIMEZONE = ZoneInfo("America/Toronto")


def fetch_json(url):
    """
    Fetches JSON from a URL.
    """
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def parse_iso_datetime(value):
    """
    Parses an ISO datetime string into a timezone-aware datetime.
    """
    if not value:
        return None

    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def format_local_time(dt):
    """
    Formats a timezone-aware datetime in the local timezone.
    """
    if dt is None:
        return None

    return dt.astimezone(LOCAL_TIMEZONE).strftime("%Y-%m-%d %I:%M %p")


def minutes_until(dt, now_dt):
    """
    Returns whole minutes from now until dt.
    """
    if dt is None:
        return None

    return int((dt - now_dt).total_seconds() // 60)


def classify_game_action(minutes_to_first_pitch, lineups_posted, probable_pitchers_posted):
    """
    Gives a practical action label for one game.
    """
    if minutes_to_first_pitch is None:
        return "UNKNOWN_TIME"

    if minutes_to_first_pitch < 0:
        return "GAME_STARTED"

    if lineups_posted:
        if minutes_to_first_pitch <= 90:
            return "RUN_NOW"
        return "LINEUPS_POSTED_WAIT_FOR_ODDS_WINDOW"

    if probable_pitchers_posted:
        if minutes_to_first_pitch <= 120:
            return "CHECK_LINEUPS_SOON"
        return "WAIT_FOR_LINEUPS"

    return "WAIT_FOR_PROBABLES"


def format_minutes_label(minutes_value):
    """
    Formats minutes to first pitch for display.
    """
    if minutes_value is None:
        return None

    if minutes_value < 0:
        return f"started {abs(minutes_value)} min ago"

    hours = minutes_value // 60
    minutes = minutes_value % 60

    if hours == 0:
        return f"{minutes} min"

    return f"{hours}h {minutes}m"


def get_schedule(game_date):
    """
    Gets MLB schedule data with probable pitchers.
    """
    params = urllib.parse.urlencode(
        {
            "sportId": 1,
            "date": game_date,
            "hydrate": "probablePitcher",
        }
    )
    url = f"{MLB_API_BASE_URL}/schedule?{params}"
    return fetch_json(url)


def get_boxscore(game_pk):
    """
    Gets MLB boxscore data for posted lineups.
    """
    url = f"{MLB_API_BASE_URL}/game/{game_pk}/boxscore"
    return fetch_json(url)


def get_team_abbreviation(game, side, boxscore=None):
    """
    Gets team abbreviation from boxscore first, then schedule fallback.
    """
    if boxscore is not None:
        box_team = boxscore.get("teams", {}).get(side, {}).get("team", {})
        if box_team:
            return box_team.get("abbreviation") or box_team.get("teamCode") or box_team.get("fileCode")

    team = game.get("teams", {}).get(side, {}).get("team", {})
    return team.get("abbreviation") or team.get("teamCode") or team.get("fileCode")


def get_probable_pitcher_name(game, side):
    """
    Gets probable pitcher name from schedule data.
    """
    probable_pitcher = game.get("teams", {}).get(side, {}).get("probablePitcher")

    if not probable_pitcher:
        return None

    return probable_pitcher.get("fullName")


def get_batting_order_count(boxscore, side):
    """
    Counts posted batting order entries for one side.
    """
    return len(boxscore.get("teams", {}).get(side, {}).get("battingOrder", []))


def get_odds_api_key():
    """
    Reads The Odds API key if present.
    """
    return os.getenv("THE_ODDS_API_KEY")


def get_odds_events(api_key, game_date):
    """
    Gets available Odds API MLB events for one date.
    """
    if not api_key:
        return []

    params = urllib.parse.urlencode(
        {
            "apiKey": api_key,
            "dateFormat": "iso",
        }
    )
    url = f"{ODDS_API_BASE_URL}/sports/{ODDS_API_SPORT}/events?{params}"
    events = fetch_json(url)

    return [
        event for event in events
        if str(event.get("commence_time", ""))[:10] == str(game_date)
    ]


def get_event_odds(api_key, event_id):
    """
    Gets batter hit odds for one Odds API event.
    """
    params = urllib.parse.urlencode(
        {
            "apiKey": api_key,
            "regions": ODDS_API_REGIONS,
            "markets": ODDS_API_MARKET,
            "oddsFormat": "american",
            "dateFormat": "iso",
        }
    )
    url = f"{ODDS_API_BASE_URL}/sports/{ODDS_API_SPORT}/events/{event_id}/odds?{params}"
    return fetch_json(url)


def count_pregame_batter_hit_markets(api_key, odds_events):
    """
    Counts odds events that currently have pregame batter_hits markets.
    """
    if not api_key:
        return 0, 0

    events_with_market = 0
    pregame_market_rows = 0

    for event in odds_events:
        event_odds = get_event_odds(api_key, event.get("id"))
        commence_dt = parse_iso_datetime(event_odds.get("commence_time"))
        event_has_market = False

        for bookmaker in event_odds.get("bookmakers", []):
            for market in bookmaker.get("markets", []):
                if market.get("key") != ODDS_API_MARKET:
                    continue

                last_update_dt = parse_iso_datetime(market.get("last_update"))

                if commence_dt is None or last_update_dt is None:
                    continue

                if last_update_dt >= commence_dt:
                    continue

                rows_for_market = len(market.get("outcomes", []))

                if rows_for_market > 0:
                    event_has_market = True
                    pregame_market_rows += rows_for_market

        if event_has_market:
            events_with_market += 1

    return events_with_market, pregame_market_rows


def check_daily_readiness(game_date, check_odds):
    """
    Prints daily MLB readiness for lineups, predictions, and odds pulls.
    """
    schedule = get_schedule(game_date)
    games = []

    for date_group in schedule.get("dates", []):
        games.extend(date_group.get("games", []))

    rows = []
    now_dt = datetime.now(timezone.utc)

    for game in games:
        game_pk = game.get("gamePk")
        game_status = game.get("status", {}).get("detailedState")
        game_time = game.get("gameDate")
        game_time_dt = parse_iso_datetime(game_time)
        game_time_local = format_local_time(game_time_dt)
        minutes_to_first_pitch = minutes_until(game_time_dt, now_dt)
        minutes_to_first_pitch_label = format_minutes_label(minutes_to_first_pitch)

        boxscore = get_boxscore(game_pk)

        away_team = get_team_abbreviation(game, "away", boxscore)
        home_team = get_team_abbreviation(game, "home", boxscore)

        away_batting_order_count = get_batting_order_count(boxscore, "away")
        home_batting_order_count = get_batting_order_count(boxscore, "home")

        away_probable_pitcher = get_probable_pitcher_name(game, "away")
        home_probable_pitcher = get_probable_pitcher_name(game, "home")

        lineups_posted = away_batting_order_count >= 9 and home_batting_order_count >= 9
        probable_pitchers_posted = bool(away_probable_pitcher) and bool(home_probable_pitcher)

        action = classify_game_action(
            minutes_to_first_pitch=minutes_to_first_pitch,
            lineups_posted=lineups_posted,
            probable_pitchers_posted=probable_pitchers_posted,
        )

        rows.append(
            {
                "game_pk": game_pk,
                "game_time_utc": game_time,
                "game_time_local": game_time_local,
                "minutes_to_first_pitch": minutes_to_first_pitch,
                "time_to_first_pitch": minutes_to_first_pitch_label,
                "game_status": game_status,
                "away_team": away_team,
                "home_team": home_team,
                "away_probable_pitcher": away_probable_pitcher,
                "home_probable_pitcher": home_probable_pitcher,
                "away_batting_order_count": away_batting_order_count,
                "home_batting_order_count": home_batting_order_count,
                "probable_pitchers_posted": probable_pitchers_posted,
                "lineups_posted": lineups_posted,
                "recommended_action": action,
            }
        )

    readiness_df = pd.DataFrame(rows)

    print("=" * 100)
    print(f"MLB readiness check for {game_date}")
    print("=" * 100)
    print()

    if len(readiness_df) == 0:
        print("No MLB games found for this date.")
        return

    total_games = len(readiness_df)
    games_with_probables = int(readiness_df["probable_pitchers_posted"].sum())
    games_with_lineups = int(readiness_df["lineups_posted"].sum())
    games_ready_to_run = int((readiness_df["recommended_action"] == "RUN_NOW").sum())
    games_to_check_soon = int((readiness_df["recommended_action"] == "CHECK_LINEUPS_SOON").sum())

    print("Summary")
    print("-" * 100)
    print(f"Scheduled games: {total_games}")
    print(f"Games with both probable starters: {games_with_probables}")
    print(f"Games with both posted batting orders: {games_with_lineups}")
    print(f"Games ready to run now: {games_ready_to_run}")
    print(f"Games to check soon: {games_to_check_soon}")
    print()

    print("Game readiness")
    print("-" * 100)
    display_columns = [
        "game_time_local",
        "time_to_first_pitch",
        "game_status",
        "away_team",
        "home_team",
        "away_probable_pitcher",
        "home_probable_pitcher",
        "away_batting_order_count",
        "home_batting_order_count",
        "lineups_posted",
        "recommended_action",
    ]
    print(readiness_df[display_columns].to_string(index=False))
    print()

    if check_odds:
        api_key = get_odds_api_key()

        print("Odds API readiness")
        print("-" * 100)

        if not api_key:
            print("THE_ODDS_API_KEY is not set, so odds readiness was skipped.")
        else:
            odds_events = get_odds_events(api_key, game_date)
            events_with_market, pregame_market_rows = count_pregame_batter_hit_markets(api_key, odds_events)

            print(f"Odds API events for date: {len(odds_events)}")
            print(f"Events with pregame batter_hits markets: {events_with_market}")
            print(f"Pregame batter_hits outcome rows: {pregame_market_rows}")

        print()

    print("Recommendation")
    print("-" * 100)

    if games_ready_to_run > 0:
        print("At least one game has posted lineups and is inside the main pregame window.")
        print("Run the full prediction + odds workflow now.")
    elif games_with_lineups > 0:
        print("Some lineups are posted, but the games are not yet inside the main odds window.")
        print("You can run predictions now, then rerun odds closer to first pitch.")
    elif games_to_check_soon > 0:
        print("Some games are within 2 hours of first pitch but do not have posted lineups yet.")
        print("Check again soon. Lineups may appear shortly.")
    elif games_with_probables > 0:
        print("Probable starters are available, but posted lineups are not ready yet.")
        print("Try again closer to first pitch, usually 60–90 minutes before game time.")
    else:
        print("Probable starters and lineups are not ready yet.")
        print("Try again later in the day.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--check-odds",
        action="store_true",
        help="Also check whether pregame batter_hits odds are available from The Odds API.",
    )
    args = parser.parse_args()

    check_daily_readiness(args.date, args.check_odds)