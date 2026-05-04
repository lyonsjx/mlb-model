from __future__ import annotations

from datetime import date
from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import sys
import time
import urllib.request

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


MLB_LIVE_FEED_URL = "https://statsapi.mlb.com/api/v1.1/game/{game_pk}/feed/live"


def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def to_int(value):
    if value in (None, ""):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def to_float(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_wind_speed_mph(wind_text: str | None) -> int | None:
    if not wind_text:
        return None
    match = re.search(r"(\d+)\s*mph", wind_text, flags=re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1))


def parse_wind_direction_flags(wind_text: str | None) -> dict[str, int | None]:
    if not wind_text:
        return {
            "wind_out_to_field": None,
            "wind_in_from_field": None,
            "wind_crossfield": None,
        }

    wind_lower = wind_text.lower()
    is_out = "out to" in wind_lower
    is_in = "in from" in wind_lower
    is_cross = "left to right" in wind_lower or "right to left" in wind_lower or "cross" in wind_lower

    return {
        "wind_out_to_field": int(is_out),
        "wind_in_from_field": int(is_in),
        "wind_crossfield": int(is_cross),
    }


def roof_flags(roof_type: str | None) -> dict[str, int | None]:
    if not roof_type:
        return {
            "roof_is_open": None,
            "roof_is_dome": None,
            "roof_is_retractable": None,
        }

    roof_lower = roof_type.lower()
    return {
        "roof_is_open": int("open" in roof_lower),
        "roof_is_dome": int("dome" in roof_lower or "fixed" in roof_lower),
        "roof_is_retractable": int("retractable" in roof_lower),
    }


def turf_flags(turf_type: str | None) -> dict[str, int | None]:
    if not turf_type:
        return {
            "turf_is_grass": None,
            "turf_is_artificial": None,
        }

    turf_lower = turf_type.lower()
    return {
        "turf_is_grass": int("grass" in turf_lower),
        "turf_is_artificial": int("artificial" in turf_lower or "turf" in turf_lower),
    }


def day_night_flags(day_night: str | None) -> dict[str, int | None]:
    if not day_night:
        return {
            "is_day_game": None,
            "is_night_game": None,
        }

    value = day_night.lower()
    return {
        "is_day_game": int(value == "day"),
        "is_night_game": int(value == "night"),
    }


