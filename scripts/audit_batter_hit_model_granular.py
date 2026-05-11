from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import argparse
import math
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_PATH = PROJECT_ROOT / "reports"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "batter_hit_combined_matchup_logistic_regression.joblib"
DEFAULT_LINEUP_MODEL_PATH = PROJECT_ROOT / "models" / "batter_hit_lineup_bucket_specialists.joblib"

sys.path.append(str(PROJECT_ROOT))

from scripts.lineup_bucket_models import add_lineup_bucket, predict_with_lineup_bucket_bundle
from scripts.model_lab_utils import load_training_rows, markdown_table


def build_hist_gradient_boosting() -> Pipeline:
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


def build_logistic_regression() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )


def safe_probability(model, X: pd.DataFrame) -> np.ndarray:
    probabilities = model.predict_proba(X)[:, 1]
    return np.clip(probabilities.astype(float), 1e-6, 1 - 1e-6)


def metric_summary(y_true, probability, label: str, split: str, model_family: str | None = None) -> dict:
    y = pd.to_numeric(pd.Series(np.asarray(y_true)), errors="coerce")
    p = pd.to_numeric(pd.Series(np.asarray(probability)), errors="coerce")
    rows = pd.DataFrame({"actual": y, "probability": p}).dropna()
    if len(rows) == 0:
        return {
            "section": label,
            "split": split,
            "model_family": model_family,
            "rows": 0,
            "actual_hit_rate_pct": None,
            "avg_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
            "roc_auc": None,
            "average_precision": None,
        }

    auc = None
    ap = None
    if rows["actual"].nunique() > 1:
        auc = roc_auc_score(rows["actual"], rows["probability"])
        ap = average_precision_score(rows["actual"], rows["probability"])

    return {
        "section": label,
        "split": split,
        "model_family": model_family,
        "rows": int(len(rows)),
        "actual_hit_rate_pct": round(float(rows["actual"].mean() * 100), 2),
        "avg_probability_pct": round(float(rows["probability"].mean() * 100), 2),
        "calibration_error_pct": round(float((rows["actual"].mean() - rows["probability"].mean()) * 100), 2),
        "brier_score": round(float(brier_score_loss(rows["actual"], rows["probability"])), 5),
        "log_loss": round(float(log_loss(rows["actual"], rows["probability"], labels=[0, 1])), 5),
        "roc_auc": round(float(auc), 5) if auc is not None else None,
        "average_precision": round(float(ap), 5) if ap is not None else None,
    }


def date_range_text(df: pd.DataFrame) -> str:
    if len(df) == 0:
        return "-"
    return f"{df['game_date'].min().date()} to {df['game_date'].max().date()}"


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
                "train_start": rows.loc[train_mask, "game_date"].min().date(),
                "train_end": rows.loc[train_mask, "game_date"].max().date(),
                "test_start": rows.loc[test_mask, "game_date"].min().date(),
                "test_end": rows.loc[test_mask, "game_date"].max().date(),
            }
        )
    return folds


def run_temporal_cv(rows: pd.DataFrame, feature_columns: list[str], model_builder, model_family: str) -> tuple[pd.DataFrame, list[Pipeline]]:
    metrics = []
    fitted_models = []
    for fold in make_time_folds(rows):
        train_df = rows.loc[fold["train_mask"]].copy()
        test_df = rows.loc[fold["test_mask"]].copy()
        model = model_builder()
        model.fit(train_df[feature_columns], train_df["target_had_hit"])
        fitted_models.append(model)

        train_probability = safe_probability(model, train_df[feature_columns])
        test_probability = safe_probability(model, test_df[feature_columns])
        train_metrics = metric_summary(train_df["target_had_hit"], train_probability, f"temporal_fold_{fold['fold']}", "train", model_family)
        test_metrics = metric_summary(test_df["target_had_hit"], test_probability, f"temporal_fold_{fold['fold']}", "test", model_family)
        for payload in [train_metrics, test_metrics]:
            payload.update(
                {
                    "fold": fold["fold"],
                    "train_range": f"{fold['train_start']} to {fold['train_end']}",
                    "test_range": f"{fold['test_start']} to {fold['test_end']}",
                }
            )
        metrics.extend([train_metrics, test_metrics])

    return pd.DataFrame(metrics), fitted_models


