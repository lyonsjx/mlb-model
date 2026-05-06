import unittest
from pathlib import Path

import pandas as pd

from webapp.backend.main import savant_percentage_rate


PROJECT_ROOT = Path(__file__).resolve().parents[1]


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

    def test_model_feature_sql_uses_statcast_barrel_flag(self):
        feature_builders = [
            PROJECT_ROOT / "scripts/create_batter_rolling_features.py",
            PROJECT_ROOT / "scripts/create_pitcher_rolling_features.py",
            PROJECT_ROOT / "scripts/create_batter_pitcher_split_features.py",
        ]

        for path in feature_builders:
            with self.subTest(path=path.name):
                source = path.read_text()
                self.assertIn("launch_speed_angle = 6", source)
                self.assertNotIn("BETWEEN 26 AND 30", source)

    def test_training_sql_uses_starter_matchup_handedness(self):
        training_source = (PROJECT_ROOT / "scripts/create_batter_hit_matchup_training.py").read_text()
        split_source = (PROJECT_ROOT / "scripts/create_batter_pitcher_split_features.py").read_text()

        self.assertIn("batter_starting_pitcher_stand", training_source)
        self.assertIn("matchup_batter_stand", training_source)
        self.assertIn("gbo.batting_order IS NOT NULL", training_source)
        self.assertIn("m.matchup_batter_stand = b.batter_stand", split_source)
        self.assertIn("m.matchup_batter_stand = p.batter_stand", split_source)

    def test_expected_stats_are_not_raw_batted_ball_averages(self):
        sources = [
            PROJECT_ROOT / "scripts/create_batter_rolling_features.py",
            PROJECT_ROOT / "scripts/create_pitcher_rolling_features.py",
            PROJECT_ROOT / "scripts/create_batter_pitcher_split_features.py",
            PROJECT_ROOT / "webapp/backend/main.py",
        ]

        for path in sources:
            with self.subTest(path=path.name):
                source = path.read_text()
                self.assertNotIn("AVG(estimated_ba_using_speedangle)", source)
                self.assertNotIn("AVG(estimated_slg_using_speedangle)", source)
                self.assertNotIn("AVG(estimated_woba_using_speedangle)", source)

    def test_live_evidence_recent_pitcher_stats_are_weighted(self):
        backend_source = (PROJECT_ROOT / "webapp/backend/main.py").read_text()

        self.assertNotIn("AVG(CASE WHEN recent_order <= 3 THEN game_xba_allowed", backend_source)
        self.assertNotIn("COUNT(launch_speed_angle)", backend_source)
        self.assertIn("game_xba_allowed * game_xstat_at_bats_allowed", backend_source)
        self.assertIn("game_barrels_allowed ELSE 0 END)::numeric", backend_source)


if __name__ == "__main__":
    unittest.main()
