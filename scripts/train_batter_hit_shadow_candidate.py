from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import argparse
import sys

import joblib
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.project_paths import (
    PRODUCTION_BATTER_HIT_MODEL_PATH,
    REPORTS_PATH,
    SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH,
)
from scripts.model_lab_utils import load_training_rows


def build_logistic_candidate() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )


def markdown_summary(metadata: dict) -> str:
    return "\n".join(
        [
            "# Batter Hit Shadow Candidate Training",
            "",
            "Trains the logistic candidate selected by the model candidate check as a shadow-only scorer.",
            "",
            "## Candidate",
            "",
            f"- Name: **{metadata['candidate_name']}**",
            f"- Model family: **{metadata['model_family']}**",
            f"- Training rows: **{metadata['training_row_count']:,}**",
            f"- Training date range: **{metadata['training_min_game_date']} to {metadata['training_max_game_date']}**",
            f"- Feature count: **{metadata['feature_count']:,}**",
            f"- Source production model: `{metadata['source_production_model_path']}`",
            f"- Saved model: `{metadata['output_model_path']}`",
            "",
            "## Safety",
            "",
            "This artifact is not used for production recommendations unless the daily pipeline is explicitly run with shadow candidate scoring enabled. Production pick gates remain unchanged.",
            "",
        ]
    )


def train_shadow_candidate(production_model_path: Path, output_model_path: Path) -> Path:
    production_bundle = joblib.load(production_model_path)
    feature_columns = production_bundle["feature_columns"]

    training_df = load_training_rows(feature_columns=feature_columns)
    X = training_df[feature_columns]
    y = training_df["target_had_hit"].astype(int)

    model = build_logistic_candidate()
    model.fit(X, y)

    metadata = {
        "candidate_name": "logistic_plain",
        "model_family": "logistic_regression",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "training_row_count": int(len(training_df)),
        "training_min_game_date": str(training_df["game_date"].min().date()),
        "training_max_game_date": str(training_df["game_date"].max().date()),
        "feature_count": int(len(feature_columns)),
        "source_production_model_path": str(production_model_path),
        "output_model_path": str(output_model_path),
    }

    output_model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "candidate_name": metadata["candidate_name"],
            "model": model,
            "feature_columns": feature_columns,
            "target_column": "target_had_hit",
            "model_family": metadata["model_family"],
            "metadata": metadata,
        },
        output_model_path,
    )

    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    dated_report_path = REPORTS_PATH / "shadow_candidate_model_training.md"
    latest_report_path = REPORTS_PATH / "latest_shadow_candidate_model_training.md"
    report_text = markdown_summary(metadata)
    dated_report_path.write_text(report_text, encoding="utf-8")
    latest_report_path.write_text(report_text, encoding="utf-8")

    print(f"Training rows: {len(training_df)}")
    print(f"Training date range: {metadata['training_min_game_date']} to {metadata['training_max_game_date']}")
    print(f"Feature count: {len(feature_columns)}")
    print(f"Saved shadow candidate model to: {output_model_path}")
    print(f"Saved training report to: {dated_report_path}")
    return output_model_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--production-model-path",
        default=str(PRODUCTION_BATTER_HIT_MODEL_PATH),
        help="Production model bundle whose feature columns define the candidate input shape.",
    )
    parser.add_argument(
        "--output-model-path",
        default=str(SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH),
        help="Where to save the trained shadow candidate bundle.",
    )
    args = parser.parse_args()

    train_shadow_candidate(
        production_model_path=Path(args.production_model_path),
        output_model_path=Path(args.output_model_path),
    )
