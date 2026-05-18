from __future__ import annotations

import argparse
from pathlib import Path
import sys

import joblib

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from backend.model_artifacts import persist_lineup_bucket_model_artifact
from scripts.lineup_bucket_models import DEFAULT_LINEUP_BUCKET_MODEL_PATH, train_lineup_bucket_bundle
from scripts.model_lab_utils import DEFAULT_MODEL_PATH, load_training_rows


def run(args) -> None:
    source_bundle = joblib.load(args.source_model_path)
    feature_columns = source_bundle["feature_columns"]
    training_rows = load_training_rows(feature_columns)

    bundle = train_lineup_bucket_bundle(
        training_rows=training_rows,
        feature_columns=feature_columns,
        model_family=args.model_family,
        min_train_rows=args.min_train_rows,
        calibration_method=args.calibration_method,
    )

    output_path = Path(args.output_path)
    if not output_path.is_absolute():
        output_path = PROJECT_ROOT / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output_path)
    artifact_result = persist_lineup_bucket_model_artifact(output_path)

    metadata = bundle["metadata"]
    print(f"Saved lineup bucket model bundle: {output_path}")
    print(f"Persisted durable artifact: {artifact_result['artifact_key']} ({artifact_result['size_bytes']} bytes)")
    print(f"Training rows: {metadata['training_row_count']}")
    print(f"Date range: {metadata['training_min_game_date']} to {metadata['training_max_game_date']}")
    for bucket, bucket_metadata in metadata["bucket_models"].items():
        status = "trained" if bucket_metadata["trained"] else "fallback"
        print(f"{bucket}: {status} on {bucket_metadata['training_rows']} rows")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--output-path", default=str(DEFAULT_LINEUP_BUCKET_MODEL_PATH))
    parser.add_argument("--model-family", choices=["logistic_regression", "hist_gradient_boosting"], default="logistic_regression")
    parser.add_argument(
        "--calibration-method",
        choices=["isotonic", "sigmoid", "none"],
        default="isotonic",
        help=(
            "Probability calibration applied to each bucket model. "
            "Defaults to isotonic to match the production matchup trainer."
        ),
    )
    parser.add_argument("--min-train-rows", type=int, default=1000)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
