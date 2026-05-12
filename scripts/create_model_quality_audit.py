from pathlib import Path
import math
import re
import shutil
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from backend.model_artifacts import load_local_model_metadata


REPORTS_PATH = PROJECT_ROOT / "reports"
DATA_PATH = PROJECT_ROOT / "data"

RESULT_FILE_PATTERN = re.compile(r"batter_hit_prediction_results_(\d{4}-\d{2}-\d{2})\.csv")
RECOMMENDED_FILE_PATTERN = re.compile(r"recommended_batter_hit_picks_(\d{4}-\d{2}-\d{2})\.csv")

PROBABILITY_BINS = [0, 50, 55, 60, 65, 70, 75, 80, 85, 90, 100]
PROBABILITY_LABELS = ["<50%", "50-55%", "55-60%", "60-65%", "65-70%", "70-75%", "75-80%", "80-85%", "85-90%", "90%+"]
EDGE_BINS = [-100, -20, -10, 0, 3, 6, 9, 12, 100]
EDGE_LABELS = ["<-20%", "-20 to -10%", "-10 to 0%", "0 to 3%", "3 to 6%", "6 to 9%", "9 to 12%", "12%+"]
IMPLIED_BINS = [0, 45, 50, 55, 60, 65, 70, 100]
IMPLIED_LABELS = ["<45%", "45-50%", "50-55%", "55-60%", "60-65%", "65-70%", "70%+"]


def markdown_table(df: pd.DataFrame) -> str:
    if len(df) == 0:
        return "No rows found."

    display_df = df.copy().fillna("")
    headers = list(display_df.columns)
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for _, row in display_df.iterrows():
        values = [str(row[column]).replace("|", "/") for column in headers]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


def copy_latest_report(source_path: Path, latest_path: Path) -> None:
    if source_path.exists():
        shutil.copy2(source_path, latest_path)


def safe_log_loss(probability: pd.Series, actual: pd.Series) -> float:
    clipped_probability = probability.clip(lower=1e-6, upper=1 - 1e-6)
    return -(
        actual * clipped_probability.apply(math.log)
        + (1 - actual) * (1 - clipped_probability).apply(math.log)
    ).mean()


def brier_score(probability: pd.Series, actual: pd.Series) -> float:
    return ((probability - actual) ** 2).mean()


def format_value(value, decimals=1):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def format_metric(value, decimals=4):
    if value is None or pd.isna(value):
        return "Unknown"
    return f"{float(value):.{decimals}f}"


def normalize_key_value(value) -> str:
    if pd.isna(value):
        return ""
    try:
        numeric_value = float(value)
        if numeric_value.is_integer():
            return str(int(numeric_value))
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def normalize_name(value) -> str:
    if pd.isna(value):
        return ""
    text = str(value).strip().lower()
    for old, new in {".": "", ",": "", "'": "", "’": "", "-": " "}.items():
        text = text.replace(old, new)
    return " ".join(text.split())


