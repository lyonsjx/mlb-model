from __future__ import annotations

from pathlib import Path
import argparse
import re
import shutil
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import REPORTS_PATH, markdown_table


RESULT_PATTERN = re.compile(r"batter_hit_prediction_results_(\d{4}-\d{2}-\d{2})\.csv")
RECOMMENDED_PATTERN = re.compile(r"recommended_batter_hit_picks_(\d{4}-\d{2}-\d{2})\.csv")


def safe_read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame()


def file_date(path: Path, pattern: re.Pattern[str]) -> str | None:
    match = pattern.match(path.name)
    return match.group(1) if match else None


def normalize_key_columns(df: pd.DataFrame) -> pd.DataFrame:
    rows = df.copy()
    if "market" not in rows.columns:
        rows["market"] = "over_hits"
    if "line" not in rows.columns:
        rows["line"] = 0.5
    for column in ["game_date", "batter_id", "team", "opponent", "sportsbook", "market"]:
        if column in rows.columns:
            rows[column] = rows[column].astype(str).str.strip()
    for column in ["line", "american_odds"]:
        if column in rows.columns:
            rows[column] = pd.to_numeric(rows[column], errors="coerce").round(3)
    return rows


def selection_key(rows: pd.DataFrame) -> pd.Series:
    key_columns = [column for column in ["game_date", "batter_id", "team", "opponent", "sportsbook", "market", "line", "american_odds"] if column in rows.columns]
    if not key_columns:
        return pd.Series([""] * len(rows), index=rows.index)
    return rows[key_columns].apply(lambda row: "|".join(str(value) for value in row.to_list()), axis=1)


def column_series(rows: pd.DataFrame, column: str, default=None) -> pd.Series:
    if column in rows.columns:
        return rows[column]
    return pd.Series([default] * len(rows), index=rows.index)


def home_away_label(value) -> str:
    normalized = str(value).strip().lower()
    if value is True or value == 1 or normalized == "true":
        return "home"
    if value is False or value == 0 or normalized == "false":
        return "away"
    return "unknown"


def text_series(rows: pd.DataFrame, column: str) -> pd.Series:
    return column_series(rows, column, "").astype(str).str.strip().str.upper()


def home_away_series(rows: pd.DataFrame) -> pd.Series:
    labels = column_series(rows, "is_home_batter").apply(home_away_label)
    unknown_mask = labels.eq("unknown")
    if not unknown_mask.any():
        return labels

    team = text_series(rows, "team")
    home_team = text_series(rows, "join_home_team")
    away_team = text_series(rows, "join_away_team")
    has_home_away = team.ne("") & (home_team.ne("") | away_team.ne(""))
    labels = labels.copy()
    labels.loc[unknown_mask & has_home_away & team.eq(home_team)] = "home"
    labels.loc[unknown_mask & has_home_away & team.eq(away_team)] = "away"
    return labels


