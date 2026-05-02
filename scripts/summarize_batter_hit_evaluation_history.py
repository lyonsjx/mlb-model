from pathlib import Path
import re
import shutil

import pandas as pd


project_root = Path(__file__).resolve().parents[1]
reports_path = project_root / "reports"

RESULT_FILE_PATTERN = re.compile(r"batter_hit_prediction_results_(\d{4}-\d{2}-\d{2})\.csv")


def calculate_brier_score(probability, actual):
    """
    Calculates Brier score for binary outcomes.
    """
    return ((probability - actual) ** 2).mean()




def safe_log_loss(probability, actual):
    """
    Calculates binary log loss without relying on optional sklearn/tabulate dependencies.
    """
    import math

    clipped_probability = probability.clip(lower=1e-6, upper=1 - 1e-6)
    return -(
        actual * clipped_probability.apply(math.log)
        + (1 - actual) * (1 - clipped_probability).apply(lambda value: math.log(value))
    ).mean()


def summarize_group(df, label):
    """
    Summarizes one evaluated result group.
    """
    if len(df) == 0:
        return {
            "section": label,
            "rows": 0,
            "unique_batters": 0,
            "hit_rate_pct": None,
            "avg_model_probability_pct": None,
            "avg_implied_probability_pct": None,
            "avg_edge_pct": None,
            "unit_profit": None,
            "roi_pct": None,
            "brier_score": None,
            "log_loss": None,
        }

    unit_profit = df["unit_profit"].sum()

    return {
        "section": label,
        "rows": len(df),
        "unique_batters": df[["batter_id", "team"]].drop_duplicates().shape[0]
        if "batter_id" in df.columns and "team" in df.columns
        else None,
        "hit_rate_pct": round(df["actual_hit"].mean() * 100, 1),
        "avg_model_probability_pct": round(df["calibrated_hit_probability_pct"].mean(), 1),
        "avg_implied_probability_pct": round(df["sportsbook_implied_probability_pct"].mean(), 1),
        "avg_edge_pct": round(df["model_edge_pct"].mean(), 1),
        "unit_profit": round(unit_profit, 2),
        "roi_pct": round(unit_profit / len(df) * 100, 1),
        "brier_score": round(calculate_brier_score(df["model_probability"], df["actual_hit"]), 4),
        "log_loss": round(safe_log_loss(df["model_probability"], df["actual_hit"]), 4),
    }


def dataframe_to_markdown_table(df):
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
    Copies a history report to a stable latest-report path.
    """
    source_path = Path(source_path)
    latest_path = Path(latest_path)

    if not source_path.exists():
        print(f"Latest copy skipped. Source file not found: {source_path}")
        return

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, latest_path)
    print(f"Updated latest report: {latest_path}")


def find_result_files():
    """
    Finds dated evaluation result CSV files.
    """
    result_files = []

    for path in sorted(reports_path.glob("batter_hit_prediction_results_*.csv")):
        match = RESULT_FILE_PATTERN.match(path.name)
        if not match:
            continue

        result_files.append((match.group(1), path))

    return result_files


def load_evaluated_rows(result_date, result_path):
    """
    Loads one evaluation result CSV and keeps only rows that matched actual results.
    """
    df = pd.read_csv(result_path)

    if "actual_hit" not in df.columns:
        return pd.DataFrame()

    evaluated_df = df[df["actual_hit"].notna()].copy()

    if len(evaluated_df) == 0:
        return evaluated_df

    evaluated_df["evaluation_date"] = result_date
    evaluated_df["actual_hit"] = pd.to_numeric(evaluated_df["actual_hit"], errors="coerce")
    evaluated_df["unit_profit"] = pd.to_numeric(evaluated_df["unit_profit"], errors="coerce")
    evaluated_df["model_edge_pct"] = pd.to_numeric(evaluated_df["model_edge_pct"], errors="coerce")
    evaluated_df["calibrated_hit_probability_pct"] = pd.to_numeric(
        evaluated_df["calibrated_hit_probability_pct"],
        errors="coerce",
    )
    evaluated_df["sportsbook_implied_probability_pct"] = pd.to_numeric(
        evaluated_df["sportsbook_implied_probability_pct"],
        errors="coerce",
    )

    if "model_probability" not in evaluated_df.columns:
        evaluated_df["model_probability"] = evaluated_df["calibrated_hit_probability_pct"] / 100
    else:
        evaluated_df["model_probability"] = pd.to_numeric(
            evaluated_df["model_probability"],
            errors="coerce",
        )

    return evaluated_df.dropna(subset=["actual_hit", "unit_profit", "model_probability"])


def best_price_rows(df):
    """
    Deduplicates odds rows to one best-price row per batter/market/date.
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


