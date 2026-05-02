

from pathlib import Path
import math
import re
import shutil

import pandas as pd


project_root = Path(__file__).resolve().parents[1]
reports_path = project_root / "reports"

RESULT_FILE_PATTERN = re.compile(r"batter_hit_prediction_results_(\d{4}-\d{2}-\d{2})\.csv")

PROBABILITY_BINS = [0, 50, 55, 60, 65, 70, 75, 80, 85, 90, 100]
PROBABILITY_LABELS = [
    "<50%",
    "50-55%",
    "55-60%",
    "60-65%",
    "65-70%",
    "70-75%",
    "75-80%",
    "80-85%",
    "85-90%",
    "90%+",
]


def find_result_files():
    """
    Finds dated batter-hit evaluation result files.
    """
    result_files = []

    for path in sorted(reports_path.glob("batter_hit_prediction_results_*.csv")):
        match = RESULT_FILE_PATTERN.match(path.name)
        if not match:
            continue

        result_files.append((match.group(1), path))

    return result_files


def safe_log_loss(probability, actual):
    """
    Calculates binary log loss without external dependencies.
    """
    clipped_probability = probability.clip(lower=1e-6, upper=1 - 1e-6)
    return -(
        actual * clipped_probability.apply(math.log)
        + (1 - actual) * (1 - clipped_probability).apply(math.log)
    ).mean()


def brier_score(probability, actual):
    """
    Calculates Brier score for binary hit/no-hit outcomes.
    """
    return ((probability - actual) ** 2).mean()


def markdown_table_from_dataframe(df):
    """
    Converts a DataFrame to a Markdown table without requiring tabulate.
    """
    if len(df) == 0:
        return "No rows found."

    display_df = df.copy().fillna("")
    headers = list(display_df.columns)
    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for _, row in display_df.iterrows():
        values = [str(row[column]).replace("|", "/") for column in headers]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


def copy_latest_report(source_path, latest_path):
    """
    Copies a report to a stable latest-report path.
    """
    source_path = Path(source_path)
    latest_path = Path(latest_path)

    if not source_path.exists():
        print(f"Latest copy skipped. Source file not found: {source_path}")
        return

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, latest_path)
    print(f"Updated latest report: {latest_path}")


def load_evaluation_rows():
    """
    Loads all evaluated prediction rows from dated evaluation result files.
    """
    result_files = find_result_files()
    frames = []

    for result_date, result_path in result_files:
        df = pd.read_csv(result_path)

        if "actual_hit" not in df.columns:
            print(f"Skipping {result_path.name}: actual_hit column not found.")
            continue

        evaluated_df = df[df["actual_hit"].notna()].copy()

        if len(evaluated_df) == 0:
            print(f"Skipping {result_path.name}: no evaluated rows found.")
            continue

        evaluated_df["evaluation_date"] = result_date
        frames.append(evaluated_df)

    if not frames:
        raise ValueError("No evaluated rows found in batter_hit_prediction_results_YYYY-MM-DD.csv files.")

    all_rows = pd.concat(frames, ignore_index=True, sort=False)

    numeric_columns = [
        "actual_hit",
        "unit_profit",
        "model_edge_pct",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "american_odds",
    ]

    for column in numeric_columns:
        if column in all_rows.columns:
            all_rows[column] = pd.to_numeric(all_rows[column], errors="coerce")

    if "model_probability" not in all_rows.columns:
        all_rows["model_probability"] = all_rows["calibrated_hit_probability_pct"] / 100
    else:
        all_rows["model_probability"] = pd.to_numeric(all_rows["model_probability"], errors="coerce")

    all_rows = all_rows.dropna(subset=["actual_hit", "model_probability", "unit_profit"])

    return result_files, all_rows


def best_price_rows(df):
    """
    Keeps one best-price row per batter/date/market/line before calibration summaries.
    """
    group_columns = [
        "evaluation_date",
        "game_date",
        "batter_name",
        "team",
        "opponent",
        "market",
        "line",
    ]
    available_group_columns = [column for column in group_columns if column in df.columns]

    return (
        df.sort_values("model_edge_pct", ascending=False)
        .drop_duplicates(subset=available_group_columns, keep="first")
        .copy()
    )


def summarize_rows(df, section):
    """
    Summarizes calibration metrics for a group of rows.
    """
    if len(df) == 0:
        return {
            "section": section,
            "rows": 0,
            "actual_hit_rate_pct": None,
            "avg_model_probability_pct": None,
            "calibration_error_pct": None,
            "avg_edge_pct": None,
            "unit_profit": None,
            "roi_pct": None,
            "brier_score": None,
            "log_loss": None,
        }

    actual_hit_rate = df["actual_hit"].mean() * 100
    avg_model_probability = df["model_probability"].mean() * 100
    unit_profit = df["unit_profit"].sum()

    return {
        "section": section,
        "rows": len(df),
        "actual_hit_rate_pct": round(actual_hit_rate, 1),
        "avg_model_probability_pct": round(avg_model_probability, 1),
        "calibration_error_pct": round(actual_hit_rate - avg_model_probability, 1),
        "avg_edge_pct": round(df["model_edge_pct"].mean(), 1) if "model_edge_pct" in df.columns else None,
        "unit_profit": round(unit_profit, 2),
        "roi_pct": round(unit_profit / len(df) * 100, 1),
        "brier_score": round(brier_score(df["model_probability"], df["actual_hit"]), 4),
        "log_loss": round(safe_log_loss(df["model_probability"], df["actual_hit"]), 4),
    }


def add_probability_buckets(df):
    """
    Adds calibrated probability buckets.
    """
    bucketed_df = df.copy()
    bucketed_df["probability_bucket"] = pd.cut(
        bucketed_df["calibrated_hit_probability_pct"],
        bins=PROBABILITY_BINS,
        labels=PROBABILITY_LABELS,
        include_lowest=True,
        right=False,
    )
    return bucketed_df


