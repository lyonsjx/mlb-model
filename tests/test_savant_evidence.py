import unittest

import pandas as pd

from webapp.backend.main import savant_percentage_rate


class SavantEvidenceTest(unittest.TestCase):
    def test_barrel_rate_prefers_batted_ball_rate_over_pa_rate(self):
        source_df = pd.DataFrame(
            [
                {
                    "barrel_batted_rate": 9.7,
                    "brl_percent": 5.7,
                    "brl_pa": 5.7,
                    "barrels": 3,
                    "attempts": 31,
                }
            ]
        )

        result = savant_percentage_rate(
            source_df,
            ["barrel_batted_rate", "brl_percent"],
            "barrels",
            "attempts",
        )

        self.assertAlmostEqual(result.iloc[0], 0.097)

    def test_barrel_rate_falls_back_to_barrels_per_batted_ball(self):
        source_df = pd.DataFrame(
            [
                {
                    "brl_pa": 5.7,
                    "barrels": 3,
                    "attempts": 31,
                }
            ]
        )

        result = savant_percentage_rate(
            source_df,
            ["barrel_batted_rate", "brl_percent"],
            "barrels",
            "attempts",
        )

        self.assertAlmostEqual(result.iloc[0], 3 / 31)


if __name__ == "__main__":
    unittest.main()
