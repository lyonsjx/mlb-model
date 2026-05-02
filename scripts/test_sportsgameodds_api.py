from pathlib import Path
import os
import requests


project_root = Path(__file__).resolve().parents[1]
env_path = project_root / ".env"

BASE_URL = "https://api.sportsgameodds.com/v2"


api_key = None


def load_env_value(possible_keys):
    """
    Loads one of several possible keys from environment variables or .env.
    """
    for key in possible_keys:
        value = os.getenv(key)
        if value:
            return key, value.strip()

    if not env_path.exists():
        return None, None

    for line in env_path.read_text().splitlines():
        cleaned = line.strip()

        if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
            continue

        env_key, env_value = cleaned.split("=", 1)
        env_key = env_key.strip()
        env_value = env_value.strip().strip('"').strip("'")

        if env_key in possible_keys:
            return env_key, env_value

    return None, None


def safe_hide_key(text):
    """
    Redacts the API key from printed URLs/bodies.
    """
    if not api_key:
        return text

    return str(text).replace(api_key, "API_KEY_HIDDEN")


def fetch_debug(label, path, params=None, headers=None):
    """
    Fetches an endpoint and prints status/body without crashing on HTTP errors.
    Uses requests instead of urllib to avoid urllib's default blocked user-agent.
    """
    params = params or {}
    headers = headers or {}
    url = f"{BASE_URL}{path}"

    print("=" * 100)
    print(label)
    print("-" * 100)
    print("URL:", safe_hide_key(url))
    print("Params:", {key: ("API_KEY_HIDDEN" if "key" in key.lower() else value) for key, value in params.items()})
    print(
        "Headers:",
        {
            key: ("API_KEY_HIDDEN" if "key" in key.lower() else value)
            for key, value in headers.items()
        },
    )
    print()

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=30,
        )

        print("Final URL:", safe_hide_key(response.url))
        print("HTTP status:", response.status_code)
        print("Response body preview:")
        print(safe_hide_key(response.text[:2000]))

        try:
            parsed = response.json()
            print()
            print("Parsed keys:", parsed.keys() if isinstance(parsed, dict) else type(parsed))

            if isinstance(parsed, dict):
                print("Success:", parsed.get("success"))
                print("Notice:", parsed.get("notice"))
                print("Error:", parsed.get("error"))
                print("Data type:", type(parsed.get("data")))

                if isinstance(parsed.get("data"), list):
                    print("Data rows:", len(parsed.get("data")))
                elif isinstance(parsed.get("data"), dict):
                    print("Data keys:", parsed.get("data").keys())

            print()
            return response.status_code, parsed

        except ValueError:
            print()
            return response.status_code, response.text

    except Exception as error:
        print("Request failed:")
        print(repr(error))
        print()
        return None, None


def summarize_events_response(events_response):
    """
    Prints a compact summary if the events endpoint works.
    """
    if not isinstance(events_response, dict):
        return

    events = events_response.get("data") or []

    if not isinstance(events, list) or len(events) == 0:
        return

    print("=" * 100)
    print("Events response summary")
    print("-" * 100)
    print(f"Events returned: {len(events)}")

    first_event = events[0]
    print("First event keys:", list(first_event.keys()))
    print("First event ID:", first_event.get("eventID"))
    print("League:", first_event.get("leagueID"))
    print("Status:", first_event.get("status"))

    teams = first_event.get("teams") or {}
    away = teams.get("away", {})
    home = teams.get("home", {})
    print("Away team:", away.get("names", {}).get("long") or away.get("teamID"))
    print("Home team:", home.get("names", {}).get("long") or home.get("teamID"))

    odds = first_event.get("odds") or {}
    print("Odds markets on first event:", len(odds))

    player_prop_count = 0
    stat_ids = {}
    bookmaker_ids = set()

    for odd in odds.values():
        stat_entity = odd.get("statEntityID")

        if stat_entity not in ["all", "home", "away", None]:
            player_prop_count += 1
            stat_id = odd.get("statID")
            stat_ids[stat_id] = stat_ids.get(stat_id, 0) + 1

        for bookmaker_id in (odd.get("byBookmaker") or {}).keys():
            bookmaker_ids.add(bookmaker_id)

    print("Player prop markets on first event:", player_prop_count)
    print("Top statIDs:", sorted(stat_ids.items(), key=lambda item: item[1], reverse=True)[:20])
    print("Bookmakers on first event:", sorted(bookmaker_ids))
    print()


def main():
    global api_key

    loaded_key_name, api_key = load_env_value(
        [
            "SPORTSGAMEODDS_KEY",
            "SPORTSGAMEODDS_API_KEY",
        ]
    )

    print("=" * 100)
    print("SportsGameOdds API test")
    print("=" * 100)
    print(f"Project root: {project_root}")
    print(f".env path: {env_path}")
    print(f".env exists: {env_path.exists()}")
    print(f"Loaded key name: {loaded_key_name}")
    print(f"API key loaded: {bool(api_key)}")
    print(f"API key length: {len(api_key) if api_key else None}")

    if api_key:
        print(f"API key preview: {api_key[:6]}...{api_key[-4:]}")
    else:
        print("No API key found. Add SPORTSGAMEODDS_KEY=your_key_here to .env")
        raise SystemExit(1)

    print()

    fetch_debug(
        label="1. /sports with x-api-key header",
        path="/sports",
        headers={
            "x-api-key": api_key,
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )

    fetch_debug(
        label="2. /sports with X-Api-Key header",
        path="/sports",
        headers={
            "X-Api-Key": api_key,
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )

    fetch_debug(
        label="3. /sports with apiKey query parameter",
        path="/sports",
        params={
            "apiKey": api_key,
        },
        headers={
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )

    fetch_debug(
        label="4. /account/usage with x-api-key header",
        path="/account/usage",
        headers={
            "x-api-key": api_key,
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )

    _, events_response_header = fetch_debug(
        label="5. /events MLB with x-api-key header",
        path="/events",
        params={
            "leagueID": "MLB",
            "finalized": "false",
            "oddsAvailable": "true",
            "limit": 5,
        },
        headers={
            "x-api-key": api_key,
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )
    summarize_events_response(events_response_header)

    _, events_response_query = fetch_debug(
        label="6. /events MLB with apiKey query parameter",
        path="/events",
        params={
            "apiKey": api_key,
            "leagueID": "MLB",
            "finalized": "false",
            "oddsAvailable": "true",
            "limit": 5,
        },
        headers={
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )
    summarize_events_response(events_response_query)

    fetch_debug(
        label="7. /events MLB with guessed batter hits wildcard oddID",
        path="/events",
        params={
            "leagueID": "MLB",
            "finalized": "false",
            "oddsAvailable": "true",
            "oddID": "batting_hits-PLAYER_ID-game-ou-over",
            "includeOpposingOdds": "true",
            "limit": 5,
        },
        headers={
            "x-api-key": api_key,
            "Accept": "application/json",
            "User-Agent": "mlb-model/1.0 requests",
        },
    )

    print("=" * 100)
    print("Test complete")
    print("=" * 100)


if __name__ == "__main__":
    main()