def normalize_probability_pct(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    non_null = numeric.dropna()
    if len(non_null) and non_null.max() <= 1.5:
        numeric = numeric * 100
    return numeric


def coalesced_probability_pct(rows: pd.DataFrame) -> pd.Series:
    probability = pd.Series(pd.NA, index=rows.index, dtype="Float64")
    for column in [
        "blended_hit_probability_pct",
        "calibrated_hit_probability_pct",
        "model_probability_pct",
        "model_probability",
    ]:
        if column not in rows.columns:
            continue
        candidate = normalize_probability_pct(rows[column])
        probability = probability.where(probability.notna(), candidate)
    return probability


def probability_bucket_series(rows: pd.DataFrame) -> pd.Series:
    existing = column_series(rows, "probability_bucket", pd.NA).replace("", pd.NA).replace("unknown", pd.NA)
    derived = pd.cut(
        coalesced_probability_pct(rows),
        bins=[-float("inf"), 55, 60, 65, 70, 75, float("inf")],
        labels=["<55", "55-60", "60-65", "65-70", "70-75", "75+"],
        include_lowest=True,
    ).astype(object)
    return existing.fillna(derived).fillna("unknown")


def load_result_rows() -> pd.DataFrame:
    frames = []
    for path in sorted(REPORTS_PATH.glob("batter_hit_prediction_results_*.csv")):
        result_date = file_date(path, RESULT_PATTERN)
        df = safe_read_csv(path)
        if len(df) == 0 or result_date is None:
            continue
        df = normalize_key_columns(df)
        df["result_file_date"] = result_date
        df["_selection_key"] = selection_key(df)
        frames.append(df)
    return pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame()


def load_official_pick_rows() -> pd.DataFrame:
    frames = []
    for path in sorted(REPORTS_PATH.glob("recommended_batter_hit_picks_*.csv")):
        report_date = file_date(path, RECOMMENDED_PATTERN)
        df = safe_read_csv(path)
        if len(df) == 0 or report_date is None:
            continue
        df = normalize_key_columns(df)
        df["recommended_file_date"] = report_date
        df["_selection_key"] = selection_key(df)
        frames.append(df[["_selection_key", "recommended_file_date"]])
    return pd.concat(frames, ignore_index=True, sort=False).drop_duplicates() if frames else pd.DataFrame()


def load_selected_result_rows() -> tuple[pd.DataFrame, str]:
    result_rows = load_result_rows()
    if len(result_rows) == 0:
        return pd.DataFrame(), "no_result_rows"

    official_rows = load_official_pick_rows()
    if len(official_rows) > 0:
        selected = result_rows.merge(official_rows, on="_selection_key", how="inner").copy()
        if len(selected) > 0:
            selected["selection_source"] = "official_recommended_picks"
            return selected, "official_recommended_picks"

    fallback = result_rows.copy()
    fallback["model_edge_pct"] = pd.to_numeric(column_series(fallback, "model_edge_pct"), errors="coerce")
    fallback["blended_hit_probability_pct"] = pd.to_numeric(column_series(fallback, "blended_hit_probability_pct"), errors="coerce")
    fallback = fallback[(fallback["model_edge_pct"] >= 1.5) & (fallback["blended_hit_probability_pct"] >= 60)].copy()
    fallback["selection_source"] = "fallback_edge_1_5_prob_60"
    return fallback, "fallback_edge_1_5_prob_60"


def add_segments(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    output["unit_profit"] = pd.to_numeric(column_series(output, "unit_profit"), errors="coerce").fillna(0)
    output["actual_hit"] = pd.to_numeric(column_series(output, "actual_hit"), errors="coerce")
    output["model_edge_pct"] = pd.to_numeric(column_series(output, "model_edge_pct"), errors="coerce")
    output["sportsbook_implied_probability_pct"] = pd.to_numeric(
        column_series(output, "sportsbook_implied_probability_pct"), errors="coerce"
    )
    batting_order = pd.to_numeric(column_series(output, "batting_order"), errors="coerce")
    output["lineup_segment"] = pd.cut(
        batting_order,
        bins=[0, 3, 6, 9],
        labels=["top_1_3", "middle_4_6", "bottom_7_9"],
        include_lowest=True,
    ).astype(object).where(batting_order.notna(), "unknown")
    output["edge_bucket"] = pd.cut(
        output["model_edge_pct"],
        bins=[-100, 0, 1.5, 3, 5, 100],
        labels=["negative", "0_to_1_5", "1_5_to_3", "3_to_5", "5_plus"],
        include_lowest=True,
    )
    output["price_bucket"] = pd.cut(
        pd.to_numeric(column_series(output, "american_odds"), errors="coerce"),
        bins=[-10000, -200, -175, -150, -125, -100, 10000],
        labels=["below_-200", "-200_to_-175", "-175_to_-150", "-150_to_-125", "-125_to_-100", "plus_or_even"],
        include_lowest=True,
    )
    output["home_away"] = home_away_series(output)
    output["probability_bucket"] = probability_bucket_series(output)
    for column in ["data_quality_flag", "odds_quality_flag"]:
        if column in output.columns:
            output[column] = output[column].replace("", pd.NA).fillna("unknown")
    return output


def summarize_group(rows: pd.DataFrame, group_column: str, min_rows: int) -> pd.DataFrame:
    if len(rows) == 0 or group_column not in rows.columns:
        return pd.DataFrame()
    summary = (
        rows.groupby(group_column, dropna=False)
        .agg(
            bets=("unit_profit", "size"),
            hit_rate_pct=("actual_hit", lambda value: value.mean() * 100),
            unit_profit=("unit_profit", "sum"),
            avg_edge_pct=("model_edge_pct", "mean"),
            avg_implied_probability_pct=("sportsbook_implied_probability_pct", "mean"),
        )
        .reset_index()
        .rename(columns={group_column: "segment"})
    )
    summary["dimension"] = group_column
    summary["roi_pct"] = summary["unit_profit"] / summary["bets"] * 100
    summary = summary[summary["bets"] >= min_rows].copy()
    for column in ["hit_rate_pct", "unit_profit", "avg_edge_pct", "avg_implied_probability_pct", "roi_pct"]:
        summary[column] = summary[column].round(2)
    return summary[["dimension", "segment", "bets", "hit_rate_pct", "unit_profit", "roi_pct", "avg_edge_pct", "avg_implied_probability_pct"]]


def daily_summary(rows: pd.DataFrame) -> pd.DataFrame:
    if len(rows) == 0:
        return pd.DataFrame()
    summary = (
        rows.groupby("game_date", dropna=False)
        .agg(
            bets=("unit_profit", "size"),
            hits=("actual_hit", "sum"),
            unit_profit=("unit_profit", "sum"),
            avg_edge_pct=("model_edge_pct", "mean"),
        )
        .reset_index()
    )
    summary["hit_rate_pct"] = summary["hits"] / summary["bets"] * 100
    summary["roi_pct"] = summary["unit_profit"] / summary["bets"] * 100
    for column in ["unit_profit", "avg_edge_pct", "hit_rate_pct", "roi_pct"]:
        summary[column] = summary[column].round(2)
    return summary.sort_values("unit_profit")


def build_report(rows: pd.DataFrame, source_label: str, daily_df: pd.DataFrame, segment_df: pd.DataFrame, files: dict[str, Path]) -> str:
    red_days = daily_df[daily_df["unit_profit"] < 0].head(10) if len(daily_df) else pd.DataFrame()
    worst_segments = segment_df.sort_values(["unit_profit", "bets"], ascending=[True, False]).head(30) if len(segment_df) else pd.DataFrame()
    overall = {
        "selected_rows": len(rows),
        "source": source_label,
        "unit_profit": round(float(rows["unit_profit"].sum()), 2) if len(rows) else 0,
        "roi_pct": round(float(rows["unit_profit"].sum() / len(rows) * 100), 2) if len(rows) else None,
        "hit_rate_pct": round(float(rows["actual_hit"].mean() * 100), 2) if len(rows) else None,
    }
    return "\n".join(
        [
            "# Loss Attribution Report",
            "",
            "Breaks red performance into actionable model and selection segments. This is meant to answer whether losses came from a particular slate shape, price band, lineup spot, book, or data-quality condition.",
            "",
            "## Executive Read",
            "",
            f"- Rows evaluated: **{overall['selected_rows']}**",
            f"- Source: **{overall['source']}**",
            f"- Unit profit: **{overall['unit_profit']}u**",
            f"- ROI: **{overall['roi_pct']}%**",
            f"- Hit rate: **{overall['hit_rate_pct']}%**",
            "",
            "## Worst Days",
            "",
            markdown_table(red_days),
            "",
            "## Worst Segments",
            "",
            markdown_table(worst_segments),
            "",
            "## All Segment Summary",
            "",
            markdown_table(segment_df),
            "",
            "## Output Files",
            "",
            *[f"- `{path.relative_to(PROJECT_ROOT)}`" for path in files.values()],
            "",
        ]
    )


def run(args: argparse.Namespace) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    selected_rows, source_label = load_selected_result_rows()
    selected_rows = add_segments(selected_rows) if len(selected_rows) else selected_rows
    daily_df = daily_summary(selected_rows)
    segment_frames = [
        summarize_group(selected_rows, column, args.min_segment_rows)
        for column in [
            "lineup_segment",
            "edge_bucket",
            "price_bucket",
            "data_quality_flag",
            "sportsbook",
            "team",
            "opponent",
            "home_away",
            "probability_bucket",
            "odds_quality_flag",
        ]
    ]
    segment_df = pd.concat([frame for frame in segment_frames if len(frame)], ignore_index=True, sort=False) if segment_frames else pd.DataFrame()

    files = {
        "daily": REPORTS_PATH / "loss_attribution_daily.csv",
        "segments": REPORTS_PATH / "loss_attribution_segments.csv",
        "report": REPORTS_PATH / "loss_attribution.md",
        "latest_report": REPORTS_PATH / "latest_loss_attribution.md",
    }
    daily_df.to_csv(files["daily"], index=False)
    segment_df.to_csv(files["segments"], index=False)
    files["report"].write_text(
        build_report(selected_rows, source_label, daily_df, segment_df, files),
        encoding="utf-8",
    )
    shutil.copy2(files["report"], files["latest_report"])

    print(f"Loss attribution rows: {len(selected_rows)}")
    print(f"Source: {source_label}")
    print(f"Wrote report: {files['latest_report']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-segment-rows", type=int, default=5)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
