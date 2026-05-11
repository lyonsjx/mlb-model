from __future__ import annotations

from pathlib import Path
import argparse
import re
import shutil
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.create_closing_line_value_report import build_clv_rows, load_snapshot_rows
from scripts.model_lab_utils import DATA_PATH, REPORTS_PATH, markdown_table


PICK_FILE_PATTERNS = {
    "production_official": re.compile(r"recommended_batter_hit_picks_(\d{4}-\d{2}-\d{2})\.csv"),
    "shadow_candidate": re.compile(r"shadow_candidate_recommended_batter_hit_picks_(\d{4}-\d{2}-\d{2})\.csv"),
}


def safe_read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame()


def normalized_name(value) -> str:
    return str(value or "").strip().lower().replace(".", "").replace("'", "").replace("’", "")


def column_series(rows: pd.DataFrame, column: str, default=None) -> pd.Series:
    if column in rows.columns:
        return rows[column]
    return pd.Series([default] * len(rows), index=rows.index)


def normalize_pick_rows(df: pd.DataFrame, pick_type: str) -> pd.DataFrame:
    rows = df.copy()
    if len(rows) == 0:
        return rows
    rows["pick_type"] = pick_type
    rows["_date"] = pd.to_datetime(column_series(rows, "game_date"), errors="coerce").dt.date.astype(str)
    rows["_name"] = column_series(rows, "batter_name").apply(normalized_name)
    rows["_team"] = column_series(rows, "team").astype(str).str.upper().str.strip()
    rows["_book"] = column_series(rows, "sportsbook").astype(str).str.lower().str.strip()
    rows["_market"] = column_series(rows, "market", "over_hits").astype(str).str.lower().str.strip()
    rows["_line"] = pd.to_numeric(column_series(rows, "line", 0.5), errors="coerce").round(3)
    return rows


def load_pick_files() -> pd.DataFrame:
    frames = []
    for pick_type, pattern in PICK_FILE_PATTERNS.items():
        for path in sorted(REPORTS_PATH.glob(f"{pattern.pattern.split('(')[0]}*.csv")):
            if not pattern.match(path.name):
                continue
            df = safe_read_csv(path)
            if len(df) == 0:
                continue
            frames.append(normalize_pick_rows(df, pick_type))

    bet_log = safe_read_csv(DATA_PATH / "bet_log.csv")
    if len(bet_log) > 0:
        bet_log = bet_log.copy()
        if "game_date" not in bet_log.columns:
            bet_log["game_date"] = bet_log.get("bet_date")
        elif "bet_date" in bet_log.columns:
            bet_log["game_date"] = bet_log["game_date"].replace("", pd.NA).fillna(bet_log["bet_date"])
        frames.append(normalize_pick_rows(bet_log, "logged_bet"))

    if not frames:
        return pd.DataFrame()

    rows = pd.concat(frames, ignore_index=True, sort=False)
    rows["_pick_key"] = rows[["_date", "_name", "_team", "_book", "_market", "_line"]].astype(str).agg("|".join, axis=1)
    return rows


def classify_shadow_adds(pick_rows: pd.DataFrame) -> pd.DataFrame:
    if len(pick_rows) == 0:
        return pick_rows

    rows = pick_rows.copy()
    production_keys = set(rows[rows["pick_type"] == "production_official"]["_pick_key"])
    shadow_mask = rows["pick_type"] == "shadow_candidate"
    rows.loc[shadow_mask & ~rows["_pick_key"].isin(production_keys), "pick_type"] = "shadow_add"
    rows.loc[shadow_mask & rows["_pick_key"].isin(production_keys), "pick_type"] = "shadow_overlap"
    return rows


def prepare_clv_rows(clv_df: pd.DataFrame) -> pd.DataFrame:
    if len(clv_df) == 0:
        return clv_df
    rows = clv_df.copy()
    rows["_date"] = pd.to_datetime(column_series(rows, "game_date"), errors="coerce").dt.date.astype(str)
    rows["_name"] = column_series(rows, "batter_name").apply(normalized_name)
    rows["_team"] = column_series(rows, "team").astype(str).str.upper().str.strip()
    rows["_book"] = column_series(rows, "sportsbook").astype(str).str.lower().str.strip()
    rows["_market"] = column_series(rows, "market").astype(str).str.lower().str.strip()
    rows["_line"] = pd.to_numeric(column_series(rows, "line"), errors="coerce").round(3)
    return rows


def join_clv_to_picks(clv_df: pd.DataFrame, pick_rows: pd.DataFrame) -> pd.DataFrame:
    if len(clv_df) == 0 or len(pick_rows) == 0:
        return pd.DataFrame()
    clv_rows = prepare_clv_rows(clv_df)
    joined = pick_rows.merge(
        clv_rows,
        how="inner",
        on=["_date", "_name", "_team", "_book", "_market", "_line"],
        suffixes=("_pick", "_clv"),
    )
    return joined


