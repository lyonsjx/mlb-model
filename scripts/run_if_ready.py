
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request

import pandas as pd


project_root = Path(__file__).resolve().parents[1]

MLB_API_BASE_URL = "https://statsapi.mlb.com/api/v1"
LINEUP_STATE_VERSION = 1
LATE_ODDS_REFRESH_WINDOW_MINUTES = 90
SGO_RATE_LIMIT_COOLDOWN_MINUTES = int(os.getenv("SGO_RATE_LIMIT_COOLDOWN_MINUTES", "15"))


def is_sgo_rate_limit_error(error_text):
    """
    Detects SportsGameOdds rate-limit failures from child-process output.
    """
    if not error_text:
        return False

    normalized_error_text = str(error_text).lower()
    return "http 429" in normalized_error_text or "rate limit exceeded" in normalized_error_text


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


def get_sgo_rate_limit_cooldown_until(state, now_dt=None):
    """
    Returns the active SportsGameOdds cooldown timestamp, if one is still active.
    """
    cooldown_until = parse_iso_datetime(state.get("sgo_rate_limited_until_utc"))

    if cooldown_until is None:
        return None

    now_dt = now_dt or datetime.now(timezone.utc)

    if cooldown_until <= now_dt:
        return None

    return cooldown_until


def apply_sgo_rate_limit_cooldown(state, checked_at_utc):
    """
    Records a short odds cooldown so scheduled refreshes stop retrying immediately.
    """
    checked_at_dt = parse_iso_datetime(checked_at_utc) or datetime.now(timezone.utc)
    cooldown_until = checked_at_dt + timedelta(minutes=SGO_RATE_LIMIT_COOLDOWN_MINUTES)
    state["sgo_rate_limited_at_utc"] = checked_at_utc
    state["sgo_rate_limited_until_utc"] = cooldown_until.isoformat()
    return cooldown_until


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


def get_batting_order_count(boxscore, side):
    """
    Counts posted batting order entries for one side.
    """
    return len(boxscore.get("teams", {}).get(side, {}).get("battingOrder", []))


def get_probable_pitcher_name(game, side):
    """
    Gets probable pitcher name from schedule data.
    """
    probable_pitcher = game.get("teams", {}).get(side, {}).get("probablePitcher")

    if not probable_pitcher:
        return None

    return probable_pitcher.get("fullName")


def classify_game_action(minutes_to_first_pitch, lineups_posted, probable_pitchers_posted):
    """
    Gives a practical action label for one game.
    """
    if minutes_to_first_pitch is None:
        return "UNKNOWN_TIME"

    if minutes_to_first_pitch < 0:
        return "GAME_STARTED"

    if lineups_posted:
        if minutes_to_first_pitch <= LATE_ODDS_REFRESH_WINDOW_MINUTES:
            return "LINEUPS_POSTED_LATE_ODDS_WINDOW"
        return "LINEUPS_POSTED"

    if probable_pitchers_posted:
        if minutes_to_first_pitch <= 90:
            return "URGENT_LINEUP_WINDOW"
        if minutes_to_first_pitch <= 120:
            return "MAIN_LINEUP_WINDOW"
        if minutes_to_first_pitch <= 240:
            return "WATCH_LINEUP_WINDOW"
        return "WAIT_FOR_LINEUPS"

    return "WAIT_FOR_PROBABLES"


def get_readiness_rows(game_date):
    """
    Builds readiness rows for all scheduled MLB games on a date.
    """
    schedule = get_schedule(game_date)
    games = []

    for date_group in schedule.get("dates", []):
        games.extend(date_group.get("games", []))

    now_dt = datetime.now(timezone.utc)
    rows = []

    for game in games:
        game_pk = game.get("gamePk")
        game_time = game.get("gameDate")
        game_time_dt = parse_iso_datetime(game_time)

        if game_time_dt is None:
            minutes_to_first_pitch = None
        else:
            minutes_to_first_pitch = int((game_time_dt - now_dt).total_seconds() // 60)

        boxscore = get_boxscore(game_pk)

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
                "minutes_to_first_pitch": minutes_to_first_pitch,
                "away_team": game.get("teams", {}).get("away", {}).get("team", {}).get("name"),
                "home_team": game.get("teams", {}).get("home", {}).get("team", {}).get("name"),
                "away_batting_order_count": away_batting_order_count,
                "home_batting_order_count": home_batting_order_count,
                "away_probable_pitcher": away_probable_pitcher,
                "home_probable_pitcher": home_probable_pitcher,
                "lineups_posted": lineups_posted,
                "probable_pitchers_posted": probable_pitchers_posted,
                "recommended_action": action,
            }
        )

    return pd.DataFrame(rows)


