from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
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


def fit_hist_gradient_boosting(train_df: pd.DataFrame, feature_columns: list[str]) -> Pipeline:
    model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                HistGradientBoostingClassifier(
                    max_iter=150,
                    learning_rate=0.04,
                    random_state=42,
                ),
            ),
        ]
    )
    model.fit(train_df[feature_columns], train_df["target_had_hit"])
    return model


def probability_summary_row(model_name: str, scored_df: pd.DataFrame, probability_column: str, feature_note: str) -> dict:
    return {
        "model": model_name,
        "feature_note": feature_note,
        **probability_metrics(scored_df, probability_column, actual_column="target_had_hit"),
    }


def build_pa_adjusted_backtest(feature_columns: list[str], holdout_start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    production_feature_columns = list(dict.fromkeys(feature_columns))
    base_feature_columns = [column for column in production_feature_columns if column != "batting_order"]
    df = load_training_rows([*base_feature_columns, "batting_order"])
    df["plate_appearances"] = pd.to_numeric(df["plate_appearances"], errors="coerce")
    df = df.dropna(subset=["plate_appearances"]).copy()
    df["batting_order"] = pd.to_numeric(df["batting_order"], errors="coerce")
    df = df.dropna(subset=["batting_order"]).copy()
    train_df, test_df = time_split(df, holdout_start)

    lineup_feature_columns = [*base_feature_columns, "batting_order"]

    pa_model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("regressor", HistGradientBoostingRegressor(max_iter=200, random_state=42)),
        ]
    )
    pa_model.fit(train_df[lineup_feature_columns], train_df["plate_appearances"])

    train_df["expected_plate_appearances"] = pa_model.predict(train_df[lineup_feature_columns]).clip(1, 6)
    test_df["expected_plate_appearances"] = pa_model.predict(test_df[lineup_feature_columns]).clip(1, 6)

    baseline_hgb_model = fit_hist_gradient_boosting(train_df, base_feature_columns)
    lineup_hgb_model = fit_hist_gradient_boosting(train_df, lineup_feature_columns)
    pa_feature_columns = [*base_feature_columns, "expected_plate_appearances"]
    lineup_pa_feature_columns = lineup_feature_columns + ["expected_plate_appearances"]
    pa_hgb_model = fit_hist_gradient_boosting(train_df, pa_feature_columns)
    lineup_pa_hgb_model = fit_hist_gradient_boosting(train_df, lineup_pa_feature_columns)

    baseline_logistic_model = fit_logistic_model(train_df, base_feature_columns)
    pa_logistic_model = fit_logistic_model(train_df, pa_feature_columns)

    test_df["baseline_hgb_probability"] = baseline_hgb_model.predict_proba(test_df[base_feature_columns])[:, 1]
    test_df["lineup_hgb_probability"] = lineup_hgb_model.predict_proba(test_df[lineup_feature_columns])[:, 1]
    test_df["pa_hgb_probability"] = pa_hgb_model.predict_proba(test_df[pa_feature_columns])[:, 1]
    test_df["lineup_pa_hgb_probability"] = lineup_pa_hgb_model.predict_proba(test_df[lineup_pa_feature_columns])[:, 1]
    test_df["baseline_logistic_probability"] = baseline_logistic_model.predict_proba(test_df[base_feature_columns])[:, 1]
    test_df["pa_logistic_probability"] = pa_logistic_model.predict_proba(test_df[pa_feature_columns])[:, 1]

    pa_rmse = mean_squared_error(test_df["plate_appearances"], test_df["expected_plate_appearances"]) ** 0.5
    pa_mae = mean_absolute_error(test_df["plate_appearances"], test_df["expected_plate_appearances"])

    summary_df = pd.DataFrame(
        [
            probability_summary_row(
                "baseline_hist_gradient_boosting",
                test_df,
                "baseline_hgb_probability",
                "Production feature set without actual batting order.",
            ),
            probability_summary_row(
                "lineup_slot_hist_gradient_boosting",
                test_df,
                "lineup_hgb_probability",
                "Production features plus actual historical starter batting order.",
            ),
            probability_summary_row(
                "expected_pa_hist_gradient_boosting",
                test_df,
                "pa_hgb_probability",
                "Production features plus expected plate appearances.",
            ),
            probability_summary_row(
                "lineup_slot_expected_pa_hist_gradient_boosting",
                test_df,
                "lineup_pa_hgb_probability",
                "Production features plus actual starter batting order and expected plate appearances.",
            ),
            probability_summary_row(
                "baseline_matchup_logistic",
                test_df,
                "baseline_logistic_probability",
                "Legacy comparison only.",
            ),
            probability_summary_row(
                "pa_adjusted_logistic",
                test_df,
                "pa_logistic_probability",
                "Legacy comparison only.",
            ),
            {
                "model": "expected_plate_appearances_regression",
                "feature_note": "Predicts PA from production features plus batting order.",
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
    ).sort_values("brier_score", na_position="last")

    return summary_df, test_df


def lineup_slot_summary(test_df: pd.DataFrame) -> pd.DataFrame:
    rows = test_df.copy()
    rows["batting_order"] = pd.to_numeric(rows["batting_order"], errors="coerce")
    summary = (
        rows.dropna(subset=["batting_order"])
        .assign(batting_order=lambda df: df["batting_order"].astype(int))
        .groupby("batting_order")
        .agg(
            rows=("target_had_hit", "size"),
            actual_hit_rate_pct=("target_had_hit", lambda value: round(value.mean() * 100, 1)),
            avg_plate_appearances=("plate_appearances", lambda value: round(value.mean(), 2)),
            avg_expected_plate_appearances=("expected_plate_appearances", lambda value: round(value.mean(), 2)),
            avg_baseline_probability_pct=("baseline_hgb_probability", lambda value: round(value.mean() * 100, 1)),
            avg_lineup_pa_probability_pct=("lineup_pa_hgb_probability", lambda value: round(value.mean() * 100, 1)),
        )
        .reset_index()
        .sort_values("batting_order")
    )
    return summary


def build_report(summary_df: pd.DataFrame, test_df: pd.DataFrame, csv_path) -> str:
    dates = sorted(test_df["game_date"].dt.date.unique())
    best = summary_df[summary_df["brier_score"].notna()].sort_values("brier_score").head(1)
    best_text = (
        f"- Best hit-probability model by Brier score: **{best.iloc[0]['model']}** at **{best.iloc[0]['brier_score']}**."
        if len(best)
        else "- No probability model rows were scored."
    )
    baseline = summary_df[summary_df["model"] == "baseline_hist_gradient_boosting"]
    best_probability = summary_df[summary_df["brier_score"].notna()].sort_values("brier_score").head(1)
    lift_text = ""
    if len(baseline) and len(best_probability):
        baseline_brier = float(baseline.iloc[0]["brier_score"])
        best_brier = float(best_probability.iloc[0]["brier_score"])
        baseline_loss = float(baseline.iloc[0]["log_loss"])
        best_loss = float(best_probability.iloc[0]["log_loss"])
        lift_text = (
            f"- Best model improves Brier by **{baseline_brier - best_brier:.4f}** "
            f"and log loss by **{baseline_loss - best_loss:.4f}** versus the production-style baseline."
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
            lift_text,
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
            "## Lineup Slot Check",
            "",
            markdown_table(lineup_slot_summary(test_df)),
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
