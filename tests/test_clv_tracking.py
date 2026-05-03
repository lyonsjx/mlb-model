import unittest

import pandas as pd

from webapp.backend.main import (
    american_odds_to_implied_probability_pct,
    build_bet_clv_rows,
    summarize_clv_group,
    summarize_clv_rows,
)


class ClvTrackingTest(unittest.TestCase):
    def test_american_odds_to_implied_probability_pct(self):
        self.assertAlmostEqual(american_odds_to_implied_probability_pct(100), 50.0)
        self.assertAlmostEqual(american_odds_to_implied_probability_pct(150), 40.0)
        self.assertAlmostEqual(american_odds_to_implied_probability_pct(-150), 60.0)
        self.assertIsNone(american_odds_to_implied_probability_pct(0))

    def test_build_bet_clv_rows_matches_latest_edge_odds(self):
        bet_log_df = pd.DataFrame(
            [
                {
                    "bet_date": "2026-05-03",
                    "game_date": "2026-05-03",
                    "batter_id": "123",
                    "batter_name": "Test Batter",
                    "team": "BOS",
                    "opponent": "NYY",
                    "sportsbook": "fanduel",
                    "market": "over_hits",
                    "line": 0.5,
                    "american_odds": 100,
                    "stake_units": 1,
                    "stake_dollars": 10,
                    "status": "Pending",
                    "result": "Pending",
                    "profit_loss_dollars": 0,
                    "strategy_mode": "selective",
                    "notes": "",
                }
            ]
        )
        edge_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "123",
                    "batter_name": "Test Batter",
                    "team": "BOS",
                    "sportsbook": "fanduel",
                    "market": "over_hits",
                    "line": 0.5,
                    "american_odds": -125,
                    "sportsbook_implied_probability_pct": 55.5556,
                }
            ]
        )

        clv_df = build_bet_clv_rows(bet_log_df, edge_df)

        self.assertTrue(clv_df.iloc[0]["clv_matched"])
        self.assertEqual(clv_df.iloc[0]["clv_status"], "Beat market")
        self.assertAlmostEqual(clv_df.iloc[0]["opening_implied_probability_pct"], 50.0)
        self.assertAlmostEqual(clv_df.iloc[0]["clv_implied_probability_pct"], 5.5556)

    def test_clv_summary_groups_by_strategy(self):
        clv_df = pd.DataFrame(
            [
                {
                    "strategy_mode": "selective",
                    "clv_matched": True,
                    "positive_clv_for_over": True,
                    "clv_implied_probability_pct": 4.0,
                },
                {
                    "strategy_mode": "selective",
                    "clv_matched": True,
                    "positive_clv_for_over": False,
                    "clv_implied_probability_pct": -1.0,
                },
                {
                    "strategy_mode": "manual",
                    "clv_matched": False,
                    "positive_clv_for_over": False,
                    "clv_implied_probability_pct": None,
                },
            ]
        )

        summary = summarize_clv_rows(clv_df)
        grouped = summarize_clv_group(clv_df, "strategy_mode")

        self.assertEqual(summary["matched_bets"], 2)
        self.assertEqual(summary["positive_clv_bets"], 1)
        self.assertAlmostEqual(summary["positive_clv_rate_pct"], 50.0)
        self.assertEqual(grouped[0]["group"], "selective")
        self.assertAlmostEqual(grouped[0]["avg_clv_implied_probability_pct"], 1.5)


if __name__ == "__main__":
    unittest.main()
