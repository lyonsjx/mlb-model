from __future__ import annotations

import argparse
import re
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import DATA_PATH, PROJECT_ROOT, REPORTS_PATH, markdown_table, write_report


SNAPSHOT_PATTERN = re.compile(r"batter_hit_odds_sgo_(\d{4}-\d{2}-\d{2})_(\d{8}T\d{6}Z)\.csv")


def safe_read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def load_snapshot_rows(snapshot_dir: Path) -> pd.DataFrame:
    frames = []
    for path in sorted(snapshot_dir.glob("batter_hit_odds_sgo_*.csv")):
        df = safe_read_csv(path)
        if len(df) == 0:
            continue
        match = SNAPSHOT_PATTERN.match(path.name)
        imported_at = match.group(2) if match else None
        df = df.copy()
        df["snapshot_file"] = path.name
        if "snapshot_imported_at_utc" not in df.columns:
            df["snapshot_imported_at_utc"] = imported_at
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    rows = pd.concat(frames, ignore_index=True, sort=False)
    rows["game_date"] = pd.to_datetime(rows["game_date"], errors="coerce").dt.date.astype(str)
    rows["line"] = pd.to_numeric(rows["line"], errors="coerce")
    rows["american_odds"] = pd.to_numeric(rows["american_odds"], errors="coerce")
    rows["sportsbook_implied_probability_pct"] = pd.to_numeric(rows["sportsbook_implied_probability_pct"], errors="coerce")
    rows["snapshot_time"] = pd.to_datetime(rows["snapshot_imported_at_utc"], errors="coerce", utc=True)
    rows["last_update_time"] = pd.to_datetime(rows.get("last_update"), errors="coerce", utc=True)
    rows["sort_time"] = rows["last_update_time"].fillna(rows["snapshot_time"])
    return rows.dropna(subset=["game_date", "batter_name", "sportsbook", "line", "american_odds", "sort_time"]).copy()


def clv_group_columns(df: pd.DataFrame) -> list[str]:
    preferred = ["game_date", "event_id", "sgo_player_id", "batter_name", "sportsbook", "market", "line"]
    return [column for column in preferred if column in df.columns]


def build_clv_rows(snapshot_rows: pd.DataFrame) -> pd.DataFrame:
    if len(snapshot_rows) == 0:
        return pd.DataFrame()

    clv_rows = []
    for group_key, group_df in snapshot_rows.sort_values("sort_time").groupby(clv_group_columns(snapshot_rows), dropna=False):
        if len(group_df) < 2:
            continue

        opening = group_df.iloc[0]
        closing = group_df.iloc[-1]
        clv_rows.append(
            {
                "game_date": opening.get("game_date"),
                "batter_name": opening.get("batter_name"),
                "team": opening.get("team"),
                "sportsbook": opening.get("sportsbook"),
                "market": opening.get("market"),
                "line": opening.get("line"),
                "snapshots": len(group_df),
                "opening_time": opening.get("sort_time"),
                "closing_time": closing.get("sort_time"),
                "opening_american_odds": opening.get("american_odds"),
                "closing_american_odds": closing.get("american_odds"),
                "opening_implied_probability_pct": opening.get("sportsbook_implied_probability_pct"),
                "closing_implied_probability_pct": closing.get("sportsbook_implied_probability_pct"),
                "clv_implied_probability_pct": (
                    closing.get("sportsbook_implied_probability_pct")
                    - opening.get("sportsbook_implied_probability_pct")
                ),
                "positive_clv_for_over": (
                    closing.get("sportsbook_implied_probability_pct")
                    > opening.get("sportsbook_implied_probability_pct")
                ),
            }
        )
    return pd.DataFrame(clv_rows)


def summarize_clv(clv_df: pd.DataFrame) -> pd.DataFrame:
    if len(clv_df) == 0:
        return pd.DataFrame()

    overall = {
        "section": "overall",
        "rows": len(clv_df),
        "positive_clv_rate_pct": round(clv_df["positive_clv_for_over"].mean() * 100, 1),
        "avg_clv_implied_probability_pct": round(clv_df["clv_implied_probability_pct"].mean(), 2),
        "median_clv_implied_probability_pct": round(clv_df["clv_implied_probability_pct"].median(), 2),
    }
    by_book = (
        clv_df.groupby("sportsbook")
        .agg(
            rows=("positive_clv_for_over", "size"),
            positive_clv_rate_pct=("positive_clv_for_over", lambda value: value.mean() * 100),
            avg_clv_implied_probability_pct=("clv_implied_probability_pct", "mean"),
            median_clv_implied_probability_pct=("clv_implied_probability_pct", "median"),
        )
        .reset_index()
        .rename(columns={"sportsbook": "section"})
    )
    for column in ["positive_clv_rate_pct", "avg_clv_implied_probability_pct", "median_clv_implied_probability_pct"]:
        by_book[column] = by_book[column].round(2)

    return pd.concat([pd.DataFrame([overall]), by_book], ignore_index=True, sort=False)


def build_report(snapshot_rows: pd.DataFrame, clv_df: pd.DataFrame, summary_df: pd.DataFrame, csv_path: Path) -> str:
    best = clv_df.sort_values("clv_implied_probability_pct", ascending=False).head(25) if len(clv_df) else pd.DataFrame()
    worst = clv_df.sort_values("clv_implied_probability_pct", ascending=True).head(25) if len(clv_df) else pd.DataFrame()
    return "\n".join(
        [
            "# Closing Line Value Report",
            "",
            "This report compares earlier saved odds snapshots against later snapshots for the same batter/book/market.",
            "",
            "## Executive Read",
            "",
            "- For over 0.5 hits, positive CLV means the closing implied probability is higher than the earlier price.",
            "- This only becomes meaningful after we save multiple snapshots per game day.",
            "- Use `scripts/import_batter_hit_odds_sgo.py --write-snapshot` on each odds refresh to collect CLV data.",
            "",
            "## Data Scanned",
            "",
            f"- Snapshot rows loaded: **{len(snapshot_rows)}**",
            f"- Price movements with 2+ snapshots: **{len(clv_df)}**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Summary",
            "",
            markdown_table(summary_df),
            "",
            "## Best Positive CLV Moves",
            "",
            markdown_table(best),
            "",
            "## Worst CLV Moves",
            "",
            markdown_table(worst),
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    snapshot_rows = load_snapshot_rows(Path(args.snapshot_dir))
    clv_df = build_clv_rows(snapshot_rows)
    summary_df = summarize_clv(clv_df)

    csv_path = REPORTS_PATH / "closing_line_value.csv"
    summary_path = REPORTS_PATH / "closing_line_value_summary.csv"
    report_path = REPORTS_PATH / "closing_line_value.md"
    latest_path = REPORTS_PATH / "latest_closing_line_value.md"
    clv_df.to_csv(csv_path, index=False)
    summary_df.to_csv(summary_path, index=False)
    write_report(build_report(snapshot_rows, clv_df, summary_df, csv_path), report_path, latest_path)

    print(f"Snapshot rows loaded: {len(snapshot_rows)}")
    print(f"CLV rows written: {len(clv_df)}")
    print(f"Wrote CLV report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot-dir", default=str(DATA_PATH / "odds_snapshots"))
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
