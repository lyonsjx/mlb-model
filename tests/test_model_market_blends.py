import unittest

import pandas as pd

from scripts.backtest_model_market_blends import (
    best_edge_rows,
    blend_probability,
    optimize_blend_weight,
    prepare_backtest_rows,
    summarize_betting_strategy,
)


class ModelMarketBlendTest(unittest.TestCase):
    def test_blend_probability_uses_model_weight(self):
        model = pd.Series([0.7])
        market = pd.Series([0.5])

        self.assertAlmostEqual(blend_probability(model, market, 0.25).iloc[0], 0.55)
        self.assertAlmostEqual(blend_probability(model, market, 1.0).iloc[0], 0.70)

    def test_prepare_backtest_rows_derives_probabilities(self):
        df = pd.DataFrame(
            {
                "evaluation_date": ["2026-05-01"],
                "actual_hit": [1],
                "unit_profit": [1.2],
                "calibrated_hit_probability_pct": [62],
                "sportsbook_implied_probability_pct": [55],
            }
        )

        rows = prepare_backtest_rows(df)

        self.assertAlmostEqual(rows.iloc[0]["model_probability"], 0.62)
        self.assertAlmostEqual(rows.iloc[0]["market_probability"], 0.55)

    def test_optimize_blend_weight_can_choose_market(self):
        train_df = pd.DataFrame(
            {
                "actual_hit": [1, 0, 1, 0],
                "model_probability": [0.1, 0.9, 0.2, 0.8],
                "market_probability": [0.9, 0.1, 0.8, 0.2],
            }
        )

        self.assertEqual(optimize_blend_weight(train_df, weights=[0.0, 0.5, 1.0]), 0.0)

    def test_best_edge_rows_keeps_best_book_per_batter(self):
        df = pd.DataFrame(
            {
                "evaluation_date": pd.to_datetime(["2026-05-01", "2026-05-01"]),
                "game_date": ["2026-05-01", "2026-05-01"],
                "join_batter_id": ["1", "1"],
                "join_batter_name": ["test hitter", "test hitter"],
                "join_team": ["TOR", "TOR"],
                "join_opponent": ["NYY", "NYY"],
                "join_market": ["over_hits", "over_hits"],
                "join_line": [0.5, 0.5],
                "model_probability": [0.65, 0.65],
                "market_probability": [0.55, 0.50],
            }
        )

        rows = best_edge_rows(df, "model_probability")

        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows.iloc[0]["_strategy_edge_pct"], 15.0)

    def test_summarize_betting_strategy_uses_edge_threshold(self):
        df = pd.DataFrame(
            {
                "evaluation_date": pd.to_datetime(["2026-05-01", "2026-05-01"]),
                "game_date": ["2026-05-01", "2026-05-01"],
                "join_batter_id": ["1", "2"],
                "join_batter_name": ["one", "two"],
                "join_team": ["TOR", "BOS"],
                "join_opponent": ["NYY", "BAL"],
                "join_market": ["over_hits", "over_hits"],
                "join_line": [0.5, 0.5],
                "actual_hit": [1, 0],
                "unit_profit": [1.0, -1.0],
                "model_probability": [0.65, 0.54],
                "market_probability": [0.55, 0.52],
            }
        )

        summary = summarize_betting_strategy(df, "model_probability", "model", 3)

        self.assertEqual(summary["rows"], 1)
        self.assertEqual(summary["unit_profit"], 1.0)


if __name__ == "__main__":
    unittest.main()
