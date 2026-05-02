from datetime import date
from pathlib import Path
import argparse
import json
import sys
import urllib.parse
import urllib.request

import pandas as pd
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
reports_path = project_root / "reports"
sys.path.append(str(project_root))

from backend.db import engine


MLB_API_BASE_URL = "https://statsapi.mlb.com/api/v1"

player_hand_cache = {}


def fetch_json(url):
    """
    Fetches JSON from an MLB Stats API URL.
    """
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def get_player_handedness(player_id):
    """
    Looks up batter and pitcher handedness from the MLB people endpoint.
    Results are cached so each player is only requested once per script run.
    """
    if player_id is None:
        return {
            "bat_side": None,
            "pitch_hand": None,
        }

    if player_id in player_hand_cache:
        return player_hand_cache[player_id]

    url = f"{MLB_API_BASE_URL}/people/{player_id}"
    data = fetch_json(url)
    people = data.get("people", [])

    if not people:
        result = {
            "bat_side": None,
            "pitch_hand": None,
        }
    else:
        person = people[0]
        result = {
            "bat_side": person.get("batSide", {}).get("code"),
            "pitch_hand": person.get("pitchHand", {}).get("code"),
        }

    player_hand_cache[player_id] = result
    return result


def get_schedule(game_date):
    """
    Gets the MLB schedule for one date, including probable pitchers when available.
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
    Gets the MLB boxscore for one game.
    Lineups are usually available here once they have been posted.
    """
    url = f"{MLB_API_BASE_URL}/game/{game_pk}/boxscore"
    return fetch_json(url)


def get_player_id(player):
    """
    Safely extracts an MLBAM player ID from an API player object.
    """
    if not player:
        return None
    return player.get("id")


def get_player_name(player):
    """
    Safely extracts a player name from an API player object.
    """
    if not player:
        return None
    return player.get("fullName")


def get_bat_side(player_entry, player_id=None):
    """
    Safely extracts batter handedness when available.
    Falls back to the MLB people endpoint when boxscore data does not include it.
    """
    bat_side = player_entry.get("batSide", {})

    if bat_side.get("code"):
        return bat_side.get("code")

    person = player_entry.get("person", {})
    bat_side = person.get("batSide", {})

    if bat_side.get("code"):
        return bat_side.get("code")

    handedness = get_player_handedness(player_id)
    return handedness["bat_side"]


def get_pitch_hand_from_player(player):
    """
    Safely extracts pitcher throwing hand when available.
    Falls back to the MLB people endpoint when schedule data does not include it.
    """
    if not player:
        return None

    pitch_hand = player.get("pitchHand", {})

    if pitch_hand.get("code"):
        return pitch_hand.get("code")

    player_id = player.get("id")
    handedness = get_player_handedness(player_id)
    return handedness["pitch_hand"]


def get_pitch_hand_from_boxscore_player(player_entry, player_id=None):
    """
    Safely extracts pitcher throwing hand from a boxscore player entry.
    Falls back to the MLB people endpoint when boxscore data does not include it.
    """
    pitch_hand = player_entry.get("pitchHand", {})

    if pitch_hand.get("code"):
        return pitch_hand.get("code")

    person = player_entry.get("person", {})
    pitch_hand = person.get("pitchHand", {})

    if pitch_hand.get("code"):
        return pitch_hand.get("code")

    handedness = get_player_handedness(player_id)
    return handedness["pitch_hand"]


def find_player_in_boxscore(boxscore, player_id):
    """
    Finds a player entry in a boxscore by MLBAM player ID.
    """
    if player_id is None:
        return None

    for side in ["home", "away"]:
        players = boxscore.get("teams", {}).get(side, {}).get("players", {})
        player_key = f"ID{player_id}"
        if player_key in players:
            return players[player_key]

    return None


def get_batting_order_rows(boxscore, side, game_info, team_info, opponent_info, opposing_pitcher_info):
    """
    Builds one row per batter from the posted batting order.
    """
    team_box = boxscore.get("teams", {}).get(side, {})
    batting_order = team_box.get("battingOrder", [])
    players = team_box.get("players", {})

    rows = []

    for lineup_index, player_id in enumerate(batting_order, start=1):
        player_key = f"ID{player_id}"
        player_entry = players.get(player_key, {})
        person = player_entry.get("person", {})

        rows.append(
            {
                "game_date": game_info["game_date"],
                "game_pk": game_info["game_pk"],
                "first_pitch_time_utc": game_info["first_pitch_time_utc"],
                "game_status": game_info["game_status"],
                "lineup_status": "posted",
                "team": team_info["abbreviation"],
                "team_name": team_info["name"],
                "opponent": opponent_info["abbreviation"],
                "opponent_name": opponent_info["name"],
                "batter_id": player_id,
                "batter_name": person.get("fullName"),
                "batting_order": lineup_index,
                "batter_stand": get_bat_side(player_entry, player_id),
                "opposing_starting_pitcher_id": opposing_pitcher_info["id"],
                "opposing_starting_pitcher_name": opposing_pitcher_info["name"],
                "opposing_starting_pitcher_throws": opposing_pitcher_info["throws"],
            }
        )

    return rows