def create_bucket_summary(df):
    """
    Builds calibration summary by probability bucket.
    """
    bucket_rows = []

    for bucket in PROBABILITY_LABELS:
        bucket_df = df[df["probability_bucket"].astype(str) == bucket].copy()
        row = summarize_rows(bucket_df, bucket)
        row["probability_bucket"] = bucket
        bucket_rows.append(row)

    output_df = pd.DataFrame(bucket_rows)
    output_df = output_df[
        [
            "probability_bucket",
            "rows",
            "actual_hit_rate_pct",
            "avg_model_probability_pct",
            "calibration_error_pct",
            "avg_edge_pct",
            "unit_profit",
            "roi_pct",
            "brier_score",
            "log_loss",
        ]
    ]

    return output_df


def create_daily_summary(df):
    """
    Builds daily calibration summary.
    """
    daily_rows = []

    for evaluation_date, date_df in df.groupby("evaluation_date"):
        row = summarize_rows(date_df, evaluation_date)
        row["evaluation_date"] = evaluation_date
        daily_rows.append(row)

    output_df = pd.DataFrame(daily_rows).sort_values("evaluation_date")
    output_df = output_df[
        [
            "evaluation_date",
            "rows",
            "actual_hit_rate_pct",
            "avg_model_probability_pct",
            "calibration_error_pct",
            "avg_edge_pct",
            "unit_profit",
            "roi_pct",
            "brier_score",
            "log_loss",
        ]
    ]

    return output_df


def create_calibration_report():
    """
    Creates calibration/reliability outputs from all saved evaluation result files.
    """
    result_files, all_rows_df = load_evaluation_rows()
    unique_rows_df = best_price_rows(all_rows_df)
    unique_rows_df = add_probability_buckets(unique_rows_df)

    positive_edge_df = unique_rows_df[unique_rows_df["model_edge_pct"] >= 3].copy()
    complete_matchup_df = unique_rows_df[
        unique_rows_df.get("data_quality_flag", "") == "complete_matchup"
    ].copy()

    overall_summary_df = pd.DataFrame(
        [
            summarize_rows(all_rows_df, "all_odds_rows"),
            summarize_rows(unique_rows_df, "unique_best_price_rows"),
            summarize_rows(positive_edge_df, "unique_edge_3_pct_plus"),
            summarize_rows(complete_matchup_df, "unique_complete_matchup"),
        ]
    )

    bucket_summary_df = create_bucket_summary(unique_rows_df)
    daily_summary_df = create_daily_summary(unique_rows_df)

    history_csv_path = reports_path / "batter_hit_calibration_history.csv"
    report_md_path = reports_path / "batter_hit_calibration_report.md"
    latest_report_md_path = reports_path / "latest_batter_hit_calibration_report.md"

    bucket_summary_for_csv = bucket_summary_df.copy()
    bucket_summary_for_csv["summary_type"] = "probability_bucket"

    daily_summary_for_csv = daily_summary_df.copy()
    daily_summary_for_csv["summary_type"] = "daily"

    overall_summary_for_csv = overall_summary_df.copy()
    overall_summary_for_csv["summary_type"] = "overall"

    combined_history_df = pd.concat(
        [overall_summary_for_csv, bucket_summary_for_csv, daily_summary_for_csv],
        ignore_index=True,
        sort=False,
    )
    combined_history_df.to_csv(history_csv_path, index=False)

    lines = [
        "# Batter Hit Calibration Report",
        "",
        "This report checks whether the model's predicted hit probabilities line up with actual hit rates.",
        "",
        "## Files Scanned",
        "",
        f"- Evaluation files found: **{len(result_files)}**",
        f"- Evaluated odds rows loaded: **{len(all_rows_df)}**",
        f"- Unique best-price rows: **{len(unique_rows_df)}**",
        f"- Output CSV: `{history_csv_path}`",
        "",
        "## How to Read This",
        "",
        "- `actual_hit_rate_pct` is what happened.",
        "- `avg_model_probability_pct` is what the model predicted on average.",
        "- `calibration_error_pct = actual - predicted`. Positive means the model was underconfident. Negative means it was overconfident.",
        "- Brier score and log loss are lower when probability estimates are better.",
        "",
        "## Overall Summary",
        "",
        markdown_table_from_dataframe(overall_summary_df),
        "",
        "## Calibration by Model Probability Bucket",
        "",
        markdown_table_from_dataframe(bucket_summary_df),
        "",
        "## Daily Calibration History",
        "",
        markdown_table_from_dataframe(daily_summary_df),
        "",
    ]

    if len(unique_rows_df) < 100:
        lines.extend(
            [
                "## Caution",
                "",
                "The sample size is still small. Treat calibration results as a pipeline check, not a final model judgment yet.",
                "",
            ]
        )

    report_md_path.write_text("\n".join(lines))
    copy_latest_report(report_md_path, latest_report_md_path)

    print(f"Evaluation files found: {len(result_files)}")
    print(f"Evaluated odds rows loaded: {len(all_rows_df)}")
    print(f"Unique best-price rows: {len(unique_rows_df)}")
    print(f"Saved calibration history CSV to: {history_csv_path}")
    print(f"Saved calibration report to: {report_md_path}")
    print(f"Latest calibration report: {latest_report_md_path}")
    print()
    print("Overall summary")
    print("=" * 100)
    print(overall_summary_df.to_string(index=False))
    print()
    print("Probability bucket summary")
    print("=" * 100)
    print(bucket_summary_df.to_string(index=False))


if __name__ == "__main__":
    create_calibration_report()
    