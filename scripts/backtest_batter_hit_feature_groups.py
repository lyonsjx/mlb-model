from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import argparse
import math
import re
import shutil
import sys

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_feature_engineering import PARK_WEATHER_CONTEXT_COLUMNS

REPORTS_DIR = PROJECT_ROOT / "reports"
DEFAULT_INPUT_PATH = REPORTS_DIR / "batter_hit_feature_table_latest.csv"
DEFAULT_SUMMARY_PATH = REPORTS_DIR / "batter_hit_feature_group_backtest.csv"
DEFAULT_MARKDOWN_PATH = REPORTS_DIR / "batter_hit_feature_group_backtest.md"
LATEST_MARKDOWN_PATH = REPORTS_DIR / "latest_batter_hit_feature_group_backtest.md"

TARGET_COLUMN = "actual_hit"
RESULT_FILE_PATTERN = re.compile(r"batter_hit_prediction_results_(\d{4}-\d{2}-\d{2})\.csv")

IDENTITY_COLUMNS = {
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "batter_stand",
    "matchup_batter_stand",
    "opposing_starting_pitcher_name",
    "opposing_starting_pitcher_throws",
    "source_results_file",
    "season",
}


@dataclass(frozen=True)
class EvaluationMetrics:
    model_name: str
    rows: int
    folds: int
    accuracy: float | None
    brier_score: float | None
    log_loss: float | None
    hit_rate_pct: float | None
    avg_probability_pct: float | None
    calibration_error_pct: float | None
    notes: str = ""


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


def safe_log_loss(y_true: pd.Series | np.ndarray, probabilities: pd.Series | np.ndarray) -> float:
    clipped_probabilities = np.clip(np.asarray(probabilities, dtype=float), 1e-6, 1 - 1e-6)
    y_array = np.asarray(y_true, dtype=float)
    return float(-(y_array * np.log(clipped_probabilities) + (1 - y_array) * np.log(1 - clipped_probabilities)).mean())


def safe_round(value: float | int | None, decimals: int = 4):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def prepare_dataset(df: pd.DataFrame) -> pd.DataFrame:
    working_df = df.copy()
    if TARGET_COLUMN not in working_df.columns:
        raise ValueError(f"Required target column not found: {TARGET_COLUMN}")

    working_df["game_date"] = pd.to_datetime(working_df["game_date"], errors="coerce")
    working_df[TARGET_COLUMN] = pd.to_numeric(working_df[TARGET_COLUMN], errors="coerce")
    working_df = working_df.dropna(subset=["game_date", TARGET_COLUMN]).copy()
    working_df[TARGET_COLUMN] = working_df[TARGET_COLUMN].astype(int)
    working_df["season"] = working_df["game_date"].dt.year.astype(int)
    working_df = working_df.sort_values(["game_date", "batter_id"]).reset_index(drop=True)
    return working_df


def numeric_feature_columns(df: pd.DataFrame) -> list[str]:
    columns = []
    for column in df.columns:
        if column in IDENTITY_COLUMNS or column == TARGET_COLUMN:
            continue

        numeric_series = pd.to_numeric(df[column], errors="coerce")
        if numeric_series.notna().sum() == 0 or numeric_series.nunique(dropna=True) <= 1:
            continue

        columns.append(column)

    return columns


def select_feature_groups(feature_columns: list[str]) -> dict[str, list[str]]:
    feature_set = set(feature_columns)

    source_core = [
        column
        for column in feature_columns
        if column.endswith("_before")
        or column in {"batting_order", "platoon_advantage", "same_hand_matchup"}
        or column.startswith("is_top_")
        or column.startswith("is_bottom_")
    ]
    batter_season = [column for column in feature_columns if column.startswith("batter_season_")]
    batter_recent = [
        column
        for column in feature_columns
        if column.startswith("batter_recent_") or column.startswith("batter_last_")
    ]
    pitcher_season = [
        column
        for column in feature_columns
        if column.startswith("opp_pitcher_season_")
        or (
            column.startswith("pitcher_")
            and "_split_" not in column
            and "split_" not in column
        )
    ]
    pitcher_split = [
        column
        for column in feature_columns
        if column.startswith("pitcher_split_") or "_split_" in column or "split_" in column
    ]
    matchup_engineered = [
        column
        for column in feature_columns
        if column.startswith("matchup_") or column in {"platoon_advantage", "same_hand_matchup"}
    ]
    lineup_context = [
        column
        for column in ["batting_order", "is_top_3_batter", "is_top_5_batter", "is_bottom_4_batter", "platoon_advantage", "same_hand_matchup"]
        if column in feature_set
    ]
    park_weather_context = [
        column
        for column in feature_columns
        if column in PARK_WEATHER_CONTEXT_COLUMNS
        or column in {"park_weather_open_air_flag", "park_weather_temperature_above_70", "park_weather_hot_weather_flag", "park_weather_cold_weather_flag"}
    ]
    park_weather_interactions = [
        column
        for column in feature_columns
        if column.startswith("park_weather_")
    ]
    no_split_core = [column for column in source_core if "split" not in column]

    groups = {
        "lineup_context": lineup_context,
        "park_weather_context": park_weather_context,
        "park_weather_interactions": park_weather_interactions,
        "batter_season": batter_season,
        "batter_recent": batter_recent,
        "pitcher_season": pitcher_season,
        "pitcher_split": pitcher_split,
        "matchup_engineered": matchup_engineered,
        "source_core_no_splits": no_split_core,
        "source_core_all": source_core,
        "all_numeric": feature_columns,
    }

    return {name: columns for name, columns in groups.items() if columns}