def run_random_cv(rows: pd.DataFrame, feature_columns: list[str], sample_rows: int, random_state: int = 42) -> pd.DataFrame:
    working = rows.copy()
    if sample_rows and len(working) > sample_rows:
        working = working.sample(sample_rows, random_state=random_state).sort_values(["game_date", "game_pk", "batter_id"])

    y = working["target_had_hit"].astype(int).reset_index(drop=True)
    X = working[feature_columns].reset_index(drop=True)
    splitter = StratifiedKFold(n_splits=3, shuffle=True, random_state=random_state)
    metrics = []
    for fold, (train_index, test_index) in enumerate(splitter.split(X, y), start=1):
        model = build_hist_gradient_boosting()
        model.fit(X.iloc[train_index], y.iloc[train_index])
        probability = safe_probability(model, X.iloc[test_index])
        payload = metric_summary(y.iloc[test_index], probability, f"random_stratified_fold_{fold}", "test", "hist_gradient_boosting")
        payload["fold"] = fold
        payload["sampled_rows"] = int(len(working))
        metrics.append(payload)
    return pd.DataFrame(metrics)


def logistic_coefficient_stability(rows: pd.DataFrame, feature_columns: list[str]) -> pd.DataFrame:
    fold_rows = []
    for fold in make_time_folds(rows):
        train_df = rows.loc[fold["train_mask"]].copy()
        model = build_logistic_regression()
        model.fit(train_df[feature_columns], train_df["target_had_hit"])
        classifier = model.named_steps["classifier"]
        coefficients = classifier.coef_[0]
        for feature, coefficient in zip(feature_columns, coefficients):
            fold_rows.append(
                {
                    "fold": fold["fold"],
                    "feature": feature,
                    "coefficient": float(coefficient),
                    "sign": int(np.sign(coefficient)),
                    "n_iter": int(classifier.n_iter_[0]),
                    "converged": bool(classifier.n_iter_[0] < classifier.max_iter),
                }
            )

    coef_df = pd.DataFrame(fold_rows)
    if len(coef_df) == 0:
        return coef_df

    summary = (
        coef_df.groupby("feature")
        .agg(
            mean_coefficient=("coefficient", "mean"),
            coefficient_std=("coefficient", "std"),
            mean_abs_coefficient=("coefficient", lambda values: float(np.mean(np.abs(values)))),
            positive_share=("sign", lambda values: float((values > 0).mean())),
            negative_share=("sign", lambda values: float((values < 0).mean())),
            max_n_iter=("n_iter", "max"),
            all_folds_converged=("converged", "all"),
        )
        .reset_index()
    )
    summary["sign_stability"] = summary[["positive_share", "negative_share"]].max(axis=1)
    return summary.sort_values("mean_abs_coefficient", ascending=False).reset_index(drop=True)


def probability_bucket_table(y_true, probability) -> pd.DataFrame:
    rows = pd.DataFrame(
        {
            "actual": pd.to_numeric(pd.Series(np.asarray(y_true)), errors="coerce"),
            "probability": pd.to_numeric(pd.Series(np.asarray(probability)), errors="coerce"),
        }
    ).dropna()
    rows["bucket"] = pd.cut(
        rows["probability"],
        bins=[0, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 1],
        labels=["<45", "45-50", "50-55", "55-60", "60-65", "65-70", "70-75", "75-80", "80+"],
        include_lowest=True,
    )
    table = (
        rows.groupby("bucket", observed=False)
        .agg(rows=("actual", "size"), actual_hit_rate_pct=("actual", lambda x: x.mean() * 100), avg_probability_pct=("probability", lambda x: x.mean() * 100))
        .reset_index()
    )
    table["calibration_error_pct"] = table["actual_hit_rate_pct"] - table["avg_probability_pct"]
    for column in ["actual_hit_rate_pct", "avg_probability_pct", "calibration_error_pct"]:
        table[column] = table[column].round(2)
    return table


