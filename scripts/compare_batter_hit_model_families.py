from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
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


def candidate_models() -> dict[str, object]:
    return {
        "global_hit_rate_baseline": DummyClassifier(strategy="prior"),
        "logistic_regression_calibrated": CalibratedClassifierCV(
            estimator=Pipeline(
                steps=[
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    ("classifier", LogisticRegression(max_iter=1000)),
                ]
            ),
            method="sigmoid",
            cv=5,
        ),
        "random_forest_calibrated": CalibratedClassifierCV(
            estimator=Pipeline(
                steps=[
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "classifier",
                        RandomForestClassifier(
                            n_estimators=150,
                            min_samples_leaf=25,
                            random_state=42,
                            n_jobs=-1,
                        ),
                    ),
                ]
            ),
            method="sigmoid",
            cv=2,
        ),
        "gradient_boosting_calibrated": CalibratedClassifierCV(
            estimator=Pipeline(
                steps=[
                    ("imputer", SimpleImputer(strategy="median")),
                    ("classifier", GradientBoostingClassifier(random_state=42, max_depth=2, n_estimators=100)),
                ]
            ),
            method="sigmoid",
            cv=2,
        ),
        "hist_gradient_boosting": Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("classifier", HistGradientBoostingClassifier(max_iter=150, learning_rate=0.04, random_state=42)),
            ]
        ),
    }


def compare_model_families(feature_columns: list[str], holdout_start: str | None = None, max_rows: int | None = 12000) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = load_training_rows(feature_columns)
    source_rows = len(df)
    if max_rows and len(df) > max_rows:
        df = df.tail(max_rows).copy()
    train_df, test_df = time_split(df, holdout_start)

    rows = []
    scored_frames = []
    for model_name, model in candidate_models().items():
        model.fit(train_df[feature_columns], train_df["target_had_hit"])
        probabilities = model.predict_proba(test_df[feature_columns])[:, 1]
        scored = test_df[["game_date", "game_pk", "batter_id", "batter_name", "target_had_hit"]].copy()
        scored["model_name"] = model_name
        scored["probability"] = probabilities
        scored_frames.append(scored)

        rows.append(
            {
                "model_name": model_name,
                "train_rows": len(train_df),
                "test_rows": len(test_df),
                "source_rows": source_rows,
                "max_rows_used": max_rows,
                **probability_metrics(scored.rename(columns={"target_had_hit": "actual_hit"}), "probability"),
            }
        )

    return pd.DataFrame(rows).sort_values("brier_score"), pd.concat(scored_frames, ignore_index=True, sort=False)


def build_report(summary_df: pd.DataFrame, scored_df: pd.DataFrame, csv_path) -> str:
    best = summary_df.iloc[0] if len(summary_df) else None
    dates = sorted(scored_df["game_date"].dt.date.unique()) if len(scored_df) else []
    return "\n".join(
        [
            "# Batter Hit Model Family Comparison",
            "",
            "This report compares several model classes on the same time-based holdout split.",
            "",
            "## Executive Read",
            "",
            (
                f"- Best model by Brier score: **{best['model_name']}** at **{best['brier_score']}**."
                if best is not None
                else "- No model rows were scored."
            ),
            "- A model should beat logistic regression on Brier/log loss before replacing production.",
            "- Default mode uses the most recent capped sample so the report can run interactively; pass `--full-run` for the heavier all-row comparison.",
            "",
            "## Data Scanned",
            "",
            f"- Scored rows: **{len(scored_df)}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Model Comparison",
            "",
            markdown_table(summary_df),
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    max_rows = None if args.full_run else args.max_rows
    summary_df, scored_df = compare_model_families(model_bundle["feature_columns"], args.holdout_start, max_rows)

    csv_path = REPORTS_PATH / "batter_hit_model_family_comparison.csv"
    scored_path = REPORTS_PATH / "batter_hit_model_family_scored_rows.csv"
    report_path = REPORTS_PATH / "batter_hit_model_family_comparison.md"
    latest_path = REPORTS_PATH / "latest_batter_hit_model_family_comparison.md"
    summary_df.to_csv(csv_path, index=False)
    scored_df.to_csv(scored_path, index=False)
    write_report(build_report(summary_df, scored_df, csv_path), report_path, latest_path)

    print(f"Wrote model family CSV: {csv_path}")
    print(f"Wrote model family report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=None)
    parser.add_argument("--max-rows", type=int, default=12000)
    parser.add_argument("--full-run", action="store_true", help="Use all available rows. This can take several minutes.")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
