import unittest
from unittest.mock import patch

from scripts import check_daily_pipeline_status as pipeline_status


class DailyPipelineStatusTest(unittest.TestCase):
    def setUp(self):
        pipeline_status.checks.clear()

    def tearDown(self):
        pipeline_status.checks.clear()

    def test_run_command_handles_missing_executable(self):
        with patch.object(pipeline_status.subprocess, "run", side_effect=FileNotFoundError):
            returncode, stdout, stderr = pipeline_status.run_command(["launchctl", "list"])

        self.assertEqual(returncode, 127)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "command not found: launchctl")

    def test_railway_skips_mac_host_checks(self):
        with patch.dict(pipeline_status.os.environ, {"RAILWAY_ENVIRONMENT": "production"}, clear=False):
            pipeline_status.check_launchd_jobs()
            pipeline_status.check_wake_schedule()
            pipeline_status.check_log_files()

        self.assertEqual([row["status"] for row in pipeline_status.checks], ["SKIP", "SKIP", "SKIP"])
        self.assertIn("Railway cron jobs manage hosted scheduling.", pipeline_status.checks[0]["detail"])
        self.assertIn("Railway cron jobs do not use local macOS wake schedules.", pipeline_status.checks[1]["detail"])
        self.assertIn("Railway stores cron logs outside the app filesystem.", pipeline_status.checks[2]["detail"])


if __name__ == "__main__":
    unittest.main()
