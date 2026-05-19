

from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import argparse
import os
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
import requests


project_root = Path(__file__).resolve().parents[1]
ENV_PATH = project_root / ".env"

SGO_BASE_URL = "https://api.sportsgameodds.com/v2"
DEFAULT_LEAGUE = "MLB"
DEFAULT_ODD_ID = "batting_hits-PLAYER_ID-game-ou-over"
DEFAULT_MARKET = "over_hits"
DEFAULT_USER_AGENT = "mlb-model/1.0 requests"
DEFAULT_RATE_LIMIT_RETRIES = int(os.getenv("SGO_RATE_LIMIT_RETRIES", "3"))
DEFAULT_RATE_LIMIT_SLEEP_SECONDS = float(os.getenv("SGO_RATE_LIMIT_SLEEP_SECONDS", "65"))
DEFAULT_MLB_SCHEDULE_TIMEZONE = os.getenv("MLB_SCHEDULE_TIMEZONE", "America/Toronto")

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

ODDS_DEDUPE_COLUMNS = [
    "game_date",
    "event_id",
    "batter_name",
    "team",
    "market",
    "line",
    "sportsbook",
    "side",
]

TEAM_NAME_TO_ABBR = {
    "Arizona Diamondbacks": "ARI",
    "Athletics": "ATH",
    "Atlanta Braves": "ATL",
    "Baltimore Orioles": "BAL",
    "Boston Red Sox": "BOS",
    "Chicago Cubs": "CHC",
    "Chicago White Sox": "CHW",
    "Cincinnati Reds": "CIN",
    "Cleveland Guardians": "CLE",
    "Colorado Rockies": "COL",
    "Detroit Tigers": "DET",
    "Houston Astros": "HOU",
    "Kansas City Royals": "KCR",
    "Los Angeles Angels": "LAA",
    "Los Angeles Dodgers": "LAD",
    "Miami Marlins": "MIA",
    "Milwaukee Brewers": "MIL",
    "Minnesota Twins": "MIN",
    "New York Mets": "NYM",
    "New York Yankees": "NYY",
    "Philadelphia Phillies": "PHI",
    "Pittsburgh Pirates": "PIT",
    "San Diego Padres": "SDP",
    "San Francisco Giants": "SFG",
    "Seattle Mariners": "SEA",
    "St. Louis Cardinals": "STL",
    "Tampa Bay Rays": "TBR",
    "Texas Rangers": "TEX",
    "Toronto Blue Jays": "TOR",
    "Washington Nationals": "WSN",
}


class SportsGameOddsRateLimitError(RuntimeError):
    def __init__(self, message, retry_after_seconds=None):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


def parse_retry_after_seconds(value):
    if not value:
        return None

    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        pass

    try:
        retry_at = parsedate_to_datetime(str(value))
    except (TypeError, ValueError, IndexError, OverflowError):
        return None

    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)

    return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())


def one_day_window(game_date: str) -> tuple[str, str]:
    """
    Returns the inclusive/exclusive SportsGameOdds date window for one MLB slate date.

    MLB slate dates are local baseball dates, not UTC calendar dates. A west-coast
    first pitch can occur after midnight UTC while still belonging to the previous
    MLB date.
    """
    slate_date = datetime.strptime(str(game_date), "%Y-%m-%d").date()
    schedule_timezone = mlb_schedule_timezone()
    start_local = datetime.combine(slate_date, datetime.min.time(), tzinfo=schedule_timezone)
    end_local = start_local + timedelta(days=1)
    return (
        start_local.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        end_local.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    )


def mlb_schedule_timezone() -> ZoneInfo:
    try:
        return ZoneInfo(DEFAULT_MLB_SCHEDULE_TIMEZONE)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def parse_bool_series(series):
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes", "y"])


def utc_timestamp(value=None):
    if value is None:
        return pd.Timestamp.now(tz="UTC")

    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def align_odds_output_columns(df):
    output_df = df.copy()
    for column in OUTPUT_COLUMNS:
        if column not in output_df.columns:
            output_df[column] = pd.NA
    return output_df[OUTPUT_COLUMNS].copy()


