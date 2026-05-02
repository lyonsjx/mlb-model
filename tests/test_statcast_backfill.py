import unittest
from datetime import date

from scripts.backfill_statcast_history import (
    BackfillDatePlan,
    build_backfill_plan,
    dates_for_windows,
    parse_seasons,
    previous_completed_seasons,
    season_window,
)


class StatcastBackfillTest(unittest.TestCase):
    def test_default_previous_completed_seasons(self):
        self.assertEqual(previous_completed_seasons(date(2026, 5, 2)), [2023, 2024, 2025])

    def test_parse_seasons_deduplicates_and_sorts(self):
        self.assertEqual(parse_seasons("2025, 2023,2025"), [2023, 2025])

    def test_season_window_clips_future_current_season(self):
        self.assertEqual(
            season_window(2026, date(2026, 5, 2)),
            ("2026-03-01", "2026-05-02"),
        )

    def test_dates_for_windows_returns_unique_sorted_dates(self):
        self.assertEqual(
            dates_for_windows([("2025-04-02", "2025-04-03"), ("2025-04-01", "2025-04-02")]),
            ["2025-04-01", "2025-04-02", "2025-04-03"],
        )

    def test_backfill_plan_skips_loaded_and_no_data_dates(self):
        plan = build_backfill_plan(
            ["2025-04-01", "2025-04-02", "2025-04-03"],
            loaded_dates={"2025-04-01"},
            no_data_dates={"2025-04-02"},
            force=False,
        )

        self.assertEqual(
            plan,
            [
                BackfillDatePlan("2025-04-01", "skip", "raw_statcast already has rows"),
                BackfillDatePlan("2025-04-02", "skip", "previous import found no data"),
                BackfillDatePlan("2025-04-03", "import", "not loaded"),
            ],
        )

    def test_force_imports_all_dates(self):
        plan = build_backfill_plan(
            ["2025-04-01", "2025-04-02"],
            loaded_dates={"2025-04-01"},
            no_data_dates={"2025-04-02"},
            force=True,
        )

        self.assertEqual([item.action for item in plan], ["import", "import"])


if __name__ == "__main__":
    unittest.main()