def build_model() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            (
                "classifier",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )


def rolling_date_folds(df: pd.DataFrame, min_train_dates: int) -> list[tuple[pd.DataFrame, pd.DataFrame, str]]:
    unique_dates = sorted(pd.to_datetime(df["game_date"]).dt.normalize().unique())
    if len(unique_dates) <= min_train_dates:
        raise ValueError(
            f"Need more than {min_train_dates} dates for rolling validation; found {len(unique_dates)}."
        )

    folds = []
    for index in range(min_train_dates, len(unique_dates)):
        test_date = unique_dates[index]
        train_dates = unique_dates[:index]
        train_df = df[pd.to_datetime(df["game_date"]).dt.normalize().isin(train_dates)].copy()
        test_df = df[pd.to_datetime(df["game_date"]).dt.normalize() == test_date].copy()
        if len(train_df) == 0 or len(test_df) == 0:
            continue
        folds.append((train_df, test_df, str(pd.Timestamp(test_date).date())))

    return folds


def summarize_predictions(model_name: str, y_true: list[int], probabilities: list[float], folds: int, notes: str = "") -> EvaluationMetrics:
    if not y_true:
        return EvaluationMetrics(model_name, 0, folds, None, None, None, None, None, None, notes)

    y_series = pd.Series(y_true)
    probability_series = pd.Series(probabilities).clip(lower=1e-6, upper=1 - 1e-6)
    predictions = (probability_series >= 0.5).astype(int)
    hit_rate_pct = float(y_series.mean() * 100)
    avg_probability_pct = float(probability_series.mean() * 100)

    return EvaluationMetrics(
        model_name=model_name,
        rows=len(y_series),
        folds=folds,
        accuracy=safe_round(accuracy_score(y_series, predictions)),
        brier_score=safe_round(brier_score_loss(y_series, probability_series)),
        log_loss=safe_round(safe_log_loss(y_series, probability_series)),
        hit_rate_pct=safe_round(hit_rate_pct, 1),
        avg_probability_pct=safe_round(avg_probability_pct, 1),
        calibration_error_pct=safe_round(hit_rate_pct - avg_probability_pct, 1),
        notes=notes,
    )


def evaluate_global_hit_rate_baseline(folds: list[tuple[pd.DataFrame, pd.DataFrame, str]]) -> EvaluationMetrics:
    y_true = []
    probabilities = []
    for train_df, test_df, _ in folds:
        probability = float(train_df[TARGET_COLUMN].mean())
        y_true.extend(test_df[TARGET_COLUMN].astype(int).tolist())
        probabilities.extend([probability] * len(test_df))
    return summarize_predictions("baseline_global_train_hit_rate", y_true, probabilities, len(folds))


def smoothed_group_probability(train_df: pd.DataFrame, group_column: str, alpha: float = 20) -> dict:
    global_probability = float(train_df[TARGET_COLUMN].mean())
    grouped = train_df.groupby(group_column)[TARGET_COLUMN].agg(["sum", "count"]).reset_index()
    grouped["probability"] = (grouped["sum"] + alpha * global_probability) / (grouped["count"] + alpha)
    return dict(zip(grouped[group_column], grouped["probability"]))


def evaluate_lineup_slot_baseline(folds: list[tuple[pd.DataFrame, pd.DataFrame, str]]) -> EvaluationMetrics:
    y_true = []
    probabilities = []
    for train_df, test_df, _ in folds:
        global_probability = float(train_df[TARGET_COLUMN].mean())
        slot_probabilities = smoothed_group_probability(train_df, "batting_order")
        y_true.extend(test_df[TARGET_COLUMN].astype(int).tolist())
        probabilities.extend(
            [
                float(slot_probabilities.get(row.get("batting_order"), global_probability))
                for _, row in test_df.iterrows()
            ]
        )
    return summarize_predictions("baseline_lineup_slot_smoothed", y_true, probabilities, len(folds))