def odds_row_key(df):
    available_columns = [column for column in ODDS_DEDUPE_COLUMNS if column in df.columns]
    if not available_columns:
        return pd.Series([""] * len(df), index=df.index)

    return (
        df[available_columns]
        .astype("string")
        .fillna("__missing__")
        .agg("|".join, axis=1)
    )


def still_pregame_mask(df, now_utc=None):
    if len(df) == 0:
        return pd.Series([], dtype=bool, index=df.index)

    output_df = align_odds_output_columns(df)
    now = utc_timestamp(now_utc)
    commence_time = pd.to_datetime(output_df["commence_time"], errors="coerce", utc=True)
    last_update = pd.to_datetime(output_df["last_update"], errors="coerce", utc=True)

    if "is_pregame_odds" in output_df.columns:
        is_pregame = parse_bool_series(output_df["is_pregame_odds"])
    else:
        is_pregame = last_update.lt(commence_time)

    event_started = parse_bool_series(output_df["event_started"])
    return commence_time.gt(now) & is_pregame & ~event_started


def load_cached_odds_frames(output_path, prediction_date):
    frames = []
    candidate_paths = []

    if output_path.exists():
        candidate_paths.append(output_path)

    snapshot_dir = project_root / "data" / "odds_snapshots"
    if snapshot_dir.exists():
        candidate_paths.extend(
            sorted(snapshot_dir.glob(f"batter_hit_odds_sgo_{prediction_date}_*.csv"))
        )

    for candidate_path in candidate_paths:
        try:
            cached_df = pd.read_csv(candidate_path)
        except Exception as error:
            print(f"Cached odds read skipped for {candidate_path}: {error}")
            continue

        if len(cached_df) == 0:
            continue

        frames.append(align_odds_output_columns(cached_df))

    return frames


