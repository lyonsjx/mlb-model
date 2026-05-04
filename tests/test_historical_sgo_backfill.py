import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

import scripts.import_batter_hit_odds_sgo as live_sgo_import
from scripts.backfill_sgo_historical_batter_hit_odds import (
    one_day_window,
    parse_events_for_date,
    summarize_outputs,
)


class HistoricalSgoBackfillTest(unittest.TestCase):
    def test_one_day_window(self):
        self.assertEqual(one_day_window("2025-06-01"), ("2025-06-01", "2025-06-02"))

    def test_parse_events_for_date_filters_to_requested_date(self):
        events = [
            {
                "eventID": "game-1",
                "status": {"startsAt": "2025-06-01T19:00:00Z"},
                "teams": {"home": {"names": {"short": "TOR"}}, "away": {"names": {"short": "NYY"}}},
                "players": {"tester_MLB": {"names": {"long": "Test Hitter"}, "teamID": "TORONTO_BLUE_JAYS_MLB"}},
                "odds": {
                    "batting_hits-tester_MLB-game-ou-over": {
                        "statID": "batting_hits",
                        "statEntityID": "tester_MLB",
                        "periodID": "game",
                        "betTypeID": "ou",
                        "sideID": "over",
                        "byBookmaker": {
                            "betmgm": {
                                "available": False,
                                "overUnder": 0.5,
                                "odds": 120,
                                "lastUpdatedAt": "2025-06-01T17:00:00Z",
                            }
                        },
                    }
                },
            },
            {
                "eventID": "game-2",
                "status": {"startsAt": "2025-06-02T19:00:00Z"},
                "odds": {},
            },
        ]

        odds_df = parse_events_for_date(events, "2025-06-01", require_pregame_odds=True)

        self.assertEqual(len(odds_df), 1)
        self.assertEqual(odds_df.iloc[0]["batter_name"], "Test Hitter")
        self.assertEqual(odds_df.iloc[0]["team"], "TOR")

    def test_summarize_outputs_returns_expected_columns_for_empty(self):
        summary_df = summarize_outputs([])

        self.assertEqual(
            list(summary_df.columns),
            [
                "game_date",
                "events_returned",
                "odds_rows",
                "books",
                "players",
                "status",
                "output_file",
                "notice",
                "error",
            ],
        )

    def test_live_import_queries_only_requested_date_window(self):
        captured_kwargs = {}

        def fake_get_all_events(**kwargs):
            captured_kwargs.update(kwargs)
            return [], []

        with TemporaryDirectory() as temp_dir:
            original_project_root = live_sgo_import.project_root
            try:
                live_sgo_import.project_root = Path(temp_dir)
                with patch.object(live_sgo_import, "get_api_key", return_value="test-key"):
                    with patch.object(live_sgo_import, "get_all_events", side_effect=fake_get_all_events):
                        live_sgo_import.import_batter_hit_odds_sgo(
                            prediction_date="2026-05-04",
                            league="MLB",
                            odd_id="batting_hits-PLAYER_ID-game-ou-over",
                            output_file="data/test_sgo.csv",
                            limit=100,
                            max_pages=3,
                            sleep_seconds=0,
                            require_pregame_odds=True,
                        )
            finally:
                live_sgo_import.project_root = original_project_root

        self.assertEqual(captured_kwargs["starts_after"], "2026-05-04")
        self.assertEqual(captured_kwargs["starts_before"], "2026-05-05")


if __name__ == "__main__":
    unittest.main()
