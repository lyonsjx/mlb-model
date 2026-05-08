from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from scripts.artifact_contracts import ArtifactContract, validate_artifact_contract
from scripts.create_dashboard_stats_audit import audit_stat_columns
from scripts import statcast_math


class PipelineContractsTest(unittest.TestCase):
    def test_statcast_math_uses_batted_ball_denominator_for_barrel_rate(self):
        sql = statcast_math.barrel_rate_sql()

        self.assertIn("launch_speed_angle = 6", sql)
        self.assertIn("COUNT(launch_speed)", sql)
        self.assertNotIn("COUNT(*)", sql)

    def test_artifact_contract_finds_missing_columns_and_duplicates(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "artifact.csv"
            pd.DataFrame(
                [
                    {"game_date": "2026-05-07", "batter_id": 1, "sportsbook": "book", "model_edge_pct": 2.0},
                    {"game_date": "2026-05-07", "batter_id": 1, "sportsbook": "book", "model_edge_pct": 2.0},
                ]
            ).to_csv(path, index=False)

            result = validate_artifact_contract(
                ArtifactContract(
                    name="Test artifact",
                    path=path,
                    required_columns=("game_date", "batter_id", "sportsbook", "model_edge_pct", "american_odds"),
                    duplicate_key_columns=("game_date", "batter_id", "sportsbook"),
                )
            )

        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["missing_columns"], ["american_odds"])
        self.assertEqual(result["duplicate_rows"], 2)

    def test_dashboard_stats_audit_fails_when_barrel_rate_is_all_zero(self):
        df = pd.DataFrame(
            [
                {
                    "batter_season_barrel_rate_before": 0.0,
                    "batter_season_hard_hit_rate_before": 0.42,
                },
                {
                    "batter_season_barrel_rate_before": 0.0,
                    "batter_season_hard_hit_rate_before": 0.37,
                },
            ]
        )

        results = audit_stat_columns(df)
        barrel_result = next(result for result in results if result["column"] == "batter_season_barrel_rate_before")

        self.assertEqual(barrel_result["status"], "fail")
        self.assertIn("all populated values are zero", barrel_result["issue"])


if __name__ == "__main__":
    unittest.main()
