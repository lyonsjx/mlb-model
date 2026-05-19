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
        self.assertEqual(
            one_day_window("2025-06-01"),
            ("2025-06-01T04:00:00Z", "2025-06-02T04:00:00Z"),
        )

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

    def test_parse_events_for_date_keeps_late_games_after_midnight_utc(self):
        events = [
            {
                "eventID": "late-game",
                "status": {"startsAt": "2026-05-05T01:40:00Z"},
                "teams": {"home": {"names": {"short": "SEA"}}, "away": {"names": {"short": "ATL"}}},
                "players": {"tester_MLB": {"names": {"long": "Late Hitter"}, "teamID": "SEATTLE_MARINERS_MLB"}},
                "odds": {
                    "batting_hits-tester_MLB-game-ou-over": {
                        "statID": "batting_hits",
                        "statEntityID": "tester_MLB",
                        "periodID": "game",
                        "betTypeID": "ou",
                        "sideID": "over",
                        "byBookmaker": {
                            "betmgm": {
                                "available": True,
                                "overUnder": 0.5,
                                "odds": -125,
                                "lastUpdatedAt": "2026-05-04T23:30:00Z",
                            }
                        },
                    }
                },
            },
        ]

        odds_df = parse_events_for_date(events, "2026-05-04", require_pregame_odds=True)

        self.assertEqual(len(odds_df), 1)
        self.assertEqual(odds_df.iloc[0]["batter_name"], "Late Hitter")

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

        self.assertEqual(captured_kwargs["starts_after"], "2026-05-04T04:00:00Z")
        self.assertEqual(captured_kwargs["starts_before"], "2026-05-05T04:00:00Z")

    def test_odds_quality_report_explains_event_team_fallback(self):
        with TemporaryDirectory() as temp_dir:
            original_project_root = live_sgo_import.project_root
            try:
                live_sgo_import.project_root = Path(temp_dir)
                odds_df = pd.DataFrame(
                    [
                        {
                            "game_date": "2026-05-04",
                            "batter_name": "Fallback Hitter",
                            "sgo_player_id": "player-1",
                            "team": None,
                            "market": "over_hits",
                            "line": 0.5,
                            "american_odds": -120,
                            "sportsbook": "betmgm",
                            "home_team": "NYM",
                            "away_team": "COL",
                            "event_id": "mets-rockies",
                            "commence_time": "2026-05-04T23:10:00Z",
                            "last_update": "2026-05-04T18:00:00Z",
                            "is_pregame_odds": True,
                            "event_started": False,
                            "event_ended": False,
                            "side": "over",
                            "sportsbook_implied_probability_pct": 54.5,
                        }
                    ]
                )

                report_path = live_sgo_import.create_odds_quality_report(
                    odds_df=odds_df,
                    prediction_date="2026-05-04",
                    output_path=Path(temp_dir) / "data" / "test_sgo.csv",
                    notices=[],
                )
                report_text = report_path.read_text()
            finally:
                live_sgo_import.project_root = original_project_root

        self.assertIn("Rows where SGO did not provide player team: **1**", report_text)
        self.assertIn("Rows protected by event home/away fallback: **1**", report_text)
        self.assertIn("event fallback available", report_text)

    def test_live_import_carries_forward_still_pregame_cached_odds(self):
        with TemporaryDirectory() as temp_dir:
            original_project_root = live_sgo_import.project_root
            try:
                live_sgo_import.project_root = Path(temp_dir)
                output_path = Path(temp_dir) / "data" / "test_sgo.csv"
                output_path.parent.mkdir(parents=True)
                cached_row = {
                    "game_date": "2026-05-04",
                    "batter_name": "Mets Hitter",
                    "sgo_player_id": "player-1",
                    "team": "NYM",
                    "market": "over_hits",
                    "line": 0.5,
                    "american_odds": -120,
                    "sportsbook": "betmgm",
                    "home_team": "NYM",
                    "away_team": "COL",
                    "event_id": "mets-rockies",
                    "commence_time": "2026-05-04T23:10:00Z",
                    "last_update": "2026-05-04T18:00:00Z",
                    "is_pregame_odds": True,
                    "event_started": False,
                    "event_ended": False,
                    "side": "over",
                    "sportsbook_implied_probability_pct": 54.5,
                }
                pd.DataFrame([cached_row]).to_csv(output_path, index=False)

                merged_df = live_sgo_import.merge_with_cached_pregame_odds(
                    pd.DataFrame(columns=live_sgo_import.OUTPUT_COLUMNS),
                    output_path,
                    "2026-05-04",
                    now_utc="2026-05-04T20:00:00Z",
                )
            finally:
                live_sgo_import.project_root = original_project_root

        self.assertEqual(len(merged_df), 1)
        self.assertEqual(merged_df.iloc[0]["batter_name"], "Mets Hitter")

    def test_live_import_fresh_odds_replace_cached_odds_for_same_key(self):
        with TemporaryDirectory() as temp_dir:
            original_project_root = live_sgo_import.project_root
            try:
                live_sgo_import.project_root = Path(temp_dir)
                output_path = Path(temp_dir) / "data" / "test_sgo.csv"
                output_path.parent.mkdir(parents=True)
                cached_row = {
                    "game_date": "2026-05-04",
                    "batter_name": "Mets Hitter",
                    "sgo_player_id": "player-1",
                    "team": "NYM",
                    "market": "over_hits",
                    "line": 0.5,
                    "american_odds": -120,
                    "sportsbook": "betmgm",
                    "home_team": "NYM",
                    "away_team": "COL",
                    "event_id": "mets-rockies",
                    "commence_time": "2026-05-04T23:10:00Z",
                    "last_update": "2026-05-04T18:00:00Z",
                    "is_pregame_odds": True,
                    "event_started": False,
                    "event_ended": False,
                    "side": "over",
                    "sportsbook_implied_probability_pct": 54.5,
                }
                fresh_row = {**cached_row, "american_odds": 100, "last_update": "2026-05-04T20:00:00Z"}
                pd.DataFrame([cached_row]).to_csv(output_path, index=False)

                merged_df = live_sgo_import.merge_with_cached_pregame_odds(
                    pd.DataFrame([fresh_row]),
                    output_path,
                    "2026-05-04",
                    now_utc="2026-05-04T20:30:00Z",
                )
            finally:
                live_sgo_import.project_root = original_project_root

        self.assertEqual(len(merged_df), 1)
        self.assertEqual(int(merged_df.iloc[0]["american_odds"]), 100)

    def test_live_import_does_not_carry_started_cached_odds(self):
        with TemporaryDirectory() as temp_dir:
            original_project_root = live_sgo_import.project_root
            try:
                live_sgo_import.project_root = Path(temp_dir)
                output_path = Path(temp_dir) / "data" / "test_sgo.csv"
                output_path.parent.mkdir(parents=True)
                cached_row = {
                    "game_date": "2026-05-04",
                    "batter_name": "Started Hitter",
                    "sgo_player_id": "player-1",
                    "team": "NYM",
                    "market": "over_hits",
                    "line": 0.5,
                    "american_odds": -120,
                    "sportsbook": "betmgm",
                    "home_team": "NYM",
                    "away_team": "COL",
                    "event_id": "mets-rockies",
                    "commence_time": "2026-05-04T18:10:00Z",
                    "last_update": "2026-05-04T17:00:00Z",
                    "is_pregame_odds": True,
                    "event_started": False,
                    "event_ended": False,
                    "side": "over",
                    "sportsbook_implied_probability_pct": 54.5,
                }
                pd.DataFrame([cached_row]).to_csv(output_path, index=False)

                merged_df = live_sgo_import.merge_with_cached_pregame_odds(
                    pd.DataFrame(columns=live_sgo_import.OUTPUT_COLUMNS),
                    output_path,
                    "2026-05-04",
                    now_utc="2026-05-04T20:00:00Z",
                )
            finally:
                live_sgo_import.project_root = original_project_root

        self.assertEqual(len(merged_df), 0)

    def test_sgo_event_fetch_retries_rate_limit_with_retry_after(self):
        rate_limit_error = live_sgo_import.SportsGameOddsRateLimitError(
            "SportsGameOdds request failed with HTTP 429: rate limit exceeded",
            retry_after_seconds=2,
        )
        success_payload = {"success": True, "data": [{"eventID": "game-1"}], "nextCursor": None}

        with patch.object(live_sgo_import, "fetch_events", side_effect=[rate_limit_error, success_payload]):
            with patch.object(live_sgo_import.time, "sleep") as sleep_mock:
                events, notices = live_sgo_import.get_all_events(
                    api_key="test-key",
                    league="MLB",
                    odd_id="batting_hits-PLAYER_ID-game-ou-over",
                    limit=100,
                    max_pages=1,
                    sleep_seconds=0,
                )

        self.assertEqual(events, [{"eventID": "game-1"}])
        self.assertEqual(notices, [])
        sleep_mock.assert_called_once_with(2)


if __name__ == "__main__":
    unittest.main()
