"""
Trim raw_statcast to rows on/after --keep-from, dropping all rebuildable
derived tables first to free disk back to the OS. Designed to recover from
"No space left on device" after a multi-season backfill.

Order of operations matters:
  1. Drop derived views (they depend on derived tables).
  2. Drop derived tables — frees OS disk immediately because pg removes
     the relation's heap and index files.
  3. DELETE old raw_statcast rows.
  4. VACUUM raw_statcast — marks tuples reusable. We deliberately do NOT
     use VACUUM FULL because it requires temp space equal to the table
     size and would fail with the same disk-full error we're trying to
     recover from. The space freed by step 2 is what gives the next
     derived rebuild room to write its CREATE TABLE __rebuild AS SELECT.

Usage:
  python scripts/trim_raw_statcast.py
  python scripts/trim_raw_statcast.py --keep-from 2024-01-01
  python scripts/trim_raw_statcast.py --keep-from 2025-01-01 --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from backend.db import engine

# Drop order matters: views first (they reference results tables), then
# matchup-training (depends on rolling + split), then split + rolling +
# training + results. Safe under CASCADE either way, but explicit ordering
# is cleaner.
DERIVED_VIEWS = [
    "batter_game_view",
    "pitcher_game_view",
]

DERIVED_TABLES = [
    "batter_hit_matchup_training",
    "batter_pitcher_split_features",
    "batter_hit_training",
    "batter_rolling_features",
    "pitcher_rolling_features",
    "game_batter_results",
    "game_pitcher_results",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--keep-from",
        default="2024-01-01",
        help="ISO date. Rows with game_date earlier than this are deleted.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would change; do not modify the database.",
    )
    return parser.parse_args()


def fetch_stats() -> dict[str, object]:
    """
    Each COUNT runs in its own AUTOCOMMIT connection so that a missing
    table (raises UndefinedTable) doesn't poison a shared transaction.
    """
    counts = {}
    for table in ["raw_statcast"] + DERIVED_TABLES:
        try:
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
        except Exception:
            count = None
        counts[table] = count
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            rng = conn.execute(text(
                "SELECT MIN(game_date) AS min_d, MAX(game_date) AS max_d FROM raw_statcast"
            )).mappings().one()
        date_min = str(rng["min_d"]) if rng["min_d"] else None
        date_max = str(rng["max_d"]) if rng["max_d"] else None
    except Exception:
        date_min = date_max = None
    return {"counts": counts, "date_min": date_min, "date_max": date_max}


def print_stats(label: str, stats: dict[str, object]) -> None:
    print(f"--- {label} ---")
    counts = stats["counts"]
    for table, count in counts.items():
        if count is None:
            print(f"  {table:42s} (table missing)")
        else:
            print(f"  {table:42s} {count:>10,d} rows")
    if stats["date_min"]:
        print(f"  raw_statcast date range: {stats['date_min']} -> {stats['date_max']}")


def main() -> int:
    args = parse_args()
    cutoff = args.keep_from

    print(f"Trim raw_statcast — keeping rows with game_date >= {cutoff}")
    if args.dry_run:
        print("  (dry-run: no writes will happen)")

    before = fetch_stats()
    print_stats("BEFORE", before)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        rows_to_delete = conn.execute(
            text("SELECT COUNT(*) FROM raw_statcast WHERE game_date < :cutoff"),
            {"cutoff": cutoff},
        ).scalar() or 0
    print(f"\n  raw_statcast rows older than {cutoff}: {rows_to_delete:,}")

    if args.dry_run:
        print("\n  dry-run complete; no changes made.")
        return 0

    # Phase 1: drop views + derived tables (frees OS disk immediately).
    with engine.begin() as conn:
        print("\n  dropping derived views and tables (frees disk)…")
        for view in DERIVED_VIEWS:
            conn.execute(text(f"DROP VIEW IF EXISTS {view} CASCADE"))
            print(f"    DROP VIEW IF EXISTS {view}")
        for table in DERIVED_TABLES:
            conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
            print(f"    DROP TABLE IF EXISTS {table}")

        # Phase 2: delete pre-cutoff rows
        print(f"\n  deleting raw_statcast rows with game_date < {cutoff}…")
        result = conn.execute(
            text("DELETE FROM raw_statcast WHERE game_date < :cutoff"),
            {"cutoff": cutoff},
        )
        deleted = result.rowcount if result.rowcount is not None else 0
        print(f"    deleted {deleted:,} rows")

    # Phase 3: VACUUM raw_statcast (autocommit; cannot run inside a txn).
    print("\n  running VACUUM raw_statcast (marks tuples reusable)…")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("VACUUM ANALYZE raw_statcast"))

    after = fetch_stats()
    print()
    print_stats("AFTER", after)
    print("\nNext step: re-run /api/pipeline/run-weekly-model-retrain?force=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
