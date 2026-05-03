from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import (
    DEFAULT_MODEL_PATH,
    PROJECT_ROOT,
    REPORTS_PATH,
    load_training_rows,
    markdown_table,
    probability_metrics,
    write_report,
)


def time_split(df: pd.DataFrame, holdout_start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = df.sort_values(["game_date", "game_pk", "batter_id"]).copy()
    if holdout_start:
        holdout_ts = pd.Timestamp(holdout_start)
        return rows[rows["game_date"] < holdout_ts].copy(), rows[rows["game_date"] >= holdout_ts].copy()

    split_index = int(len(rows) * 0.75)
    return rows.iloc[:split_index].copy(), rows.iloc[split_index:].copy()


def fit_logistic_model(train_df: pd.DataFrame, feature_columns: list[str]) -> CalibratedClassifierCV:
    base_model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    model = CalibratedClassifierCV(estimator=base_model, method="sigmoid", cv=5)
    model.fit(train_df[feature_columns], train_df["target_had_hit"])
    return model


def build_pa_adjusted_backtest(feature_columns: list[str], holdout_start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = load_training_rows(feature_columns)
    df["plate_appearances"] = pd.to_numeric(df["plate_appearances"], errors="coerce")
    df = df.dropna(subset=["plate_appearances"]).copy()
    train_df, test_df = time_split(df, holdout_start)

    pa_model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("regressor", HistGradientBoostingRegressor(max_iter=200, random_state=42)),
        ]
    )
    pa_model.fit(train_df[feature_columns], train_df["plate_appearances"])

    train_df["expected_plate_appearances"] = pa_model.predict(train_df[feature_columns]).clip(1, 6)
    test_df["expected_plate_appearances"] = pa_model.predict(test_df[feature_columns]).clip(1, 6)

    baseline_model = fit_logistic_model(train_df, feature_columns)
    pa_feature_columns = feature_columns + ["expected_plate_appearances"]
    pa_adjusted_model = fit_logistic_model(train_df, pa_feature_columns)

    test_df["baseline_probability"] = baseline_model.predict_proba(test_df[feature_columns])[:, 1]
    test_df["pa_adjusted_probability"] = pa_adjusted_model.predict_proba(test_df[pa_feature_columns])[:, 1]

    pa_rmse = mean_squared_error(test_df["plate_appearances"], test_df["expected_plate_appearances"]) ** 0.5
    pa_mae = mean_absolute_error(test_df["plate_appearances"], test_df["expected_plate_appearances"])

    summary_df = pd.DataFrame(
        [
            {
                "model": "baseline_matchup_logistic",
                **probability_metrics(test_df, "baseline_probability", actual_column="target_had_hit"),
            },
            {
                "model": "pa_adjusted_logistic",
                **probability_metrics(test_df, "pa_adjusted_probability", actual_column="target_had_hit"),
            },
            {
                "model": "expected_plate_appearances_regression",
                "rows": len(test_df),
                "actual_hit_rate_pct": None,
                "avg_probability_pct": round(test_df["expected_plate_appearances"].mean(), 2),
                "calibration_error_pct": round((test_df["plate_appearances"] - test_df["expected_plate_appearances"]).mean(), 2),
                "brier_score": None,
                "log_loss": None,
                "roc_auc": None,
                "pa_mae": round(pa_mae, 3),
                "pa_rmse": round(pa_rmse, 3),
            },
        ]
    )

    return summary_df, test_df


def build_report(summary_df: pd.DataFrame, test_df: pd.DataFrame, csv_path) -> str:
    dates = sorted(test_df["game_date"].dt.date.unique())
    best = summary_df[summary_df["brier_score"].notna()].sort_values("brier_score").head(1)
    best_text = (
        f"- Best hit-probability model by Brier score: **{best.iloc[0]['model']}** at **{best.iloc[0]['brier_score']}**."
        if len(best)
        else "- No probability model rows were scored."
    )
    pa_rows = (
        test_df[["batter_name", "team", "opponent", "plate_appearances", "expected_plate_appearances"]]
        .assign(pa_error=lambda df: df["plate_appearances"] - df["expected_plate_appearances"])
        .sort_values("pa_error", key=lambda value: value.abs(), ascending=False)
        .head(20)
    )
    return "\n".join(
        [
            "# Plate Appearance Adjusted Model Backtest",
            "",
            "This experiment predicts expected plate appearances from pregame features, then adds that expectation to the hit model.",
            "",
            "## Executive Read",
            "",
            best_text,
            "- This is an experiment. It does not replace the production model unless it beats the baseline on holdout data.",
            "",
            "## Data Scanned",
            "",
            f"- Holdout rows: **{len(test_df)}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Model Comparison",
            "",
            markdown_table(summary_df),
            "",
            "## Largest Expected PA Errors",
            "",
            markdown_table(pa_rows),
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    summary_df, test_df = build_pa_adjusted_backtest(model_bundle["feature_columns"], args.holdout_start)

    csv_path = REPORTS_PATH / "plate_appearance_adjusted_model_backtest.csv"
    report_path = REPORTS_PATH / "plate_appearance_adjusted_model_backtest.md"
    latest_path = REPORTS_PATH / "latest_plate_appearance_adjusted_model_backtest.md"
    summary_df.to_csv(csv_path, index=False)
    write_report(build_report(summary_df, test_df, csv_path), report_path, latest_path)

    print(f"Wrote PA-adjusted CSV: {csv_path}")
    print(f"Wrote PA-adjusted report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=None)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
