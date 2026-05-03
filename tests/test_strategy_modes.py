import unittest

import pandas as pd

from webapp.backend.main import build_recommendation_candidate_df, strategy_thresholds


class StrategyModeTest(unittest.TestCase):
    def test_selective_strategy_uses_backtest_thresholds(self):
        thresholds = strategy_thresholds({"strategy_mode": "selective"})

        self.assertEqual(thresholds["min_edge_pct"], 12.0)
        self.assertEqual(thresholds["min_probability_pct"], 65.0)
        self.assertEqual(thresholds["max_implied_probability_pct"], 58.0)

    def test_strategy_filter_applies_edge_probability_and_implied_cap(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Keep",
                    "model_edge_pct": 12.5,
                    "blended_hit_probability_pct": 66.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Chalky",
                    "model_edge_pct": 12.5,
                    "blended_hit_probability_pct": 66.0,
                    "sportsbook_implied_probability_pct": 61.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Low Probability",
                    "model_edge_pct": 12.5,
                    "blended_hit_probability_pct": 64.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = build_recommendation_candidate_df(source_df, {"strategy_mode": "selective"})

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Keep"])


if __name__ == "__main__":
    unittest.main()
