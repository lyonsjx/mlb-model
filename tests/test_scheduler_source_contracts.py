from pathlib import Path
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class SchedulerSourceContractsTest(unittest.TestCase):
    def test_results_catchup_settles_logs_even_when_result_rows_exist(self):
        source = (PROJECT_ROOT / "scripts/catch_up_missing_results.py").read_text()

        self.assertIn(
            "Completed batter results already exist. Skipping import/rebuild; settling bet logs.",
            source,
        )
        self.assertIn('"Settling dashboard user bet logs"', source)
        self.assertNotIn("Completed batter results already exist. Catch-up is not needed.", source)


if __name__ == "__main__":
    unittest.main()
