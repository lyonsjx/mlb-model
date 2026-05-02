import unittest

import pandas as pd

from scripts.create_model_quality_audit import (
    best_price_rows,
    mark_recommended_rows,
    summarize_rows,
)


class ModelQualityAuditTest(unittest.TestCase):
    def test_mark_recommended_rows_matches_saved_pick_keys(self):
        evaluation_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-01",
                    "join_batter_id": "123",
                    "join_batter_name": "test batter",
                    "join_team": "BOS",
                    "join_opponent": "NYY",
                    "join_sportsbook": "betmgm",
                    "join_market": "over_hits",
                    "join_line": 0.5,
                },
                {
                    "game_date": "2026-05-01",
                    "join_batter_id": "456",
                    "join_batter_name": "other batter",
                    "join_team": "BOS",
                    "join_opponent": "NYY",
                    "join_sportsbook": "betmgm",
                    "join_market": "over_hits",
                    "join_line": 0.5,
                },
            ]
        )
        recommended_df = evaluation_df.iloc[[0]].copy()

        marked_df = mark_recommended_rows(evaluation_df, recommended_df)

        self.assertTrue(marked_df.iloc[0]["is_recommended_pick"])
        self.assertFalse(marked_df.iloc[1]["is_recommended_pick"])

    def test_best_price_rows_keeps_highest_edge_per_batter_market(self):
        df = pd.DataFrame(
            [
                {
                    "evaluation_date": "2026-05-01",
                    "game_date": "2026-05-01",
                    "join_batter_id": "123",
                    "join_batter_name": "test batter",
                    "join_team": "BOS",
                    "join_opponent": "NYY",
                    "join_market": "over_hits",
                    "join_line": 0.5,
                    "sportsbook": "book_a",
                    "model_edge_pct": 3.0,
                },
                {
                    "evaluation_date": "2026-05-01",
                    "game_date": "2026-05-01",
                    "join_batter_id": "123",
                    "join_batter_name": "test batter",
                    "join_team": "BOS",
                    "join_opponent": "NYY",
                    "join_market": "over_hits",
                    "join_line": 0.5,
                    "sportsbook": "book_b",
                    "model_edge_pct": 6.0,
                },
            ]
        )

        best_df = best_price_rows(df)

        self.assertEqual(len(best_df), 1)
        self.assertEqual(best_df.iloc[0]["sportsbook"], "book_b")

    def test_summarize_rows_reports_calibration_error_and_roi(self):
        df = pd.DataFrame(
            [
                {
                    "actual_hit": 1,
                    "model_probability": 0.6,
                    "sportsbook_implied_probability_pct": 52,
                    "model_edge_pct": 8,
                    "unit_profit": 0.9,
                },
                {
                    "actual_hit": 0,
                    "model_probability": 0.6,
                    "sportsbook_implied_probability_pct": 52,
                    "model_edge_pct": 8,
                    "unit_profit": -1,
                },
            ]
        )

        summary = summarize_rows(df, "sample")

        self.assertEqual(summary["rows"], 2)
        self.assertEqual(summary["hit_rate_pct"], 50.0)
        self.assertEqual(summary["calibration_error_pct"], -10.0)
        self.assertEqual(summary["roi_pct"], -5.0)


if __name__ == "__main__":
    unittest.main()