def get_probable_pitcher_info(game, side, boxscore):
    """
    Gets probable pitcher info for home or away side.
    """
    team_data = game.get("teams", {}).get(side, {})
    probable_pitcher = team_data.get("probablePitcher")

    pitcher_id = get_player_id(probable_pitcher)
    pitcher_name = get_player_name(probable_pitcher)
    pitcher_throws = get_pitch_hand_from_player(probable_pitcher)

    if pitcher_id is not None and pitcher_throws is None:
        player_entry = find_player_in_boxscore(boxscore, pitcher_id)
        if player_entry:
            pitcher_throws = get_pitch_hand_from_boxscore_player(player_entry, pitcher_id)

    if pitcher_id is not None and pitcher_throws is None:
        handedness = get_player_handedness(pitcher_id)
        pitcher_throws = handedness["pitch_hand"]

    return {
        "id": pitcher_id,
        "name": pitcher_name,
        "throws": pitcher_throws,
    }


def get_team_info(game, side, boxscore=None):
    """
    Extracts team metadata from the boxscore first, then falls back to the schedule object.
    """
    if boxscore is not None:
        boxscore_team = boxscore.get("teams", {}).get(side, {}).get("team", {})

        if boxscore_team:
            return {
                "id": boxscore_team.get("id"),
                "name": boxscore_team.get("name"),
                "abbreviation": boxscore_team.get("abbreviation") or boxscore_team.get("teamCode") or boxscore_team.get("fileCode"),
            }

    team = game.get("teams", {}).get(side, {}).get("team", {})

    return {
        "id": team.get("id"),
        "name": team.get("name"),
        "abbreviation": team.get("abbreviation") or team.get("teamCode") or team.get("fileCode"),
    }


# Helper: Build markdown table from DataFrame without using tabulate
def dataframe_to_markdown_table(df):
    """
    Builds a simple markdown table without requiring pandas' optional tabulate dependency.
    """
    if len(df) == 0:
        return ""

    columns = list(df.columns)
    lines = []
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")

    for _, row in df.iterrows():
        values = []
        for column in columns:
            value = row[column]
            if pd.isna(value):
                values.append("")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


def save_lineup_coverage_report(game_date, coverage_rows, imported_rows_count):
    """
    Saves a coverage report showing which games and teams have posted lineups.
    """
    reports_path.mkdir(parents=True, exist_ok=True)

    coverage_df = pd.DataFrame(coverage_rows)

    coverage_csv_path = reports_path / f"lineup_coverage_{game_date}.csv"
    latest_coverage_csv_path = reports_path / "latest_lineup_coverage.csv"
    coverage_md_path = reports_path / f"lineup_coverage_{game_date}.md"
    latest_coverage_md_path = reports_path / "latest_lineup_coverage.md"

    coverage_df.to_csv(coverage_csv_path, index=False)
    coverage_df.to_csv(latest_coverage_csv_path, index=False)

    total_games = len(coverage_df)
    games_with_both_lineups = int(coverage_df["both_lineups_posted"].sum()) if total_games else 0
    games_with_any_lineup = int(coverage_df["any_lineup_posted"].sum()) if total_games else 0
    teams_with_posted_lineups = int(coverage_df["posted_lineup_teams_count"].sum()) if total_games else 0
    total_team_lineups = total_games * 2
    missing_team_lineups = total_team_lineups - teams_with_posted_lineups

    missing_rows = coverage_df[
        (coverage_df["away_lineup_posted"] == False)
        | (coverage_df["home_lineup_posted"] == False)
    ].copy()

    lines = [
        f"# Lineup Coverage - {game_date}",
        "",
        f"Generated rows imported into daily_lineups: **{imported_rows_count}**",
        "",
        "## Summary",
        "",
        f"- Total scheduled games: **{total_games}**",
        f"- Games with both posted lineups: **{games_with_both_lineups}**",
        f"- Games with at least one posted lineup: **{games_with_any_lineup}**",
        f"- Posted team lineups: **{teams_with_posted_lineups} / {total_team_lineups}**",
        f"- Missing team lineups: **{missing_team_lineups}**",
        "",
        "## Game Coverage",
        "",
    ]

    if len(coverage_df) == 0:
        lines.append("No scheduled games found.")
    else:
        game_coverage_df = coverage_df[
            [
                "game_pk",
                "first_pitch_time_utc",
                "game_status",
                "away_team",
                "home_team",
                "away_lineup_posted",
                "home_lineup_posted",
                "away_batters_imported",
                "home_batters_imported",
            ]
        ]
        lines.append(dataframe_to_markdown_table(game_coverage_df))

    lines.extend(["", "## Missing Lineups", ""])

    if len(missing_rows) == 0:
        lines.append("All scheduled team lineups are posted.")
    else:
        missing_lineups_df = missing_rows[
            [
                "game_pk",
                "first_pitch_time_utc",
                "away_team",
                "home_team",
                "away_lineup_posted",
                "home_lineup_posted",
            ]
        ]
        lines.append(dataframe_to_markdown_table(missing_lineups_df))

    coverage_md = "\n".join(lines)
    coverage_md_path.write_text(coverage_md)
    latest_coverage_md_path.write_text(coverage_md)

    print(f"Saved lineup coverage CSV to: {coverage_csv_path}")
    print(f"Saved latest lineup coverage CSV to: {latest_coverage_csv_path}")
    print(f"Saved lineup coverage report to: {coverage_md_path}")
    print(f"Saved latest lineup coverage report to: {latest_coverage_md_path}")