def evaluate_feature_group(
    folds: list[tuple[pd.DataFrame, pd.DataFrame, str]],
    group_name: str,
    feature_columns: list[str],
) -> EvaluationMetrics:
    y_true = []
    probabilities = []
    used_folds = 0

    for train_df, test_df, _ in folds:
        train_features = train_df[feature_columns].apply(pd.to_numeric, errors="coerce")
        test_features = test_df[feature_columns].apply(pd.to_numeric, errors="coerce")

        usable_columns = [
            column
            for column in feature_columns
            if train_features[column].notna().sum() > 0 and train_features[column].nunique(dropna=True) > 1
        ]
        if not usable_columns or train_df[TARGET_COLUMN].nunique() < 2:
            continue

        model = build_model()
        model.fit(train_features[usable_columns], train_df[TARGET_COLUMN].astype(int))
        fold_probabilities = model.predict_proba(test_features[usable_columns])[:, 1]

        y_true.extend(test_df[TARGET_COLUMN].astype(int).tolist())
        probabilities.extend(fold_probabilities.tolist())
        used_folds += 1

    return summarize_predictions(
        f"model_{group_name}",
        y_true,
        probabilities,
        used_folds,
        notes=f"{len(feature_columns)} configured feature(s)",
    )


def metrics_to_dataframe(metrics: list[EvaluationMetrics]) -> pd.DataFrame:
    rows = []
    for metric in metrics:
        rows.append(
            {
                "model_name": metric.model_name,
                "rows": metric.rows,
                "folds": metric.folds,
                "accuracy": metric.accuracy,
                "brier_score": metric.brier_score,
                "log_loss": metric.log_loss,
                "hit_rate_pct": metric.hit_rate_pct,
                "avg_probability_pct": metric.avg_probability_pct,
                "calibration_error_pct": metric.calibration_error_pct,
                "notes": metric.notes,
            }
        )

    df = pd.DataFrame(rows)
    if len(df) > 0:
        df = df.sort_values(["brier_score", "log_loss"], na_position="last").reset_index(drop=True)
    return df


def result_files() -> list[tuple[str, Path]]:
    files = []
    for path in sorted(REPORTS_DIR.glob("batter_hit_prediction_results_*.csv")):
        match = RESULT_FILE_PATTERN.match(path.name)
        if match:
            files.append((match.group(1), path))
    return files


def load_unique_evaluation_rows() -> pd.DataFrame:
    frames = []
    for evaluation_date, path in result_files():
        df = pd.read_csv(path)
        if "actual_hit" not in df.columns:
            continue
        df = df[df["actual_hit"].notna()].copy()
        if len(df) == 0:
            continue
        df["evaluation_date"] = evaluation_date
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    rows = pd.concat(frames, ignore_index=True, sort=False)
    for column in [
        "actual_hit",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
    ]:
        if column in rows.columns:
            rows[column] = pd.to_numeric(rows[column], errors="coerce")

    group_columns = [
        "evaluation_date",
        "game_date",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "market",
        "line",
    ]
    available_group_columns = [column for column in group_columns if column in rows.columns]
    return (
        rows.sort_values("model_edge_pct", ascending=False)
        .drop_duplicates(subset=available_group_columns, keep="first")
        .copy()
    )


def evaluate_market_probability_benchmarks() -> pd.DataFrame:
    rows = load_unique_evaluation_rows()
    if len(rows) == 0:
        return pd.DataFrame()

    metrics = []
    benchmark_map = {
        "deployed_model_probability": "calibrated_hit_probability_pct",
        "sportsbook_implied_probability": "sportsbook_implied_probability_pct",
    }
    for model_name, column in benchmark_map.items():
        if column not in rows.columns:
            continue
        benchmark_df = rows.dropna(subset=["actual_hit", column]).copy()
        metrics.append(
            summarize_predictions(
                model_name,
                benchmark_df["actual_hit"].astype(int).tolist(),
                (benchmark_df[column] / 100).clip(1e-6, 1 - 1e-6).tolist(),
                folds=benchmark_df["evaluation_date"].nunique() if "evaluation_date" in benchmark_df.columns else 0,
                notes="evaluated on historical odds-result rows",
            )
        )

    return metrics_to_dataframe(metrics)