def summarize_history():
    """
    Builds daily and overall evaluation history summaries.
    """
    result_files = find_result_files()

    if not result_files:
        raise FileNotFoundError(
            f"No evaluation result files found in {reports_path}. Expected files like "
            "batter_hit_prediction_results_YYYY-MM-DD.csv."
        )

    evaluated_frames = []

    for result_date, result_path in result_files:
        evaluated_df = load_evaluated_rows(result_date, result_path)

        if len(evaluated_df) == 0:
            print(f"Skipping {result_path.name}: no evaluated rows found.")
            continue

        evaluated_frames.append(evaluated_df)

    if not evaluated_frames:
        raise ValueError("No evaluated rows found across result files.")

    all_odds_rows_df = pd.concat(evaluated_frames, ignore_index=True, sort=False)
    unique_rows_df = best_price_rows(all_odds_rows_df)
    positive_unique_rows_df = unique_rows_df[unique_rows_df["model_edge_pct"] >= 3].copy()
    complete_unique_rows_df = unique_rows_df[
        unique_rows_df.get("data_quality_flag", "") == "complete_matchup"
    ].copy()

    daily_rows = []

    for result_date, date_df in unique_rows_df.groupby("evaluation_date"):
        positive_date_df = date_df[date_df["model_edge_pct"] >= 3].copy()
        complete_date_df = date_df[date_df.get("data_quality_flag", "") == "complete_matchup"].copy()

        daily_summary = summarize_group(date_df, "unique_best_price_rows")
        daily_summary["evaluation_date"] = result_date
        daily_summary["positive_edge_rows"] = len(positive_date_df)
        daily_summary["positive_edge_hit_rate_pct"] = round(positive_date_df["actual_hit"].mean() * 100, 1) if len(positive_date_df) else None
        daily_summary["positive_edge_unit_profit"] = round(positive_date_df["unit_profit"].sum(), 2) if len(positive_date_df) else None
        daily_summary["positive_edge_roi_pct"] = round(positive_date_df["unit_profit"].sum() / len(positive_date_df) * 100, 1) if len(positive_date_df) else None
        daily_summary["complete_matchup_rows"] = len(complete_date_df)
        daily_rows.append(daily_summary)

    daily_history_df = pd.DataFrame(daily_rows).sort_values("evaluation_date")

    overall_rows = [
        summarize_group(all_odds_rows_df, "all_odds_rows"),
        summarize_group(unique_rows_df, "unique_best_price_rows"),
        summarize_group(positive_unique_rows_df, "unique_edge_3_pct_plus"),
        summarize_group(complete_unique_rows_df, "unique_complete_matchup"),
    ]
    overall_summary_df = pd.DataFrame(overall_rows)

    history_csv_path = reports_path / "batter_hit_evaluation_history.csv"
    summary_md_path = reports_path / "batter_hit_evaluation_history_summary.md"

    daily_history_df.to_csv(history_csv_path, index=False)

    lines = [
        "# Batter Hit Evaluation History",
        "",
        "This report summarizes all saved daily batter-hit evaluation result files.",
        "",
        "## Files Scanned",
        "",
        f"- Evaluation files found: **{len(result_files)}**",
        f"- Evaluation files with matched rows: **{len(evaluated_frames)}**",
        f"- Output CSV: `{history_csv_path}`",
        "",
        "## Overall Summary",
        "",
        dataframe_to_markdown_table(overall_summary_df),
        "",
        "## Daily History",
        "",
        dataframe_to_markdown_table(daily_history_df),
        "",
    ]

    if len(daily_history_df) >= 3:
        recent_df = daily_history_df.tail(7).copy()
        lines.extend(
            [
                "## Recent Window",
                "",
                f"- Days in recent window: **{len(recent_df)}**",
                f"- Recent unique rows: **{int(recent_df['rows'].sum())}**",
                f"- Recent unit profit: **{recent_df['unit_profit'].sum():.2f} units**",
                f"- Recent ROI: **{recent_df['unit_profit'].sum() / recent_df['rows'].sum() * 100:.1f}%**",
                "",
            ]
        )

    summary_md_path.write_text("\n".join(lines))

    latest_history_csv_path = reports_path / "latest_batter_hit_evaluation_history.csv"
    latest_history_summary_path = reports_path / "latest_batter_hit_evaluation_history_summary.md"

    copy_latest_report(history_csv_path, latest_history_csv_path)
    copy_latest_report(summary_md_path, latest_history_summary_path)

    print(f"Evaluation files found: {len(result_files)}")
    print(f"Evaluation files with matched rows: {len(evaluated_frames)}")
    print(f"Saved history CSV to: {history_csv_path}")
    print(f"Saved history summary to: {summary_md_path}")
    print(f"Latest history CSV: {latest_history_csv_path}")
    print(f"Latest history summary: {latest_history_summary_path}")
    print()
    print("Overall summary")
    print("=" * 100)
    print(overall_summary_df.to_string(index=False))
    print()
    print("Daily history")
    print("=" * 100)
    print(daily_history_df.to_string(index=False))


if __name__ == "__main__":
    summarize_history()