def get_lineup_state_path(game_date):
    """
    Gets the persisted lineup state path for one date.
    """
    return project_root / "logs" / f"lineup_state_{game_date}.json"


def load_lineup_state(game_date):
    """
    Loads the persisted lineup state used to avoid duplicate workflow runs.
    """
    state_path = get_lineup_state_path(game_date)

    if not state_path.exists():
        return {
            "version": LINEUP_STATE_VERSION,
            "game_date": game_date,
            "games": {},
        }

    with state_path.open("r", encoding="utf-8") as state_file:
        state = json.load(state_file)

    state.setdefault("version", LINEUP_STATE_VERSION)
    state.setdefault("game_date", game_date)
    state.setdefault("games", {})

    return state


def save_lineup_state(
    game_date,
    readiness_df,
    state,
    checked_at_utc,
    workflow_completed_game_pks=None,
    late_odds_refresh_game_pks=None,
):
    """
    Persists the current lineup state after a readiness check.
    """
    workflow_completed_game_pks = {str(game_pk) for game_pk in workflow_completed_game_pks or []}
    late_odds_refresh_game_pks = {str(game_pk) for game_pk in late_odds_refresh_game_pks or []}

    state["version"] = LINEUP_STATE_VERSION
    state["game_date"] = game_date
    state["last_checked_at_utc"] = checked_at_utc
    games_state = state.setdefault("games", {})

    for row in readiness_df.to_dict("records"):
        game_pk = str(row["game_pk"])
        previous_game_state = games_state.get(game_pk, {})
        lineups_posted = bool(row["lineups_posted"])

        game_state = {
            **previous_game_state,
            "game_pk": row["game_pk"],
            "game_time_utc": row["game_time_utc"],
            "away_team": row.get("away_team"),
            "home_team": row.get("home_team"),
            "away_batting_order_count": int(row["away_batting_order_count"]),
            "home_batting_order_count": int(row["home_batting_order_count"]),
            "lineups_posted": lineups_posted,
            "probable_pitchers_posted": bool(row["probable_pitchers_posted"]),
            "recommended_action": row["recommended_action"],
            "last_seen_at_utc": checked_at_utc,
        }

        if lineups_posted and not game_state.get("first_lineups_completed_at_utc"):
            game_state["first_lineups_completed_at_utc"] = checked_at_utc

        if game_pk in workflow_completed_game_pks:
            game_state["lineup_workflow_completed_at_utc"] = checked_at_utc

        if game_pk in late_odds_refresh_game_pks:
            game_state["late_odds_refresh_completed_at_utc"] = checked_at_utc

        games_state[game_pk] = game_state

    state_path = get_lineup_state_path(game_date)
    state_path.parent.mkdir(exist_ok=True)

    with state_path.open("w", encoding="utf-8") as state_file:
        json.dump(state, state_file, indent=2, sort_keys=True)
        state_file.write("\n")


def format_game_label(row):
    """
    Returns a readable game label for logs.
    """
    away_team = row.get("away_team") or "Away"
    home_team = row.get("home_team") or "Home"
    return f"{away_team} at {home_team} ({row['game_pk']})"


def get_newly_complete_games(readiness_df, state):
    """
    Finds games whose complete lineups appeared since the last check.
    """
    games_state = state.get("games", {})
    newly_complete_games = []

    for row in readiness_df.to_dict("records"):
        game_pk = str(row["game_pk"])
        previous_lineups_posted = bool(games_state.get(game_pk, {}).get("lineups_posted"))

        if bool(row["lineups_posted"]) and not previous_lineups_posted:
            newly_complete_games.append(row)

    return newly_complete_games


def get_lineup_workflow_games(readiness_df, state):
    """
    Finds complete-lineup games that still need predictions, odds, and picks generated.
    """
    games_state = state.get("games", {})
    workflow_games = []

    for row in readiness_df.to_dict("records"):
        game_pk = str(row["game_pk"])
        game_state = games_state.get(game_pk, {})

        if bool(row["lineups_posted"]) and not game_state.get("lineup_workflow_completed_at_utc"):
            workflow_games.append(row)

    return workflow_games