def ensure_game_context_table():
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS game_context_features (
                    game_pk BIGINT PRIMARY KEY,
                    game_date DATE,
                    game_datetime_utc TEXT,
                    day_night TEXT,
                    is_day_game INTEGER,
                    is_night_game INTEGER,
                    away_team TEXT,
                    home_team TEXT,
                    venue_id BIGINT,
                    venue_name TEXT,
                    venue_city TEXT,
                    venue_state TEXT,
                    venue_latitude DOUBLE PRECISION,
                    venue_longitude DOUBLE PRECISION,
                    venue_elevation_ft DOUBLE PRECISION,
                    venue_azimuth_angle DOUBLE PRECISION,
                    roof_type TEXT,
                    roof_is_open INTEGER,
                    roof_is_dome INTEGER,
                    roof_is_retractable INTEGER,
                    turf_type TEXT,
                    turf_is_grass INTEGER,
                    turf_is_artificial INTEGER,
                    left_line_ft DOUBLE PRECISION,
                    left_center_ft DOUBLE PRECISION,
                    center_ft DOUBLE PRECISION,
                    right_center_ft DOUBLE PRECISION,
                    right_line_ft DOUBLE PRECISION,
                    weather_condition TEXT,
                    temperature_f DOUBLE PRECISION,
                    wind_text TEXT,
                    wind_speed_mph DOUBLE PRECISION,
                    wind_out_to_field INTEGER,
                    wind_in_from_field INTEGER,
                    wind_crossfield INTEGER,
                    imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE INDEX IF NOT EXISTS idx_game_context_features_date
                ON game_context_features (game_date);

                CREATE INDEX IF NOT EXISTS idx_game_context_features_home_team
                ON game_context_features (home_team);
                """
            )
        )


def extract_context(game_pk: int, data: dict) -> dict:
    game_data = data.get("gameData", {})
    venue = game_data.get("venue", {}) or {}
    venue_location = venue.get("location", {}) or {}
    coordinates = venue_location.get("defaultCoordinates", {}) or {}
    field_info = venue.get("fieldInfo", {}) or {}
    weather = game_data.get("weather", {}) or {}
    datetime_info = game_data.get("datetime", {}) or {}
    teams = game_data.get("teams", {}) or {}

    roof = roof_flags(field_info.get("roofType"))
    turf = turf_flags(field_info.get("turfType"))
    day_night = day_night_flags(datetime_info.get("dayNight"))
    wind = parse_wind_direction_flags(weather.get("wind"))

    return {
        "game_pk": game_pk,
        "game_date": datetime_info.get("officialDate") or datetime_info.get("originalDate"),
        "game_datetime_utc": datetime_info.get("dateTime"),
        "day_night": datetime_info.get("dayNight"),
        **day_night,
        "away_team": (teams.get("away") or {}).get("abbreviation"),
        "home_team": (teams.get("home") or {}).get("abbreviation"),
        "venue_id": to_int(venue.get("id")),
        "venue_name": venue.get("name"),
        "venue_city": venue_location.get("city"),
        "venue_state": venue_location.get("stateAbbrev") or venue_location.get("state"),
        "venue_latitude": to_float(coordinates.get("latitude")),
        "venue_longitude": to_float(coordinates.get("longitude")),
        "venue_elevation_ft": to_float(venue_location.get("elevation")),
        "venue_azimuth_angle": to_float(venue_location.get("azimuthAngle")),
        "roof_type": field_info.get("roofType"),
        **roof,
        "turf_type": field_info.get("turfType"),
        **turf,
        "left_line_ft": to_float(field_info.get("leftLine")),
        "left_center_ft": to_float(field_info.get("leftCenter")),
        "center_ft": to_float(field_info.get("center")),
        "right_center_ft": to_float(field_info.get("rightCenter")),
        "right_line_ft": to_float(field_info.get("rightLine")),
        "weather_condition": weather.get("condition"),
        "temperature_f": to_float(weather.get("temp")),
        "wind_text": weather.get("wind"),
        "wind_speed_mph": to_float(parse_wind_speed_mph(weather.get("wind"))),
        **wind,
    }


def upsert_context(row: dict):
    columns = list(row.keys())
    insert_columns = ", ".join(columns)
    values = ", ".join(f":{column}" for column in columns)
    update_columns = ", ".join(
        f"{column} = EXCLUDED.{column}"
        for column in columns
        if column != "game_pk"
    )

    with engine.begin() as conn:
        conn.execute(
            text(
                f"""
                INSERT INTO game_context_features ({insert_columns})
                VALUES ({values})
                ON CONFLICT (game_pk) DO UPDATE SET
                    {update_columns},
                    imported_at = NOW();
                """
            ),
            row,
        )


def fetch_and_store_context(game_pk: int) -> tuple[int, bool, str | None]:
    try:
        data = fetch_json(MLB_LIVE_FEED_URL.format(game_pk=game_pk))
        row = extract_context(game_pk, data)
        upsert_context(row)
        return game_pk, True, None
    except Exception as exc:
        return game_pk, False, str(exc)


def get_candidate_game_pks(
    target_date: str | None,
    start_date: str | None,
    end_date: str | None,
    include_existing: bool,
    limit: int | None,
) -> list[int]:
    filters = []
    params = {}

    if target_date:
        filters.append("game_date = :target_date")
        params["target_date"] = target_date
    if start_date:
        filters.append("game_date >= :start_date")
        params["start_date"] = start_date
    if end_date:
        filters.append("game_date <= :end_date")
        params["end_date"] = end_date

    source_filter = ""
    if filters:
        source_filter = "WHERE " + " AND ".join(filters)

    candidate_filters = ["g.game_pk IS NOT NULL"]
    if not include_existing:
        candidate_filters.append("g.game_pk NOT IN (SELECT game_pk FROM game_context_features)")

    candidate_filter_sql = "WHERE " + " AND ".join(candidate_filters)

    limit_sql = ""
    if limit:
        limit_sql = "LIMIT :limit"
        params["limit"] = limit

    query = f"""
    WITH games AS (
        SELECT DISTINCT game_pk
        FROM batter_rolling_features
        {source_filter}
        UNION
        SELECT DISTINCT game_pk
        FROM daily_lineups
        {source_filter}
    )
    SELECT g.game_pk
    FROM games g
    {candidate_filter_sql}
    ORDER BY g.game_pk
    {limit_sql};
    """

    with engine.connect() as conn:
        return [int(row.game_pk) for row in conn.execute(text(query), params)]


def import_game_context(
    target_date: str | None,
    start_date: str | None,
    end_date: str | None,
    include_existing: bool,
    limit: int | None,
    sleep_seconds: float,
    workers: int,
):
    ensure_game_context_table()

    game_pks = get_candidate_game_pks(target_date, start_date, end_date, include_existing, limit)

    print("MLB game context import")
    print("=" * 80)
    print(f"Target date: {target_date or 'all available dates'}")
    if start_date or end_date:
        print(f"Date range: {start_date or 'beginning'} to {end_date or 'latest'}")
    print(f"Games to fetch: {len(game_pks)}")

    imported_count = 0
    failed_count = 0

    if workers <= 1:
        for index, game_pk in enumerate(game_pks, start=1):
            print(f"[{index}/{len(game_pks)}] Fetching game context for {game_pk}", flush=True)
            _, success, error = fetch_and_store_context(game_pk)
            if success:
                imported_count += 1
            else:
                failed_count += 1
                print(f"Failed game_pk={game_pk}: {error}", flush=True)

            if sleep_seconds > 0 and index < len(game_pks):
                time.sleep(sleep_seconds)
    else:
        print(f"Fetching with {workers} workers", flush=True)
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_lookup = {
                executor.submit(fetch_and_store_context, game_pk): game_pk
                for game_pk in game_pks
            }

            for index, future in enumerate(as_completed(future_lookup), start=1):
                game_pk, success, error = future.result()
                if success:
                    imported_count += 1
                else:
                    failed_count += 1
                    print(f"Failed game_pk={game_pk}: {error}", flush=True)

                if index == 1 or index % 50 == 0 or index == len(game_pks):
                    print(f"[{index}/{len(game_pks)}] Imported game context rows", flush=True)

                if sleep_seconds > 0 and index < len(game_pks):
                    time.sleep(sleep_seconds)

    print("=" * 80)
    print(f"Imported/updated: {imported_count}")
    print(f"Failed: {failed_count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=None, help="Optional game date in YYYY-MM-DD format.")
    parser.add_argument("--start-date", default=None, help="Optional start date in YYYY-MM-DD format.")
    parser.add_argument("--end-date", default=None, help="Optional end date in YYYY-MM-DD format.")
    parser.add_argument("--include-existing", action="store_true", help="Refresh games that already have context rows.")
    parser.add_argument("--limit", type=int, default=None, help="Optional max number of games to fetch.")
    parser.add_argument("--sleep-seconds", type=float, default=0.0, help="Delay between MLB API requests.")
    parser.add_argument("--workers", type=int, default=8, help="Number of parallel MLB API fetch workers.")
    parser.add_argument(
        "--today",
        action="store_true",
        help="Fetch context for today's games. Ignored when --date is provided.",
    )
    args = parser.parse_args()

    target_date = args.date
    if args.today and not target_date:
        target_date = date.today().strftime("%Y-%m-%d")

    import_game_context(
        target_date=target_date,
        start_date=args.start_date,
        end_date=args.end_date,
        include_existing=args.include_existing,
        limit=args.limit,
        sleep_seconds=args.sleep_seconds,
        workers=args.workers,
    )
