import argparse
import os
from pathlib import Path
import subprocess
import sys

from sqlalchemy import text



project_root = Path(__file__).resolve().parents[1]

sys.path.append(str(project_root))

from backend.db import engine
from scripts.create_db_storage_report import write_storage_report

views_to_drop = [
    "batter_game_view",
    "pitcher_game_view",
]

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rebuild derived MLB model tables and views.")
    parser.add_argument(
        "--max-db-size-mb",
        type=float,
        default=float(os.getenv("MAX_DB_SIZE_MB", "0") or 0),
        help="Abort before rebuilding if the database is already at or above this size.",
    )
    parser.add_argument("--storage-report-limit", type=int, default=40)
    return parser.parse_args()


args = parse_args()

print("=" * 80)
print("Storage preflight before rebuilding derived tables")
print("=" * 80)
preflight_size_mb, _, _ = write_storage_report(
    limit=args.storage_report_limit,
    warn_mb=args.max_db_size_mb or None,
)
print(f"Database size before rebuild: {preflight_size_mb:,.2f} MB")
if args.max_db_size_mb and preflight_size_mb >= args.max_db_size_mb:
    raise SystemExit(
        f"Database is already {preflight_size_mb:,.2f} MB, at or above the configured "
        f"{args.max_db_size_mb:,.2f} MB limit. Increase storage or clean derived tables before rebuilding."
    )

print("=" * 80)
print("Dropping dependent views before rebuilding tables")
print("=" * 80)

with engine.begin() as conn:
    for view_name in views_to_drop:
        conn.execute(text(f"DROP VIEW IF EXISTS {view_name};"))
        print(f"Dropped view if it existed: {view_name}")

print()

scripts_to_run = [
    "scripts/create_batter_results_table.py",
    "scripts/create_player_lookup_table.py",
    "scripts/create_batter_results_view.py",
    "scripts/create_batter_hit_training_table.py",
    "scripts/create_batter_rolling_features.py",
    "scripts/create_pitcher_results_table.py",
    "scripts/create_pitcher_results_view.py",
    "scripts/create_pitcher_rolling_features.py",
    "scripts/import_game_context.py",
    "scripts/import_game_batting_orders.py",
    "scripts/create_batter_hit_matchup_training.py",
    "scripts/create_batter_pitcher_split_features.py",
    "scripts/check_database_status.py",
]

for script_path in scripts_to_run:
    full_path = project_root / script_path

    print("=" * 80)
    print(f"Running {script_path}")
    print("=" * 80)

    result = subprocess.run(
        [sys.executable, str(full_path)],
        cwd=project_root,
        check=True,
    )

print("=" * 80)
print("Finished rebuilding derived tables and views.")
print("=" * 80)

print("=" * 80)
print("Storage report after rebuilding derived tables")
print("=" * 80)
post_size_mb, csv_path, md_path = write_storage_report(
    limit=args.storage_report_limit,
    warn_mb=args.max_db_size_mb or None,
)
print(f"Database size after rebuild: {post_size_mb:,.2f} MB")
print(f"Storage CSV: {csv_path}")
print(f"Storage report: {md_path}")
