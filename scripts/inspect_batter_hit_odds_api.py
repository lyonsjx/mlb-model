from datetime import date
from pathlib import Path
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))


ODDS_API_BASE_URL = "https://api.the-odds-api.com/v4"
DEFAULT_SPORT = "baseball_mlb"
DEFAULT_MARKET = "batter_hits"
DEFAULT_REGIONS = "us"
DEFAULT_ODDS_FORMAT = "american"
DEFAULT_DATE_FORMAT = "iso"


def fetch_json(url):
    """
    Fetches JSON from The Odds API.
    """
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def get_api_key():
    """
    Reads The Odds API key from the environment.
    """
    api_key = os.getenv("THE_ODDS_API_KEY")

    if not api_key:
        raise EnvironmentError(
            "Missing THE_ODDS_API_KEY. Set it with: export THE_ODDS_API_KEY='your_api_key_here'"
        )

    return api_key


def get_events(api_key, sport, target_date):
    """
    Gets MLB events from The Odds API for one date.
    """
    params = urllib.parse.urlencode(
        {
            "apiKey": api_key,
            "dateFormat": DEFAULT_DATE_FORMAT,
        }
    )
    url = f"{ODDS_API_BASE_URL}/sports/{sport}/events?{params}"
    events = fetch_json(url)

    return [
        event for event in events
        if str(event.get("commence_time", ""))[:10] == str(target_date)
    ]


def get_event_odds(api_key, sport, event_id, regions, market):
    """
    Gets player prop odds for one event.
    """
    params = urllib.parse.urlencode(
        {
            "apiKey": api_key,
            "regions": regions,
            "markets": market,
            "oddsFormat": DEFAULT_ODDS_FORMAT,
            "dateFormat": DEFAULT_DATE_FORMAT,
        }
    )
    url = f"{ODDS_API_BASE_URL}/sports/{sport}/events/{event_id}/odds?{params}"
    return fetch_json(url)


def inspect_batter_hit_odds(prediction_date, sport, regions, market, max_events, max_rows):
    """
    Prints raw market/outcome rows for batter hit odds.
    """
    api_key = get_api_key()
    events = get_events(api_key, sport, prediction_date)

    print(f"Found {len(events)} events for {prediction_date}.")
    print()

    printed_rows = 0
    inspected_events = 0

    for event_index, event in enumerate(events, start=1):
        if inspected_events >= max_events:
            break

        event_id = event.get("id")
        away_team = event.get("away_team")
        home_team = event.get("home_team")
        commence_time = event.get("commence_time")

        print("=" * 120)
        print(f"Event {event_index}: {away_team} at {home_team}")
        print(f"Event ID: {event_id}")
        print(f"Commence time: {commence_time}")
        print("=" * 120)

        event_odds = get_event_odds(
            api_key=api_key,
            sport=sport,
            event_id=event_id,
            regions=regions,
            market=market,
        )

        event_row_count = 0

        for bookmaker in event_odds.get("bookmakers", []):
            sportsbook = bookmaker.get("title") or bookmaker.get("key")

            for market_object in bookmaker.get("markets", []):
                market_key = market_object.get("key")
                last_update = market_object.get("last_update")

                for outcome in market_object.get("outcomes", []):
                    outcome_name = outcome.get("name")
                    player_name = outcome.get("description")
                    point = outcome.get("point")
                    price = outcome.get("price")

                    print(
                        f"book={sportsbook} | "
                        f"market={market_key} | "
                        f"last_update={last_update} | "
                        f"outcome={outcome_name} | "
                        f"player={player_name} | "
                        f"point={point} | "
                        f"price={price}"
                    )

                    printed_rows += 1
                    event_row_count += 1

                    if printed_rows >= max_rows:
                        print()
                        print(f"Stopped after {printed_rows} outcome rows.")
                        return

        if event_row_count == 0:
            print(f"No {market} rows returned for this event.")
        else:
            inspected_events += 1

        print()

    print(f"Inspected {inspected_events} events with returned {market} rows.")
    print(f"Printed {printed_rows} outcome rows.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Odds date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--sport",
        default=DEFAULT_SPORT,
        help="The Odds API sport key. Defaults to baseball_mlb.",
    )
    parser.add_argument(
        "--regions",
        default=DEFAULT_REGIONS,
        help="Odds API regions. Defaults to us.",
    )
    parser.add_argument(
        "--market",
        default=DEFAULT_MARKET,
        help="Odds API market key. Defaults to batter_hits.",
    )
    parser.add_argument(
        "--max-events",
        type=int,
        default=1,
        help="Maximum number of events to inspect. Defaults to 1.",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=120,
        help="Maximum number of outcome rows to print. Defaults to 120.",
    )
    args = parser.parse_args()

    inspect_batter_hit_odds(
        prediction_date=args.date,
        sport=args.sport,
        regions=args.regions,
        market=args.market,
        max_events=args.max_events,
        max_rows=args.max_rows,
    )