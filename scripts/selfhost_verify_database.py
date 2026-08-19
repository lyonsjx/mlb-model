from __future__ import annotations

import argparse
import json
import os
from typing import Any

from sqlalchemy import create_engine, text


IMPORTANT_TABLES = [
    "raw_statcast",
    "player_lookup",
    "game_batter_results",
    "game_pitcher_results",
    "batter_rolling_features",
    "pitcher_rolling_features",
    "batter_pitcher_split_features",
    "batter_hit_training",
    "batter_hit_matchup_training",
    "daily_lineups",
    "game_context_features",
    "game_batting_orders",
    "import_logs",
    "schema_migrations",
    "dashboard_artifacts",
    "dashboard_binary_artifacts",
    "pipeline_jobs",
    "dashboard_alerts",
]

DATE_COLUMNS = {
    "raw_statcast": "game_date",
    "game_batter_results": "game_date",
    "game_pitcher_results": "game_date",
    "batter_rolling_features": "game_date",
    "pitcher_rolling_features": "game_date",
    "batter_pitcher_split_features": "game_date",
    "batter_hit_training": "game_date",
    "batter_hit_matchup_training": "game_date",
    "daily_lineups": "game_date",
    "game_context_features": "game_date",
    "game_batting_orders": "game_date",
    "import_logs": "imported_at",
    "dashboard_artifacts": "updated_at",
    "dashboard_binary_artifacts": "updated_at",
    "pipeline_jobs": "started_at",
    "dashboard_alerts": "created_at",
}


def table_exists(conn, table_name: str) -> bool:
    return conn.execute(text("SELECT to_regclass(:table_name);"), {"table_name": table_name}).scalar() is not None


def table_summary(database_url: str) -> dict[str, dict[str, Any]]:
    engine = create_engine(database_url)
    summary: dict[str, dict[str, Any]] = {}

    with engine.connect() as conn:
        for table_name in IMPORTANT_TABLES:
            if not table_exists(conn, table_name):
                summary[table_name] = {"exists": False, "row_count": None}
                continue

            row_count = conn.execute(text(f'SELECT COUNT(*) FROM "{table_name}";')).scalar()
            record: dict[str, Any] = {"exists": True, "row_count": int(row_count or 0)}

            date_column = DATE_COLUMNS.get(table_name)
            if date_column:
                columns = {
                    row["column_name"]
                    for row in conn.execute(
                        text(
                            """
                            SELECT column_name
                            FROM information_schema.columns
                            WHERE table_schema = 'public'
                              AND table_name = :table_name;
                            """
                        ),
                        {"table_name": table_name},
                    ).mappings()
                }
                if date_column in columns:
                    min_value, max_value = conn.execute(
                        text(f'SELECT MIN("{date_column}"), MAX("{date_column}") FROM "{table_name}";')
                    ).one()
                    record["min_value"] = str(min_value) if min_value is not None else None
                    record["max_value"] = str(max_value) if max_value is not None else None

            summary[table_name] = record

    return summary


def print_table(summary: dict[str, dict[str, Any]], title: str) -> None:
    print(f"\n{title}")
    print("=" * len(title))
    print(f"{'table':38} {'exists':>6} {'rows':>14} {'min':>20} {'max':>20}")
    for table_name in IMPORTANT_TABLES:
        record = summary.get(table_name, {})
        rows = record.get("row_count")
        print(
            f"{table_name:38} "
            f"{str(bool(record.get('exists'))):>6} "
            f"{rows if rows is not None else 'N/A':>14} "
            f"{str(record.get('min_value') or '')[:20]:>20} "
            f"{str(record.get('max_value') or '')[:20]:>20}"
        )


def print_comparison(local_summary: dict[str, dict[str, Any]], remote_summary: dict[str, dict[str, Any]]) -> int:
    print("\nRailway vs local count comparison")
    print("===============================")
    print(f"{'table':38} {'railway':>14} {'local':>14} {'delta':>14}")
    issue_count = 0
    for table_name in IMPORTANT_TABLES:
        remote_count = remote_summary.get(table_name, {}).get("row_count")
        local_count = local_summary.get(table_name, {}).get("row_count")
        delta = None if remote_count is None or local_count is None else int(local_count) - int(remote_count)
        if delta not in (None, 0):
            issue_count += 1
        print(
            f"{table_name:38} "
            f"{remote_count if remote_count is not None else 'N/A':>14} "
            f"{local_count if local_count is not None else 'N/A':>14} "
            f"{delta if delta is not None else 'N/A':>14}"
        )
    return issue_count


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify important MLB app database tables after self-host restore.")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL"), help="Local/self-host DATABASE_URL.")
    parser.add_argument(
        "--compare-database-url",
        default=os.getenv("RAILWAY_DATABASE_URL"),
        help="Optional source/Railway database URL for count comparison.",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON instead of tables.")
    args = parser.parse_args()

    if not args.database_url:
        raise SystemExit("Set DATABASE_URL or pass --database-url.")

    local_summary = table_summary(args.database_url)
    remote_summary = table_summary(args.compare_database_url) if args.compare_database_url else None

    if args.json:
        print(json.dumps({"local": local_summary, "compare": remote_summary}, indent=2))
        return 0

    print_table(local_summary, "Local database")
    if remote_summary:
        issue_count = print_comparison(local_summary, remote_summary)
        if issue_count:
            print(f"\nReview: {issue_count} table(s) have count deltas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
