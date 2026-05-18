from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LINEUP_BUCKET_MODEL_PATH = PROJECT_ROOT / "models" / "batter_hit_lineup_bucket_specialists.joblib"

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


def build_estimator(
    model_family: str = "logistic_regression",
    calibration_method: str = "isotonic",
):
    """
    Construct a fresh per-bucket estimator. For HGB, wraps the base classifier
    in CalibratedClassifierCV when calibration_method is isotonic/sigmoid so
    the same calibration policy applies to both families. calibration_method
    defaults to isotonic (matches scripts/train_batter_hit_matchup_model.py).
    """
    if model_family == "hist_gradient_boosting":
        base = Pipeline(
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
        if calibration_method == "none":
            return base
        return CalibratedClassifierCV(
            estimator=base, method=calibration_method, cv=5
        )

    base = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )
    if calibration_method == "none":
        return base
    return CalibratedClassifierCV(
        estimator=base, method=calibration_method, cv=5
    )


def train_lineup_bucket_bundle(
    training_rows: pd.DataFrame,
    feature_columns: list[str],
    target_column: str = "target_had_hit",
    model_family: str = "logistic_regression",
    min_train_rows: int = 1000,
    calibration_method: str = "isotonic",
) -> dict:
    rows = add_lineup_bucket(training_rows)

    global_model = build_estimator(model_family, calibration_method)
    global_model.fit(rows[feature_columns], rows[target_column])

    bucket_models = {}
    bucket_metadata = {}
    for bucket in LINEUP_BUCKETS:
        bucket_rows = rows[rows["lineup_bucket"] == bucket].copy()
        if len(bucket_rows) < min_train_rows or bucket_rows[target_column].nunique() < 2:
            bucket_metadata[bucket] = {
                "trained": False,
                "training_rows": int(len(bucket_rows)),
                "reason": "insufficient rows or target variety",
            }
            continue

        model = build_estimator(model_family, calibration_method)
        model.fit(bucket_rows[feature_columns], bucket_rows[target_column])
        bucket_models[bucket] = model
        bucket_metadata[bucket] = {
            "trained": True,
            "training_rows": int(len(bucket_rows)),
            "hit_rate": float(bucket_rows[target_column].mean()),
        }

    metadata = {
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_type": "lineup_bucket_specialists",
        "model_family": model_family,
        "calibration_method": calibration_method,
        "training_row_count": int(len(rows)),
        "training_min_game_date": str(rows["game_date"].min()) if "game_date" in rows else None,
        "training_max_game_date": str(rows["game_date"].max()) if "game_date" in rows else None,
        "min_train_rows": int(min_train_rows),
        "bucket_models": bucket_metadata,
    }

    return {
        "model_type": "lineup_bucket_specialists",
        "model_family": model_family,
        "global_model": global_model,
        "bucket_models": bucket_models,
        "feature_columns": feature_columns,
        "target_column": target_column,
        "metadata": metadata,
    }


def predict_with_lineup_bucket_bundle(df: pd.DataFrame, bundle: dict, feature_columns: list[str] | None = None) -> pd.DataFrame:
    rows = add_lineup_bucket(df)
    feature_columns = feature_columns or bundle["feature_columns"]
    global_model = bundle["global_model"]
    bucket_models = bundle.get("bucket_models", {})

    output = pd.DataFrame(index=rows.index)
    output["lineup_bucket"] = rows["lineup_bucket"]
    output["lineup_bucket_model_used"] = "global_fallback"
    output["lineup_bucket_probability"] = global_model.predict_proba(rows[feature_columns])[:, 1]

    for bucket, model in bucket_models.items():
        mask = rows["lineup_bucket"] == bucket
        if not mask.any():
            continue
        output.loc[mask, "lineup_bucket_probability"] = model.predict_proba(rows.loc[mask, feature_columns])[:, 1]
        output.loc[mask, "lineup_bucket_model_used"] = bucket

    return output
