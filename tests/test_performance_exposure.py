import unittest

import pandas as pd

from webapp.backend.main import (
    summarize_game_performance,
    summarize_group_performance,
    summarize_strategy_team_performance,
    summarize_team_game_performance,
)


class PerformanceExposureTest(unittest.TestCase):
    def test_group_performance_includes_pending_exposure(self):
        df = pd.DataFrame(
            [
                {
                    "strategy_mode": "balanced",
                    "status": "Settled",
                    "result": "Win",
                    "stake_dollars": 10,
                    "profit_loss_dollars": 8,
                },
                {
                    "strategy_mode": "balanced",
                    "status": "Pending",
                    "result": "Pending",
                    "stake_dollars": 12,
                    "profit_loss_dollars": 0,
                },
            ]
        )

        rows = summarize_group_performance(df, "strategy_mode")

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["group"], "balanced")
        self.assertEqual(rows[0]["settled_bets"], 1)
        self.assertEqual(rows[0]["pending_bets"], 1)
        self.assertAlmostEqual(rows[0]["pending_exposure_dollars"], 12.0)

    def test_game_and_team_game_exposure_rollups(self):
        df = pd.DataFrame(
            [
                {
                    "bet_date": "2026-05-03",
                    "game_date": "2026-05-03",
                    "team": "BOS",
                    "opponent": "NYY",
                    "status": "Settled",
                    "result": "Win",
                    "stake_dollars": 10,
                    "profit_loss_dollars": 8,
                },
                {
                    "bet_date": "2026-05-03",
                    "game_date": "2026-05-03",
                    "team": "NYY",
                    "opponent": "BOS",
                    "status": "Pending",
                    "result": "Pending",
                    "stake_dollars": 15,
                    "profit_loss_dollars": 0,
                },
            ]
        )

        by_game = summarize_game_performance(df)
        by_team_game = summarize_team_game_performance(df)

        self.assertEqual(len(by_game), 1)
        self.assertEqual(by_game[0]["group"], "2026-05-03 | BOS vs NYY")
        self.assertEqual(by_game[0]["bets"], 2)
        self.assertEqual(by_game[0]["pending_bets"], 1)
        self.assertAlmostEqual(by_game[0]["pending_exposure_dollars"], 15.0)

        self.assertEqual(len(by_team_game), 2)
        self.assertIn("2026-05-03 | BOS vs NYY", [row["group"] for row in by_team_game])
        self.assertIn("2026-05-03 | NYY vs BOS", [row["group"] for row in by_team_game])

    def test_strategy_team_rollup_groups_by_mode_and_team(self):
        df = pd.DataFrame(
            [
                {
                    "strategy_mode": "balanced",
                    "team": "BOS",
                    "opponent": "NYY",
                    "status": "Settled",
                    "result": "Win",
                    "stake_dollars": 10,
                    "profit_loss_dollars": 8,
                },
                {
                    "strategy_mode": "balanced",
                    "team": "BOS",
                    "opponent": "TOR",
                    "status": "Pending",
                    "result": "Pending",
                    "stake_dollars": 5,
                    "profit_loss_dollars": 0,
                },
            ]
        )

        rows = summarize_strategy_team_performance(df)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["group"], "balanced | BOS")
        self.assertEqual(rows[0]["bets"], 2)
        self.assertAlmostEqual(rows[0]["pending_exposure_dollars"], 5.0)


if __name__ == "__main__":
    unittest.main()
