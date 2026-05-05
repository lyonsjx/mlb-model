from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import (
    DEFAULT_MODEL_PATH,
    REPORTS_PATH,
    load_training_rows,
    markdown_table,
    probability_metrics,
    write_report,
)


LINEUP_BUCKETS = ["top_1_3", "middle_4_6", "bottom_7_9"]


def lineup_bucket(value) -> str:
    numeric = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(numeric):
        return "unknown"
    if numeric <= 3:
        return "top_1_3"
    if numeric <= 6:
        return "middle_4_6"
    return "bottom_7_9"


def add_lineup_bucket(df: pd.DataFrame) -> pd.DataFrame:
    rows = df.copy()
    rows["lineup_bucket"] = rows.get("batting_order", pd.Series(index=rows.index, dtype="object")).apply(lineup_bucket)
    return rows


def time_split(df: pd.DataFrame, holdout_start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = df.sort_values(["game_date", "game_pk", "batter_id"]).copy()
    if holdout_start:
        holdout_ts = pd.Timestamp(holdout_start)
        return rows[rows["game_date"] < holdout_ts].copy(), rows[rows["game_date"] >= holdout_ts].copy()
    split_index = int(len(rows) * 0.75)
    return rows.iloc[:split_index].copy(), rows.iloc[split_index:].copy()


def build_estimator(model_family: str):
    if model_family == "hist_gradient_boosting":
        return Pipeline(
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

    base = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    return CalibratedClassifierCV(estimator=base, method="sigmoid", cv=5)


def score_frame(
    rows: pd.DataFrame,
    probabilities,
    model_name: str,
) -> pd.DataFrame:
    scored = rows[
        [
            "game_date",
            "game_pk",
            "batter_id",
            "batter_name",
            "team",
            "opponent",
            "batting_order",
            "lineup_bucket",
            "target_had_hit",
        ]
    ].copy()
    scored["model_name"] = model_name
    scored["probability"] = probabilities
    return scored


def summarize_scored(scored: pd.DataFrame, model_name: str, segment: str = "all") -> dict:
    if len(scored) == 0:
        return {
            "model_name": model_name,
            "segment": segment,
            "rows": 0,
            "accuracy": None,
            **probability_metrics(pd.DataFrame(), "probability"),
        }

    rows = scored.rename(columns={"target_had_hit": "actual_hit"}).copy()
    actual = pd.to_numeric(rows["actual_hit"], errors="coerce")
    probability = pd.to_numeric(rows["probability"], errors="coerce")
    clean = rows.loc[actual.notna() & probability.notna()].copy()
    if len(clean) == 0:
        return summarize_scored(pd.DataFrame(), model_name, segment)

    predictions = (clean["probability"] >= 0.5).astype(int)
    return {
        "model_name": model_name,
        "segment": segment,
        "rows": len(clean),
        "accuracy": round(float(accuracy_score(clean["actual_hit"], predictions)), 4),
        **probability_metrics(clean, "probability", actual_column="actual_hit"),
    }


def compare_lineup_bucket_models(
    feature_columns: list[str],
    holdout_start: str | None = None,
    model_family: str = "logistic_regression",
    min_train_rows: int = 1000,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = add_lineup_bucket(load_training_rows(feature_columns))
    train_df, test_df = time_split(df, holdout_start)

    global_model = build_estimator(model_family)
    global_model.fit(train_df[feature_columns], train_df["target_had_hit"])
    global_scored = score_frame(
        test_df,
        global_model.predict_proba(test_df[feature_columns])[:, 1],
        "global_model",
    )

    scored_frames = [global_scored]
    specialist_frames = []
    specialist_notes = []

    for bucket in LINEUP_BUCKETS:
        bucket_train = train_df[train_df["lineup_bucket"] == bucket].copy()
        bucket_test = test_df[test_df["lineup_bucket"] == bucket].copy()
        if len(bucket_train) < min_train_rows or len(bucket_test) == 0 or bucket_train["target_had_hit"].nunique() < 2:
            specialist_notes.append(f"{bucket}: fallback to global ({len(bucket_train)} train rows)")
            fallback = global_scored[global_scored["lineup_bucket"] == bucket].copy()
            fallback["model_name"] = "lineup_bucket_specialists"
            specialist_frames.append(fallback)
            continue

        specialist_model = build_estimator(model_family)
        specialist_model.fit(bucket_train[feature_columns], bucket_train["target_had_hit"])
        specialist_frames.append(
            score_frame(
                bucket_test,
                specialist_model.predict_proba(bucket_test[feature_columns])[:, 1],
                "lineup_bucket_specialists",
            )
        )
        specialist_notes.append(f"{bucket}: trained on {len(bucket_train)} rows")

    unknown_test = test_df[~test_df["lineup_bucket"].isin(LINEUP_BUCKETS)].copy()
    if len(unknown_test):
        fallback = global_scored[global_scored["lineup_bucket"] == "unknown"].copy()
        fallback["model_name"] = "lineup_bucket_specialists"
        specialist_frames.append(fallback)
        specialist_notes.append(f"unknown: fallback to global ({len(unknown_test)} test rows)")

    specialist_scored = pd.concat(specialist_frames, ignore_index=True, sort=False) if specialist_frames else pd.DataFrame()
    scored_frames.append(specialist_scored)

    summary_rows = [
        {
            "train_rows": len(train_df),
            "test_rows": len(test_df),
            "model_family": model_family,
            "notes": "single model trained on all lineup slots",
            **summarize_scored(global_scored, "global_model"),
        },
        {
            "train_rows": len(train_df),
            "test_rows": len(test_df),
            "model_family": model_family,
            "notes": "; ".join(specialist_notes),
            **summarize_scored(specialist_scored, "lineup_bucket_specialists"),
        },
    ]

    for model_name, scored in [("global_model", global_scored), ("lineup_bucket_specialists", specialist_scored)]:
        for bucket, bucket_scored in scored.groupby("lineup_bucket", observed=False):
            summary_rows.append(
                {
                    "train_rows": len(train_df[train_df["lineup_bucket"] == bucket]),
                    "test_rows": len(bucket_scored),
                    "model_family": model_family,
                    "notes": "",
                    **summarize_scored(bucket_scored, model_name, str(bucket)),
                }
            )

    summary_df = pd.DataFrame(summary_rows)
    scored_df = pd.concat(scored_frames, ignore_index=True, sort=False)
    return summary_df.sort_values(["segment", "brier_score", "model_name"], na_position="last"), scored_df


def build_report(summary_df: pd.DataFrame, scored_df: pd.DataFrame, csv_path: Path, holdout_start: str | None) -> str:
    overall = summary_df[summary_df["segment"] == "all"].copy()
    best = overall.sort_values("brier_score").iloc[0] if len(overall) else None
    dates = sorted(scored_df["game_date"].dt.date.unique()) if len(scored_df) else []
    return "\n".join(
        [
            "# Lineup Bucket Model Comparison",
            "",
            "This report tests whether separate top/middle/bottom lineup models beat one global model on the same time-based holdout.",
            "",
            "## Executive Read",
            "",
            (
                f"- Best overall by Brier score: **{best['model_name']}** at **{best['brier_score']}**."
                if best is not None
                else "- No holdout rows were scored."
            ),
            "- Only promote specialists if they improve overall Brier/log loss and do not create ugly bucket-level regressions.",
            "- This is an experiment report only; production picks still use the current global model.",
            "",
            "## Data Scanned",
            "",
            f"- Holdout start: **{holdout_start or '75/25 time split'}**",
            f"- Scored rows: **{len(scored_df)}**",
            f"- Dates: **{len(dates)}**",
            f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Results",
            "",
            markdown_table(summary_df),
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    summary_df, scored_df = compare_lineup_bucket_models(
        feature_columns=model_bundle["feature_columns"],
        holdout_start=args.holdout_start,
        model_family=args.model_family,
        min_train_rows=args.min_train_rows,
    )

    csv_path = REPORTS_PATH / "lineup_bucket_model_comparison.csv"
    scored_path = REPORTS_PATH / "lineup_bucket_model_scored_rows.csv"
    report_path = REPORTS_PATH / "lineup_bucket_model_comparison.md"
    latest_path = REPORTS_PATH / "latest_lineup_bucket_model_comparison.md"
    summary_df.to_csv(csv_path, index=False)
    scored_df.to_csv(scored_path, index=False)
    write_report(build_report(summary_df, scored_df, csv_path, args.holdout_start), report_path, latest_path)

    print(f"Wrote lineup bucket comparison CSV: {csv_path}")
    print(f"Wrote lineup bucket comparison report: {report_path}")
    print(summary_df[summary_df["segment"] == "all"].to_string(index=False))


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=None)
    parser.add_argument("--model-family", choices=["logistic_regression", "hist_gradient_boosting"], default="logistic_regression")
    parser.add_argument("--min-train-rows", type=int, default=1000)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
