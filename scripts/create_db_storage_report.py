from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import text

PROJECT_ROOT_BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT_BOOTSTRAP))

from backend.db import engine
from backend.project_paths import PROJECT_ROOT, REPORTS_PATH


def fetch_storage_rows(limit: int = 40) -> tuple[float, list[dict[str, object]]]:
    table_query = text(
        """
        SELECT
            schemaname,
            relname AS table_name,
            pg_total_relation_size(format('%I.%I', schemaname, relname)) AS total_bytes,
            pg_relation_size(format('%I.%I', schemaname, relname)) AS table_bytes,
            pg_indexes_size(format('%I.%I', schemaname, relname)) AS index_bytes
        FROM pg_stat_user_tables
        ORDER BY pg_total_relation_size(format('%I.%I', schemaname, relname)) DESC
        LIMIT :limit;
        """
    )
    with engine.connect() as conn:
        database_bytes = conn.execute(text("SELECT pg_database_size(current_database())")).scalar_one()
        rows = [dict(row) for row in conn.execute(table_query, {"limit": limit}).mappings()]

    return float(database_bytes), rows


def _mb(value: object) -> float:
    return round(float(value or 0) / 1024 / 1024, 2)


def write_storage_report(limit: int = 40, warn_mb: float | None = None) -> tuple[float, str, str]:
    REPORTS_PATH.mkdir(exist_ok=True)
    database_bytes, rows = fetch_storage_rows(limit=limit)
    database_mb = _mb(database_bytes)

    normalized_rows = [
        {
            **row,
            "total_mb": _mb(row.get("total_bytes")),
            "table_mb": _mb(row.get("table_bytes")),
            "index_mb": _mb(row.get("index_bytes")),
        }
        for row in rows
    ]

    csv_path = REPORTS_PATH / "latest_db_storage_report.csv"
    md_path = REPORTS_PATH / "latest_db_storage_report.md"
    pd.DataFrame(normalized_rows).to_csv(csv_path, index=False)

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status = "WARN" if warn_mb is not None and database_mb >= warn_mb else "OK"
    lines = [
        "# Database Storage Report",
        "",
        f"- Generated at: `{generated_at}`",
        f"- Database size: **{database_mb:,.2f} MB**",
        f"- Status: **{status}**",
    ]
    if warn_mb is not None:
        lines.append(f"- Warning threshold: `{warn_mb:,.2f} MB`")
    lines.extend(
        [
            "",
            "| Table | Total MB | Table MB | Index MB |",
            "| --- | ---: | ---: | ---: |",
        ]
    )

    for row in normalized_rows[:limit]:
        lines.append(
            f"| {row.get('schemaname')}.{row.get('table_name')} | "
            f"{row.get('total_mb'):,.2f} | {row.get('table_mb'):,.2f} | {row.get('index_mb'):,.2f} |"
        )

    lines.extend(
        [
            "",
            "Use this before heavy rebuilds on hosted Postgres so derived-table growth is visible before Railway runs out of disk.",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")

    return database_mb, str(csv_path.relative_to(PROJECT_ROOT)), str(md_path.relative_to(PROJECT_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write a Postgres database storage report for the MLB model app.")
    parser.add_argument("--limit", type=int, default=40, help="Number of largest tables to include.")
    parser.add_argument("--warn-mb", type=float, default=None, help="Warn when total database size is at or above this value.")
    parser.add_argument("--strict", action="store_true", help="Return non-zero when --warn-mb is exceeded.")
    args = parser.parse_args(argv)

    database_mb, csv_path, md_path = write_storage_report(limit=args.limit, warn_mb=args.warn_mb)
    print(f"Database size: {database_mb:,.2f} MB")
    print(f"CSV: {csv_path}")
    print(f"Report: {md_path}")

    if args.strict and args.warn_mb is not None and database_mb >= args.warn_mb:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
