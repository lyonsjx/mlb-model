from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import DEFAULT_MODEL_PATH, PROJECT_ROOT, REPORTS_PATH, load_training_rows, markdown_table, write_report


def time_split(df: pd.DataFrame, holdout_start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = df.sort_values(["game_date", "game_pk", "batter_id"]).copy()
    if holdout_start:
        holdout_ts = pd.Timestamp(holdout_start)
        return rows[rows["game_date"] < holdout_ts].copy(), rows[rows["game_date"] >= holdout_ts].copy()
    split_index = int(len(rows) * 0.75)
    return rows.iloc[:split_index].copy(), rows.iloc[split_index:].copy()


def feature_group(feature_name: str) -> str:
    if feature_name.startswith("batter_last_"):
        return "batter_recent"
    if feature_name.startswith("batter_season"):
        return "batter_season"
    if feature_name.startswith("opp_pitcher_last_"):
        return "pitcher_recent"
    if feature_name.startswith("opp_pitcher_season"):
        return "pitcher_season"
    if feature_name.startswith("batter_split"):
        return "batter_split"
    if feature_name.startswith("pitcher_split"):
        return "pitcher_split"
    if "lefty" in feature_name or "righty" in feature_name or "side" in feature_name:
        return "handedness"
    return "other"


def create_feature_audit(feature_columns: list[str], holdout_start: str | None = None, max_permutation_rows: int = 5000) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = load_training_rows(feature_columns)
    train_df, test_df = time_split(df, holdout_start)

    base_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    model = CalibratedClassifierCV(estimator=base_pipeline, method="sigmoid", cv=5)
    model.fit(train_df[feature_columns], train_df["target_had_hit"])

    permutation_df = test_df
    if len(permutation_df) > max_permutation_rows:
        permutation_df = permutation_df.sample(max_permutation_rows, random_state=42)

    permutation = permutation_importance(
        model,
        permutation_df[feature_columns],
        permutation_df["target_had_hit"],
        scoring="neg_brier_score",
        n_repeats=5,
        random_state=42,
        n_jobs=-1,
    )

    audit_rows = []
    for index, feature_name in enumerate(feature_columns):
        train_values = pd.to_numeric(train_df[feature_name], errors="coerce")
        audit_rows.append(
            {
                "feature": feature_name,
                "feature_group": feature_group(feature_name),
                "train_missing_pct": round(train_values.isna().mean() * 100, 1),
                "train_unique_values": int(train_values.nunique(dropna=True)),
                "train_mean": round(train_values.mean(), 4) if train_values.notna().any() else None,
                "train_std": round(train_values.std(), 4) if train_values.notna().any() else None,
                "permutation_brier_improvement": round(float(permutation.importances_mean[index]), 6),
                "permutation_std": round(float(permutation.importances_std[index]), 6),
            }
        )

    audit_df = pd.DataFrame(audit_rows).sort_values("permutation_brier_improvement", ascending=False)
    group_df = (
        audit_df.groupby("feature_group")
        .agg(
            features=("feature", "count"),
            avg_missing_pct=("train_missing_pct", "mean"),
            total_permutation_brier_improvement=("permutation_brier_improvement", "sum"),
            top_feature=("feature", "first"),
        )
        .reset_index()
        .sort_values("total_permutation_brier_improvement", ascending=False)
    )
    group_df["avg_missing_pct"] = group_df["avg_missing_pct"].round(1)
    group_df["total_permutation_brier_improvement"] = group_df["total_permutation_brier_improvement"].round(6)
    return audit_df, group_df


def build_report(audit_df: pd.DataFrame, group_df: pd.DataFrame, csv_path) -> str:
    return "\n".join(
        [
            "# Batter Hit Feature Audit",
            "",
            "This report looks for useful, noisy, sparse, and potentially dead features using holdout permutation importance.",
            "",
            "## Executive Read",
            "",
            "- Positive permutation importance means the feature helped Brier score on holdout rows.",
            "- Near-zero or negative features are candidates for removal or regularization.",
            "- High missingness can be fine if it is meaningful, but it should be intentional.",
            "",
            f"- Output CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            "",
            "## Feature Group Summary",
            "",
            markdown_table(group_df),
            "",
            "## Top Helpful Features",
            "",
            markdown_table(audit_df.head(40)),
            "",
            "## Lowest / Negative Importance Features",
            "",
            markdown_table(audit_df.tail(40).sort_values("permutation_brier_improvement")),
            "",
            "## Highest Missingness",
            "",
            markdown_table(audit_df.sort_values("train_missing_pct", ascending=False).head(40)),
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    audit_df, group_df = create_feature_audit(
        model_bundle["feature_columns"],
        holdout_start=args.holdout_start,
        max_permutation_rows=args.max_permutation_rows,
    )

    csv_path = REPORTS_PATH / "batter_hit_feature_audit.csv"
    group_csv_path = REPORTS_PATH / "batter_hit_feature_audit_groups.csv"
    report_path = REPORTS_PATH / "batter_hit_feature_audit.md"
    latest_path = REPORTS_PATH / "latest_batter_hit_feature_audit.md"
    audit_df.to_csv(csv_path, index=False)
    group_df.to_csv(group_csv_path, index=False)
    write_report(build_report(audit_df, group_df, csv_path), report_path, latest_path)

    print(f"Wrote feature audit CSV: {csv_path}")
    print(f"Wrote feature audit report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=None)
    parser.add_argument("--max-permutation-rows", type=int, default=5000)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
