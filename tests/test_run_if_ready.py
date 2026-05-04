import unittest

import pandas as pd

from scripts.run_if_ready import (
    get_late_odds_refresh_games,
    get_lineup_workflow_games,
    get_newly_complete_games,
    is_sgo_rate_limit_error,
    should_run_full_workflow,
)


def readiness_df(rows):
    defaults = {
        "game_time_utc": "2026-05-02T23:07:00Z",
        "minutes_to_first_pitch": 180,
        "away_team": "Away Team",
        "home_team": "Home Team",
        "away_batting_order_count": 0,
        "home_batting_order_count": 0,
        "away_probable_pitcher": "Away Pitcher",
        "home_probable_pitcher": "Home Pitcher",
        "lineups_posted": False,
        "probable_pitchers_posted": True,
        "recommended_action": "WATCH_LINEUP_WINDOW",
    }

    return pd.DataFrame([{**defaults, **row} for row in rows])


class RunIfReadyStatefulTriggerTest(unittest.TestCase):
    def test_newly_complete_lineup_triggers_workflow(self):
        df = readiness_df(
            [
                {
                    "game_pk": 1,
                    "away_batting_order_count": 9,
                    "home_batting_order_count": 9,
                    "lineups_posted": True,
                    "recommended_action": "LINEUPS_POSTED",
                }
            ]
        )
        state = {"games": {"1": {"lineups_posted": False}}}

        newly_complete_games = get_newly_complete_games(df, state)
        workflow_games = get_lineup_workflow_games(df, state)
        should_run, reason, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertEqual([game["game_pk"] for game in newly_complete_games], [1])
        self.assertEqual([game["game_pk"] for game in workflow_games], [1])
        self.assertTrue(should_run)
        self.assertEqual(trigger_type, "NEW_LINEUPS")
        self.assertIn("newly posted", reason)

    def test_already_processed_lineup_does_not_rerun(self):
        df = readiness_df(
            [
                {
                    "game_pk": 1,
                    "away_batting_order_count": 9,
                    "home_batting_order_count": 9,
                    "lineups_posted": True,
                    "recommended_action": "LINEUPS_POSTED",
                }
            ]
        )
        state = {
            "games": {
                "1": {
                    "lineups_posted": True,
                    "lineup_workflow_completed_at_utc": "2026-05-02T15:00:00+00:00",
                }
            }
        }

        should_run, _, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertFalse(should_run)
        self.assertEqual(trigger_type, "NOT_READY")

    def test_late_odds_refresh_runs_once_inside_window(self):
        df = readiness_df(
            [
                {
                    "game_pk": 1,
                    "minutes_to_first_pitch": 45,
                    "away_batting_order_count": 9,
                    "home_batting_order_count": 9,
                    "lineups_posted": True,
                    "recommended_action": "LINEUPS_POSTED_LATE_ODDS_WINDOW",
                }
            ]
        )
        state = {
            "games": {
                "1": {
                    "lineups_posted": True,
                    "lineup_workflow_completed_at_utc": "2026-05-02T15:00:00+00:00",
                }
            }
        }

        refresh_games = get_late_odds_refresh_games(df, state)
        should_run, _, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertEqual([game["game_pk"] for game in refresh_games], [1])
        self.assertTrue(should_run)
        self.assertEqual(trigger_type, "LATE_ODDS_REFRESH")

        state["games"]["1"]["late_odds_refresh_completed_at_utc"] = "2026-05-02T22:15:00+00:00"
        should_run, _, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertFalse(should_run)
        self.assertEqual(trigger_type, "NOT_READY")

    def test_sgo_rate_limit_cooldown_skips_workflow(self):
        df = readiness_df(
            [
                {
                    "game_pk": 1,
                    "away_batting_order_count": 9,
                    "home_batting_order_count": 9,
                    "lineups_posted": True,
                    "recommended_action": "LINEUPS_POSTED",
                }
            ]
        )
        state = {"games": {}, "sgo_rate_limited_until_utc": "2999-01-01T00:00:00+00:00"}

        should_run, reason, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertFalse(should_run)
        self.assertEqual(trigger_type, "SGO_RATE_LIMIT_COOLDOWN")
        self.assertIn("cooldown", reason)

    def test_sgo_rate_limit_detection_handles_child_output(self):
        self.assertTrue(is_sgo_rate_limit_error('SportsGameOdds request failed with HTTP 429'))
        self.assertTrue(is_sgo_rate_limit_error('{"error":"Rate limit exceeded"}'))
        self.assertFalse(is_sgo_rate_limit_error("Prediction report not found"))


if __name__ == "__main__":
    unittest.main()