def import_daily_lineups(game_date):
    """
    Imports posted daily batting orders and probable starters into daily_lineups.
    """
    schedule = get_schedule(game_date)
    dates = schedule.get("dates", [])

    rows = []
    coverage_rows = []

    for date_group in dates:
        for game in date_group.get("games", []):
            game_pk = game.get("gamePk")
            first_pitch_time_utc = game.get("gameDate")
            game_status = game.get("status", {}).get("detailedState")

            game_info = {
                "game_date": game_date,
                "game_pk": game_pk,
                "first_pitch_time_utc": first_pitch_time_utc,
                "game_status": game_status,
            }

            boxscore = get_boxscore(game_pk)

            home_team = get_team_info(game, "home", boxscore)
            away_team = get_team_info(game, "away", boxscore)

            home_pitcher = get_probable_pitcher_info(game, "home", boxscore)
            away_pitcher = get_probable_pitcher_info(game, "away", boxscore)

            away_rows = get_batting_order_rows(
                boxscore=boxscore,
                side="away",
                game_info=game_info,
                team_info=away_team,
                opponent_info=home_team,
                opposing_pitcher_info=home_pitcher,
            )

            home_rows = get_batting_order_rows(
                boxscore=boxscore,
                side="home",
                game_info=game_info,
                team_info=home_team,
                opponent_info=away_team,
                opposing_pitcher_info=away_pitcher,
            )

            away_lineup_posted = len(away_rows) > 0
            home_lineup_posted = len(home_rows) > 0

            if not away_lineup_posted:
                print(f"No away batting order posted yet for {away_team['abbreviation']} at {home_team['abbreviation']}.")

            if not home_lineup_posted:
                print(f"No home batting order posted yet for {away_team['abbreviation']} at {home_team['abbreviation']}.")

            coverage_rows.append(
                {
                    "game_date": game_date,
                    "game_pk": game_pk,
                    "first_pitch_time_utc": first_pitch_time_utc,
                    "game_status": game_status,
                    "away_team": away_team["abbreviation"],
                    "home_team": home_team["abbreviation"],
                    "away_lineup_posted": away_lineup_posted,
                    "home_lineup_posted": home_lineup_posted,
                    "any_lineup_posted": away_lineup_posted or home_lineup_posted,
                    "both_lineups_posted": away_lineup_posted and home_lineup_posted,
                    "posted_lineup_teams_count": int(away_lineup_posted) + int(home_lineup_posted),
                    "away_batters_imported": len(away_rows),
                    "home_batters_imported": len(home_rows),
                }
            )

            rows.extend(away_rows)
            rows.extend(home_rows)

    columns = [
        "game_date",
        "game_pk",
        "first_pitch_time_utc",
        "game_status",
        "lineup_status",
        "team",
        "team_name",
        "opponent",
        "opponent_name",
        "batter_id",
        "batter_name",
        "batting_order",
        "batter_stand",
        "opposing_starting_pitcher_id",
        "opposing_starting_pitcher_name",
        "opposing_starting_pitcher_throws",
    ]

    lineups_df = pd.DataFrame(rows, columns=columns)
    save_lineup_coverage_report(game_date, coverage_rows, len(lineups_df))

    create_table_sql = """
    CREATE TABLE IF NOT EXISTS daily_lineups (
        game_date DATE,
        game_pk BIGINT,
        first_pitch_time_utc TEXT,
        game_status TEXT,
        lineup_status TEXT,
        team TEXT,
        team_name TEXT,
        opponent TEXT,
        opponent_name TEXT,
        batter_id BIGINT,
        batter_name TEXT,
        batting_order INTEGER,
        batter_stand TEXT,
        opposing_starting_pitcher_id BIGINT,
        opposing_starting_pitcher_name TEXT,
        opposing_starting_pitcher_throws TEXT,
        imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """

    with engine.begin() as conn:
        conn.execute(text(create_table_sql))
        conn.execute(text("ALTER TABLE daily_lineups ADD COLUMN IF NOT EXISTS first_pitch_time_utc TEXT"))
        conn.execute(
            text("DELETE FROM daily_lineups WHERE game_date = :game_date"),
            {"game_date": game_date},
        )

    if len(lineups_df) == 0:
        print(f"No posted lineups found for {game_date}.")
        return

    lineups_df.to_sql(
        "daily_lineups",
        engine,
        if_exists="append",
        index=False,
    )

    print(f"Imported daily lineups for {game_date}.")
    print(f"Rows saved: {len(lineups_df)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Game date in YYYY-MM-DD format. Defaults to today.",
    )
    args = parser.parse_args()

    import_daily_lineups(args.date)
