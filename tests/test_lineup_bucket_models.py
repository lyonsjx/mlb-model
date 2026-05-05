import unittest

import numpy as np
import pandas as pd

from scripts.compare_lineup_bucket_models import summarize_scored
from scripts.lineup_bucket_models import add_lineup_bucket, predict_with_lineup_bucket_bundle


class FixedProbabilityModel:
    def __init__(self, probability):
        self.probability = probability

    def predict_proba(self, rows):
        return np.array([[1 - self.probability, self.probability] for _ in range(len(rows))])


class LineupBucketModelsTest(unittest.TestCase):
    def test_add_lineup_bucket_labels_top_middle_bottom_and_unknown(self):
        df = pd.DataFrame({"batting_order": [1, 3, 4, 6, 7, 9, None]})

        output = add_lineup_bucket(df)

        self.assertEqual(
            output["lineup_bucket"].tolist(),
            ["top_1_3", "top_1_3", "middle_4_6", "middle_4_6", "bottom_7_9", "bottom_7_9", "unknown"],
        )

    def test_summarize_scored_includes_accuracy_and_probability_metrics(self):
        scored = pd.DataFrame(
            {
                "target_had_hit": [1, 0, 1, 0],
                "probability": [0.8, 0.4, 0.7, 0.2],
            }
        )

        summary = summarize_scored(scored, "test_model")

        self.assertEqual(summary["model_name"], "test_model")
        self.assertEqual(summary["rows"], 4)
        self.assertEqual(summary["accuracy"], 1.0)
        self.assertLess(summary["brier_score"], 0.2)

    def test_predict_with_lineup_bucket_bundle_uses_bucket_model_with_global_fallback(self):
        df = pd.DataFrame(
            {
                "batting_order": [1, 5, None],
                "feature": [10, 20, 30],
            }
        )
        bundle = {
            "global_model": FixedProbabilityModel(0.40),
            "bucket_models": {
                "top_1_3": FixedProbabilityModel(0.70),
                "middle_4_6": FixedProbabilityModel(0.60),
            },
            "feature_columns": ["feature"],
        }

        output = predict_with_lineup_bucket_bundle(df, bundle)

        self.assertEqual(output["lineup_bucket_model_used"].tolist(), ["top_1_3", "middle_4_6", "global_fallback"])
        self.assertEqual(output["lineup_bucket_probability"].tolist(), [0.70, 0.60, 0.40])


if __name__ == "__main__":
    unittest.main()
