import unittest

import pandas as pd

from scripts.create_loss_attribution_report import add_segments


class LossAttributionTest(unittest.TestCase):
    def test_add_segments_backfills_probability_and_home_away(self):
        rows = pd.DataFrame(
            [
                {
                    "unit_profit": 1,
                    "actual_hit": 1,
                    "model_edge_pct": 3.1,
                    "american_odds": -130,
                    "sportsbook_implied_probability_pct": 56.5,
                    "calibrated_hit_probability_pct": 64.2,
                    "team": "TOR",
                    "join_home_team": "TOR",
                    "join_away_team": "BOS",
                },
                {
                    "unit_profit": -1,
                    "actual_hit": 0,
                    "model_edge_pct": 2.0,
                    "american_odds": -105,
                    "sportsbook_implied_probability_pct": 51.2,
                    "model_probability": 0.721,
                    "team": "BOS",
                    "join_home_team": "TOR",
                    "join_away_team": "BOS",
                },
            ]
        )

        output = add_segments(rows)

        self.assertEqual(output["probability_bucket"].tolist(), ["60-65", "70-75"])
        self.assertEqual(output["home_away"].tolist(), ["home", "away"])


if __name__ == "__main__":
    unittest.main()
