from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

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


SPLITS = [
    ("default_75_pct_time_split", None),
    ("2025_plus_holdout", "2025-03-18"),
    ("2026_april_plus_holdout", "2026-04-01"),
]


def time_split(df: pd.DataFrame, holdout_start: str | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = df.sort_values(["game_date", "game_pk", "batter_id"]).copy()
    if holdout_start:
        holdout_ts = pd.Timestamp(holdout_start)
        return rows[rows["game_date"] < holdout_ts].copy(), rows[rows["game_date"] >= holdout_ts].copy()

    split_index = int(len(rows) * 0.75)
    return rows.iloc[:split_index].copy(), rows.iloc[split_index:].copy()


def fit_hgb(train_df: pd.DataFrame, feature_columns: list[str]) -> Pipeline:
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


def add_shuffled_batting_order(train_df: pd.DataFrame, test_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    train_rows = train_df.copy()
    test_rows = test_df.copy()

    train_rows["shuffled_batting_order"] = (
        train_rows["batting_order"]
        .sample(frac=1.0, random_state=42)
        .reset_index(drop=True)
        .to_numpy()
    )
    test_rows["shuffled_batting_order"] = (
        test_rows["batting_order"]
        .sample(frac=1.0, random_state=43)
        .reset_index(drop=True)
        .to_numpy()
    )

    return train_rows, test_rows


def score_variant(
    split_name: str,
    variant_name: str,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_columns: list[str],
) -> tuple[dict, pd.DataFrame]:
    model = fit_hgb(train_df, feature_columns)
    scored_df = test_df[
        [
            "game_date",
            "game_pk",
            "batter_id",
            "batter_name",
            "team",
            "opponent",
            "batting_order",
            "target_had_hit",
        ]
    ].copy()
    scored_df["split_name"] = split_name
    scored_df["variant_name"] = variant_name
    scored_df["probability"] = model.predict_proba(test_df[feature_columns])[:, 1]

    metric_row = {
        "split_name": split_name,
        "variant_name": variant_name,
        "feature_count": len(feature_columns),
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "train_start": train_df["game_date"].min().date().isoformat(),
        "train_end": train_df["game_date"].max().date().isoformat(),
        "test_start": test_df["game_date"].min().date().isoformat(),
        "test_end": test_df["game_date"].max().date().isoformat(),
        **probability_metrics(
            scored_df.rename(columns={"target_had_hit": "actual_hit"}),
            "probability",
        ),
    }

    return metric_row, scored_df


def add_improvement_columns(summary_df: pd.DataFrame) -> pd.DataFrame:
    rows = summary_df.copy()
    baseline_lookup = (
        rows[rows["variant_name"] == "baseline"]
        .set_index("split_name")[["brier_score", "log_loss", "roc_auc"]]
        .to_dict(orient="index")
    )

    def diff_from_baseline(row, metric: str):
        baseline = baseline_lookup.get(row["split_name"], {}).get(metric)
        value = row.get(metric)
        if pd.isna(baseline) or pd.isna(value):
            return None
        if metric == "roc_auc":
            return round(float(value) - float(baseline), 4)
        return round(float(baseline) - float(value), 4)

    rows["brier_improvement_vs_baseline"] = rows.apply(lambda row: diff_from_baseline(row, "brier_score"), axis=1)
    rows["log_loss_improvement_vs_baseline"] = rows.apply(lambda row: diff_from_baseline(row, "log_loss"), axis=1)
    rows["roc_auc_lift_vs_baseline"] = rows.apply(lambda row: diff_from_baseline(row, "roc_auc"), axis=1)
    return rows


def build_lineup_slot_summary(scored_df: pd.DataFrame, split_name: str) -> pd.DataFrame:
    rows = scored_df[scored_df["split_name"] == split_name].copy()
    if len(rows) == 0:
        return pd.DataFrame()

    pivot_rows = []
    for batting_order, slot_df in rows.groupby("batting_order"):
        baseline_df = slot_df[slot_df["variant_name"] == "baseline"]
        order_df = slot_df[slot_df["variant_name"] == "actual_batting_order"]
        if len(baseline_df) == 0 or len(order_df) == 0:
            continue

        baseline_metrics = probability_metrics(
            baseline_df.rename(columns={"target_had_hit": "actual_hit"}),
            "probability",
        )
        order_metrics = probability_metrics(
            order_df.rename(columns={"target_had_hit": "actual_hit"}),
            "probability",
        )
        pivot_rows.append(
            {
                "batting_order": int(batting_order),
                "rows": int(len(order_df)),
                "actual_hit_rate_pct": order_metrics["actual_hit_rate_pct"],
                "baseline_avg_probability_pct": baseline_metrics["avg_probability_pct"],
                "order_avg_probability_pct": order_metrics["avg_probability_pct"],
                "baseline_brier": baseline_metrics["brier_score"],
                "order_brier": order_metrics["brier_score"],
                "brier_improvement": round(float(baseline_metrics["brier_score"]) - float(order_metrics["brier_score"]), 4),
            }
        )

    return pd.DataFrame(pivot_rows).sort_values("batting_order")


def run_batting_order_backtest(feature_columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    baseline_features = [column for column in feature_columns if column != "batting_order"]
    df = load_training_rows([*baseline_features, "batting_order"])
    df["batting_order"] = pd.to_numeric(df["batting_order"], errors="coerce")
    df = df.dropna(subset=["batting_order"]).copy()

    actual_order_features = [*baseline_features, "batting_order"]
    shuffled_order_features = [*baseline_features, "shuffled_batting_order"]

    summary_rows = []
    scored_frames = []

    for split_name, holdout_start in SPLITS:
        train_df, test_df = time_split(df, holdout_start)
        train_df, test_df = add_shuffled_batting_order(train_df, test_df)

        variants = [
            ("baseline", baseline_features),
            ("actual_batting_order", actual_order_features),
            ("shuffled_batting_order", shuffled_order_features),
        ]

        for variant_name, variant_features in variants:
            metric_row, scored_df = score_variant(split_name, variant_name, train_df, test_df, variant_features)
            summary_rows.append(metric_row)
            scored_frames.append(scored_df)

    summary_df = add_improvement_columns(pd.DataFrame(summary_rows))
    scored_df = pd.concat(scored_frames, ignore_index=True, sort=False)
    slot_summary_df = build_lineup_slot_summary(scored_df, "default_75_pct_time_split")
    return summary_df, scored_df, slot_summary_df


def build_report(summary_df: pd.DataFrame, slot_summary_df: pd.DataFrame, csv_path: Path, scored_path: Path) -> str:
    actual_rows = summary_df[summary_df["variant_name"] == "actual_batting_order"]
    wins = int((actual_rows["brier_improvement_vs_baseline"] > 0).sum())
    total_splits = int(len(actual_rows))
    avg_brier_lift = actual_rows["brier_improvement_vs_baseline"].mean()
    shuffled_rows = summary_df[summary_df["variant_name"] == "shuffled_batting_order"]
    shuffled_avg_lift = shuffled_rows["brier_improvement_vs_baseline"].mean()

    return "\n".join(
        [
            "# Actual Batting Order Feature Backtest",
            "",
            "This report tests whether backfilled MLB starting batting order adds signal to the production-style hit model.",
            "",
            "## Executive Read",
            "",
            f"- Actual batting order improved Brier in **{wins}/{total_splits}** tested holdout splits.",
            f"- Average actual-order Brier lift: **{avg_brier_lift:.4f}**.",
            f"- Average shuffled-order Brier lift: **{shuffled_avg_lift:.4f}**.",
            "- Shuffled batting order is a placebo check; actual order should beat both baseline and shuffled order before promotion.",
            "",
            "## Split Comparison",
            "",
            markdown_table(
                summary_df.sort_values(["split_name", "brier_score"])[
                    [
                        "split_name",
                        "variant_name",
                        "train_rows",
                        "test_rows",
                        "test_start",
                        "test_end",
                        "actual_hit_rate_pct",
                        "avg_probability_pct",
                        "calibration_error_pct",
                        "brier_score",
                        "brier_improvement_vs_baseline",
                        "log_loss",
                        "log_loss_improvement_vs_baseline",
                        "roc_auc",
                        "roc_auc_lift_vs_baseline",
                    ]
                ]
            ),
            "",
            "## Lineup Slot Calibration",
            "",
            "Default 75% time split only. Positive Brier improvement means adding batting order helped that slot.",
            "",
            markdown_table(slot_summary_df),
            "",
            "## Files",
            "",
            f"- Summary CSV: `{csv_path.relative_to(PROJECT_ROOT)}`",
            f"- Scored rows CSV: `{scored_path.relative_to(PROJECT_ROOT)}`",
            "",
        ]
    )


def run(args) -> None:
    REPORTS_PATH.mkdir(exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    summary_df, scored_df, slot_summary_df = run_batting_order_backtest(model_bundle["feature_columns"])

    csv_path = REPORTS_PATH / "batting_order_feature_backtest.csv"
    scored_path = REPORTS_PATH / "batting_order_feature_scored_rows.csv"
    report_path = REPORTS_PATH / "batting_order_feature_backtest.md"
    latest_path = REPORTS_PATH / "latest_batting_order_feature_backtest.md"

    summary_df.to_csv(csv_path, index=False)
    scored_df.to_csv(scored_path, index=False)
    write_report(build_report(summary_df, slot_summary_df, csv_path, scored_path), report_path, latest_path)

    print(f"Wrote batting-order backtest CSV: {csv_path}")
    print(f"Wrote batting-order report: {report_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