def normalize_team(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip().upper()


def get_column_or_default(df: pd.DataFrame, column: str, default_value):
    if column in df.columns:
        return df[column]
    return pd.Series([default_value] * len(df), index=df.index)


def result_files() -> list[tuple[str, Path]]:
    files = []
    for path in sorted(REPORTS_PATH.glob("batter_hit_prediction_results_*.csv")):
        match = RESULT_FILE_PATTERN.match(path.name)
        if match:
            files.append((match.group(1), path))
    return files


def recommended_files() -> list[tuple[str, Path]]:
    files = []
    for path in sorted(REPORTS_PATH.glob("recommended_batter_hit_picks_*.csv")):
        match = RECOMMENDED_FILE_PATTERN.match(path.name)
        if match:
            files.append((match.group(1), path))
    return files


def load_evaluation_rows() -> pd.DataFrame:
    frames = []

    for evaluation_date, path in result_files():
        df = pd.read_csv(path)
        if "actual_hit" not in df.columns:
            continue

        evaluated_df = df[df["actual_hit"].notna()].copy()
        if len(evaluated_df) == 0:
            continue

        evaluated_df["evaluation_date"] = evaluation_date
        frames.append(evaluated_df)

    if not frames:
        raise ValueError("No evaluated batter-hit result files found.")

    rows = pd.concat(frames, ignore_index=True, sort=False)
    numeric_columns = [
        "actual_hit",
        "actual_hits",
        "unit_profit",
        "model_edge_pct",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "raw_hit_probability_pct",
        "american_odds",
        "line",
    ]
    for column in numeric_columns:
        if column in rows.columns:
            rows[column] = pd.to_numeric(rows[column], errors="coerce")

    if "model_probability" not in rows.columns:
        rows["model_probability"] = rows["calibrated_hit_probability_pct"] / 100
    else:
        rows["model_probability"] = pd.to_numeric(rows["model_probability"], errors="coerce")

    rows = rows.dropna(subset=["actual_hit", "model_probability", "unit_profit"]).copy()
    rows["join_batter_id"] = get_column_or_default(rows, "batter_id", "").apply(normalize_key_value)
    rows["join_batter_name"] = get_column_or_default(rows, "batter_name", "").apply(normalize_name)
    rows["join_team"] = get_column_or_default(rows, "team", "").apply(normalize_team)
    rows["join_opponent"] = get_column_or_default(rows, "opponent", "").apply(normalize_team)
    rows["join_sportsbook"] = get_column_or_default(rows, "sportsbook", "").astype(str).str.strip().str.lower()
    rows["join_market"] = get_column_or_default(rows, "market", "over_hits").fillna("over_hits").astype(str)
    rows["join_line"] = pd.to_numeric(get_column_or_default(rows, "line", 0.5), errors="coerce").fillna(0.5)

    return rows


def load_recommended_rows() -> pd.DataFrame:
    frames = []

    for recommendation_date, path in recommended_files():
        try:
            df = pd.read_csv(path)
        except pd.errors.EmptyDataError:
            continue

        if len(df) == 0:
            continue

        df = df.copy()
        df["recommendation_date"] = recommendation_date
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    rows = pd.concat(frames, ignore_index=True, sort=False)
    rows["join_batter_id"] = get_column_or_default(rows, "batter_id", "").apply(normalize_key_value)
    rows["join_batter_name"] = get_column_or_default(rows, "batter_name", "").apply(normalize_name)
    rows["join_team"] = get_column_or_default(rows, "team", "").apply(normalize_team)
    rows["join_opponent"] = get_column_or_default(rows, "opponent", "").apply(normalize_team)
    rows["join_sportsbook"] = get_column_or_default(rows, "sportsbook", "").astype(str).str.strip().str.lower()
    rows["join_market"] = get_column_or_default(rows, "market", "over_hits").fillna("over_hits").astype(str)
    rows["join_line"] = pd.to_numeric(get_column_or_default(rows, "line", 0.5), errors="coerce").fillna(0.5)

    return rows


def best_price_rows(df: pd.DataFrame) -> pd.DataFrame:
    group_columns = [
        "evaluation_date",
        "game_date",
        "join_batter_id",
        "join_batter_name",
        "join_team",
        "join_opponent",
        "join_market",
        "join_line",
    ]
    available_group_columns = [column for column in group_columns if column in df.columns]
    return (
        df.sort_values("model_edge_pct", ascending=False)
        .drop_duplicates(subset=available_group_columns, keep="first")
        .copy()
    )


def mark_recommended_rows(evaluation_df: pd.DataFrame, recommended_df: pd.DataFrame) -> pd.DataFrame:
    rows = evaluation_df.copy()
    rows["is_recommended_pick"] = False

    if len(recommended_df) == 0:
        return rows

    key_columns = [
        "game_date",
        "join_batter_id",
        "join_batter_name",
        "join_team",
        "join_opponent",
        "join_sportsbook",
        "join_market",
        "join_line",
    ]
    available_key_columns = [column for column in key_columns if column in rows.columns and column in recommended_df.columns]

    recommended_keys = recommended_df[available_key_columns].drop_duplicates()
    recommended_keys["is_recommended_pick"] = True

    rows = rows.merge(recommended_keys, how="left", on=available_key_columns, suffixes=("", "_recommended"))
    rows["is_recommended_pick"] = rows["is_recommended_pick_recommended"].fillna(False).astype(bool)
    rows = rows.drop(columns=["is_recommended_pick_recommended"], errors="ignore")

    return rows


def summarize_rows(df: pd.DataFrame, section: str) -> dict:
    if len(df) == 0:
        return {
            "section": section,
            "rows": 0,
            "hit_rate_pct": None,
            "avg_model_probability_pct": None,
            "avg_implied_probability_pct": None,
            "calibration_error_pct": None,
            "avg_edge_pct": None,
            "unit_profit": None,
            "roi_pct": None,
            "brier_score": None,
            "log_loss": None,
        }

    hit_rate_pct = df["actual_hit"].mean() * 100
    avg_model_probability_pct = df["model_probability"].mean() * 100
    unit_profit = df["unit_profit"].sum()

    return {
        "section": section,
        "rows": len(df),
        "hit_rate_pct": format_value(hit_rate_pct),
        "avg_model_probability_pct": format_value(avg_model_probability_pct),
        "avg_implied_probability_pct": format_value(df["sportsbook_implied_probability_pct"].mean()) if "sportsbook_implied_probability_pct" in df.columns else None,
        "calibration_error_pct": format_value(hit_rate_pct - avg_model_probability_pct),
        "avg_edge_pct": format_value(df["model_edge_pct"].mean()) if "model_edge_pct" in df.columns else None,
        "unit_profit": format_value(unit_profit, 2),
        "roi_pct": format_value(unit_profit / len(df) * 100),
        "brier_score": format_value(brier_score(df["model_probability"], df["actual_hit"]), 4),
        "log_loss": format_value(safe_log_loss(df["model_probability"], df["actual_hit"]), 4),
    }


def bucket_summary(df: pd.DataFrame, column: str, bins: list[float], labels: list[str], section_prefix: str) -> pd.DataFrame:
    if len(df) == 0 or column not in df.columns:
        return pd.DataFrame()

    bucketed_df = df.copy()
    bucketed_df["_bucket"] = pd.cut(
        bucketed_df[column],
        bins=bins,
        labels=labels,
        include_lowest=True,
        right=False,
    )

    rows = []
    for label in labels:
        row = summarize_rows(bucketed_df[bucketed_df["_bucket"].astype(str) == label].copy(), f"{section_prefix}_{label}")
        row["bucket"] = label
        rows.append(row)

    return pd.DataFrame(rows)


def group_summary(df: pd.DataFrame, column: str, min_rows: int = 1) -> pd.DataFrame:
    if len(df) == 0 or column not in df.columns:
        return pd.DataFrame()

    rows = []
    for value, group_df in df.groupby(column, dropna=False):
        if len(group_df) < min_rows:
            continue
        rows.append(summarize_rows(group_df, str(value) if str(value) else "N/A"))

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows).sort_values(["rows", "roi_pct"], ascending=[False, False])


