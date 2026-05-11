from __future__ import annotations

from datetime import date
from pathlib import Path
import argparse
import shutil
import sys

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.project_paths import REPORTS_PATH
from backend.recommendation_rules import strategy_thresholds
from scripts.create_recommended_batter_hit_picks import (
    PICK_COLUMNS,
    apply_portfolio_controls,
    apply_recommended_filters,
    dedupe_to_best_pick_rows,
    format_odds,
    format_pct,
    markdown_table_from_dataframe,
)


DEFAULT_RECOMMENDATION_THRESHOLDS = strategy_thresholds({"strategy_mode": "balanced"})
SHADOW_PICK_COLUMNS = [
    *PICK_COLUMNS,
    "shadow_candidate_model_name",
    "production_blended_hit_probability_pct",
    "production_model_edge_pct",
]


def copy_latest_report(source_path: Path, latest_path: Path) -> None:
    if not source_path.exists():
        print(f"Latest copy skipped. Source file not found: {source_path}")
        return

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, latest_path)
    print(f"Updated latest report: {latest_path}")


def build_shadow_frame(source_df: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "shadow_candidate_hit_probability_pct",
        "shadow_candidate_blended_hit_probability_pct",
        "shadow_candidate_model_edge_pct",
        "shadow_candidate_raw_model_edge_pct",
    ]
    missing = [column for column in required_columns if column not in source_df.columns]
    if missing:
        raise ValueError(
            "Shadow candidate columns are missing from the odds report. "
            f"Run predictions with --include-shadow-candidate first. Missing: {missing}"
        )

    shadow_df = source_df.copy()
    shadow_df["production_blended_hit_probability_pct"] = shadow_df.get("blended_hit_probability_pct")
    shadow_df["production_model_edge_pct"] = shadow_df.get("model_edge_pct")
    shadow_df["calibrated_hit_probability_pct"] = shadow_df["shadow_candidate_hit_probability_pct"]
    shadow_df["blended_hit_probability_pct"] = shadow_df["shadow_candidate_blended_hit_probability_pct"]
    shadow_df["raw_model_edge_pct"] = shadow_df["shadow_candidate_raw_model_edge_pct"]
    shadow_df["model_edge_pct"] = shadow_df["shadow_candidate_model_edge_pct"]
    shadow_df["raw_hit_probability_pct"] = shadow_df["shadow_candidate_hit_probability_pct"]
    shadow_df["prediction_model_variant"] = shadow_df.get(
        "shadow_candidate_model_name",
        "shadow_candidate",
    )
    return shadow_df


def build_pick_set(
    source_df: pd.DataFrame,
    min_edge: float,
    min_probability: float,
    max_implied_probability: float | None,
    min_american_odds: float | None,
) -> pd.DataFrame:
    numeric_columns = [
        "model_edge_pct",
        "raw_model_edge_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "american_odds",
    ]
    rows = source_df.copy()
    for column in numeric_columns:
        if column in rows.columns:
            rows[column] = pd.to_numeric(rows[column], errors="coerce")

    filtered_df = apply_recommended_filters(
        df=rows,
        min_edge=min_edge,
        min_probability=min_probability,
        max_implied_probability=max_implied_probability,
        min_american_odds=min_american_odds,
    )
    picks_df = apply_portfolio_controls(dedupe_to_best_pick_rows(filtered_df))

    if len(picks_df) == 0:
        return pd.DataFrame(columns=SHADOW_PICK_COLUMNS)

    return picks_df.reindex(columns=SHADOW_PICK_COLUMNS).copy()


def pick_key(row: pd.Series) -> str:
    parts = [
        row.get("game_date"),
        row.get("batter_id"),
        row.get("batter_name"),
        row.get("team"),
        row.get("opponent"),
        row.get("market"),
        row.get("line"),
    ]
    return "|".join("" if pd.isna(part) else str(part) for part in parts)


def comparison_table(df: pd.DataFrame, limit: int = 20) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame()

    display_df = df.head(limit).copy()
    display_df["odds"] = display_df["american_odds"].apply(format_odds)
    display_df["blend_prob"] = display_df["blended_hit_probability_pct"].apply(format_pct)
    display_df["edge"] = display_df["model_edge_pct"].apply(format_pct)
    return display_df[
        [
            "batter_name",
            "team",
            "opponent",
            "batting_order",
            "opposing_starting_pitcher_name",
            "sportsbook",
            "odds",
            "blend_prob",
            "edge",
        ]
    ]


def build_markdown(
    report_date: str,
    source_rows: int,
    production_picks_df: pd.DataFrame,
    shadow_picks_df: pd.DataFrame,
    added_df: pd.DataFrame,
    dropped_df: pd.DataFrame,
    common_df: pd.DataFrame,
    min_edge: float,
    min_probability: float,
    max_implied_probability: float | None,
    min_american_odds: float | None,
) -> str:
    candidate_name = "N/A"
    if len(shadow_picks_df) and "shadow_candidate_model_name" in shadow_picks_df.columns:
        names = shadow_picks_df["shadow_candidate_model_name"].dropna().astype(str).unique()
        if len(names):
            candidate_name = names[0]

    lines = [
        f"# Shadow Candidate Pick Comparison - {report_date}",
        "",
        "Compares production recommendations against the shadow logistic candidate using the same odds join, recommendation gates, lineup filters, and portfolio caps.",
        "",
        "## Summary",
        "",
        f"- Source odds rows: **{source_rows:,}**",
        f"- Candidate: **{candidate_name}**",
        f"- Production official picks: **{len(production_picks_df):,}**",
        f"- Shadow official picks: **{len(shadow_picks_df):,}**",
        f"- Added by shadow: **{len(added_df):,}**",
        f"- Dropped by shadow: **{len(dropped_df):,}**",
        f"- Shared picks: **{len(common_df):,}**",
        f"- Minimum edge: **{format_pct(min_edge)}**",
        f"- Minimum blended hit probability: **{format_pct(min_probability)}**",
        f"- Maximum implied probability: **{format_pct(max_implied_probability) if max_implied_probability is not None else 'None'}**",
        f"- Worst acceptable American odds: **{format_odds(min_american_odds) if min_american_odds is not None else 'None'}**",
        "",
        "## Shadow Adds",
        "",
        markdown_table_from_dataframe(comparison_table(added_df)),
        "",
        "## Shadow Drops",
        "",
        markdown_table_from_dataframe(comparison_table(dropped_df)),
        "",
        "## Shared Picks",
        "",
        markdown_table_from_dataframe(comparison_table(common_df)),
        "",
    ]
    return "\n".join(lines)