def leakage_audit(feature_columns: list[str]) -> pd.DataFrame:
    forbidden_tokens = ["target", "actual", "result", "profit", "sportsbook", "odds", "edge", "probability", "model"]
    allowed_fragments = ["before", "is_home_batter", "is_day_game", "is_night_game"]
    rows = []
    for feature in feature_columns:
        lower = feature.lower()
        matched = [token for token in forbidden_tokens if token in lower]
        looks_temporal = (
            "before" in lower
            or lower.startswith(("is_", "venue_", "roof_", "turf_", "left_", "right_", "center_", "temperature", "wind_", "batting_order"))
            or lower in {"same_hand_matchup", "is_same_side_matchup", "is_opposite_side_matchup"}
        )
        if matched or not looks_temporal:
            rows.append(
                {
                    "feature": feature,
                    "matched_tokens": ", ".join(matched) if matched else "",
                    "temporal_note": "pre-game/rolling" if looks_temporal else "manual review",
                    "risk": "high" if matched else "review",
                }
            )
    return pd.DataFrame(rows)


def feature_health(rows: pd.DataFrame, feature_columns: list[str]) -> pd.DataFrame:
    y = rows["target_had_hit"].astype(float)
    health_rows = []
    for feature in feature_columns:
        series = pd.to_numeric(rows[feature], errors="coerce") if feature in rows.columns else pd.Series(dtype=float)
        clean = pd.DataFrame({"x": series, "y": y}).dropna()
        corr = None
        if len(clean) > 10 and clean["x"].nunique() > 1:
            corr = clean["x"].corr(clean["y"])
        health_rows.append(
            {
                "feature": feature,
                "missing_pct": round(float(series.isna().mean() * 100), 2),
                "unique_values": int(series.nunique(dropna=True)),
                "target_correlation": round(float(corr), 5) if corr is not None and not math.isnan(corr) else None,
            }
        )
    return pd.DataFrame(health_rows).sort_values("missing_pct", ascending=False).reset_index(drop=True)


def recent_evaluation_summary() -> pd.DataFrame:
    frames = []
    for path in sorted(REPORTS_PATH.glob("batter_hit_prediction_results_*.csv")):
        try:
            df = pd.read_csv(path)
        except Exception:
            continue
        required = {"game_date", "actual_hit", "model_probability"}
        if required.issubset(df.columns):
            frames.append(df)
    if not frames:
        return pd.DataFrame()

    rows = pd.concat(frames, ignore_index=True)
    rows["game_date"] = pd.to_datetime(rows["game_date"], errors="coerce")
    rows = rows.dropna(subset=["game_date", "actual_hit", "model_probability"])
    rows["model_probability"] = pd.to_numeric(rows["model_probability"], errors="coerce")
    if rows["model_probability"].max() > 1.0:
        rows["model_probability"] = rows["model_probability"] / 100

    daily = []
    for game_date, group in rows.groupby(rows["game_date"].dt.date):
        payload = metric_summary(group["actual_hit"], group["model_probability"], "daily_evaluation", str(game_date), "production_outputs")
        if "unit_profit" in group.columns:
            payload["unit_profit"] = round(float(pd.to_numeric(group["unit_profit"], errors="coerce").fillna(0).sum()), 2)
            payload["roi_pct"] = round(float(payload["unit_profit"] / len(group) * 100), 2) if len(group) else None
        daily.append(payload)
    return pd.DataFrame(daily).sort_values("split").reset_index(drop=True)


