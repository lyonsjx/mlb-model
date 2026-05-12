from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import argparse
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import DEFAULT_MODEL_PATH, REPORTS_PATH, load_training_rows, markdown_table
from scripts.model_feature_engineering import EXPECTED_STAT_DELTA_FEATURES, LEAGUE_ADJUSTED_WOBA_FEATURES


def hgb(max_iter: int = 150, learning_rate: float = 0.04, l2_regularization: float = 0.0) -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                HistGradientBoostingClassifier(
                    max_iter=max_iter,
                    learning_rate=learning_rate,
                    l2_regularization=l2_regularization,
                    random_state=42,
                ),
            ),
        ]
    )


def logistic() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )


def candidate_models(include_heavy: bool = False) -> dict[str, object]:
    candidates: dict[str, object] = {
        "global_prior": DummyClassifier(strategy="prior"),
        "logistic_plain": logistic(),
        "production_hgb": hgb(max_iter=150, learning_rate=0.04),
        "hgb_conservative": hgb(max_iter=100, learning_rate=0.03, l2_regularization=0.05),
    }
    if include_heavy:
        candidates["logistic_sigmoid_calibrated"] = CalibratedClassifierCV(
            estimator=logistic(),
            method="sigmoid",
            cv=5,
        )
        candidates["hgb_sigmoid_calibrated"] = CalibratedClassifierCV(
            estimator=hgb(max_iter=150, learning_rate=0.04),
            method="sigmoid",
            cv=3,
        )
    return candidates


def build_feature_sets(base_feature_columns: list[str], include_feature_variants: bool = False) -> dict[str, list[str]]:
    feature_sets = {
        "production": list(dict.fromkeys(base_feature_columns)),
    }
    if not include_feature_variants:
        return feature_sets

    feature_sets["production_plus_expected_delta"] = list(
        dict.fromkeys([*base_feature_columns, *EXPECTED_STAT_DELTA_FEATURES])
    )
    feature_sets["production_plus_league_adjusted"] = list(
        dict.fromkeys([*base_feature_columns, *LEAGUE_ADJUSTED_WOBA_FEATURES])
    )
    feature_sets["production_plus_expected_delta_and_league"] = list(
        dict.fromkeys([*base_feature_columns, *EXPECTED_STAT_DELTA_FEATURES, *LEAGUE_ADJUSTED_WOBA_FEATURES])
    )
    return feature_sets


def make_time_folds(rows: pd.DataFrame, fold_count: int = 4, min_train_share: float = 0.40) -> list[dict]:
    unique_dates = np.array(sorted(rows["game_date"].dt.normalize().unique()))
    start_index = max(1, int(len(unique_dates) * min_train_share))
    fold_edges = np.linspace(start_index, len(unique_dates), fold_count + 1, dtype=int)
    folds = []
    for fold_number in range(fold_count):
        test_start = int(fold_edges[fold_number])
        test_end = int(fold_edges[fold_number + 1])
        if test_end <= test_start:
            continue
        train_dates = set(unique_dates[:test_start])
        test_dates = set(unique_dates[test_start:test_end])
        train_mask = rows["game_date"].dt.normalize().isin(train_dates)
        test_mask = rows["game_date"].dt.normalize().isin(test_dates)
        if train_mask.sum() == 0 or test_mask.sum() == 0:
            continue
        folds.append(
            {
                "fold": fold_number + 1,
                "train_mask": train_mask,
                "test_mask": test_mask,
                "train_range": f"{rows.loc[train_mask, 'game_date'].min().date()} to {rows.loc[train_mask, 'game_date'].max().date()}",
                "test_range": f"{rows.loc[test_mask, 'game_date'].min().date()} to {rows.loc[test_mask, 'game_date'].max().date()}",
            }
        )
    return folds


def predict_probability(model, features: pd.DataFrame) -> np.ndarray:
    return np.clip(model.predict_proba(features)[:, 1].astype(float), 1e-6, 1 - 1e-6)


def summarize_probability(y_true, probability) -> dict:
    actual = pd.Series(np.asarray(y_true, dtype=float))
    predicted = pd.Series(np.asarray(probability, dtype=float))
    clean = pd.DataFrame({"actual": actual, "probability": predicted}).dropna()
    if len(clean) == 0:
        return {
            "rows": 0,
            "actual_hit_rate_pct": None,
            "avg_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
            "roc_auc": None,
            "average_precision": None,
        }
    auc = roc_auc_score(clean["actual"], clean["probability"]) if clean["actual"].nunique() > 1 else None
    ap = average_precision_score(clean["actual"], clean["probability"]) if clean["actual"].nunique() > 1 else None
    return {
        "rows": int(len(clean)),
        "actual_hit_rate_pct": round(float(clean["actual"].mean() * 100), 2),
        "avg_probability_pct": round(float(clean["probability"].mean() * 100), 2),
        "calibration_error_pct": round(float((clean["actual"].mean() - clean["probability"].mean()) * 100), 2),
        "brier_score": round(float(brier_score_loss(clean["actual"], clean["probability"])), 5),
        "log_loss": round(float(log_loss(clean["actual"], clean["probability"], labels=[0, 1])), 5),
        "roc_auc": round(float(auc), 5) if auc is not None else None,
        "average_precision": round(float(ap), 5) if ap is not None else None,
    }


