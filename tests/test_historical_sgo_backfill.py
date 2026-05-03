import unittest

import pandas as pd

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


if __name__ == "__main__":
    unittest.main()