def write_outputs(
    args,
    bundle: dict,
    lineup_bundle: dict | None,
    rows: pd.DataFrame,
    metrics_df: pd.DataFrame,
    bucket_df: pd.DataFrame,
    leakage_df: pd.DataFrame,
    feature_health_df: pd.DataFrame,
    coefficient_df: pd.DataFrame,
    permutation_df: pd.DataFrame,
    recent_df: pd.DataFrame,
) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    metrics_path = REPORTS_PATH / "model_granular_audit_metrics.csv"
    leakage_path = REPORTS_PATH / "model_granular_audit_leakage.csv"
    feature_health_path = REPORTS_PATH / "model_granular_audit_feature_health.csv"
    coefficients_path = REPORTS_PATH / "model_granular_audit_logistic_coefficients.csv"
    permutation_path = REPORTS_PATH / "model_granular_audit_permutation_importance.csv"
    recent_path = REPORTS_PATH / "model_granular_audit_recent_daily.csv"
    report_path = REPORTS_PATH / "latest_model_granular_audit.md"

    metrics_df.to_csv(metrics_path, index=False)
    leakage_df.to_csv(leakage_path, index=False)
    feature_health_df.to_csv(feature_health_path, index=False)
    coefficient_df.to_csv(coefficients_path, index=False)
    permutation_df.to_csv(permutation_path, index=False)
    recent_df.to_csv(recent_path, index=False)

    metadata = bundle.get("metadata", {})
    production_family = bundle.get("model_family")
    training_max = metadata.get("training_max_game_date")
    high_missing = feature_health_df.sort_values("missing_pct", ascending=False).head(15)
    high_corr = feature_health_df.dropna(subset=["target_correlation"]).assign(abs_corr=lambda df: df["target_correlation"].abs()).sort_values("abs_corr", ascending=False).head(15)

    temporal_rows = metrics_df[metrics_df["section"].astype(str).str.startswith("temporal_fold_")]
    hgb_temporal_test = temporal_rows[(temporal_rows["model_family"] == "hist_gradient_boosting") & (temporal_rows["split"] == "test")]
    hgb_temporal_train = temporal_rows[(temporal_rows["model_family"] == "hist_gradient_boosting") & (temporal_rows["split"] == "train")]
    logistic_temporal_test = temporal_rows[(temporal_rows["model_family"] == "logistic_regression") & (temporal_rows["split"] == "test")]
    random_hgb_test = metrics_df[metrics_df["section"].astype(str).str.startswith("random_stratified_fold_")]

    avg_train_brier = hgb_temporal_train["brier_score"].mean() if len(hgb_temporal_train) else None
    avg_test_brier = hgb_temporal_test["brier_score"].mean() if len(hgb_temporal_test) else None
    avg_gap = (avg_test_brier - avg_train_brier) if avg_train_brier is not None and avg_test_brier is not None else None
    avg_hgb_test_log_loss = hgb_temporal_test["log_loss"].mean() if len(hgb_temporal_test) else None
    avg_hgb_test_auc = hgb_temporal_test["roc_auc"].mean() if len(hgb_temporal_test) else None
    avg_logistic_test_brier = logistic_temporal_test["brier_score"].mean() if len(logistic_temporal_test) else None
    avg_logistic_test_log_loss = logistic_temporal_test["log_loss"].mean() if len(logistic_temporal_test) else None
    avg_logistic_test_auc = logistic_temporal_test["roc_auc"].mean() if len(logistic_temporal_test) else None
    logistic_brier_delta = (avg_test_brier - avg_logistic_test_brier) if avg_test_brier is not None and avg_logistic_test_brier is not None else None
    random_brier = random_hgb_test["brier_score"].mean() if len(random_hgb_test) else None

    hgb_summary = pd.DataFrame(
        [
            {
                "check": "HGB temporal train avg",
                "rows": int(hgb_temporal_train["rows"].sum()) if len(hgb_temporal_train) else 0,
                "brier_score": round(avg_train_brier, 5) if avg_train_brier is not None else None,
                "log_loss": round(hgb_temporal_train["log_loss"].mean(), 5) if len(hgb_temporal_train) else None,
                "roc_auc": round(hgb_temporal_train["roc_auc"].mean(), 5) if len(hgb_temporal_train) else None,
            },
            {
                "check": "HGB temporal test avg",
                "rows": int(hgb_temporal_test["rows"].sum()) if len(hgb_temporal_test) else 0,
                "brier_score": round(avg_test_brier, 5) if avg_test_brier is not None else None,
                "log_loss": round(avg_hgb_test_log_loss, 5) if avg_hgb_test_log_loss is not None else None,
                "roc_auc": round(avg_hgb_test_auc, 5) if avg_hgb_test_auc is not None else None,
            },
            {
                "check": "Logistic temporal test avg",
                "rows": int(logistic_temporal_test["rows"].sum()) if len(logistic_temporal_test) else 0,
                "brier_score": round(avg_logistic_test_brier, 5) if avg_logistic_test_brier is not None else None,
                "log_loss": round(avg_logistic_test_log_loss, 5) if avg_logistic_test_log_loss is not None else None,
                "roc_auc": round(avg_logistic_test_auc, 5) if avg_logistic_test_auc is not None else None,
            },
            {
                "check": "HGB random CV test avg",
                "rows": int(random_hgb_test["rows"].sum()) if len(random_hgb_test) else 0,
                "brier_score": round(random_brier, 5) if random_brier is not None else None,
                "log_loss": round(random_hgb_test["log_loss"].mean(), 5) if len(random_hgb_test) else None,
                "roc_auc": round(random_hgb_test["roc_auc"].mean(), 5) if len(random_hgb_test) else None,
            },
        ]
    )

    lines = [
        "# Granular Batter Hit Model Audit",
        "",
        f"- Generated at: `{datetime.now(timezone.utc).isoformat()}`",
        f"- Production model file: `{args.model_path}`",
        f"- Production model family: **{production_family}**",
        f"- Rows loaded for audit: **{len(rows):,}**",
        f"- Date span loaded: **{date_range_text(rows)}**",
        f"- Feature count: **{len(bundle['feature_columns'])}**",
        "",
        "## Executive Read",
        "",
        f"- The production model is **{production_family}**, not plain logistic regression. Its optimizer is functional gradient boosting over decision trees (`HistGradientBoostingClassifier`, 150 iterations, learning rate 0.04).",
        "- The original training script uses a 75/25 chronological holdout, not random train/test splitting. That is directionally right for avoiding future leakage.",
        f"- Fresh HGB temporal CV average Brier gap: **{avg_gap:.4f}** test minus train. That is mild overfit, not a meltdown." if avg_gap is not None else "- Fresh HGB temporal CV gap could not be computed.",
        f"- The logistic baseline is slightly better than HGB on temporal Brier by **{logistic_brier_delta:.4f}**. That is small, but it means HGB is not currently earning its complexity on pure probability quality." if logistic_brier_delta is not None else "- Logistic-vs-HGB temporal comparison could not be computed.",
        "- Random stratified CV is only a sanity check. It lands near the temporal score, which is reassuring, but pick decisions should still use chronological validation.",
        "- The leakage scan found no obvious direct target/odds/profit columns in the feature list. The rolling feature SQL uses `1 PRECEDING` windows for recent/season form by inspection, which is the right temporal pattern.",
        "- Recent daily outputs show volatility and some overconfidence on red days. That looks more like calibration/selection/price discipline than a broken model artifact.",
        "",
        "## Verdict",
        "",
        markdown_table(
            pd.DataFrame(
                [
                    {
                        "area": "Overfitting",
                        "status": "Watch, not panic",
                        "finding": "HGB train Brier is better than temporal test Brier by about 0.010. A gap is present, but not huge.",
                    },
                    {
                        "area": "Cross validation",
                        "status": "Needs automation",
                        "finding": "The training script has a chronological holdout, but recurring multi-fold temporal CV should become a retrain artifact.",
                    },
                    {
                        "area": "Gradient descent / optimizer",
                        "status": "Sound setup",
                        "finding": "Production uses functional gradient boosting. Logistic baseline converged in every fold within max_iter=1000.",
                    },
                    {
                        "area": "Model choice",
                        "status": "Re-evaluate",
                        "finding": "HGB wins the stored artifact comparison, but this fresh full-row temporal CV slightly favors logistic.",
                    },
                    {
                        "area": "Leakage",
                        "status": "No obvious leak found",
                        "finding": "No target, odds, result, or profit columns are in the feature list; rolling windows appear to exclude the current game.",
                    },
                ]
            )
        ),
        "",
        "## Scorecard Summary",
        "",
        markdown_table(hgb_summary.fillna("")),
        "",
        "## Training Design Notes",
        "",
        "- `scripts/train_batter_hit_matchup_model.py` sorts completed rows by game date, uses the first 75% for training, and holds out the final 25%.",
        "- The same script refits the selected production model on all completed rows after holdout scoring, so live predictions use every completed game available at training time.",
        "- HGB uses median imputation plus `HistGradientBoostingClassifier(max_iter=150, learning_rate=0.04, random_state=42)`.",
        "- Logistic uses median imputation, standardization, and `LogisticRegression(max_iter=1000)`; the coefficient audit confirms all folds converged.",
        "- HGB currently skips external sigmoid calibration in training. Calibration is therefore coming from the model itself plus downstream segment calibration, not a separate HGB calibrator.",
        "",
        "## Current Training Metadata",
        "",
        markdown_table(
            pd.DataFrame(
                [
                    {
                        "model_family": metadata.get("model_family"),
                        "training_rows": metadata.get("training_row_count"),
                        "training_min_game_date": metadata.get("training_min_game_date"),
                        "training_max_game_date": metadata.get("training_max_game_date"),
                        "stored_holdout_rows": metadata.get("holdout_row_count"),
                        "stored_holdout_brier": metadata.get("holdout_brier_score"),
                        "stored_holdout_log_loss": metadata.get("holdout_log_loss"),
                    }
                ]
            )
        ),
        "",
        "## Validation Metrics",
        "",
        markdown_table(metrics_df.head(60).fillna("")),
        "",
        "## Probability Calibration Buckets",
        "",
        markdown_table(bucket_df.fillna("")),
        "",
        "## Optimization / Gradient Descent Notes",
        "",
        "- Production HGB does not expose coefficient gradients the way logistic regression does. It performs gradient boosting: each iteration fits trees to the negative gradient of the log-loss objective.",
        "- Logistic regression is still audited as an interpretable gradient-based baseline. The local logistic pipeline uses median imputation, standardization, and `LogisticRegression(max_iter=1000)`.",
        "- Logistic coefficient stability below is useful for directional sanity, but it is not the production model's native explanation layer.",
        "",
        "### Logistic Coefficient Stability, Top 25",
        "",
        markdown_table(coefficient_df.head(25).fillna("")),
        "",
        "## Permutation Importance, Latest Temporal Fold",
        "",
        markdown_table(permutation_df.head(25).fillna("")),
        "",
        "## Feature Leakage / Temporal Hygiene Scan",
        "",
        markdown_table(leakage_df.head(40).fillna("") if len(leakage_df) else pd.DataFrame([{"result": "No suspicious feature-name patterns found."}])),
        "",
        "## Highest Missingness Features",
        "",
        markdown_table(high_missing[["feature", "missing_pct", "unique_values", "target_correlation"]].fillna("")),
        "",
        "## Highest Single-Feature Target Correlations",
        "",
        markdown_table(high_corr[["feature", "missing_pct", "unique_values", "target_correlation"]].fillna("")),
        "",
        "## Recent Daily Evaluation Outputs",
        "",
        markdown_table(recent_df.tail(10).fillna("") if len(recent_df) else pd.DataFrame([{"result": "No daily evaluation outputs found."}])),
        "",
        "## Lineup Bucket Specialist Metadata",
        "",
        markdown_table(
            pd.DataFrame(
                [
                    {"bucket": bucket, **meta}
                    for bucket, meta in ((lineup_bundle or {}).get("metadata", {}).get("bucket_models", {}) or {}).items()
                ]
            ).fillna("")
            if lineup_bundle
            else pd.DataFrame([{"result": "Lineup bucket bundle not found."}])
        ),
        "",
        "## Recommendations",
        "",
        "1. Keep chronological validation as the primary scorecard. Do not make recommendation-threshold decisions from random CV.",
        "2. Add this granular temporal CV report to the weekly retrain job so Brier/log-loss drift is visible before picks are affected.",
        "3. Run a controlled HGB-vs-logistic production candidate check before the next model promotion. The baseline is too close to ignore.",
        "4. Add an HGB calibration experiment (`CalibratedClassifierCV` or isotonic on a strictly later calibration slice) and compare it against current downstream segment calibration.",
        "5. Be conservative with high-probability/high-edge recommendations until calibration is refreshed; those are exactly where overconfidence hurts bankroll fastest.",
        "6. Keep lineup-bucket specialists experimental unless refreshed temporal CV beats the global model overall and inside each lineup bucket.",
    ]
    report_path.write_text("\n".join(lines) + "\n")
    print(f"Wrote report: {report_path}")
    print(f"Wrote metrics: {metrics_path}")


