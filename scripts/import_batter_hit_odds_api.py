from datetime import date, datetime, timezone
from pathlib import Path
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd


project_root = Path(__file__).resolve().parents[1]
ENV_PATH = project_root / ".env"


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




def load_env_value(key):
    """
    Loads one key from a local .env file if it exists.
    Expected format: KEY=value
    """
    if not ENV_PATH.exists():
        return None

    with ENV_PATH.open("r") as env_file:
        for line in env_file:
            cleaned_line = line.strip()

            if not cleaned_line or cleaned_line.startswith("#"):
                continue

            if "=" not in cleaned_line:
                continue

            env_key, env_value = cleaned_line.split("=", 1)

            if env_key.strip() == key:
                return env_value.strip().strip('"').strip("'")

    return None


def get_api_key():
    """
    Reads The Odds API key from the environment, then falls back to a local .env file.
    """
    api_key = os.getenv("THE_ODDS_API_KEY") or load_env_value("THE_ODDS_API_KEY")

    if not api_key:
        raise EnvironmentError(
            "Missing THE_ODDS_API_KEY. Set it with: export THE_ODDS_API_KEY='your_api_key_here' "
            "or add THE_ODDS_API_KEY=your_api_key_here to a local .env file."
        )

    return api_key


def get_events(api_key, sport, target_date=None):
    """
    Gets MLB events from The Odds API.
    """
    params = urllib.parse.urlencode(
        {
            "apiKey": api_key,
            "dateFormat": DEFAULT_DATE_FORMAT,
        }
    )
    url = f"{ODDS_API_BASE_URL}/sports/{sport}/events?{params}"
    events = fetch_json(url)

    if target_date is None:
        return events

    target_date_string = str(target_date)

    return [
        event for event in events
        if str(event.get("commence_time", ""))[:10] == target_date_string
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


def normalize_team_abbreviation(team_name):
    """
    Maps common Odds API team names to the same abbreviations used by the prediction report.
    """
    team_map = {
        "Arizona Diamondbacks": "AZ",
        "Athletics": "ATH",
        "Atlanta Braves": "ATL",
        "Baltimore Orioles": "BAL",
        "Boston Red Sox": "BOS",
        "Chicago Cubs": "CHC",
        "Chicago White Sox": "CWS",
        "Cincinnati Reds": "CIN",
        "Cleveland Guardians": "CLE",
        "Colorado Rockies": "COL",
        "Detroit Tigers": "DET",
        "Houston Astros": "HOU",
        "Kansas City Royals": "KC",
        "Los Angeles Angels": "LAA",
        "Los Angeles Dodgers": "LAD",
        "Miami Marlins": "MIA",
        "Milwaukee Brewers": "MIL",
        "Minnesota Twins": "MIN",
        "New York Mets": "NYM",
        "New York Yankees": "NYY",
        "Philadelphia Phillies": "PHI",
        "Pittsburgh Pirates": "PIT",
        "San Diego Padres": "SD",
        "San Francisco Giants": "SF",
        "Seattle Mariners": "SEA",
        "St. Louis Cardinals": "STL",
        "Tampa Bay Rays": "TB",
        "Texas Rangers": "TEX",
        "Toronto Blue Jays": "TOR",
        "Washington Nationals": "WSH",
    }

    return team_map.get(team_name, team_name)


def infer_player_team(player_name, home_team, away_team):
    """
    Placeholder for team inference.

    The Odds API player prop outcomes usually include player names but not always player teams.
    We leave team blank here and resolve it later by matching against the prediction report.
    """
    return None


def parse_iso_datetime(value):
    """
    Parses an ISO datetime from The Odds API into a timezone-aware datetime.
    """
    if not value:
        return None

    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def parse_batter_hits_odds(event_odds, prediction_date, require_pregame_odds=True):
    """
    Converts The Odds API event odds response into our local batter_hit_odds CSV shape.
    """
    rows = []

    home_team_name = event_odds.get("home_team")
    away_team_name = event_odds.get("away_team")
    home_team = normalize_team_abbreviation(home_team_name)
    away_team = normalize_team_abbreviation(away_team_name)
    event_commence_time = event_odds.get("commence_time")
    event_commence_dt = parse_iso_datetime(event_commence_time)

    for bookmaker in event_odds.get("bookmakers", []):
        sportsbook = bookmaker.get("title") or bookmaker.get("key")

        for market in bookmaker.get("markets", []):
            market_key = market.get("key")
            market_last_update = market.get("last_update")
            market_last_update_dt = parse_iso_datetime(market_last_update)
            is_pregame_odds = (
                event_commence_dt is not None
                and market_last_update_dt is not None
                and market_last_update_dt < event_commence_dt
            )

            if market_key != DEFAULT_MARKET:
                continue

            if require_pregame_odds and not is_pregame_odds:
                continue

            for outcome in market.get("outcomes", []):
                outcome_name = outcome.get("name")
                player_name = outcome.get("description")
                line = outcome.get("point")
                american_odds = outcome.get("price")

                if not player_name:
                    continue

                if outcome_name != "Over":
                    continue

                if line != 0.5:
                    continue

                rows.append(
                    {
                        "game_date": prediction_date,
                        "batter_name": player_name,
                        "team": infer_player_team(player_name, home_team, away_team),
                        "market": "over_hits",
                        "line": line,
                        "american_odds": american_odds,
                        "sportsbook": sportsbook,
                        "home_team": home_team,
                        "away_team": away_team,
                        "event_id": event_odds.get("id"),
                        "commence_time": event_commence_time,
                        "last_update": market_last_update,
                        "is_pregame_odds": is_pregame_odds,
                    }
                )

    return rows


def attach_team_from_predictions(odds_df, prediction_date):
    """
    Fills the team column by matching odds player names to the prediction report.
    """
    predictions_path = project_root / "reports" / f"batter_hit_predictions_{prediction_date}.csv"

    if not predictions_path.exists():
        print(
            f"Prediction report not found at {predictions_path}. "
            "Team will remain blank in the odds CSV."
        )
        return odds_df

    predictions_df = pd.read_csv(predictions_path)

    predictions_df["join_batter_name"] = predictions_df["batter_name"].apply(normalize_name)
    predictions_df = predictions_df[["join_batter_name", "team"]].drop_duplicates()

    odds_df["join_batter_name"] = odds_df["batter_name"].apply(normalize_name)

    odds_df = odds_df.merge(
        predictions_df,
        how="left",
        on="join_batter_name",
        suffixes=("", "_prediction"),
    )

    odds_df["team"] = odds_df["team"].fillna(odds_df["team_prediction"])

    odds_df = odds_df.drop(columns=["join_batter_name", "team_prediction"])

    return odds_df


def normalize_name(name):
    """
    Normalizes player names for simple matching.
    """
    if pd.isna(name):
        return None

    return (
        str(name)
        .strip()
        .lower()
        .replace(".", "")
        .replace("'", "")
        .replace("’", "")
    )


def import_batter_hit_odds(prediction_date, sport, regions, market, output_file, sleep_seconds, require_pregame_odds):
    """
    Imports batter hit odds from The Odds API into a CSV that our edge script can read.
    """
    api_key = get_api_key()
    events = get_events(api_key, sport, prediction_date)

    print(f"Found {len(events)} events for {prediction_date}.")
    if require_pregame_odds:
        print("Keeping only odds where last_update is before commence_time.")
    else:
        print("Including live/in-game odds.")

    rows = []

    for index, event in enumerate(events, start=1):
        event_id = event.get("id")
        away_team = event.get("away_team")
        home_team = event.get("home_team")

        print(f"Fetching batter hit odds {index}/{len(events)}: {away_team} at {home_team}")

        event_odds = get_event_odds(
            api_key=api_key,
            sport=sport,
            event_id=event_id,
            regions=regions,
            market=market,
        )

        rows.extend(
            parse_batter_hits_odds(
                event_odds,
                prediction_date,
                require_pregame_odds=require_pregame_odds,
            )
        )

        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    output_path = Path(output_file)

    if not output_path.is_absolute():
        output_path = project_root / output_path

    output_path.parent.mkdir(exist_ok=True)

    if not rows:
        print("No batter hit odds were returned.")
        empty_df = pd.DataFrame(
            columns=[
                "game_date",
                "batter_name",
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
            ]
        )
        empty_df.to_csv(output_path, index=False)
        print(f"Saved empty odds file to: {output_path}")
        return

    odds_df = pd.DataFrame(rows)
    odds_df = attach_team_from_predictions(odds_df, prediction_date)

    # Keep the core columns first so add_odds_to_batter_hit_predictions.py can read this directly.
    output_columns = [
        "game_date",
        "batter_name",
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
    ]

    odds_df = odds_df[output_columns]
    odds_df = odds_df.sort_values(["batter_name", "sportsbook"]).reset_index(drop=True)
    odds_df.to_csv(output_path, index=False)

    matched_team_count = odds_df["team"].notna().sum()

    print()
    print("Imported batter hit odds.")
    print(f"Rows saved: {len(odds_df)}")
    print(f"Rows with matched team: {matched_team_count}")
    print(f"Saved odds CSV to: {output_path}")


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
        "--output-file",
        default="data/batter_hit_odds.csv",
        help="Output CSV path. Defaults to data/batter_hit_odds.csv.",
    )
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=0.2,
        help="Pause between event odds requests. Defaults to 0.2 seconds.",
    )
    parser.add_argument(
        "--include-live-odds",
        action="store_true",
        help="Include odds updated after game start. By default, only pregame odds are saved.",
    )
    args = parser.parse_args()

    import_batter_hit_odds(
        prediction_date=args.date,
        sport=args.sport,
        regions=args.regions,
        market=args.market,
        output_file=args.output_file,
        sleep_seconds=args.sleep_seconds,
        require_pregame_odds=not args.include_live_odds,
    )