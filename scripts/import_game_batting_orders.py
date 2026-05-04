from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
import argparse
import json
import sys
import time
import urllib.request

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


MLB_BOXSCORE_URL = "https://statsapi.mlb.com/api/v1/game/{game_pk}/boxscore"


def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def to_int(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def ensure_game_batting_orders_table():
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS game_batting_orders (
                    game_pk BIGINT NOT NULL,
                    game_date DATE,
                    side TEXT NOT NULL,
                    team TEXT,
                    opponent TEXT,
                    player_id BIGINT NOT NULL,
                    batter_name TEXT,
                    batting_order_raw TEXT,
                    batting_order INTEGER,
                    lineup_sequence INTEGER,
                    is_starting_lineup BOOLEAN,
                    imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (game_pk, team, player_id, batting_order_raw)
                );

                CREATE INDEX IF NOT EXISTS idx_game_batting_orders_date
                ON game_batting_orders (game_date);

                CREATE INDEX IF NOT EXISTS idx_game_batting_orders_game
                ON game_batting_orders (game_pk);

                CREATE INDEX IF NOT EXISTS idx_game_batting_orders_player
                ON game_batting_orders (player_id);
                """
            )
        )


def normalize_boxscore_team(team_box: dict, side: str, opponent_team: str | None, game_pk: int, game_date: str | None) -> list[dict]:
    team_abbreviation = (team_box.get("team") or {}).get("abbreviation")
    players = team_box.get("players", {}) or {}
    rows = []

    for player in players.values():
        raw_order = player.get("battingOrder")
        if raw_order in (None, ""):
            continue

        raw_order_text = str(raw_order)
        lineup_sequence = to_int(raw_order_text)
        batting_order = int(raw_order_text[:1]) if raw_order_text[:1].isdigit() else None
        is_starting_lineup = bool(raw_order_text.endswith("00"))
        person = player.get("person", {}) or {}

        rows.append(
            {
                "game_pk": game_pk,
                "game_date": game_date,
                "side": side,
                "team": team_abbreviation,
                "opponent": opponent_team,
                "player_id": to_int(person.get("id")),
                "batter_name": person.get("fullName"),
                "batting_order_raw": raw_order_text,
                "batting_order": batting_order,
                "lineup_sequence": lineup_sequence,
                "is_starting_lineup": is_starting_lineup,
            }
        )

    return [row for row in rows if row["player_id"] is not None]


def extract_batting_order_rows(game_pk: int, game_date: str | None, data: dict) -> list[dict]:
    teams = data.get("teams", {}) or {}
    away_box = teams.get("away", {}) or {}
    home_box = teams.get("home", {}) or {}
    away_team = (away_box.get("team") or {}).get("abbreviation")
    home_team = (home_box.get("team") or {}).get("abbreviation")

    return [
        *normalize_boxscore_team(away_box, "away", home_team, game_pk, game_date),
        *normalize_boxscore_team(home_box, "home", away_team, game_pk, game_date),
    ]


def replace_game_batting_orders(game_pk: int, rows: list[dict]) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM game_batting_orders WHERE game_pk = :game_pk"), {"game_pk": game_pk})
        if not rows:
            return

        conn.execute(
            text(
                """
                INSERT INTO game_batting_orders (
                    game_pk,
                    game_date,
                    side,
                    team,
                    opponent,
                    player_id,
                    batter_name,
                    batting_order_raw,
                    batting_order,
                    lineup_sequence,
                    is_starting_lineup
                )
                VALUES (
                    :game_pk,
                    :game_date,
                    :side,
                    :team,
                    :opponent,
                    :player_id,
                    :batter_name,
                    :batting_order_raw,
                    :batting_order,
                    :lineup_sequence,
                    :is_starting_lineup
                )
                ON CONFLICT (game_pk, team, player_id, batting_order_raw) DO UPDATE SET
                    game_date = EXCLUDED.game_date,
                    side = EXCLUDED.side,
                    opponent = EXCLUDED.opponent,
                    batter_name = EXCLUDED.batter_name,
                    batting_order = EXCLUDED.batting_order,
                    lineup_sequence = EXCLUDED.lineup_sequence,
                    is_starting_lineup = EXCLUDED.is_starting_lineup,
                    imported_at = NOW();
                """
            ),
            rows,
        )


def fetch_and_store_batting_order(game_pk: int, game_date: str | None = None) -> tuple[int, bool, int, str | None]:
    try:
        data = fetch_json(MLB_BOXSCORE_URL.format(game_pk=game_pk))
        rows = extract_batting_order_rows(game_pk, game_date, data)
        replace_game_batting_orders(game_pk, rows)
        return game_pk, True, len(rows), None
    except Exception as exc:
        return game_pk, False, 0, str(exc)


def get_candidate_game_pks(
    target_date: str | None,
    start_date: str | None,
    end_date: str | None,
    include_existing: bool,
    limit: int | None,
) -> list[tuple[int, str | None]]:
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
        candidate_filters.append("g.game_pk NOT IN (SELECT DISTINCT game_pk FROM game_batting_orders)")

    limit_sql = ""
    if limit:
        limit_sql = "LIMIT :limit"
        params["limit"] = limit

    query = f"""
    WITH games AS (
        SELECT game_pk, MIN(game_date)::text AS game_date
        FROM batter_rolling_features
        {source_filter}
        GROUP BY game_pk
        UNION
        SELECT game_pk, MIN(game_date)::text AS game_date
        FROM daily_lineups
        {source_filter}
        GROUP BY game_pk
        UNION
        SELECT game_pk, MIN(game_date)::text AS game_date
        FROM game_context_features
        {source_filter}
        GROUP BY game_pk
    )
    SELECT g.game_pk, MIN(g.game_date) AS game_date
    FROM games g
    WHERE {" AND ".join(candidate_filters)}
    GROUP BY g.game_pk
    ORDER BY g.game_pk
    {limit_sql};
    """

    with engine.connect() as conn:
        return [(int(row.game_pk), row.game_date) for row in conn.execute(text(query), params)]


def import_game_batting_orders(
    target_date: str | None,
    start_date: str | None,
    end_date: str | None,
    include_existing: bool,
    limit: int | None,
    sleep_seconds: float,
    workers: int,
) -> None:
    ensure_game_batting_orders_table()

    candidate_games = get_candidate_game_pks(target_date, start_date, end_date, include_existing, limit)
    print("MLB game batting-order import")
    print("=" * 80)
    print(f"Target date: {target_date or 'all available dates'}")
    if start_date or end_date:
        print(f"Date range: {start_date or 'beginning'} to {end_date or 'latest'}")
    print(f"Games to fetch: {len(candidate_games)}")

    imported_games = 0
    imported_rows = 0
    failed_count = 0

    if workers <= 1:
        for index, (game_pk, game_date) in enumerate(candidate_games, start=1):
            print(f"[{index}/{len(candidate_games)}] Fetching batting order for {game_pk}", flush=True)
            _, success, row_count, error = fetch_and_store_batting_order(game_pk, game_date)
            if success:
                imported_games += 1
                imported_rows += row_count
            else:
                failed_count += 1
                print(f"Failed game_pk={game_pk}: {error}", flush=True)
            if sleep_seconds > 0 and index < len(candidate_games):
                time.sleep(sleep_seconds)
    else:
        print(f"Fetching with {workers} workers", flush=True)
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_lookup = {
                executor.submit(fetch_and_store_batting_order, game_pk, game_date): game_pk
                for game_pk, game_date in candidate_games
            }
            for index, future in enumerate(as_completed(future_lookup), start=1):
                game_pk, success, row_count, error = future.result()
                if success:
                    imported_games += 1
                    imported_rows += row_count
                else:
                    failed_count += 1
                    print(f"Failed game_pk={game_pk}: {error}", flush=True)
                if index == 1 or index % 50 == 0 or index == len(candidate_games):
                    print(f"[{index}/{len(candidate_games)}] Imported batting-order games", flush=True)
                if sleep_seconds > 0 and index < len(candidate_games):
                    time.sleep(sleep_seconds)

    print("=" * 80)
    print(f"Imported/updated games: {imported_games}")
    print(f"Imported rows: {imported_rows}")
    print(f"Failed: {failed_count}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=None, help="Optional game date in YYYY-MM-DD format.")
    parser.add_argument("--start-date", default=None, help="Optional start date in YYYY-MM-DD format.")
    parser.add_argument("--end-date", default=None, help="Optional end date in YYYY-MM-DD format.")
    parser.add_argument("--include-existing", action="store_true", help="Refresh games that already have batting-order rows.")
    parser.add_argument("--limit", type=int, default=None, help="Optional max number of games to fetch.")
    parser.add_argument("--sleep-seconds", type=float, default=0.0, help="Delay between MLB API requests.")
    parser.add_argument("--workers", type=int, default=8, help="Number of parallel MLB API fetch workers.")
    parser.add_argument("--today", action="store_true", help="Fetch today's games. Ignored when --date is provided.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    target_date = args.date
    if args.today and not target_date:
        target_date = date.today().strftime("%Y-%m-%d")

    import_game_batting_orders(
        target_date=target_date,
        start_date=args.start_date,
        end_date=args.end_date,
        include_existing=args.include_existing,
        limit=args.limit,
        sleep_seconds=args.sleep_seconds,
        workers=args.workers,
    )