def write_report(
    output_path: Path,
    summary_df: pd.DataFrame,
    market_df: pd.DataFrame,
    feature_groups: dict[str, list[str]],
    df: pd.DataFrame,
    folds: list[tuple[pd.DataFrame, pd.DataFrame, str]],
) -> None:
    best_row = summary_df.iloc[0] if len(summary_df) else None
    fold_labels = [fold_label for _, _, fold_label in folds]
    lines = [
        "# Batter Hit Baseline and Feature Group Backtest",
        "",
        "This report asks a deliberately blunt question: which simple baselines or feature groups actually improve future-date hit prediction?",
        "",
        "## Executive Read",
        "",
    ]

    if best_row is not None:
        lines.append(
            f"- Best rolling feature-table result by Brier score: **{best_row['model_name']}** at **{best_row['brier_score']}**."
        )

    global_row = summary_df[summary_df["model_name"] == "baseline_global_train_hit_rate"]
    if len(global_row) and best_row is not None:
        improvement = float(global_row.iloc[0]["brier_score"]) - float(best_row["brier_score"])
        lines.append(f"- Brier improvement versus global hit-rate baseline: **{improvement:.4f}**.")

    all_numeric_row = summary_df[summary_df["model_name"] == "model_all_numeric"]
    if len(all_numeric_row) and len(global_row):
        all_numeric_improvement = float(global_row.iloc[0]["brier_score"]) - float(all_numeric_row.iloc[0]["brier_score"])
        if all_numeric_improvement < 0:
            lines.append("- The full feature set is currently worse than the simple global hit-rate baseline on rolling validation.")
        else:
            lines.append("- The full feature set beats the global baseline on rolling validation, but sample size still matters.")

    lines.extend(
        [
            "",
            "## Data Scanned",
            "",
            f"- Feature rows after target/date cleanup: **{len(df)}**",
            f"- Unique dates: **{df['game_date'].dt.date.nunique()}**",
            f"- Rolling test dates: **{', '.join(fold_labels)}**",
            "",
            "## Rolling Feature-Table Backtest",
            "",
            markdown_table(summary_df),
            "",
        ]
    )

    if len(market_df) > 0:
        lines.extend(
            [
                "## Market Probability Benchmarks",
                "",
                "These use evaluated prediction/odds rows rather than the feature table, so they are not a direct feature-group fold comparison.",
                "",
                markdown_table(market_df),
                "",
            ]
        )

    group_rows = [
        {
            "feature_group": group_name,
            "feature_count": len(columns),
            "sample_features": ", ".join(columns[:6]),
        }
        for group_name, columns in feature_groups.items()
    ]
    lines.extend(
        [
            "## Feature Groups Tested",
            "",
            markdown_table(pd.DataFrame(group_rows)),
            "",
            "## Recommended Next Step",
            "",
            "Use the best-performing small feature group as the next challenger model, then retrain with a larger historical window before changing production picks.",
            "",
        ]
    )

    output_path.write_text("\n".join(lines), encoding="utf-8")


def run_backtest(
    input_path: Path = DEFAULT_INPUT_PATH,
    output_csv_path: Path = DEFAULT_SUMMARY_PATH,
    output_markdown_path: Path = DEFAULT_MARKDOWN_PATH,
    min_train_dates: int = 2,
) -> pd.DataFrame:
    if not input_path.exists():
        raise FileNotFoundError(f"Feature table not found: {input_path}")

    df = prepare_dataset(pd.read_csv(input_path))
    feature_columns = numeric_feature_columns(df)
    feature_groups = select_feature_groups(feature_columns)
    folds = rolling_date_folds(df, min_train_dates=min_train_dates)

    metrics = [
        evaluate_global_hit_rate_baseline(folds),
        evaluate_lineup_slot_baseline(folds),
    ]
    for group_name, columns in feature_groups.items():
        metrics.append(evaluate_feature_group(folds, group_name, columns))

    summary_df = metrics_to_dataframe(metrics)
    market_df = evaluate_market_probability_benchmarks()

    output_csv_path.parent.mkdir(parents=True, exist_ok=True)
    output_markdown_path.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(output_csv_path, index=False)
    write_report(
        output_path=output_markdown_path,
        summary_df=summary_df,
        market_df=market_df,
        feature_groups=feature_groups,
        df=df,
        folds=folds,
    )
    copy_latest_report(output_markdown_path, LATEST_MARKDOWN_PATH)

    return summary_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest simple baselines and feature groups for batter-hit prediction.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--output-md", type=Path, default=DEFAULT_MARKDOWN_PATH)
    parser.add_argument("--min-train-dates", type=int, default=2)
    args = parser.parse_args()

    summary_df = run_backtest(
        input_path=args.input,
        output_csv_path=args.output_csv,
        output_markdown_path=args.output_md,
        min_train_dates=args.min_train_dates,
    )

    print(f"Saved feature group backtest CSV to: {args.output_csv}")
    print(f"Saved feature group backtest report to: {args.output_md}")
    print(f"Latest feature group backtest report: {LATEST_MARKDOWN_PATH}")
    print()
    print(summary_df.to_string(index=False))


if __name__ == "__main__":
    main()
