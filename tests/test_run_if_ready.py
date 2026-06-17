import unittest
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

import scripts.run_if_ready as run_if_ready
from scripts.run_if_ready import (
    estimate_sgo_objects_for_games,
    get_late_odds_refresh_games,
    get_lineup_workflow_games,
    get_newly_complete_games,
    get_sgo_target_time_window,
    load_lineup_state,
    is_sgo_rate_limit_error,
    parse_sgo_event_objects_from_output,
    record_sgo_object_usage,
    sgo_budget_status,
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
    def test_project_root_is_importable_for_durable_state_helpers(self):
        self.assertIn(str(run_if_ready.project_root), sys.path)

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

        refresh_games = get_late_odds_refresh_games(
            df,
            state,
            now_dt=datetime(2026, 5, 2, 22, 0, tzinfo=timezone.utc),
        )
        should_run, _, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertEqual([game["game_pk"] for game in refresh_games], [1])
        self.assertTrue(should_run)
        self.assertEqual(trigger_type, "LATE_ODDS_REFRESH")

        state["games"]["1"]["late_odds_refresh_completed_at_utc"] = "2026-05-02T22:15:00+00:00"
        should_run, _, trigger_type, _, _, _ = should_run_full_workflow(df, state=state)

        self.assertFalse(should_run)
        self.assertEqual(trigger_type, "NOT_READY")

    def test_recent_lineup_refresh_skips_final_odds_refresh(self):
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
                    "lineup_workflow_completed_at_utc": "2026-05-02T21:45:00+00:00",
                }
            }
        }

        refresh_games = get_late_odds_refresh_games(
            df,
            state,
            now_dt=datetime(2026, 5, 2, 22, 0, tzinfo=timezone.utc),
        )

        self.assertEqual(refresh_games, [])

    def test_sgo_budget_warns_and_hard_stops(self):
        state = {"sgo_object_budget": {"used_objects": 65, "warning_limit": 70, "hard_limit": 85}}

        self.assertEqual(sgo_budget_status(state, 4)["status"], "ok")
        self.assertEqual(sgo_budget_status(state, 5)["status"], "warning")
        self.assertEqual(sgo_budget_status(state, 21)["status"], "hard_stop")

    def test_record_sgo_object_usage_updates_ledger(self):
        state = {}

        record_sgo_object_usage(
            state=state,
            checked_at_utc="2026-05-02T22:00:00+00:00",
            trigger_type="NEW_LINEUPS",
            estimated_objects=3,
            actual_objects=4,
            target_game_pks=["1", "2", "3"],
        )

        ledger = state["sgo_object_budget"]
        self.assertEqual(ledger["used_objects"], 4)
        self.assertEqual(ledger["entries"][0]["actual_objects"], 4)
        self.assertEqual(ledger["entries"][0]["target_game_pks"], ["1", "2", "3"])

    def test_sgo_target_window_uses_only_target_games(self):
        games = [
            {"game_pk": 1, "game_time_utc": "2026-05-02T23:07:00Z"},
            {"game_pk": 2, "game_time_utc": "2026-05-02T23:40:00Z"},
        ]

        starts_after, starts_before = get_sgo_target_time_window(games, padding_minutes=2)

        self.assertEqual(starts_after, "2026-05-02T23:05:00Z")
        self.assertEqual(starts_before, "2026-05-02T23:42:00Z")
        self.assertEqual(estimate_sgo_objects_for_games(games), 2)

    def test_parse_sgo_object_count_from_workflow_output(self):
        output = "hello\nSGO_EVENT_OBJECTS_RETURNED=12\nworld"

        self.assertEqual(parse_sgo_event_objects_from_output(output), 12)
        self.assertIsNone(parse_sgo_event_objects_from_output("no object count"))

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

    def test_lineup_state_loads_from_durable_artifact(self):
        durable_state = {
            "version": 1,
            "game_date": "2026-05-19",
            "games": {"1": {"lineups_posted": True}},
            "sgo_rate_limited_until_utc": "2026-05-19T18:00:00+00:00",
        }

        with patch.object(run_if_ready, "read_durable_artifact_text", return_value=json.dumps(durable_state)):
            state = load_lineup_state("2026-05-19")

        self.assertEqual(state["games"]["1"]["lineups_posted"], True)
        self.assertEqual(state["sgo_rate_limited_until_utc"], "2026-05-19T18:00:00+00:00")

    def test_lineup_state_save_writes_durable_artifact(self):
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

        with TemporaryDirectory() as temp_dir:
            original_project_root = run_if_ready.project_root
            try:
                run_if_ready.project_root = Path(temp_dir)
                with patch.object(run_if_ready, "write_durable_artifact_text") as write_mock:
                    run_if_ready.save_lineup_state(
                        game_date="2026-05-19",
                        readiness_df=df,
                        state={"games": {}, "sgo_rate_limited_until_utc": "2026-05-19T18:00:00+00:00"},
                        checked_at_utc="2026-05-19T17:45:00+00:00",
                        workflow_completed_game_pks=[1],
                    )
            finally:
                run_if_ready.project_root = original_project_root

        artifact_key, artifact_type, content_text = write_mock.call_args.args[:3]
        self.assertEqual(artifact_key, "lineup_state_2026-05-19_json")
        self.assertEqual(artifact_type, "json")
        saved_state = json.loads(content_text)
        self.assertEqual(saved_state["games"]["1"]["lineup_workflow_completed_at_utc"], "2026-05-19T17:45:00+00:00")
        self.assertEqual(saved_state["sgo_rate_limited_until_utc"], "2026-05-19T18:00:00+00:00")

    def test_run_if_ready_defers_readiness_fetch_errors(self):
        with (
            patch.object(run_if_ready, "load_lineup_state", return_value={"games": {}}),
            patch.object(run_if_ready, "get_readiness_rows", side_effect=TimeoutError("handshake timed out")),
            patch.object(run_if_ready, "append_run_log") as append_log_mock,
            patch.object(run_if_ready, "save_lineup_state") as save_state_mock,
            patch.object(run_if_ready, "sync_dashboard_artifacts") as sync_mock,
        ):
            run_if_ready.run_if_ready("2026-06-17", force=False)

        append_kwargs = append_log_mock.call_args.kwargs
        self.assertEqual(append_kwargs["decision"], "SKIP")
        self.assertEqual(append_kwargs["trigger_type"], "READINESS_FETCH_ERROR")
        self.assertEqual(append_kwargs["workflow_status"], "deferred")
        self.assertIn("handshake timed out", append_kwargs["workflow_error"])
        save_state_mock.assert_called_once()
        sync_mock.assert_called_once()

    def test_run_if_ready_defers_lineup_import_errors(self):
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
        error = subprocess.CalledProcessError(
            1,
            ["python", "scripts/import_daily_lineups.py"],
            output="lineup stdout",
            stderr="lineup stderr",
        )

        with (
            patch.object(run_if_ready, "load_lineup_state", return_value={"games": {}}),
            patch.object(run_if_ready, "get_readiness_rows", return_value=df),
            patch.object(run_if_ready, "run_script", side_effect=error),
            patch.object(run_if_ready, "append_run_log") as append_log_mock,
            patch.object(run_if_ready, "save_lineup_state") as save_state_mock,
            patch.object(run_if_ready, "sync_dashboard_artifacts") as sync_mock,
        ):
            run_if_ready.run_if_ready("2026-06-17", force=False)

        append_kwargs = append_log_mock.call_args.kwargs
        self.assertEqual(append_kwargs["decision"], "SKIP")
        self.assertEqual(append_kwargs["trigger_type"], "LINEUP_IMPORT_ERROR")
        self.assertEqual(append_kwargs["workflow_status"], "deferred")
        self.assertIn("lineup stderr", append_kwargs["workflow_error"])
        save_state_mock.assert_called_once()
        sync_mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
