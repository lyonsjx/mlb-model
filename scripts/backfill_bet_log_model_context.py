"""
One-shot backfill: enrich existing bet_log rows with model-context fields.

Older bet rows were written before the API enriched on save, so columns like
model_edge_pct, lineup_bucket, segment_calibrated_*, portfolio_warning,
batting_order, opposing_starting_pitcher_name, etc. are NaN. This script
loads the bet log, runs the same enrichment the API uses on every write
going forward, and saves the result.

Safe to re-run: rows that already have context are skipped.

Usage:
    python scripts/backfill_bet_log_model_context.py
    python scripts/backfill_bet_log_model_context.py --username coreyjazz
    python scripts/backfill_bet_log_model_context.py --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Make the webapp backend importable
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd  # noqa: E402

from webapp.backend.main import (  # noqa: E402
    BET_LOG_MODEL_CONTEXT_COLUMNS,
    bet_row_has_model_context,
    enrich_bet_log_model_context,
    get_legacy_username,
    normalize_bet_log_df,
    read_bet_log,
    save_bet_log,
    user_bet_log_path,
)


def count_enriched(df: pd.DataFrame) -> int:
    if len(df) == 0:
        return 0
    return int(sum(bet_row_has_model_context(row) for _, row in df.iterrows()))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--username",
        help="Dashboard user to backfill (default: legacy/admin user).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would change without writing the file.",
    )
    args = parser.parse_args()

    username = args.username or get_legacy_username()
    bet_log_path = user_bet_log_path(username)

    print(f"Backfilling bet log for user: {username}")
    print(f"  path: {bet_log_path}")

    raw_df = normalize_bet_log_df(read_bet_log(username))
    total = len(raw_df)
    if total == 0:
        print("  bet log is empty; nothing to do.")
        return 0

    before_enriched = count_enriched(raw_df)
    print(f"  rows total       : {total}")
    print(f"  rows with context: {before_enriched}")
    print(f"  rows missing ctx : {total - before_enriched}")

    enriched_df = enrich_bet_log_model_context(raw_df)
    after_enriched = count_enriched(enriched_df)
    delta = after_enriched - before_enriched
    print(f"  rows newly enriched: {delta}")

    # Per-column fill rate diff for visibility
    if delta > 0:
        print("\n  fill rate change by column:")
        for column in BET_LOG_MODEL_CONTEXT_COLUMNS:
            before_filled = int(raw_df[column].notna().sum()) if column in raw_df.columns else 0
            after_filled = int(enriched_df[column].notna().sum()) if column in enriched_df.columns else 0
            if after_filled > before_filled:
                print(f"    {column:48s}  {before_filled:>4d} -> {after_filled:>4d}")

    # Diagnostic: how many rows could not be fully enriched and why
    print("\n  un-enrichable diagnostic:")
    legacy_rows = 0
    missing_game_date_rows = 0
    untracked_rows = 0
    fully_enriched = 0
    partially_enriched = 0
    context_columns = list(BET_LOG_MODEL_CONTEXT_COLUMNS)
    for _, row in enriched_df.iterrows():
        game_date = str(row.get("game_date") or "").strip()
        strategy_mode = str(row.get("strategy_mode") or "").lower()
        is_legacy = (not game_date) or strategy_mode == "untracked"
        if is_legacy:
            legacy_rows += 1
        if not game_date:
            missing_game_date_rows += 1
        if strategy_mode == "untracked":
            untracked_rows += 1
        filled = sum(
            1
            for column in context_columns
            if column in enriched_df.columns
            and pd.notna(row[column])
            and str(row[column]).strip() != ""
        )
        if filled >= 25:
            fully_enriched += 1
        elif filled > 0:
            partially_enriched += 1
    print(f"    rows total                 : {len(enriched_df)}")
    print(f"    rows fully enriched (>=25) : {fully_enriched}")
    print(f"    rows partially enriched    : {partially_enriched}")
    print(f"    rows with empty game_date  : {missing_game_date_rows}")
    print(f"    rows with strategy_mode=untracked: {untracked_rows}")
    print(f"    legacy rows (manual entry) : {legacy_rows}")
    if legacy_rows > 0:
        print(
            "    note: legacy rows predate the rich prediction schema; "
            "lineup_bucket / batting_order / opposing_starting_pitcher_name "
            "etc. were never written to disk for these dates and cannot be "
            "retroactively recovered from CSV. They are excluded from the "
            "schema-integrity test."
        )

    if args.dry_run:
        print("\n  --dry-run: file NOT written.")
        return 0

    save_bet_log(enriched_df, username)
    print(f"\n  wrote enriched bet log to {bet_log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
