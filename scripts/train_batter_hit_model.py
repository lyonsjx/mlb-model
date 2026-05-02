
from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, classification_report, log_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"
MODELS_DIR = PROJECT_ROOT / "models"
MODELS_DIR.mkdir(exist_ok=True)

DEFAULT_INPUT_PATH = REPORTS_DIR / "batter_hit_feature_table_latest.csv"
DEFAULT_MODEL_PATH = MODELS_DIR / "batter_hit_logistic_regression_feature_table.joblib"
DEFAULT_IMPORTANCE_PATH = REPORTS_DIR / "batter_hit_model_feature_importance.csv"
DEFAULT_METRICS_PATH = REPORTS_DIR / "batter_hit_model_metrics.md"
TARGET_COLUMN = "actual_hit"

IDENTITY_COLUMNS = {
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "opposing_starting_pitcher_name",
    "source_results_file",
    "season",
}


def safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    return pd.read_csv(path)


def prepare_dataset(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy()

    if TARGET_COLUMN not in working.columns:
        raise ValueError(f"Required target column not found: {TARGET_COLUMN}")

    working["game_date"] = pd.to_datetime(working["game_date"], errors="coerce")
    working[TARGET_COLUMN] = pd.to_numeric(working[TARGET_COLUMN], errors="coerce")

    working = working.dropna(subset=["game_date", TARGET_COLUMN]).copy()
    working[TARGET_COLUMN] = working[TARGET_COLUMN].astype(int)
    working["season"] = working["game_date"].dt.year.astype(int)
    working = working.sort_values(["game_date", "batter_id"]).reset_index(drop=True)

    return working


def get_feature_columns(df: pd.DataFrame) -> list[str]:
    feature_columns: list[str] = []

    for column in df.columns:
        if column in IDENTITY_COLUMNS or column == TARGET_COLUMN:
            continue

        numeric_series = pd.to_numeric(df[column], errors="coerce")
        non_null_count = int(numeric_series.notna().sum())
        unique_count = int(numeric_series.nunique(dropna=True))

        if non_null_count == 0 or unique_count <= 1:
            continue

        feature_columns.append(column)

    return feature_columns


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


def build_feature_importance_df(model: Pipeline, feature_columns: list[str]) -> pd.DataFrame:
    classifier = model.named_steps["classifier"]
    coefficients = classifier.coef_[0]

    importance_df = pd.DataFrame(
        {
            "feature": feature_columns,
            "coefficient": coefficients,
            "abs_coefficient": np.abs(coefficients),
        }
    ).sort_values("abs_coefficient", ascending=False)

    return importance_df.reset_index(drop=True)


def parse_year_list(years_text: str | None) -> list[int]:
    if years_text is None or not years_text.strip():
        return []
    return [int(part.strip()) for part in years_text.split(",") if part.strip()]


def split_dataset(
    df: pd.DataFrame,
    train_fraction: float,
    train_years: list[int],
    test_years: list[int],
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    if train_years and test_years:
        train_df = df[df["season"].isin(train_years)].copy()
        test_df = df[df["season"].isin(test_years)].copy()
        split_description = (
            f"Season-based split | train years: {sorted(train_years)} | test years: {sorted(test_years)}"
        )
        return train_df, test_df, split_description

    unique_dates = sorted(df["game_date"].dropna().unique())
    split_date_index = int(len(unique_dates) * train_fraction)
    split_date_index = min(max(split_date_index, 1), len(unique_dates) - 1)
    split_date = unique_dates[split_date_index]

    train_df = df[df["game_date"] < split_date].copy()
    test_df = df[df["game_date"] >= split_date].copy()
    split_description = f"Date-based split | split date: {pd.Timestamp(split_date).date()}"
    return train_df, test_df, split_description


def write_metrics_report(
    markdown_path: Path,
    input_path: Path,
    df: pd.DataFrame,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_columns: list[str],
    baseline_accuracy: float,
    baseline_brier: float,
    baseline_loss: float,
    model_accuracy: float,
    model_brier: float,
    model_loss: float,
    importance_df: pd.DataFrame,
) -> None:
    lines: list[str] = []
    lines.append("# Batter Hit Model Training Report")
    lines.append("")
    lines.append(f"Input file: `{input_path}`")
    lines.append("")
    lines.append("## Dataset")
    lines.append("")
    lines.append(f"- Rows used: {len(df)}")
    lines.append(f"- Feature count: {len(feature_columns)}")
    lines.append(f"- Training rows: {len(train_df)}")
    lines.append(f"- Testing rows: {len(test_df)}")
    lines.append(f"- Training dates: {train_df['game_date'].min().date()} to {train_df['game_date'].max().date()}")
    lines.append(f"- Testing dates: {test_df['game_date'].min().date()} to {test_df['game_date'].max().date()}")
    lines.append("")
    lines.append("## Metrics")
    lines.append("")
    lines.append("| Metric | Baseline | Model | Improvement |")
    lines.append("|---|---:|---:|---:|")
    lines.append(f"| Accuracy | {baseline_accuracy:.4f} | {model_accuracy:.4f} | {model_accuracy - baseline_accuracy:.4f} |")
    lines.append(f"| Brier score | {baseline_brier:.4f} | {model_brier:.4f} | {baseline_brier - model_brier:.4f} |")
    lines.append(f"| Log loss | {baseline_loss:.4f} | {model_loss:.4f} | {baseline_loss - model_loss:.4f} |")
    lines.append("")
    lines.append("## Top 20 Features by Absolute Coefficient")
    lines.append("")
    lines.append("| Feature | Coefficient | Abs coefficient |")
    lines.append("|---|---:|---:|")

    for _, row in importance_df.head(20).iterrows():
        lines.append(
            f"| {row['feature']} | {row['coefficient']:.6f} | {row['abs_coefficient']:.6f} |"
        )

    markdown_path.write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train and backtest a first-pass batter hit model using the feature table."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Feature table CSV to use for training and testing.",
    )
    parser.add_argument(
        "--model-output",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Where to save the trained model artifact.",
    )
    parser.add_argument(
        "--importance-output",
        type=Path,
        default=DEFAULT_IMPORTANCE_PATH,
        help="Where to save feature importance CSV.",
    )
    parser.add_argument(
        "--metrics-output",
        type=Path,
        default=DEFAULT_METRICS_PATH,
        help="Where to save the markdown metrics report.",
    )
    parser.add_argument(
        "--train-fraction",
        type=float,
        default=0.75,
        help="Fraction of earliest rows to use for training in the time-based split.",
    )
    parser.add_argument(
        "--train-years",
        type=str,
        default="",
        help="Comma-separated seasons to use for training, for example '2023,2024,2025'.",
    )
    parser.add_argument(
        "--test-years",
        type=str,
        default="",
        help="Comma-separated seasons to use for testing, for example '2026'.",
    )
    args = parser.parse_args()

    if not 0.5 <= args.train_fraction <= 0.95:
        raise ValueError("--train-fraction must be between 0.5 and 0.95")

    train_years = parse_year_list(args.train_years)
    test_years = parse_year_list(args.test_years)

    if bool(train_years) != bool(test_years):
        raise ValueError("--train-years and --test-years must either both be provided or both be omitted")

    raw_df = safe_read_csv(args.input)
    df = prepare_dataset(raw_df)

    print("Loaded training data.")
    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    print()

    if len(df) < 100:
        print("Warning: this is still a fairly small dataset. Treat results as directional, not definitive.")
        print()

    feature_columns = get_feature_columns(df)
    if not feature_columns:
        raise ValueError("No usable numeric feature columns were found.")

    print(f"Usable feature columns: {len(feature_columns)}")
    print()

    target_series = df[TARGET_COLUMN]
    print("Target distribution")
    print(target_series.value_counts(normalize=True).rename("share"))
    print()

    majority_class = int(target_series.mode()[0])
    baseline_probability = float(target_series.mean())

    print("Baseline setup")
    print("=" * 60)
    print(f"Majority class: {majority_class}")
    print(f"Training-set overall hit rate baseline probability: {baseline_probability:.4f}")
    print()

    train_df, test_df, split_description = split_dataset(
        df=df,
        train_fraction=args.train_fraction,
        train_years=train_years,
        test_years=test_years,
    )

    if train_df.empty or test_df.empty:
        raise ValueError(
            "Training or testing split is empty. Check your available seasons/dates and split arguments."
        )

    X_train = train_df[feature_columns]
    y_train = train_df[TARGET_COLUMN]
    X_test = test_df[feature_columns]
    y_test = test_df[TARGET_COLUMN]

    print("Data split")
    print("=" * 60)
    print(split_description)
    print(f"Training rows: {len(train_df)}")
    print(f"Testing rows: {len(test_df)}")
    print(f"Training seasons: {sorted(train_df['season'].unique().tolist())}")
    print(f"Testing seasons: {sorted(test_df['season'].unique().tolist())}")
    print(f"Training date range: {train_df['game_date'].min()} to {train_df['game_date'].max()}")
    print(f"Testing date range: {test_df['game_date'].min()} to {test_df['game_date'].max()}")
    print()

    model = build_model()
    model.fit(X_train, y_train)

    predictions = model.predict(X_test)
    predicted_probabilities = model.predict_proba(X_test)[:, 1]

    baseline_predictions = np.full(len(y_test), majority_class)
    baseline_probabilities = np.full(len(y_test), baseline_probability)

    model_accuracy = accuracy_score(y_test, predictions)
    model_brier = brier_score_loss(y_test, predicted_probabilities)
    model_loss = log_loss(y_test, predicted_probabilities)

    baseline_accuracy = accuracy_score(y_test, baseline_predictions)
    baseline_brier = brier_score_loss(y_test, baseline_probabilities)
    baseline_loss = log_loss(y_test, baseline_probabilities)

    print("Baseline evaluation")
    print("=" * 60)
    print(f"Baseline accuracy: {baseline_accuracy:.4f}")
    print(f"Baseline Brier score: {baseline_brier:.4f}")
    print(f"Baseline log loss: {baseline_loss:.4f}")
    print()

    print("Model evaluation")
    print("=" * 60)
    print(f"Model accuracy: {model_accuracy:.4f}")
    print(f"Model Brier score: {model_brier:.4f}")
    print(f"Model log loss: {model_loss:.4f}")
    print()

    print("Model minus baseline")
    print("=" * 60)
    print(f"Accuracy lift: {model_accuracy - baseline_accuracy:.4f}")
    print(f"Brier improvement: {baseline_brier - model_brier:.4f}")
    print(f"Log loss improvement: {baseline_loss - model_loss:.4f}")
    print()

    print("Classification report")
    print("=" * 60)
    print(classification_report(y_test, predictions))

    importance_df = build_feature_importance_df(model, feature_columns)

    print("Top 20 features by absolute coefficient")
    print("=" * 100)
    print(importance_df.head(20).to_string(index=False))
    print()

    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    args.importance_output.parent.mkdir(parents=True, exist_ok=True)
    args.metrics_output.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(
        {
            "model": model,
            "feature_columns": feature_columns,
            "target_column": TARGET_COLUMN,
            "train_fraction": args.train_fraction,
        },
        args.model_output,
    )
    importance_df.to_csv(args.importance_output, index=False)
    write_metrics_report(
        markdown_path=args.metrics_output,
        input_path=args.input,
        df=df,
        train_df=train_df,
        test_df=test_df,
        feature_columns=feature_columns,
        baseline_accuracy=baseline_accuracy,
        baseline_brier=baseline_brier,
        baseline_loss=baseline_loss,
        model_accuracy=model_accuracy,
        model_brier=model_brier,
        model_loss=model_loss,
        importance_df=importance_df,
    )

    print(f"Saved model to: {args.model_output}")
    print(f"Saved feature importance CSV to: {args.importance_output}")
    print(f"Saved metrics report to: {args.metrics_output}")


if __name__ == "__main__":
    main()