def get_late_odds_refresh_games(readiness_df, state):
    """
    Finds posted-lineup games that need one late pregame odds refresh.
    """
    games_state = state.get("games", {})
    refresh_games = []

    for row in readiness_df.to_dict("records"):
        minutes_to_first_pitch = row.get("minutes_to_first_pitch")

        if minutes_to_first_pitch is None:
            continue

        game_pk = str(row["game_pk"])
        game_state = games_state.get(game_pk, {})
        lineups_posted = bool(row["lineups_posted"])
        inside_late_window = 0 <= int(minutes_to_first_pitch) <= LATE_ODDS_REFRESH_WINDOW_MINUTES
        already_refreshed = bool(game_state.get("late_odds_refresh_completed_at_utc"))

        if lineups_posted and inside_late_window and not already_refreshed:
            refresh_games.append(row)

    return refresh_games


def get_game_pks(games):
    """
    Returns stable game primary keys from readiness rows.
    """
    return [str(game["game_pk"]) for game in games]


def get_game_labels(games):
    """
    Returns readable labels from readiness rows.
    """
    return [format_game_label(game) for game in games]


def should_run_full_workflow(
    readiness_df,
    state=None,
    force=False,
):
    """
    Decides whether to run the full predictions + SGO odds workflow.
    """
    if force:
        return True, "Force flag was passed.", "FORCE", [], [], []

    if len(readiness_df) == 0:
        return False, "No MLB games found for this date.", "NO_GAMES", [], [], []

    state = state or {"games": {}}
    cooldown_until = get_sgo_rate_limit_cooldown_until(state)

    if cooldown_until is not None:
        return (
            False,
            f"SportsGameOdds rate-limit cooldown is active until {cooldown_until.isoformat()}.",
            "SGO_RATE_LIMIT_COOLDOWN",
            [],
            [],
            [],
        )

    newly_complete_games = get_newly_complete_games(readiness_df, state)
    lineup_workflow_games = get_lineup_workflow_games(readiness_df, state)
    late_odds_refresh_games = get_late_odds_refresh_games(readiness_df, state)

    if lineup_workflow_games:
        newly_complete_count = len(newly_complete_games)
        workflow_count = len(lineup_workflow_games)

        if newly_complete_count:
            reason = f"{newly_complete_count} game(s) have newly posted complete lineups."
        else:
            reason = f"{workflow_count} complete-lineup game(s) still need picks generated."

        return (
            True,
            reason,
            "NEW_LINEUPS",
            newly_complete_games,
            lineup_workflow_games,
            [],
        )

    if late_odds_refresh_games:
        return (
            True,
            f"{len(late_odds_refresh_games)} game(s) need a late pregame odds refresh.",
            "LATE_ODDS_REFRESH",
            newly_complete_games,
            [],
            late_odds_refresh_games,
        )

    urgent_count = int((readiness_df["recommended_action"] == "URGENT_LINEUP_WINDOW").sum())

    if urgent_count > 0:
        return (
            False,
            f"{urgent_count} game(s) are inside 90 minutes of first pitch, but lineups are not posted yet.",
            "WAITING_FOR_URGENT_LINEUPS",
            newly_complete_games,
            [],
            [],
        )

    watch_count = int(
        readiness_df["recommended_action"]
        .isin(["WATCH_LINEUP_WINDOW", "MAIN_LINEUP_WINDOW"])
        .sum()
    )

    if watch_count > 0:
        return (
            False,
            f"{watch_count} game(s) are in the lineup watch window, but no new complete lineups are ready.",
            "WATCHING_LINEUPS",
            newly_complete_games,
            [],
            [],
        )

    return False, "No new complete lineups or late odds refreshes are ready.", "NOT_READY", newly_complete_games, [], []


def run_script(script_path, prediction_date, extra_args=None):
    """
    Runs one project script with a date argument.
    """
    full_path = project_root / script_path
    command = [
        sys.executable,
        str(full_path),
        "--date",
        prediction_date,
    ]

    if extra_args:
        command.extend(extra_args)

    print("=" * 100)
    print(f"Running {script_path} for {prediction_date}")
    print("=" * 100)

    result = subprocess.run(
        command,
        cwd=project_root,
        text=True,
        capture_output=True,
    )

    if result.stdout:
        print(result.stdout, end="")

    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)

    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode,
            command,
            output=result.stdout,
            stderr=result.stderr,
        )

    print()


def sync_dashboard_artifacts():
    """
    Persists the latest dashboard artifacts when Postgres is available.
    """
    result = subprocess.run(
        [sys.executable, str(project_root / "scripts/sync_dashboard_artifacts.py")],
        cwd=project_root,
        text=True,
        capture_output=True,
    )

    if result.returncode == 0:
        print("Dashboard artifacts synced to Postgres.")
        return

    print(f"Dashboard artifact sync skipped after exit code {result.returncode}.")
    if result.stderr:
        print(result.stderr)


