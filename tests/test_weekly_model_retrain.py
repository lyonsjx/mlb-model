from datetime import date
from pathlib import Path
import subprocess
from unittest.mock import patch
import tempfile
import unittest

import joblib

from scripts import run_weekly_model_retrain as weekly


class WeeklyModelRetrainTest(unittest.TestCase):
    def status(self, new_rows=1200):
        return weekly.TrainingStatus(
            total_rows=10000,
            first_game_date="2025-03-18",
            latest_game_date="2026-05-03",
            distinct_game_dates=200,
            new_rows_since_model=new_rows,
            new_dates_since_model=3,
        )

    def test_monday_with_enough_new_rows_runs(self):
        should_run, reason = weekly.should_retrain(
            date(2026, 5, 4),
            False,
            self.status(new_rows=1200),
            min_new_rows=1000,
        )

        self.assertTrue(should_run)
        self.assertIn("1200", reason)

    def test_non_monday_skips_without_force(self):
        should_run, reason = weekly.should_retrain(
            date(2026, 5, 5),
            False,
            self.status(new_rows=5000),
            min_new_rows=1000,
        )

        self.assertFalse(should_run)
        self.assertIn("Mondays", reason)

    def test_monday_skips_when_not_enough_new_rows(self):
        should_run, reason = weekly.should_retrain(
            date(2026, 5, 4),
            False,
            self.status(new_rows=999),
            min_new_rows=1000,
        )

        self.assertFalse(should_run)
        self.assertIn("999", reason)

    def test_force_runs_even_without_new_rows(self):
        should_run, reason = weekly.should_retrain(
            date(2026, 5, 5),
            True,
            self.status(new_rows=0),
            min_new_rows=1000,
        )

        self.assertTrue(should_run)
        self.assertIn("force", reason.lower())

    def test_post_retrain_reports_include_portfolio_tuning_before_artifact_sync(self):
        commands = weekly.post_retrain_report_commands("hist_gradient_boosting")
        scripts = [script_path for _, script_path, _ in commands]

        self.assertIn("scripts/tune_portfolio_rules.py", scripts)
        self.assertLess(
            scripts.index("scripts/backtest_model_market_blends.py"),
            scripts.index("scripts/tune_portfolio_rules.py"),
        )
        self.assertLess(
            scripts.index("scripts/tune_portfolio_rules.py"),
            scripts.index("scripts/create_model_quality_audit.py"),
        )
        self.assertNotIn("scripts/sync_dashboard_artifacts.py", scripts)

    def test_post_retrain_strategy_tuners_use_pregame_odds(self):
        commands = weekly.post_retrain_report_commands("hist_gradient_boosting")
        command_args = {script_path: script_args for _, script_path, script_args in commands}

        self.assertNotIn("--include-live-odds", command_args["scripts/tune_portfolio_rules.py"])
        self.assertNotIn("--include-live-odds", command_args["scripts/tune_dynamic_recommendation_gates.py"])

    def test_load_model_metadata_handles_missing_or_legacy_model(self):
        self.assertEqual(weekly.load_model_metadata(Path("/tmp/not-a-real-model.joblib")), {})

        with tempfile.TemporaryDirectory() as tmp_dir:
            model_path = Path(tmp_dir) / "model.joblib"
            joblib.dump({"model": object()}, model_path)

            self.assertEqual(weekly.load_model_metadata(model_path), {})

            joblib.dump({"metadata": {"training_max_game_date": "2026-05-03"}}, model_path)

            self.assertEqual(
                weekly.model_training_max_date(weekly.load_model_metadata(model_path)),
                "2026-05-03",
            )

    def test_post_report_failure_does_not_restore_model_backup(self):
        calls = []

        def fake_run_python_script(script_path, args=None):
            calls.append(script_path)
            if script_path == "scripts/backtest_model_market_blends.py":
                raise subprocess.CalledProcessError(
                    1,
                    ["python", script_path, *(args or [])],
                    output="",
                    stderr="backtest crashed",
                )
            return subprocess.CompletedProcess([script_path, *(args or [])], 0, "ok", "")

        with patch("sys.argv", ["run_weekly_model_retrain.py", "--today", "2026-05-18", "--force", "--skip-derived-rebuild"]), \
            patch.object(weekly, "read_training_status", return_value=self.status(new_rows=1500)), \
            patch.object(weekly, "load_model_metadata", return_value={"training_max_game_date": "2026-05-06"}), \
            patch.object(weekly, "backup_model", return_value=Path("/tmp/model-backup.joblib")), \
            patch.object(weekly, "run_python_script", side_effect=fake_run_python_script), \
            patch.object(weekly, "restore_model_backup") as restore_model_backup, \
            patch.object(weekly, "write_report") as write_report:
            exit_code = weekly.main()

        self.assertEqual(exit_code, 0)
        restore_model_backup.assert_not_called()
        self.assertIn("scripts/train_batter_hit_matchup_model.py", calls)
        self.assertIn("scripts/train_lineup_bucket_models.py", calls)
        self.assertIn("scripts/backtest_model_market_blends.py", calls)

        final_report_kwargs = write_report.call_args.kwargs
        self.assertEqual(final_report_kwargs["status_label"], "partial_success")
        self.assertEqual(len(final_report_kwargs["post_report_failures"]), 1)
        self.assertEqual(final_report_kwargs["post_report_failures"][0][0], "Model-market blend backtest")


if __name__ == "__main__":
    unittest.main()
