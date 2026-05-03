import unittest

import pandas as pd

from scripts.backtest_historical_betting_strategies import apply_strategy_filters
from scripts.create_closing_line_value_report import build_clv_rows
from scripts.model_lab_utils import best_edge_rows, kelly_fraction


class ModelLabUtilsTest(unittest.TestCase):
    def test_best_edge_rows_keeps_best_price_per_batter_game(self):
        df = pd.DataFrame(
            {
                "game_date": pd.to_datetime(["2026-05-01", "2026-05-01"]),
                "game_pk": [1, 1],
                "batter_id": [10, 10],
                "join_batter_name": ["test hitter", "test hitter"],
                "join_team": ["TOR", "TOR"],
                "join_opponent": ["NYY", "NYY"],
                "market": ["over_hits", "over_hits"],
                "line": [0.5, 0.5],
                "blended_probability": [0.62, 0.62],
                "market_probability": [0.55, 0.50],
                "sportsbook": ["worse", "better"],
            }
        )

        rows = best_edge_rows(df)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.iloc[0]["sportsbook"], "better")
        self.assertAlmostEqual(rows.iloc[0]["_strategy_edge_pct"], 12.0)

    def test_strategy_filters_use_edge_probability_implied_and_odds(self):
        df = pd.DataFrame(
            {
                "_strategy_edge_pct": [4, 4, 2, 5],
                "_strategy_probability": [0.56, 0.54, 0.60, 0.58],
                "market_probability": [0.52, 0.50, 0.58, 0.70],
                "american_odds": [-120, -120, -120, -260],
            }
        )

        rows = apply_strategy_filters(
            df,
            min_edge=3,
            min_probability=55,
            max_implied=65,
            min_american_odds=-200,
        )

        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows.iloc[0]["_strategy_probability"], 0.56)

    def test_kelly_fraction_caps_and_never_returns_negative(self):
        self.assertEqual(kelly_fraction(0.40, -150), 0)
        self.assertGreater(kelly_fraction(0.70, -120), 0)
        self.assertLessEqual(kelly_fraction(0.90, 200, cap=0.01), 0.01)

    def test_clv_rows_compare_opening_and_closing_implied(self):
        snapshots = pd.DataFrame(
            {
                "game_date": ["2026-05-01", "2026-05-01"],
                "event_id": ["event-1", "event-1"],
                "sgo_player_id": ["player-1", "player-1"],
                "batter_name": ["Test Hitter", "Test Hitter"],
                "sportsbook": ["book", "book"],
                "market": ["over_hits", "over_hits"],
                "line": [0.5, 0.5],
                "team": ["TOR", "TOR"],
                "american_odds": [-110, -130],
                "sportsbook_implied_probability_pct": [52.4, 56.5],
                "sort_time": pd.to_datetime(["2026-05-01T12:00:00Z", "2026-05-01T18:00:00Z"]),
            }
        )

        rows = build_clv_rows(snapshots)

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows.iloc[0]["positive_clv_for_over"])
        self.assertAlmostEqual(rows.iloc[0]["clv_implied_probability_pct"], 4.1)


if __name__ == "__main__":
    unittest.main()
