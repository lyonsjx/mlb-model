from __future__ import annotations

import unittest
from unittest.mock import patch

import pandas as pd

from scripts import settle_bet_log


def pending_bets_frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


class MlbBoxscoreSettlementFallbackTest(unittest.TestCase):
    def test_final_boxscore_result_matches_pending_bet_by_batter_and_team(self):
        pending_df = pending_bets_frame(
            [
                {
                    "join_game_date": "2026-05-20",
                    "join_batter_id": "12345",
                    "join_team": "TOR",
                    "opponent": "NYY",
                }
            ]
        )

        schedule = {
            "dates": [
                {
                    "games": [
                        {
                            "gamePk": 999001,
                            "status": {
                                "abstractGameState": "Final",
                                "detailedState": "Final",
                                "codedGameState": "F",
                            },
                        }
                    ]
                }
            ]
        }
        boxscore = {
            "teams": {
                "away": {
                    "team": {"abbreviation": "TOR"},
                    "players": {
                        "ID12345": {
                            "stats": {
                                "batting": {
                                    "hits": 1,
                                    "atBats": 4,
                                    "plateAppearances": 4,
                                }
                            }
                        }
                    },
                },
                "home": {
                    "team": {"abbreviation": "NYY"},
                    "players": {},
                },
            }
        }

        def fake_fetch(url: str):
            if "/schedule?" in url:
                return schedule
            if "/boxscore" in url:
                return boxscore
            raise AssertionError(f"Unexpected URL: {url}")

        with patch.object(settle_bet_log, "fetch_mlb_json", side_effect=fake_fetch):
            results_df = settle_bet_log.load_mlb_boxscore_results_for_pending_bets(pending_df)

        self.assertEqual(len(results_df), 1)
        result = results_df.iloc[0]
        self.assertEqual(result["game_pk"], 999001)
        self.assertEqual(result["batter_id"], "12345")
        self.assertEqual(result["team"], "TOR")
        self.assertEqual(result["opponent"], "NYY")
        self.assertEqual(result["actual_hit"], 1)

    def test_boxscore_fallback_skips_non_final_games(self):
        pending_df = pending_bets_frame(
            [
                {
                    "join_game_date": "2026-05-20",
                    "join_batter_id": "12345",
                    "join_team": "TOR",
                    "opponent": "NYY",
                }
            ]
        )

        schedule = {
            "dates": [
                {
                    "games": [
                        {
                            "gamePk": 999001,
                            "status": {
                                "abstractGameState": "Live",
                                "detailedState": "In Progress",
                                "codedGameState": "I",
                            },
                        }
                    ]
                }
            ]
        }

        with patch.object(settle_bet_log, "fetch_mlb_json", return_value=schedule):
            results_df = settle_bet_log.load_mlb_boxscore_results_for_pending_bets(pending_df)

        self.assertEqual(len(results_df), 0)

    def test_boxscore_fallback_skips_players_without_plate_appearances(self):
        self.assertIsNone(
            settle_bet_log.batting_result_from_boxscore_player(
                {
                    "stats": {
                        "batting": {
                            "hits": 0,
                            "atBats": 0,
                            "plateAppearances": 0,
                        }
                    }
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