def read_markdown_file(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def relative_project_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def load_feature_importance() -> pd.DataFrame:
    path = REPORTS_PATH / "batter_hit_model_feature_importance.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path).head(15)


def load_bet_log_summary() -> pd.DataFrame:
    path = DATA_PATH / "bet_log.csv"
    if not path.exists():
        return pd.DataFrame()

    bet_df = pd.read_csv(path)
    if len(bet_df) == 0:
        return pd.DataFrame()

    bet_df["stake_dollars"] = pd.to_numeric(bet_df.get("stake_dollars", 0), errors="coerce").fillna(0)
    bet_df["profit_loss_dollars"] = pd.to_numeric(bet_df.get("profit_loss_dollars", 0), errors="coerce").fillna(0)
    settled_df = bet_df[bet_df.get("status", "").astype(str).str.lower() == "settled"].copy()
    pending_df = bet_df[bet_df.get("status", "").astype(str).str.lower() != "settled"].copy()

    settled_stake = settled_df["stake_dollars"].sum()
    pending_stake = pending_df["stake_dollars"].sum()
    profit = settled_df["profit_loss_dollars"].sum()

    return pd.DataFrame(
        [
            {
                "logged_bets": len(bet_df),
                "settled_bets": len(settled_df),
                "pending_bets": len(pending_df),
                "settled_stake_dollars": round(float(settled_stake), 2),
                "pending_stake_dollars": round(float(pending_stake), 2),
                "settled_profit_loss_dollars": round(float(profit), 2),
                "settled_roi_pct": round(float(profit / settled_stake * 100), 1) if settled_stake else None,
            }
        ]
    )


def load_production_model_metadata() -> dict:
    try:
        return load_local_model_metadata()
    except Exception:
        return {}


def production_model_metadata_table(metadata: dict) -> pd.DataFrame:
    if not metadata:
        return pd.DataFrame()

    return pd.DataFrame(
        [
            {"metric": "Model family", "value": metadata.get("model_family", "Unknown")},
            {"metric": "Trained at UTC", "value": metadata.get("trained_at_utc", "Unknown")},
            {"metric": "Training date range", "value": f"{metadata.get('training_min_game_date', 'Unknown')} to {metadata.get('training_max_game_date', 'Unknown')}"},
            {"metric": "Training rows", "value": metadata.get("training_row_count", "Unknown")},
            {"metric": "Holdout accuracy", "value": format_metric(metadata.get("holdout_accuracy"))},
            {"metric": "Holdout Brier score", "value": format_metric(metadata.get("holdout_brier_score"))},
            {"metric": "Baseline Brier score", "value": format_metric(metadata.get("baseline_brier_score"))},
            {"metric": "Holdout log loss", "value": format_metric(metadata.get("holdout_log_loss"))},
        ]
    )


def build_diagnostic_notes(
    overall_df: pd.DataFrame,
    daily_df: pd.DataFrame,
    probability_df: pd.DataFrame,
    recommended_df: pd.DataFrame,
    model_metadata: dict | None = None,
) -> list[str]:
    notes = []
    overall_lookup = overall_df.set_index("section").to_dict("index") if len(overall_df) else {}

    model_metadata = model_metadata or {}
    if model_metadata:
        family = model_metadata.get("model_family", "current production model")
        max_training_date = model_metadata.get("training_max_game_date", "unknown date")
        rows = model_metadata.get("training_row_count", "unknown")
        notes.append(f"Current production model is {family}, trained through {max_training_date} on {rows} rows.")
        holdout_brier = model_metadata.get("holdout_brier_score")
        baseline_brier = model_metadata.get("baseline_brier_score")
        if holdout_brier is not None and baseline_brier is not None:
            if float(holdout_brier) > float(baseline_brier):
                notes.append("Current production holdout Brier score is worse than baseline. Treat recommendation thresholds as provisional.")
            else:
                notes.append("Current production holdout Brier score beats baseline; recent red should be checked by tier and exposure, not assumed to be model decay.")

    positive_edge = overall_lookup.get("positive_edge_3_pct_plus", {})
    if positive_edge and positive_edge.get("calibration_error_pct") is not None and float(positive_edge["calibration_error_pct"]) < -5:
        notes.append("Positive-edge rows are materially overconfident: actual hit rate is below predicted probability.")

    recommended = overall_lookup.get("recommended_picks", {})
    if recommended and recommended.get("rows", 0) and recommended.get("roi_pct") is not None:
        if float(recommended["roi_pct"]) < 0:
            notes.append("Historical recommended picks are negative ROI so far. Keep this as a monitoring signal because the sample is still small.")
        else:
            notes.append("Historical recommended picks are positive ROI so far, but the recommendation sample is still small.")

    if len(daily_df) > 0:
        worst_day = daily_df.copy()
        worst_day["abs_calibration_error_pct"] = worst_day["calibration_error_pct"].abs()
        worst_row = worst_day.sort_values("abs_calibration_error_pct", ascending=False).iloc[0]
        notes.append(
            f"Largest daily calibration miss is {worst_row['section']} at {worst_row['calibration_error_pct']} percentage points."
        )

    if len(probability_df) > 0:
        high_prob_df = probability_df[probability_df["bucket"].isin(["65-70%", "75-80%", "80-85%"])].copy()
        high_prob_df = high_prob_df[high_prob_df["rows"] >= 10].copy()
        if len(high_prob_df) > 0 and (high_prob_df["calibration_error_pct"] < -8).any():
            notes.append("Some high-probability buckets are overconfident. This suggests the model needs stronger calibration or stricter high-edge gates.")

    if len(notes) == 0:
        notes.append("No major automatic warnings fired. Continue collecting out-of-sample outcomes before trusting the edge estimates.")

    return notes


def create_model_quality_audit() -> None:
    evaluation_df = load_evaluation_rows()
    recommended_df = load_recommended_rows()
    evaluation_df = mark_recommended_rows(evaluation_df, recommended_df)
    unique_df = best_price_rows(evaluation_df)
    recommended_eval_df = evaluation_df[evaluation_df["is_recommended_pick"]].copy()

    positive_edge_df = unique_df[unique_df["model_edge_pct"] >= 3].copy()
    complete_matchup_df = unique_df[unique_df.get("data_quality_flag", "") == "complete_matchup"].copy()

    overall_rows = [
        summarize_rows(evaluation_df, "all_odds_rows"),
        summarize_rows(unique_df, "unique_best_price_rows"),
        summarize_rows(positive_edge_df, "positive_edge_3_pct_plus"),
        summarize_rows(complete_matchup_df, "complete_matchup"),
        summarize_rows(recommended_eval_df, "recommended_picks"),
    ]
    overall_df = pd.DataFrame(overall_rows)

    probability_df = bucket_summary(unique_df, "calibrated_hit_probability_pct", PROBABILITY_BINS, PROBABILITY_LABELS, "probability")
    edge_df = bucket_summary(unique_df, "model_edge_pct", EDGE_BINS, EDGE_LABELS, "edge")
    implied_df = bucket_summary(unique_df, "sportsbook_implied_probability_pct", IMPLIED_BINS, IMPLIED_LABELS, "implied")
    data_quality_df = group_summary(unique_df, "data_quality_flag")
    sportsbook_df = group_summary(
        unique_df.assign(sportsbook_normalized=unique_df["join_sportsbook"]),
        "sportsbook_normalized",
        min_rows=10,
    )
    daily_df = group_summary(unique_df, "evaluation_date").sort_values("section")
    feature_df = load_feature_importance()
    bet_log_df = load_bet_log_summary()
    model_metadata = load_production_model_metadata()
    model_metadata_df = production_model_metadata_table(model_metadata)

    summary_csv_path = REPORTS_PATH / "model_quality_audit_summary.csv"
    audit_md_path = REPORTS_PATH / "model_quality_audit.md"
    latest_audit_md_path = REPORTS_PATH / "latest_model_quality_audit.md"

    combined_summary_df = pd.concat(
        [
            overall_df.assign(summary_type="overall"),
            probability_df.assign(summary_type="probability_bucket"),
            edge_df.assign(summary_type="edge_bucket"),
            implied_df.assign(summary_type="implied_bucket"),
            data_quality_df.assign(summary_type="data_quality"),
            sportsbook_df.assign(summary_type="sportsbook"),
            daily_df.assign(summary_type="daily"),
        ],
        ignore_index=True,
        sort=False,
    )
    combined_summary_df.to_csv(summary_csv_path, index=False)

    notes = build_diagnostic_notes(overall_df, daily_df, probability_df, recommended_eval_df, model_metadata)
    weekly_retrain_text = read_markdown_file(REPORTS_PATH / "latest_weekly_model_retrain.md")

    lines = [
        "# Model Quality Audit",
        "",
        "This audit combines training metrics, saved prediction evaluations, recommendation outcomes, and tracked bet-log results.",
        "",
        "## Executive Read",
        "",
    ]
    lines.extend([f"- {note}" for note in notes])
    lines.extend(
        [
            "",
            "## Data Scanned",
            "",
            f"- Evaluation result files: **{len(result_files())}**",
            f"- Evaluated odds rows: **{len(evaluation_df)}**",
            f"- Unique best-price batter rows: **{len(unique_df)}**",
            f"- Historical recommended pick rows matched to outcomes: **{len(recommended_eval_df)}**",
            f"- Summary CSV: `{relative_project_path(summary_csv_path)}`",
            "",
            "## Overall Quality",
            "",
            markdown_table(overall_df),
            "",
            "## Calibration by Probability Bucket",
            "",
            markdown_table(probability_df[["bucket", "rows", "hit_rate_pct", "avg_model_probability_pct", "calibration_error_pct", "avg_edge_pct", "unit_profit", "roi_pct", "brier_score", "log_loss"]]),
            "",
            "## Edge Bucket Performance",
            "",
            markdown_table(edge_df[["bucket", "rows", "hit_rate_pct", "avg_model_probability_pct", "calibration_error_pct", "avg_edge_pct", "unit_profit", "roi_pct"]]),
            "",
            "## Implied Probability Bucket Performance",
            "",
            markdown_table(implied_df[["bucket", "rows", "hit_rate_pct", "avg_implied_probability_pct", "avg_model_probability_pct", "unit_profit", "roi_pct"]]),
            "",
            "## Data Quality Flags",
            "",
            markdown_table(data_quality_df[["section", "rows", "hit_rate_pct", "avg_model_probability_pct", "calibration_error_pct", "unit_profit", "roi_pct"]].head(20)),
            "",
            "## Sportsbook Outcomes",
            "",
            markdown_table(sportsbook_df[["section", "rows", "hit_rate_pct", "avg_edge_pct", "unit_profit", "roi_pct"]].head(20)),
            "",
            "## Daily Out-of-Sample Trend",
            "",
            markdown_table(daily_df[["section", "rows", "hit_rate_pct", "avg_model_probability_pct", "calibration_error_pct", "avg_edge_pct", "unit_profit", "roi_pct", "brier_score", "log_loss"]]),
            "",
        ]
    )

    if len(bet_log_df) > 0:
        lines.extend(["## Logged Bet Performance", "", markdown_table(bet_log_df), ""])

    if len(feature_df) > 0:
        lines.extend(["## Top Model Coefficients", "", markdown_table(feature_df), ""])

    if len(model_metadata_df) > 0:
        lines.extend(["## Current Production Model Metadata", "", markdown_table(model_metadata_df), ""])

    if weekly_retrain_text:
        lines.extend(
            [
                "## Latest Weekly Retrain Snapshot",
                "",
                "The latest scheduled retrain report is copied below for context.",
                "",
                weekly_retrain_text,
                "",
            ]
        )

    lines.extend(
        [
            "## Recommended Next Model Work",
            "",
            "1. Track Official, Watchlist, Radar, and full-board outcomes separately so review tiers cannot be mistaken for recommended bets.",
            "2. Recalibrate probabilities as more 2026 out-of-sample days arrive, with special attention to high-probability misses.",
            "3. Keep tiny-edge and negative-edge rows out of default bet-slip flows unless the user explicitly opts into review tiers.",
            "4. Keep closing-line value tracking alongside hit/no-hit results so bet quality is not judged only by noisy outcomes.",
            "5. Alert when source results lag the expected completed slate; stale result data can make red/green reads untrustworthy.",
            "",
        ]
    )

    audit_md_path.write_text("\n".join(lines), encoding="utf-8")
    copy_latest_report(audit_md_path, latest_audit_md_path)

    print(f"Saved model quality audit to: {audit_md_path}")
    print(f"Saved model quality summary CSV to: {summary_csv_path}")
    print(f"Latest model quality audit: {latest_audit_md_path}")
    print()
    print(overall_df.to_string(index=False))


if __name__ == "__main__":
    create_model_quality_audit()