def merge_with_cached_pregame_odds(fresh_odds_df, output_path, prediction_date, now_utc=None):
    """
    Keeps still-pregame odds rows from earlier same-day imports when a later
    SportsGameOdds response is thinner. Fresh rows always win for the same
    player/book/market key, so line movement is still reflected when available.
    """
    fresh_df = align_odds_output_columns(fresh_odds_df)
    cached_frames = load_cached_odds_frames(Path(output_path), prediction_date)

    if not cached_frames:
        return fresh_df

    cached_df = pd.concat(cached_frames, ignore_index=True)
    cached_df = cached_df[still_pregame_mask(cached_df, now_utc=now_utc)].copy()

    if len(cached_df) == 0:
        return fresh_df

    cached_df["_odds_row_key"] = odds_row_key(cached_df)
    cached_df["_last_update_sort"] = pd.to_datetime(
        cached_df["last_update"],
        errors="coerce",
        utc=True,
    )
    cached_df = (
        cached_df.sort_values("_last_update_sort")
        .drop_duplicates(subset=["_odds_row_key"], keep="last")
        .drop(columns=["_last_update_sort"])
    )

    fresh_keys = set(odds_row_key(fresh_df)) if len(fresh_df) else set()
    carry_forward_df = cached_df[~cached_df["_odds_row_key"].isin(fresh_keys)].copy()
    carry_forward_df = carry_forward_df.drop(columns=["_odds_row_key"], errors="ignore")

    if len(carry_forward_df) == 0:
        return fresh_df

    merged_df = pd.concat([fresh_df, carry_forward_df], ignore_index=True)
    merged_df = merged_df[OUTPUT_COLUMNS].sort_values(
        ["game_date", "event_id", "batter_name", "sportsbook"],
        na_position="last",
    )
    print(
        "Carried forward still-pregame odds rows from earlier same-day imports: "
        f"{len(carry_forward_df)}"
    )
    return merged_df.reset_index(drop=True)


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
    Reads the SportsGameOdds API key from the environment, then falls back to .env.
    """
    api_key = (
        os.getenv("SPORTSGAMEODDS_KEY")
        or os.getenv("SPORTSGAMEODDS_API_KEY")
        or load_env_value("SPORTSGAMEODDS_KEY")
        or load_env_value("SPORTSGAMEODDS_API_KEY")
    )

    if not api_key:
        raise EnvironmentError(
            "Missing SportsGameOdds API key. Add SPORTSGAMEODDS_KEY=your_key_here "
            "or SPORTSGAMEODDS_API_KEY=your_key_here to your environment or local .env file."
        )

    return api_key


def api_key_fingerprint(api_key):
    """
    Returns a safe short fingerprint for logs without exposing the full key.
    """
    if not api_key:
        return "none"

    return f"{api_key[:4]}...{api_key[-4:]}"


def parse_iso_datetime(value):
    """
    Parses an ISO datetime string into a timezone-aware datetime.
    """
    if not value:
        return None

    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def event_mlb_game_date(event) -> str | None:
    """
    Returns the MLB slate date for an SGO event using the configured schedule timezone.
    """
    starts_at = (event.get("status") or {}).get("startsAt")
    start_dt = parse_iso_datetime(starts_at)
    if start_dt is None:
        return None

    return start_dt.astimezone(mlb_schedule_timezone()).date().isoformat()


def normalize_team_abbreviation(team_object):
    """
    Gets a consistent MLB team abbreviation from a SportsGameOdds team object.
    """
    if not team_object:
        return None

    names = team_object.get("names") or {}
    short_name = names.get("short")
    long_name = names.get("long")

    if short_name:
        if short_name == "SD":
            return "SDP"
        if short_name == "SF":
            return "SFG"
        if short_name == "KC":
            return "KCR"
        if short_name == "TB":
            return "TBR"
        return short_name

    return TEAM_NAME_TO_ABBR.get(long_name, long_name)


def format_player_name(player_id, event_players):
    """
    Converts a SportsGameOdds player ID into a readable player name.
    Prefer the event players dictionary when available.
    """
    if not player_id:
        return None

    player = (event_players or {}).get(player_id) or {}
    player_names = player.get("names") or {}

    for name_key in ["long", "full", "display", "medium", "short"]:
        if player_names.get(name_key):
            return player_names[name_key]

    if player.get("name"):
        return player["name"]

    parts = str(player_id).split("_")

    if len(parts) >= 3:
        name_parts = parts[:-2]
    else:
        name_parts = parts

    return " ".join(part.capitalize() for part in name_parts)


def infer_player_team(player_id, event_players, home_team, away_team):
    """
    Infers player team abbreviation from the event players dictionary when possible.
    """
    player = (event_players or {}).get(player_id) or {}
    player_team_id = player.get("teamID") or player.get("teamId")

    if player_team_id:
        if str(player_team_id).endswith("_MLB"):
            team_slug = str(player_team_id).replace("_MLB", "")
            slug_to_abbr = {
                "ARIZONA_DIAMONDBACKS": "ARI",
                "ATHLETICS": "ATH",
                "ATLANTA_BRAVES": "ATL",
                "BALTIMORE_ORIOLES": "BAL",
                "BOSTON_RED_SOX": "BOS",
                "CHICAGO_CUBS": "CHC",
                "CHICAGO_WHITE_SOX": "CHW",
                "CINCINNATI_REDS": "CIN",
                "CLEVELAND_GUARDIANS": "CLE",
                "COLORADO_ROCKIES": "COL",
                "DETROIT_TIGERS": "DET",
                "HOUSTON_ASTROS": "HOU",
                "KANSAS_CITY_ROYALS": "KCR",
                "LOS_ANGELES_ANGELS": "LAA",
                "LOS_ANGELES_DODGERS": "LAD",
                "MIAMI_MARLINS": "MIA",
                "MILWAUKEE_BREWERS": "MIL",
                "MINNESOTA_TWINS": "MIN",
                "NEW_YORK_METS": "NYM",
                "NEW_YORK_YANKEES": "NYY",
                "PHILADELPHIA_PHILLIES": "PHI",
                "PITTSBURGH_PIRATES": "PIT",
                "SAN_DIEGO_PADRES": "SDP",
                "SAN_FRANCISCO_GIANTS": "SFG",
                "SEATTLE_MARINERS": "SEA",
                "ST_LOUIS_CARDINALS": "STL",
                "TAMPA_BAY_RAYS": "TBR",
                "TEXAS_RANGERS": "TEX",
                "TORONTO_BLUE_JAYS": "TOR",
                "WASHINGTON_NATIONALS": "WSN",
            }
            return slug_to_abbr.get(team_slug)

    # Fallback: do not guess from player name. The edge join can still match on player name.
    return None


def american_to_implied_probability(american_odds):
    """
    Converts American odds to implied probability percentage.
    """
    if pd.isna(american_odds):
        return None

    odds = int(american_odds)

    if odds > 0:
        return round(100 / (odds + 100) * 100, 1)

    return round(abs(odds) / (abs(odds) + 100) * 100, 1)


def fetch_events(
    api_key,
    league,
    odd_id,
    limit,
    cursor=None,
    finalized="false",
    odds_available="true",
    starts_after=None,
    starts_before=None,
):
    """
    Fetches one page of SportsGameOdds events for MLB batter hit odds.
    """
    params = {
        "leagueID": league,
        "finalized": finalized,
        "oddsAvailable": odds_available,
        "oddID": odd_id,
        "includeOpposingOdds": "true",
        "limit": limit,
    }

    if starts_after:
        params["startsAfter"] = starts_after

    if starts_before:
        params["startsBefore"] = starts_before

    if cursor:
        params["cursor"] = cursor

    response = requests.get(
        f"{SGO_BASE_URL}/events",
        params=params,
        headers={
            "x-api-key": api_key,
            "Accept": "application/json",
            "User-Agent": DEFAULT_USER_AGENT,
        },
        timeout=30,
    )

    if response.status_code == 429:
        raise SportsGameOddsRateLimitError(
            f"SportsGameOdds request failed with HTTP {response.status_code}: {response.text[:1000]}",
            retry_after_seconds=parse_retry_after_seconds(response.headers.get("Retry-After")),
        )

    if response.status_code != 200:
        raise RuntimeError(
            f"SportsGameOdds request failed with HTTP {response.status_code}: {response.text[:1000]}"
        )

    payload = response.json()

    if not payload.get("success"):
        raise RuntimeError(f"SportsGameOdds request was not successful: {payload}")

    return payload


def get_all_events(
    api_key,
    league,
    odd_id,
    limit,
    max_pages,
    sleep_seconds,
    finalized="false",
    odds_available="true",
    starts_after=None,
    starts_before=None,
):
    """
    Fetches SportsGameOdds event pages with cursor pagination.
    """
    events = []
    cursor = None
    page_count = 0
    notices = []

    while True:
        page_count += 1
        rate_limit_attempt = 0

        while True:
            try:
                payload = fetch_events(
                    api_key=api_key,
                    league=league,
                    odd_id=odd_id,
                    limit=limit,
                    cursor=cursor,
                    finalized=finalized,
                    odds_available=odds_available,
                    starts_after=starts_after,
                    starts_before=starts_before,
                )
                break
            except RuntimeError as error:
                error_text = str(error).lower()
                is_rate_limited = (
                    isinstance(error, SportsGameOddsRateLimitError)
                    or "http 429" in error_text
                    or "rate limit exceeded" in error_text
                )

                if not is_rate_limited or rate_limit_attempt >= DEFAULT_RATE_LIMIT_RETRIES:
                    raise

                rate_limit_attempt += 1
                retry_sleep_seconds = (
                    error.retry_after_seconds
                    if isinstance(error, SportsGameOddsRateLimitError) and error.retry_after_seconds is not None
                    else DEFAULT_RATE_LIMIT_SLEEP_SECONDS
                )
                print(
                    "SportsGameOdds rate limit hit. "
                    f"Sleeping {retry_sleep_seconds:g} seconds before retry "
                    f"{rate_limit_attempt}/{DEFAULT_RATE_LIMIT_RETRIES}."
                )
                time.sleep(retry_sleep_seconds)

        if payload.get("notice"):
            notices.append(payload.get("notice"))

        page_events = payload.get("data") or []
        events.extend(page_events)

        cursor = payload.get("nextCursor")

        if not cursor:
            break

        if page_count >= max_pages:
            print(f"Reached max pages limit: {max_pages}")
            break

        time.sleep(sleep_seconds)

    return events, notices


def bookmaker_row_to_output(
    prediction_date,
    event,
    odd,
    bookmaker_id,
    bookmaker_data,
    player_id,
    player_name,
    player_team,
    home_team,
    away_team,
    side_id,
):
    """
    Converts one bookmaker-specific SportsGameOdds row into our local odds schema.
    """
    status = event.get("status") or {}
    commence_time = status.get("startsAt")
    event_started = bool(status.get("started"))
    event_ended = bool(status.get("ended")) or bool(status.get("completed"))

    last_update = bookmaker_data.get("lastUpdatedAt") or bookmaker_data.get("updatedAt")
    commence_dt = parse_iso_datetime(commence_time)
    last_update_dt = parse_iso_datetime(last_update)

    if commence_dt is not None and last_update_dt is not None:
        is_pregame_odds = last_update_dt < commence_dt
    else:
        is_pregame_odds = not event_started

    line = bookmaker_data.get("overUnder") or odd.get("bookOverUnder") or odd.get("fairOverUnder")
    american_odds = bookmaker_data.get("odds")

    if american_odds is None:
        return None

    if line is None:
        return None

    try:
        line = float(line)
    except (TypeError, ValueError):
        return None

    try:
        american_odds = int(american_odds)
    except (TypeError, ValueError):
        return None

    return {
        "game_date": prediction_date,
        "batter_name": player_name,
        "sgo_player_id": player_id,
        "team": player_team,
        "market": DEFAULT_MARKET,
        "line": line,
        "american_odds": american_odds,
        "sportsbook": bookmaker_id,
        "home_team": home_team,
        "away_team": away_team,
        "event_id": event.get("eventID"),
        "commence_time": commence_time,
        "last_update": last_update,
        "is_pregame_odds": is_pregame_odds,
        "event_started": event_started,
        "event_ended": event_ended,
        "side": side_id,
        "sportsbook_implied_probability_pct": american_to_implied_probability(american_odds),
    }


def parse_batter_hit_odds(events, prediction_date, require_pregame_odds):
    return parse_batter_hit_odds_from_events(
        events=events,
        prediction_date=prediction_date,
        require_pregame_odds=require_pregame_odds,
        include_unavailable_bookmakers=False,
    )


def parse_batter_hit_odds_from_events(
    events,
    prediction_date,
    require_pregame_odds,
    include_unavailable_bookmakers=False,
):
    """
    Parses SportsGameOdds event objects into our local batter_hit_odds CSV shape.
    """
    rows = []

    for event in events:
        teams = event.get("teams") or {}
        home_team = normalize_team_abbreviation(teams.get("home"))
        away_team = normalize_team_abbreviation(teams.get("away"))
        event_players = event.get("players") or {}

        for odd_id, odd in (event.get("odds") or {}).items():
            stat_id = odd.get("statID")
            stat_entity_id = odd.get("statEntityID")
            period_id = odd.get("periodID")
            bet_type_id = odd.get("betTypeID")
            side_id = odd.get("sideID")

            if stat_id != "batting_hits":
                continue

            if period_id != "game":
                continue

            if bet_type_id != "ou":
                continue

            if side_id != "over":
                continue

            if stat_entity_id in [None, "all", "home", "away"]:
                continue

            player_id = stat_entity_id
            player_name = format_player_name(player_id, event_players)
            player_team = infer_player_team(player_id, event_players, home_team, away_team)

            for bookmaker_id, bookmaker_data in (odd.get("byBookmaker") or {}).items():
                if not include_unavailable_bookmakers and not bookmaker_data.get("available", True):
                    continue

                row = bookmaker_row_to_output(
                    prediction_date=prediction_date,
                    event=event,
                    odd=odd,
                    bookmaker_id=bookmaker_id,
                    bookmaker_data=bookmaker_data,
                    player_id=player_id,
                    player_name=player_name,
                    player_team=player_team,
                    home_team=home_team,
                    away_team=away_team,
                    side_id=side_id,
                )

                if row is None:
                    continue

                if require_pregame_odds and not row["is_pregame_odds"]:
                    continue

                rows.append(row)

    return rows


# ------------------------------------------------------------------------
# Odds Quality Reporting
# ------------------------------------------------------------------------

def markdown_table_from_dataframe(df):
    """
    Converts a small DataFrame to a Markdown table without extra dependencies.
    """
    if len(df) == 0:
        return "No rows found."

    display_df = df.copy().fillna("")
    headers = list(display_df.columns)
    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for _, row in display_df.iterrows():
        values = [str(row[column]).replace("|", "/") for column in headers]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


def create_odds_quality_report(odds_df, prediction_date, output_path, notices):
    """
    Creates a small QA report for the raw SportsGameOdds import.
    """
    reports_path = project_root / "reports"
    reports_path.mkdir(parents=True, exist_ok=True)
    quality_path = reports_path / f"sgo_odds_quality_{prediction_date}.md"

    lines = [
        f"# SportsGameOdds Odds Quality Report — {prediction_date}",
        "",
        "This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.",
        "",
        "## Source File",
        "",
        f"- Odds CSV: `{output_path}`",
        f"- Total raw rows: **{len(odds_df)}**",
        "",
    ]

    if notices:
        lines.append("## SportsGameOdds Notices")
        lines.append("")
        for notice in sorted(set(notices)):
            lines.append(f"- {notice}")
        lines.append("")

    if len(odds_df) == 0:
        lines.append("No rows were imported.")
        quality_path.write_text("\n".join(lines))
        print(f"Saved SportsGameOdds quality report to: {quality_path}")
        return quality_path

    quality_df = odds_df.copy()
    quality_df["line"] = pd.to_numeric(quality_df["line"], errors="coerce")
    quality_df["team_is_blank"] = quality_df["team"].isna() | (quality_df["team"].astype(str).str.strip() == "")
    quality_df["event_teams_available"] = (
        quality_df["home_team"].notna()
        & (quality_df["home_team"].astype(str).str.strip() != "")
        & quality_df["away_team"].notna()
        & (quality_df["away_team"].astype(str).str.strip() != "")
    )
    quality_df["event_matchup_fallback_available"] = (
        quality_df["team_is_blank"] & quality_df["event_teams_available"]
    )
    quality_df["team_not_in_event"] = (
        ~quality_df["team_is_blank"]
        & (quality_df["team"] != quality_df["home_team"])
        & (quality_df["team"] != quality_df["away_team"])
    )

    lines.extend(
        [
            "## Basic Checks",
            "",
            f"- Rows with over 0.5 hits line: **{int((quality_df['line'] == 0.5).sum())}**",
            f"- Rows with non-0.5 line: **{int((quality_df['line'] != 0.5).sum())}**",
            f"- Rows where SGO did not provide player team: **{int(quality_df['team_is_blank'].sum())}**",
            f"- Rows protected by event home/away fallback: **{int(quality_df['event_matchup_fallback_available'].sum())}**",
            f"- Rows where team is not home_team or away_team: **{int(quality_df['team_not_in_event'].sum())}**",
            f"- Rows where event_started is True: **{int(quality_df['event_started'].sum())}**",
            f"- Rows where is_pregame_odds is False: **{int((~quality_df['is_pregame_odds']).sum())}**",
            "",
        ]
    )

    line_counts = (
        quality_df["line"]
        .value_counts(dropna=False)
        .reset_index()
        .rename(columns={"line": "line", "count": "rows"})
    )
    lines.append("## Rows by Hit Line")
    lines.append("")
    lines.append(markdown_table_from_dataframe(line_counts))
    lines.append("")

    sportsbook_counts = (
        quality_df["sportsbook"]
        .value_counts(dropna=False)
        .reset_index()
        .rename(columns={"sportsbook": "sportsbook", "count": "rows"})
    )
    lines.append("## Rows by Sportsbook")
    lines.append("")
    lines.append(markdown_table_from_dataframe(sportsbook_counts))
    lines.append("")

    suspicious_rows = quality_df[
        quality_df["team_is_blank"] | quality_df["team_not_in_event"]
    ].copy()

    if len(suspicious_rows) > 0:
        suspicious_rows["mapping_status"] = "team mismatch"
        suspicious_rows.loc[
            suspicious_rows["event_matchup_fallback_available"],
            "mapping_status",
        ] = "event fallback available"
        sample_columns = [
            "batter_name",
            "sgo_player_id",
            "team",
            "home_team",
            "away_team",
            "mapping_status",
            "line",
            "sportsbook",
            "event_id",
        ]
        lines.append("## Sample Team Mapping Fallbacks / Issues")
        lines.append("")
        lines.append(
            markdown_table_from_dataframe(
                suspicious_rows[sample_columns].head(30)
            )
        )
        lines.append("")

    non_05_rows = quality_df[quality_df["line"] != 0.5].copy()

    if len(non_05_rows) > 0:
        sample_columns = [
            "batter_name",
            "team",
            "home_team",
            "away_team",
            "line",
            "american_odds",
            "sportsbook",
        ]
        lines.append("## Sample Non-0.5 Hit Lines")
        lines.append("")
        lines.append(markdown_table_from_dataframe(non_05_rows[sample_columns].head(30)))
        lines.append("")

    quality_path.write_text("\n".join(lines))
    print(f"Saved SportsGameOdds quality report to: {quality_path}")
    return quality_path


def import_batter_hit_odds_sgo(
    prediction_date,
    league,
    odd_id,
    output_file,
    limit,
    max_pages,
    sleep_seconds,
    require_pregame_odds,
    write_snapshot=False,
    starts_after_override=None,
    starts_before_override=None,
):
    """
    Imports MLB batter hit odds from SportsGameOdds.
    """
    api_key = get_api_key()
    output_path = project_root / output_file
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Fetching SportsGameOdds events for {prediction_date}.")
    print(f"League: {league}")
    print(f"Odd ID: {odd_id}")

    if require_pregame_odds:
        print("Keeping only pregame odds.")
    else:
        print("Including live/in-game odds.")

    starts_after, starts_before = one_day_window(prediction_date)
    starts_after = starts_after_override or starts_after
    starts_before = starts_before_override or starts_before
    print(f"Date window: startsAfter={starts_after}, startsBefore={starts_before}")

    events, notices = get_all_events(
        api_key=api_key,
        league=league,
        odd_id=odd_id,
        limit=limit,
        max_pages=max_pages,
        sleep_seconds=sleep_seconds,
        starts_after=starts_after,
        starts_before=starts_before,
    )

    events_for_date = [
        event for event in events
        if event_mlb_game_date(event) == str(prediction_date)
    ]

    print(f"Events returned: {len(events)}")
    print(f"Events for {prediction_date}: {len(events_for_date)}")
    print(f"SGO_EVENT_OBJECTS_RETURNED={len(events)}")

    if notices:
        unique_notices = sorted(set(notices))
        print("SportsGameOdds notice(s):")
        for notice in unique_notices:
            print(f"- {notice}")

    rows = parse_batter_hit_odds(
        events=events_for_date,
        prediction_date=prediction_date,
        require_pregame_odds=require_pregame_odds,
    )

    if not rows:
        empty_df = pd.DataFrame(columns=OUTPUT_COLUMNS)
        odds_df = merge_with_cached_pregame_odds(empty_df, output_path, prediction_date)
        odds_df.to_csv(output_path, index=False)
        if write_snapshot:
            write_odds_snapshot(odds_df, prediction_date)
        create_odds_quality_report(
            odds_df=odds_df,
            prediction_date=prediction_date,
            output_path=output_path,
            notices=notices,
        )
        if len(odds_df) > 0:
            print(
                "No fresh SportsGameOdds batter hit odds rows found. "
                f"Preserved {len(odds_df)} still-pregame cached rows in {output_path}"
            )
        else:
            print(f"No SportsGameOdds batter hit odds rows found. Empty file saved to {output_path}")
        return

    odds_df = pd.DataFrame(rows)
    odds_df = align_odds_output_columns(odds_df)
    odds_df = merge_with_cached_pregame_odds(odds_df, output_path, prediction_date)
    odds_df = odds_df.sort_values(
        ["game_date", "event_id", "batter_name", "sportsbook"]
    )

    odds_df.to_csv(output_path, index=False)
    if write_snapshot:
        write_odds_snapshot(odds_df, prediction_date)
    create_odds_quality_report(
        odds_df=odds_df,
        prediction_date=prediction_date,
        output_path=output_path,
        notices=notices,
    )

    print(f"Saved SportsGameOdds batter hit odds rows: {len(odds_df)}")
    print(f"Saved odds CSV to: {output_path}")
    print()
    print("Rows by sportsbook")
    print("=" * 80)
    print(odds_df["sportsbook"].value_counts().to_string())
    print()
    print("Sample rows")
    print("=" * 80)
    print(odds_df.head(30).to_string(index=False))


def write_odds_snapshot(odds_df, prediction_date):
    """
    Stores a timestamped odds file so closing-line value can be measured later.
    """
    snapshot_dir = project_root / "data" / "odds_snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    imported_at = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_df = odds_df.copy()
    snapshot_df["snapshot_imported_at_utc"] = imported_at
    snapshot_path = snapshot_dir / f"batter_hit_odds_sgo_{prediction_date}_{imported_at}.csv"
    snapshot_df.to_csv(snapshot_path, index=False)
    print(f"Saved odds snapshot to: {snapshot_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Odds date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--league",
        default=DEFAULT_LEAGUE,
        help="SportsGameOdds leagueID. Defaults to MLB.",
    )
    parser.add_argument(
        "--odd-id",
        default=DEFAULT_ODD_ID,
        help="SportsGameOdds oddID filter. Defaults to batting_hits-PLAYER_ID-game-ou-over.",
    )
    parser.add_argument(
        "--output-file",
        default="data/batter_hit_odds_sgo.csv",
        help="Output CSV path. Defaults to data/batter_hit_odds_sgo.csv.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="SportsGameOdds events page size. Defaults to 100.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=3,
        help="Maximum pages to fetch. Defaults to 3.",
    )
    parser.add_argument(
        "--sleep-seconds",
        type=float,
        default=0.2,
        help="Pause between paginated requests. Defaults to 0.2 seconds.",
    )
    parser.add_argument(
        "--include-live-odds",
        action="store_true",
        help="Include odds updated after game start. By default, only pregame odds are saved.",
    )
    parser.add_argument(
        "--write-snapshot",
        action="store_true",
        help="Also save a timestamped copy under data/odds_snapshots for CLV tracking.",
    )
    parser.add_argument(
        "--starts-after",
        help="Override the SGO startsAfter timestamp. Useful for targeted lineup refresh windows.",
    )
    parser.add_argument(
        "--starts-before",
        help="Override the SGO startsBefore timestamp. Useful for targeted lineup refresh windows.",
    )
    args = parser.parse_args()

    import_batter_hit_odds_sgo(
        prediction_date=args.date,
        league=args.league,
        odd_id=args.odd_id,
        output_file=args.output_file,
        limit=args.limit,
        max_pages=args.max_pages,
        sleep_seconds=args.sleep_seconds,
        require_pregame_odds=not args.include_live_odds,
        write_snapshot=args.write_snapshot,
        starts_after_override=args.starts_after,
        starts_before_override=args.starts_before,
    )