def calibration_bucket_table(scored_df: pd.DataFrame) -> pd.DataFrame:
    rows = scored_df.copy()
    rows["probability_bucket"] = pd.cut(
        rows["probability"],
        bins=[0, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 1.0],
        labels=["<45", "45-50", "50-55", "55-60", "60-65", "65-70", "70-75", "75-80", "80+"],
        include_lowest=True,
    )
    group_columns = ["model_name", "probability_bucket"]
    if "feature_set" in rows.columns:
        group_columns = ["feature_set", *group_columns]
    table = (
        rows.groupby(group_columns, observed=False)
        .agg(
            rows=("actual", "size"),
            actual_hit_rate_pct=("actual", lambda value: round(float(value.mean() * 100), 2)),
            avg_probability_pct=("probability", lambda value: round(float(value.mean() * 100), 2)),
        )
        .reset_index()
    )
    table["calibration_error_pct"] = table["actual_hit_rate_pct"] - table["avg_probability_pct"]
    return table


def run(args) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    bundle = joblib.load(args.model_path)
    base_feature_columns = list(bundle["feature_columns"])
    feature_sets = build_feature_sets(base_feature_columns, args.include_feature_variants)
    metrics = []
    scored_frames = []
    candidates = candidate_models(include_heavy=args.include_heavy)
    rows_by_feature_set = {}
    folds_by_feature_set = {}

    for feature_set_name, feature_columns in feature_sets.items():
        rows = load_training_rows(feature_columns).dropna(subset=["target_had_hit"]).copy()
        rows["target_had_hit"] = rows["target_had_hit"].astype(int)

        if args.max_rows and len(rows) > args.max_rows:
            rows = rows.tail(args.max_rows).copy()

        rows_by_feature_set[feature_set_name] = rows
        folds = make_time_folds(rows, fold_count=args.folds)
        folds_by_feature_set[feature_set_name] = folds

        for fold in folds:
            train_df = rows.loc[fold["train_mask"]].copy()
            test_df = rows.loc[fold["test_mask"]].copy()
            X_train = train_df[feature_columns]
            y_train = train_df["target_had_hit"]
            X_test = test_df[feature_columns]

            for model_name, model in candidates.items():
                fitted_model = model
                fitted_model.fit(X_train, y_train)
                train_probability = predict_probability(fitted_model, X_train)
                test_probability = predict_probability(fitted_model, X_test)

                for split, split_rows, probability in [
                    ("train", train_df, train_probability),
                    ("test", test_df, test_probability),
                ]:
                    payload = summarize_probability(split_rows["target_had_hit"], probability)
                    payload.update(
                        {
                            "feature_set": feature_set_name,
                            "feature_count": len(feature_columns),
                            "model_name": model_name,
                            "fold": fold["fold"],
                            "split": split,
                            "train_range": fold["train_range"],
                            "test_range": fold["test_range"],
                        }
                    )
                    metrics.append(payload)

                scored = test_df[["game_date", "game_pk", "batter_id", "batter_name", "team", "opponent", "target_had_hit"]].copy()
                scored["feature_set"] = feature_set_name
                scored["model_name"] = model_name
                scored["fold"] = fold["fold"]
                scored["probability"] = test_probability
                scored = scored.rename(columns={"target_had_hit": "actual"})
                scored_frames.append(scored)

    metrics_df = pd.DataFrame(metrics)
    scored_df = pd.concat(scored_frames, ignore_index=True) if scored_frames else pd.DataFrame()
    test_metrics = metrics_df[metrics_df["split"] == "test"].copy()
    summary_df = (
        test_metrics.groupby(["feature_set", "model_name"])
        .agg(
            folds=("fold", "nunique"),
            rows=("rows", "sum"),
            feature_count=("feature_count", "max"),
            actual_hit_rate_pct=("actual_hit_rate_pct", "mean"),
            avg_probability_pct=("avg_probability_pct", "mean"),
            calibration_error_pct=("calibration_error_pct", "mean"),
            brier_score=("brier_score", "mean"),
            log_loss=("log_loss", "mean"),
            roc_auc=("roc_auc", "mean"),
            average_precision=("average_precision", "mean"),
        )
        .reset_index()
    )
    for column in [
        "feature_count",
        "actual_hit_rate_pct",
        "avg_probability_pct",
        "calibration_error_pct",
        "brier_score",
        "log_loss",
        "roc_auc",
        "average_precision",
    ]:
        summary_df[column] = summary_df[column].round(5)
    summary_df = summary_df.sort_values(["brier_score", "log_loss", "calibration_error_pct"]).reset_index(drop=True)
    winner = summary_df.iloc[0].to_dict() if len(summary_df) else {}
    production_mask = (summary_df["feature_set"] == "production") & (summary_df["model_name"] == "production_hgb")
    production = summary_df[production_mask].iloc[0].to_dict() if production_mask.any() else {}

    calibration_df = calibration_bucket_table(scored_df) if len(scored_df) else pd.DataFrame()

    metrics_path = REPORTS_PATH / "batter_hit_model_candidate_metrics.csv"
    summary_path = REPORTS_PATH / "batter_hit_model_candidate_summary.csv"
    scored_path = REPORTS_PATH / "batter_hit_model_candidate_scored_rows.csv"
    calibration_path = REPORTS_PATH / "batter_hit_model_candidate_calibration.csv"
    report_path = REPORTS_PATH / "latest_batter_hit_model_candidate_check.md"
    metrics_df.to_csv(metrics_path, index=False)
    summary_df.to_csv(summary_path, index=False)
    scored_df.to_csv(scored_path, index=False)
    calibration_df.to_csv(calibration_path, index=False)

    delta_brier = None
    if winner and production:
        delta_brier = float(production["brier_score"]) - float(winner["brier_score"])

    lines = [
        "# Batter Hit Model Candidate Check",
        "",
        f"- Generated at: `{datetime.now(timezone.utc).isoformat()}`",
        f"- Feature sets checked: **{len(feature_sets)}** ({', '.join(feature_sets.keys())})",
        f"- Rows loaded per feature set: **{', '.join(f'{name}: {len(rows):,}' for name, rows in rows_by_feature_set.items())}**",
        f"- Date span: **{min(rows['game_date'].min() for rows in rows_by_feature_set.values()).date()} to {max(rows['game_date'].max() for rows in rows_by_feature_set.values()).date()}**",
        f"- Temporal folds per feature set: **{', '.join(f'{name}: {len(folds)}' for name, folds in folds_by_feature_set.items())}**",
        f"- Heavy calibrated candidates included: **{args.include_heavy}**",
        "",
        "## Executive Read",
        "",
        (
            f"- Best temporal-CV candidate by Brier: **{winner.get('feature_set')} / {winner.get('model_name')}** at **{winner.get('brier_score')}**."
            if winner
            else "- No candidate produced scored rows."
        ),
        (
            f"- Production HGB trails the winner by **{delta_brier:.5f}** Brier."
            if delta_brier is not None
            else "- Production-vs-winner delta could not be computed."
        ),
        "- A model promotion should beat production on Brier and log loss without creating worse calibration in the 55-70% pickable range.",
        "",
        "## Candidate Summary",
        "",
        markdown_table(summary_df),
        "",
        "## Fold-Level Metrics",
        "",
        markdown_table(test_metrics.sort_values(["fold", "brier_score"]).fillna("")),
        "",
        "## Calibration Buckets",
        "",
        markdown_table(calibration_df.fillna("").head(120)),
        "",
        "## Recommendation",
        "",
    ]

    winner_is_production = winner.get("feature_set") == "production" and winner.get("model_name") == "production_hgb"
    if winner and not winner_is_production and delta_brier is not None and delta_brier > 0.00025:
        lines.extend(
            [
                f"- Do **not** blindly keep production HGB. `{winner.get('feature_set')} / {winner.get('model_name')}` is meaningfully ahead on temporal Brier.",
                "- Before promotion, run a historical odds/strategy backtest using the candidate probabilities so we know the pick board improves, not just probability scoring.",
            ]
        )
    elif winner and not winner_is_production:
        lines.extend(
            [
                f"- `{winner.get('feature_set')} / {winner.get('model_name')}` edges production HGB, but the margin is small.",
                "- Treat this as a warning to keep testing, not enough by itself to swap production today.",
            ]
        )
    else:
        lines.extend(
            [
                "- Production HGB remains defensible on this candidate check.",
                "- Keep monitoring temporal CV and calibration before making a model-family change.",
            ]
        )

    report_path.write_text("\n".join(lines) + "\n")
    print(f"Wrote candidate report: {report_path}")
    print(f"Wrote candidate summary: {summary_path}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--folds", type=int, default=4)
    parser.add_argument("--max-rows", type=int, default=None)
    parser.add_argument("--include-heavy", action="store_true")
    parser.add_argument(
        "--include-feature-variants",
        action="store_true",
        help="Also test production features plus expected-delta and league-adjusted wOBA feature variants.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