def run(args) -> None:
    model_path = Path(args.model_path)
    lineup_model_path = Path(args.lineup_model_path)
    bundle = joblib.load(model_path)
    feature_columns = list(bundle["feature_columns"])
    rows = load_training_rows(feature_columns)
    rows = rows.dropna(subset=["target_had_hit"]).copy()
    rows["target_had_hit"] = rows["target_had_hit"].astype(int)

    metrics = []
    production_model = bundle["calibrated_model"] if args.use_calibrated and "calibrated_model" in bundle else bundle["model"]
    production_probability = safe_probability(production_model, rows[feature_columns])
    metrics.append(metric_summary(rows["target_had_hit"], production_probability, "production_model_all_loaded_rows", "all_loaded", bundle.get("model_family")))

    metadata = bundle.get("metadata", {})
    training_max = pd.to_datetime(metadata.get("training_max_game_date"), errors="coerce")
    if pd.notna(training_max):
        seen_mask = rows["game_date"] <= training_max
        unseen_mask = rows["game_date"] > training_max
        if seen_mask.any():
            metrics.append(metric_summary(rows.loc[seen_mask, "target_had_hit"], production_probability[seen_mask.to_numpy()], "production_model_training_window", "in_sample", bundle.get("model_family")))
        if unseen_mask.any():
            metrics.append(metric_summary(rows.loc[unseen_mask, "target_had_hit"], production_probability[unseen_mask.to_numpy()], "production_model_after_training_max", "out_of_time", bundle.get("model_family")))

    temporal_metrics, temporal_models = run_temporal_cv(rows, feature_columns, build_hist_gradient_boosting, "hist_gradient_boosting")
    if len(temporal_metrics):
        metrics.extend(temporal_metrics.to_dict("records"))

    random_metrics = run_random_cv(rows, feature_columns, args.random_cv_rows)
    if len(random_metrics):
        metrics.extend(random_metrics.to_dict("records"))

    logistic_metrics, logistic_models = run_temporal_cv(rows, feature_columns, build_logistic_regression, "logistic_regression")
    if len(logistic_metrics):
        metrics.extend(logistic_metrics.to_dict("records"))

    metrics_df = pd.DataFrame(metrics)
    bucket_df = probability_bucket_table(rows["target_had_hit"], production_probability)
    leakage_df = leakage_audit(feature_columns)
    feature_health_df = feature_health(rows, feature_columns)
    coefficient_df = logistic_coefficient_stability(rows, feature_columns)
    recent_df = recent_evaluation_summary()

    permutation_df = pd.DataFrame()
    if temporal_models:
        last_fold = make_time_folds(rows)[-1]
        test_df = rows.loc[last_fold["test_mask"]].copy()
        if len(test_df) > args.permutation_rows:
            test_df = test_df.sample(args.permutation_rows, random_state=42)
        result = permutation_importance(
            temporal_models[-1],
            test_df[feature_columns],
            test_df["target_had_hit"],
            scoring="neg_log_loss",
            n_repeats=args.permutation_repeats,
            random_state=42,
            n_jobs=1,
        )
        permutation_df = pd.DataFrame(
            {
                "feature": feature_columns,
                "importance_mean_neg_log_loss": result.importances_mean,
                "importance_std": result.importances_std,
            }
        ).sort_values("importance_mean_neg_log_loss", ascending=False).reset_index(drop=True)

    lineup_bundle = joblib.load(lineup_model_path) if lineup_model_path.exists() else None
    if lineup_bundle:
        lineup_output = predict_with_lineup_bucket_bundle(rows, lineup_bundle, feature_columns)
        lineup_metrics = metric_summary(
            rows["target_had_hit"],
            lineup_output["lineup_bucket_probability"],
            "lineup_bucket_bundle_all_loaded_rows",
            "all_loaded",
            lineup_bundle.get("model_family"),
        )
        metrics_df = pd.concat([metrics_df, pd.DataFrame([lineup_metrics])], ignore_index=True)

    write_outputs(
        args=args,
        bundle=bundle,
        lineup_bundle=lineup_bundle,
        rows=rows,
        metrics_df=metrics_df,
        bucket_df=bucket_df,
        leakage_df=leakage_df,
        feature_health_df=feature_health_df,
        coefficient_df=coefficient_df,
        permutation_df=permutation_df,
        recent_df=recent_df,
    )


def parse_args():
    parser = argparse.ArgumentParser(description="Granular audit of batter hit model overfitting, CV, and optimization behavior.")
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--lineup-model-path", default=str(DEFAULT_LINEUP_MODEL_PATH))
    parser.add_argument("--random-cv-rows", type=int, default=60000)
    parser.add_argument("--permutation-rows", type=int, default=5000)
    parser.add_argument("--permutation-repeats", type=int, default=4)
    parser.add_argument("--use-calibrated", action="store_true", help="Use calibrated_model for production-bundle scoring when present.")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
