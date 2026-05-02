from pathlib import Path
import unittest

import pandas as pd

from webapp.backend import main as api


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"


class ProjectSmokeTest(unittest.TestCase):
    def test_api_health_uses_expected_project_root(self):
        payload = api.health()

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["project_root"], str(PROJECT_ROOT))

    def test_latest_report_files_exist(self):
        required_files = [
            "latest_batter_hit_predictions_with_odds.csv",
            "latest_recommended_batter_hit_picks.csv",
            "latest_daily_batter_hit_card.md",
            "latest_sgo_odds_quality.md",
            "latest_batter_hit_calibration_report.md",
        ]

        for file_name in required_files:
            with self.subTest(file_name=file_name):
                path = REPORTS_DIR / file_name
                self.assertTrue(path.exists(), f"Missing latest report: {path}")
                self.assertGreater(path.stat().st_size, 0, f"Empty latest report: {path}")

    def test_latest_recommended_picks_schema(self):
        picks_path = REPORTS_DIR / "latest_recommended_batter_hit_picks.csv"
        picks_df = pd.read_csv(picks_path)
        required_columns = {
            "game_date",
            "batter_name",
            "team",
            "opponent",
            "sportsbook",
            "american_odds",
            "calibrated_hit_probability_pct",
            "model_edge_pct",
        }

        self.assertTrue(required_columns.issubset(picks_df.columns))

    def test_rebuild_creates_prediction_dependency_tables(self):
        rebuild_script = PROJECT_ROOT / "scripts" / "rebuild_derived_tables.py"
        script_text = rebuild_script.read_text()

        self.assertIn("scripts/create_batter_hit_matchup_training.py", script_text)
        self.assertIn("scripts/create_batter_pitcher_split_features.py", script_text)

    def test_dashboard_endpoint_functions_load_latest_artifacts(self):
        overview = api.overview()
        recommended = api.recommended_picks()
        file_status = api.file_status()
        report = api.report_markdown("recommended-picks")

        self.assertIn("recommended_picks_count", overview)
        self.assertIn("rows", recommended)
        self.assertIsInstance(recommended["rows"], list)
        self.assertIn("files", file_status)
        self.assertIn("markdown", report)
        self.assertGreater(len(report["markdown"]), 0)


if __name__ == "__main__":
    unittest.main()
