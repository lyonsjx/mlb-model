import unittest

import pandas as pd

from scripts.compare_lineup_bucket_models import add_lineup_bucket, summarize_scored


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


if __name__ == "__main__":
    unittest.main()