def count_csv_rows(path):
    """
    Counts rows in a CSV artifact without failing the workflow if it is missing.
    """
    path = Path(path)

    if not path.exists():
        return None

    try:
        return int(len(pd.read_csv(path)))
    except Exception:
        return None


def summarize_prediction_outputs(game_date):
    """
    Returns the row counts that prove the pick refresh produced fresh artifacts.
    """
    edge_report_path = project_root / "reports" / f"batter_hit_predictions_with_odds_{game_date}.csv"
    recommended_picks_path = project_root / "reports" / f"recommended_batter_hit_picks_{game_date}.csv"

    return {
        "edge_rows": count_csv_rows(edge_report_path),
        "recommended_picks": count_csv_rows(recommended_picks_path),
    }


def append_run_log(
    game_date,
    decision,
    reason,
    readiness_df,
    trigger_type,
    newly_complete_games=None,
    lineup_workflow_games=None,
    late_odds_refresh_games=None,
    workflow_status=None,
    workflow_completed_at_utc=None,
    edge_rows=None,
    recommended_picks=None,
    workflow_error=None,
):
    """
    Saves a lightweight run log to logs/run_if_ready_log.csv.
    """
    log_path = project_root / "logs" / "run_if_ready_log.csv"
    log_path.parent.mkdir(exist_ok=True)
    newly_complete_games = newly_complete_games or []
    lineup_workflow_games = lineup_workflow_games or []
    late_odds_refresh_games = late_odds_refresh_games or []

    log_row = pd.DataFrame(
        [
            {
                "checked_at_utc": datetime.now(timezone.utc).isoformat(),
                "game_date": game_date,
                "decision": decision,
                "reason": reason,
                "trigger_type": trigger_type,
                "scheduled_games": len(readiness_df),
                "posted_lineup_games": int(readiness_df["lineups_posted"].sum()) if len(readiness_df) else 0,
                "newly_complete_games": "; ".join(get_game_labels(newly_complete_games)),
                "lineup_triggered_games": "; ".join(get_game_labels(lineup_workflow_games)),
                "late_odds_refresh_games": "; ".join(get_game_labels(late_odds_refresh_games)),
                "late_odds_window_games": int(
                    (readiness_df["recommended_action"] == "LINEUPS_POSTED_LATE_ODDS_WINDOW").sum()
                )
                if len(readiness_df)
                else 0,
                "urgent_lineup_window_games": int(
                    (readiness_df["recommended_action"] == "URGENT_LINEUP_WINDOW").sum()
                )
                if len(readiness_df)
                else 0,
                "workflow_status": workflow_status,
                "workflow_completed_at_utc": workflow_completed_at_utc,
                "edge_rows": edge_rows,
                "recommended_picks": recommended_picks,
                "workflow_error": workflow_error,
            }
        ]
    )

    if log_path.exists():
        existing_log = pd.read_csv(log_path)
        updated_log = pd.concat([existing_log, log_row], ignore_index=True)
    else:
        updated_log = log_row

    updated_log.to_csv(log_path, index=False)


