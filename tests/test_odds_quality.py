import unittest

import pandas as pd

from scripts.odds_quality import add_odds_quality_flags, trusted_odds_mask


class OddsQualityTest(unittest.TestCase):
    def test_add_odds_quality_flags_identifies_fresh_pregame(self):
        rows = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-04",
                    "batter_id": 1,
                    "join_batter_name": "test hitter",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "commence_time": "2026-05-04T23:00:00Z",
                    "last_update": "2026-05-04T20:00:00Z",
                    "is_pregame_odds": True,
                },
                {
                    "game_date": "2026-05-04",
                    "batter_id": 1,
                    "join_batter_name": "test hitter",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_b",
                    "commence_time": "2026-05-04T23:00:00Z",
                    "last_update": "2026-05-04T20:00:00Z",
                    "is_pregame_odds": True,
                },
                {
                    "game_date": "2026-05-04",
                    "batter_id": 1,
                    "join_batter_name": "test hitter",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_c",
                    "commence_time": "2026-05-04T23:00:00Z",
                    "last_update": "2026-05-04T20:00:00Z",
                    "is_pregame_odds": True,
                },
            ]
        )

        output = add_odds_quality_flags(rows)

        self.assertEqual(set(output["odds_quality_flag"]), {"fresh_pregame"})
        self.assertEqual(output.iloc[0]["available_books_count"], 3)
        self.assertAlmostEqual(output.iloc[0]["odds_minutes_before_first_pitch"], 180.0)

    def test_add_odds_quality_flags_marks_thin_market(self):
        rows = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-04",
                    "batter_id": 1,
                    "join_batter_name": "test hitter",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "commence_time": "2026-05-04T23:00:00Z",
                    "last_update": "2026-05-04T20:00:00Z",
                    "is_pregame_odds": True,
                },
            ]
        )

        output = add_odds_quality_flags(rows)

        self.assertEqual(output.iloc[0]["odds_quality_flag"], "thin_market")
        self.assertFalse(trusted_odds_mask(output).iloc[0])

    def test_add_odds_quality_flags_prioritizes_possible_live(self):
        rows = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-04",
                    "batter_id": 1,
                    "join_batter_name": "test hitter",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "commence_time": "2026-05-04T23:00:00Z",
                    "last_update": "2026-05-04T23:05:00Z",
                    "is_pregame_odds": False,
                },
            ]
        )

        output = add_odds_quality_flags(rows)

        self.assertEqual(output.iloc[0]["odds_quality_flag"], "possible_live")


if __name__ == "__main__":
    unittest.main()