def create_shadow_candidate_pick_report(
    report_date: str,
    min_edge: float,
    min_probability: float,
    max_implied_probability: float | None,
    min_american_odds: float | None,
) -> None:
    source_path = REPORTS_PATH / f"batter_hit_predictions_with_odds_{report_date}.csv"
    if not source_path.exists():
        raise FileNotFoundError(f"Could not find source odds report: {source_path}")

    source_df = pd.read_csv(source_path)
    shadow_source_df = build_shadow_frame(source_df)
    shadow_picks_df = build_pick_set(
        shadow_source_df,
        min_edge=min_edge,
        min_probability=min_probability,
        max_implied_probability=max_implied_probability,
        min_american_odds=min_american_odds,
    )

    production_path = REPORTS_PATH / f"recommended_batter_hit_picks_{report_date}.csv"
    if production_path.exists():
        production_picks_df = pd.read_csv(production_path)
    else:
        production_picks_df = build_pick_set(
            source_df,
            min_edge=min_edge,
            min_probability=min_probability,
            max_implied_probability=max_implied_probability,
            min_american_odds=min_american_odds,
        )

    shadow_picks_df = shadow_picks_df.copy()
    production_picks_df = production_picks_df.copy()
    shadow_pick_keys = shadow_picks_df.apply(pick_key, axis=1) if len(shadow_picks_df) else pd.Series(dtype=str)
    production_pick_keys = (
        production_picks_df.apply(pick_key, axis=1) if len(production_picks_df) else pd.Series(dtype=str)
    )
    production_keys = set(production_pick_keys)
    shadow_keys = set(shadow_pick_keys)
    shadow_picks_df["_pick_key"] = shadow_pick_keys
    production_picks_df["_pick_key"] = production_pick_keys

    added_df = shadow_picks_df[shadow_picks_df["_pick_key"].isin(shadow_keys - production_keys)].copy()
    dropped_df = production_picks_df[production_picks_df["_pick_key"].isin(production_keys - shadow_keys)].copy()
    common_df = shadow_picks_df[shadow_picks_df["_pick_key"].isin(shadow_keys & production_keys)].copy()

    shadow_csv_path = REPORTS_PATH / f"shadow_candidate_recommended_batter_hit_picks_{report_date}.csv"
    shadow_md_path = REPORTS_PATH / f"shadow_candidate_pick_comparison_{report_date}.md"
    latest_shadow_csv_path = REPORTS_PATH / "latest_shadow_candidate_recommended_batter_hit_picks.csv"
    latest_shadow_md_path = REPORTS_PATH / "latest_shadow_candidate_pick_comparison.md"

    shadow_picks_df.drop(columns=["_pick_key"], errors="ignore").to_csv(shadow_csv_path, index=False)
    shadow_md_path.write_text(
        build_markdown(
            report_date=report_date,
            source_rows=len(source_df),
            production_picks_df=production_picks_df,
            shadow_picks_df=shadow_picks_df,
            added_df=added_df,
            dropped_df=dropped_df,
            common_df=common_df,
            min_edge=min_edge,
            min_probability=min_probability,
            max_implied_probability=max_implied_probability,
            min_american_odds=min_american_odds,
        ),
        encoding="utf-8",
    )

    copy_latest_report(shadow_csv_path, latest_shadow_csv_path)
    copy_latest_report(shadow_md_path, latest_shadow_md_path)

    print(f"Source odds rows: {len(source_df)}")
    print(f"Production official picks: {len(production_picks_df)}")
    print(f"Shadow official picks: {len(shadow_picks_df)}")
    print(f"Shadow adds: {len(added_df)}")
    print(f"Shadow drops: {len(dropped_df)}")
    print(f"Shared picks: {len(common_df)}")
    print(f"Saved shadow candidate picks CSV to: {shadow_csv_path}")
    print(f"Saved shadow comparison Markdown to: {shadow_md_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=date.today().strftime("%Y-%m-%d"))
    parser.add_argument("--min-edge", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_edge_pct"])
    parser.add_argument("--min-probability", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_probability_pct"])
    parser.add_argument("--max-implied-probability", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["max_implied_probability_pct"])
    parser.add_argument("--min-american-odds", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_american_odds"])
    args = parser.parse_args()

    create_shadow_candidate_pick_report(
        report_date=args.date,
        min_edge=args.min_edge,
        min_probability=args.min_probability,
        max_implied_probability=args.max_implied_probability,
        min_american_odds=args.min_american_odds,
    )