def run_if_ready(game_date, force):
    """
    Checks MLB readiness and runs the full prediction workflow only when useful.
    """
    checked_at_utc = datetime.now(timezone.utc).isoformat()
    state = load_lineup_state(game_date)
    readiness_df = get_readiness_rows(game_date)
    run_script("scripts/import_daily_lineups.py", game_date)
    (
        should_run,
        reason,
        trigger_type,
        newly_complete_games,
        lineup_workflow_games,
        late_odds_refresh_games,
    ) = should_run_full_workflow(
        readiness_df,
        state=state,
        force=force,
    )
    decision = "RUN" if should_run else "SKIP"

    print("=" * 100)
    print(f"Run-if-ready check for {game_date}")
    print("=" * 100)
    print(f"Decision: {decision}")
    print(f"Trigger: {trigger_type}")
    print(f"Reason: {reason}")
    print()

    if len(readiness_df) > 0:
        display_columns = [
            "away_team",
            "home_team",
            "game_time_utc",
            "minutes_to_first_pitch",
            "away_batting_order_count",
            "home_batting_order_count",
            "lineups_posted",
            "recommended_action",
        ]
        print(readiness_df[display_columns].to_string(index=False))
        print()

    if newly_complete_games:
        print("Newly complete lineups:")
        for game_label in get_game_labels(newly_complete_games):
            print(f"- {game_label}")
        print()

    if late_odds_refresh_games:
        print("Late odds refresh games:")
        for game_label in get_game_labels(late_odds_refresh_games):
            print(f"- {game_label}")
        print()

    if not should_run:
        append_run_log(
            game_date=game_date,
            decision=decision,
            reason=reason,
            readiness_df=readiness_df,
            trigger_type=trigger_type,
            newly_complete_games=newly_complete_games,
            lineup_workflow_games=lineup_workflow_games,
            late_odds_refresh_games=late_odds_refresh_games,
            workflow_status="skipped",
        )
        save_lineup_state(
            game_date=game_date,
            readiness_df=readiness_df,
            state=state,
            checked_at_utc=checked_at_utc,
        )
        sync_dashboard_artifacts()
        return

    try:
        run_script("scripts/run_daily_predictions_with_sgo_odds.py", game_date, extra_args=["--skip-db-update"])
    except subprocess.CalledProcessError as error:
        workflow_completed_at_utc = datetime.now(timezone.utc).isoformat()
        error_output = "\n".join(
            part for part in [str(error), error.output or "", error.stderr or ""] if part
        )
        error_message = f"{error.cmd} exited with code {error.returncode}"

        if is_sgo_rate_limit_error(error_output):
            cooldown_until = apply_sgo_rate_limit_cooldown(
                state=state,
                checked_at_utc=workflow_completed_at_utc,
            )

            print("Pick refresh status: DEFERRED")
            print("SportsGameOdds rate limit hit. The next refresh will wait before trying again.")
            print(f"Cooldown until: {cooldown_until.isoformat()}")
            print(error_message)

            append_run_log(
                game_date=game_date,
                decision=decision,
                reason=reason,
                readiness_df=readiness_df,
                trigger_type=trigger_type,
                newly_complete_games=newly_complete_games,
                lineup_workflow_games=lineup_workflow_games,
                late_odds_refresh_games=late_odds_refresh_games,
                workflow_status="rate_limited",
                workflow_completed_at_utc=workflow_completed_at_utc,
                workflow_error=f"SportsGameOdds rate limit. Cooldown until {cooldown_until.isoformat()}",
            )
            save_lineup_state(
                game_date=game_date,
                readiness_df=readiness_df,
                state=state,
                checked_at_utc=workflow_completed_at_utc,
            )
            sync_dashboard_artifacts()
            return

        print("Pick refresh status: FAILED")
        print(error_message)

        append_run_log(
            game_date=game_date,
            decision=decision,
            reason=reason,
            readiness_df=readiness_df,
            trigger_type=trigger_type,
            newly_complete_games=newly_complete_games,
            lineup_workflow_games=lineup_workflow_games,
            late_odds_refresh_games=late_odds_refresh_games,
            workflow_status="failed",
            workflow_completed_at_utc=workflow_completed_at_utc,
            workflow_error=error_message,
        )
        sync_dashboard_artifacts()
        raise

    workflow_completed_at_utc = datetime.now(timezone.utc).isoformat()
    output_summary = summarize_prediction_outputs(game_date)

    print("Pick refresh status: COMPLETE")
    print(f"Edge rows: {output_summary.get('edge_rows')}")
    print(f"Recommended picks: {output_summary.get('recommended_picks')}")

    append_run_log(
        game_date=game_date,
        decision=decision,
        reason=reason,
        readiness_df=readiness_df,
        trigger_type=trigger_type,
        newly_complete_games=newly_complete_games,
        lineup_workflow_games=lineup_workflow_games,
        late_odds_refresh_games=late_odds_refresh_games,
        workflow_status="complete",
        workflow_completed_at_utc=workflow_completed_at_utc,
        edge_rows=output_summary.get("edge_rows"),
        recommended_picks=output_summary.get("recommended_picks"),
    )

    completed_lineup_game_pks = readiness_df.loc[
        readiness_df["lineups_posted"].astype(bool), "game_pk"
    ].astype(str).tolist()

    save_lineup_state(
        game_date=game_date,
        readiness_df=readiness_df,
        state=state,
        checked_at_utc=checked_at_utc,
        workflow_completed_game_pks=completed_lineup_game_pks,
        late_odds_refresh_game_pks=get_game_pks(late_odds_refresh_games),
    )
    sync_dashboard_artifacts()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Run the full workflow even if readiness checks say to skip.",
    )
    args = parser.parse_args()

    run_if_ready(
        game_date=args.date,
        force=args.force,
    )
