import sys
import unittest

from scripts import run_daily_update


class DailyUpdateWorkflowTest(unittest.TestCase):
    def test_optional_report_steps_refresh_model_guardrails(self):
        step_scripts = [script_args[0] for _, script_args in run_daily_update.optional_report_steps()]

        self.assertIn("scripts/create_high_confidence_calibration_report.py", step_scripts)
        self.assertIn("scripts/tune_recommendation_thresholds.py", step_scripts)
        self.assertIn("scripts/tune_dynamic_recommendation_gates.py", step_scripts)
        self.assertIn("scripts/tune_portfolio_rules.py", step_scripts)
        self.assertIn("scripts/create_loss_attribution_report.py", step_scripts)
        self.assertIn("scripts/create_model_quality_audit.py", step_scripts)
        self.assertLess(
            step_scripts.index("scripts/tune_dynamic_recommendation_gates.py"),
            step_scripts.index("scripts/tune_portfolio_rules.py"),
        )
        self.assertLess(
            step_scripts.index("scripts/tune_portfolio_rules.py"),
            step_scripts.index("scripts/create_model_quality_audit.py"),
        )

    def test_guardrail_tuning_uses_pregame_odds_only(self):
        guardrail_scripts = {
            "scripts/create_high_confidence_calibration_report.py",
            "scripts/tune_recommendation_thresholds.py",
            "scripts/tune_dynamic_recommendation_gates.py",
            "scripts/tune_portfolio_rules.py",
        }
        guardrail_steps = [
            script_args
            for _, script_args in run_daily_update.optional_report_steps()
            if script_args[0] in guardrail_scripts
        ]

        self.assertEqual(len(guardrail_steps), len(guardrail_scripts))
        for script_args in guardrail_steps:
            self.assertNotIn("--include-live-odds", script_args)

    def test_python_command_uses_current_interpreter_and_project_script(self):
        command = run_daily_update.python_command(["scripts/example.py", "--flag"])

        self.assertEqual(command[0], sys.executable)
        self.assertTrue(command[1].endswith("/scripts/example.py"))
        self.assertEqual(command[2:], ["--flag"])


if __name__ == "__main__":
    unittest.main()