def summarize(rows: pd.DataFrame, group_column: str) -> pd.DataFrame:
    if len(rows) == 0 or group_column not in rows.columns:
        return pd.DataFrame()
    summary = (
        rows.groupby(group_column, dropna=False)
        .agg(
            rows=("clv_implied_probability_pct", "size"),
            positive_clv_rate_pct=("positive_clv_for_over", lambda value: value.mean() * 100),
            avg_clv_implied_probability_pct=("clv_implied_probability_pct", "mean"),
            median_clv_implied_probability_pct=("clv_implied_probability_pct", "median"),
        )
        .reset_index()
        .rename(columns={group_column: "segment"})
    )
    summary["dimension"] = group_column
    for column in ["positive_clv_rate_pct", "avg_clv_implied_probability_pct", "median_clv_implied_probability_pct"]:
        summary[column] = summary[column].round(2)
    return summary[["dimension", "segment", "rows", "positive_clv_rate_pct", "avg_clv_implied_probability_pct", "median_clv_implied_probability_pct"]]


def build_report(snapshot_rows: pd.DataFrame, clv_df: pd.DataFrame, pick_rows: pd.DataFrame, joined_df: pd.DataFrame, summary_df: pd.DataFrame, files: dict[str, Path]) -> str:
    if len(joined_df) == 0:
        executive = [
            "- No pick rows matched a 2+ snapshot CLV movement yet.",
            "- This usually means the odds snapshot archive is thin for the selected pick set.",
            "- Keep running SGO refreshes with `--write-snapshot`; this report becomes more useful as intraday snapshots accumulate.",
        ]
    else:
        best_type = summary_df[summary_df["dimension"] == "pick_type"].sort_values("avg_clv_implied_probability_pct", ascending=False).head(1)
        executive = [
            f"- Pick rows matched to CLV: **{len(joined_df)}**",
            f"- Best pick type by average CLV: **{best_type.iloc[0]['segment']}** ({best_type.iloc[0]['avg_clv_implied_probability_pct']} pts)" if len(best_type) else "- Best pick type: N/A",
        ]

    display_columns = [
        "game_date_pick",
        "batter_name_pick",
        "team_pick",
        "opponent",
        "pick_type",
        "sportsbook_pick",
        "american_odds",
        "opening_american_odds",
        "closing_american_odds",
        "opening_implied_probability_pct",
        "closing_implied_probability_pct",
        "clv_implied_probability_pct",
        "positive_clv_for_over",
        "model_edge_pct",
        "blended_hit_probability_pct",
    ]
    matched_preview = joined_df[[column for column in display_columns if column in joined_df.columns]].head(50)

    return "\n".join(
        [
            "# Segmented Closing Line Value Audit",
            "",
            "Measures whether production picks, shadow adds, shadow overlap, and logged bets are getting better prices than the later market.",
            "",
            "## Executive Read",
            "",
            *executive,
            "",
            "## Data Scanned",
            "",
            f"- Snapshot rows: **{len(snapshot_rows)}**",
            f"- CLV movement rows: **{len(clv_df)}**",
            f"- Pick rows scanned: **{len(pick_rows)}**",
            f"- Pick rows matched to CLV: **{len(joined_df)}**",
            "",
            "## Segment Summary",
            "",
            markdown_table(summary_df),
            "",
            "## Matched CLV Rows",
            "",
            markdown_table(matched_preview),
            "",
            "## Output Files",
            "",
            *[f"- `{path.relative_to(PROJECT_ROOT)}`" for path in files.values()],
            "",
        ]
    )


def run(args: argparse.Namespace) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    snapshot_rows = load_snapshot_rows(Path(args.snapshot_dir))
    clv_df = build_clv_rows(snapshot_rows)
    pick_rows = classify_shadow_adds(load_pick_files())
    joined_df = join_clv_to_picks(clv_df, pick_rows)
    summary_frames = [summarize(joined_df, column) for column in ["pick_type", "sportsbook_pick", "strategy_mode"]]
    summary_df = pd.concat([frame for frame in summary_frames if len(frame)], ignore_index=True, sort=False) if summary_frames else pd.DataFrame()

    files = {
        "matched_rows": REPORTS_PATH / "segmented_clv_audit_rows.csv",
        "summary": REPORTS_PATH / "segmented_clv_audit_summary.csv",
        "report": REPORTS_PATH / "segmented_clv_audit.md",
        "latest_report": REPORTS_PATH / "latest_segmented_clv_audit.md",
    }
    joined_df.to_csv(files["matched_rows"], index=False)
    summary_df.to_csv(files["summary"], index=False)
    files["report"].write_text(
        build_report(snapshot_rows, clv_df, pick_rows, joined_df, summary_df, files),
        encoding="utf-8",
    )
    shutil.copy2(files["report"], files["latest_report"])

    print(f"Snapshot rows: {len(snapshot_rows)}")
    print(f"Matched CLV pick rows: {len(joined_df)}")
    print(f"Wrote report: {files['latest_report']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot-dir", default=str(DATA_PATH / "odds_snapshots"))
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
