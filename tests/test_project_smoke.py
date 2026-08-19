from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from scripts import add_odds_to_batter_hit_predictions, create_recommended_batter_hit_picks, predict_batter_hit_probs
from scripts import sync_dashboard_artifacts
from webapp.backend import main as api


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"


class ProjectSmokeTest(unittest.TestCase):
    def test_api_health_uses_expected_project_root(self):
        payload = api.health()

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["project_root"], str(PROJECT_ROOT))

    def test_static_shell_metadata_revalidates(self):
        with TemporaryDirectory() as temp_dir:
            dist_path = Path(temp_dir)
            (dist_path / "index.html").write_text("<!doctype html><div id=\"root\"></div>")
            (dist_path / "favicon.svg").write_text("<svg></svg>")
            (dist_path / "mlb-logo.svg").write_text("<svg></svg>")
            (dist_path / "manifest.webmanifest").write_text("{}")
            (dist_path / "sw.js").write_text("self.skipWaiting()")
            original_frontend_dist_path = api.FRONTEND_DIST_PATH

            try:
                api.FRONTEND_DIST_PATH = dist_path
                route_handlers = {
                    "/": api.serve_frontend_index,
                    "/favicon.svg": api.serve_favicon,
                    "/mlb-logo.svg": api.serve_mlb_logo,
                    "/manifest.webmanifest": api.serve_manifest,
                    "/sw.js": api.serve_service_worker,
                }

                for route, handler in route_handlers.items():
                    with self.subTest(route=route):
                        response = handler()

                    self.assertEqual(response.headers.get("cache-control"), "no-cache, must-revalidate")
            finally:
                api.FRONTEND_DIST_PATH = original_frontend_dist_path

    def test_latest_report_files_exist(self):
        required_files = [
            "latest_batter_hit_predictions_with_odds.csv",
            "latest_recommended_batter_hit_picks.csv",
            "latest_daily_batter_hit_card.md",
            "latest_sgo_odds_quality.md",
            "latest_batter_hit_calibration_report.md",
            "latest_model_quality_audit.md",
            "latest_batter_hit_feature_group_backtest.md",
            "latest_portfolio_rule_tuning.md",
        ]

        for file_name in required_files:
            with self.subTest(file_name=file_name):
                path = REPORTS_DIR / file_name
                self.assertTrue(path.exists(), f"Missing latest report: {path}")
                self.assertGreater(path.stat().st_size, 0, f"Empty latest report: {path}")

    def test_latest_recommended_picks_schema(self):
        picks_path = REPORTS_DIR / "latest_recommended_batter_hit_picks.csv"
        picks_df = pd.read_csv(picks_path)
        required_columns = {
            "game_date",
            "batter_name",
            "team",
            "opponent",
            "sportsbook",
            "american_odds",
            "calibrated_hit_probability_pct",
            "model_edge_pct",
        }

        self.assertTrue(required_columns.issubset(picks_df.columns))

    def test_pick_evidence_columns_survive_prediction_and_odds_reports(self):
        required_columns = set(api.PICK_EVIDENCE_COLUMNS)

        self.assertTrue(required_columns.issubset(set(predict_batter_hit_probs.REPORT_COLUMNS)))
        self.assertTrue(required_columns.issubset(set(add_odds_to_batter_hit_predictions.OUTPUT_COLUMNS)))
        self.assertTrue(required_columns.issubset(set(create_recommended_batter_hit_picks.PICK_COLUMNS)))

    def test_read_csv_handles_empty_local_files(self):
        with TemporaryDirectory() as temp_dir:
            empty_path = Path(temp_dir) / "empty.csv"
            empty_path.write_text("")

            df = api.read_csv(empty_path)

        self.assertTrue(df.empty)

    def test_read_csv_caches_static_artifact_text_until_invalidated(self):
        with TemporaryDirectory() as temp_dir:
            artifact_path = Path(temp_dir) / "artifact.csv"
            artifact_key = "test_static_artifact_csv"
            original_read_artifact_text = api.read_artifact_text
            artifact_text = {"body": "value\n1\n"}
            calls = []

            def fake_read_artifact_text(key):
                calls.append(key)
                return artifact_text["body"]

            try:
                api.ARTIFACT_KEYS_BY_PATH[str(artifact_path)] = artifact_key
                api.invalidate_artifact_cache(artifact_key)
                api.read_artifact_text = fake_read_artifact_text

                first_df = api.read_csv(artifact_path)
                second_df = api.read_csv(artifact_path)

                self.assertEqual(first_df["value"].tolist(), [1])
                self.assertEqual(second_df["value"].tolist(), [1])
                self.assertEqual(calls, [artifact_key])

                artifact_text["body"] = "value\n2\n"
                api.invalidate_artifact_cache(artifact_key)
                refreshed_df = api.read_csv(artifact_path)

                self.assertEqual(refreshed_df["value"].tolist(), [2])
                self.assertEqual(calls, [artifact_key, artifact_key])
            finally:
                api.read_artifact_text = original_read_artifact_text
                api.ARTIFACT_KEYS_BY_PATH.pop(str(artifact_path), None)
                api.invalidate_artifact_cache(artifact_key)

    def test_read_csv_prefers_durable_artifact_over_local_file_on_railway(self):
        with TemporaryDirectory() as temp_dir:
            artifact_path = Path(temp_dir) / "artifact.csv"
            artifact_path.write_text("value\nlocal\n")
            artifact_key = "test_hosted_static_artifact_csv"
            original_read_artifact_text = api.read_artifact_text
            original_get_artifact_status = api.get_artifact_status
            original_railway_environment = os.environ.get("RAILWAY_ENVIRONMENT")

            try:
                api.ARTIFACT_KEYS_BY_PATH[str(artifact_path)] = artifact_key
                api.invalidate_artifact_cache(artifact_key)
                api.read_artifact_text = lambda key: "value\nartifact\n"
                api.get_artifact_status = lambda key: {"modified_at": "2000-01-01T00:00:00+00:00"}
                os.environ["RAILWAY_ENVIRONMENT"] = "production"

                df = api.read_csv(artifact_path)
            finally:
                api.read_artifact_text = original_read_artifact_text
                api.get_artifact_status = original_get_artifact_status
                if original_railway_environment is None:
                    os.environ.pop("RAILWAY_ENVIRONMENT", None)
                else:
                    os.environ["RAILWAY_ENVIRONMENT"] = original_railway_environment
                api.ARTIFACT_KEYS_BY_PATH.pop(str(artifact_path), None)
                api.invalidate_artifact_cache(artifact_key)

        self.assertEqual(df["value"].tolist(), ["artifact"])

    def test_scheduler_flags_can_be_enabled_without_railway_environment(self):
        tracked_names = [
            "RAILWAY_ENVIRONMENT",
            "RAILWAY_PROJECT_ID",
            "ENABLE_APP_SCHEDULERS",
            "ENABLE_LINEUP_SCHEDULER",
            "ENABLE_RESULTS_CATCHUP_SCHEDULER",
            "ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER",
        ]
        original_env = {name: os.environ.get(name) for name in tracked_names}

        try:
            for name in tracked_names:
                os.environ.pop(name, None)

            self.assertFalse(api.lineup_scheduler_should_run())
            self.assertFalse(api.results_catchup_should_run())
            self.assertFalse(api.weekly_model_retrain_should_run())

            os.environ["ENABLE_LINEUP_SCHEDULER"] = "true"
            os.environ["ENABLE_RESULTS_CATCHUP_SCHEDULER"] = "true"
            os.environ["ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER"] = "true"

            self.assertTrue(api.lineup_scheduler_should_run())
            self.assertTrue(api.results_catchup_should_run())
            self.assertTrue(api.weekly_model_retrain_should_run())
        finally:
            for name, value in original_env.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    def test_self_hosted_mode_requires_durable_artifact_storage_by_default(self):
        tracked_names = ["RAILWAY_ENVIRONMENT", "SELF_HOSTED", "REQUIRE_DURABLE_ARTIFACT_STORAGE"]
        original_env = {name: os.environ.get(name) for name in tracked_names}

        try:
            for name in tracked_names:
                os.environ.pop(name, None)

            self.assertFalse(api.durable_artifact_storage_required())

            os.environ["SELF_HOSTED"] = "true"
            self.assertTrue(api.durable_artifact_storage_required())

            os.environ["REQUIRE_DURABLE_ARTIFACT_STORAGE"] = "false"
            self.assertFalse(api.durable_artifact_storage_required())
        finally:
            for name, value in original_env.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    def test_automation_health_uses_edge_board_freshness_for_pick_refresh_warning(self):
        original_read_csv = api.read_csv
        original_get_file_status = api.get_file_status

        def fake_read_csv(path):
            if path == api.LATEST_FILES["lineup_coverage_csv"]:
                return pd.DataFrame(
                    [
                        {
                            "game_date": "2099-05-08",
                            "away_team": "TOR",
                            "home_team": "NYY",
                            "first_pitch_time_utc": "2099-05-08T23:05:00Z",
                            "away_lineup_posted": True,
                            "home_lineup_posted": True,
                        }
                    ]
                )
            return pd.DataFrame()

        def fake_get_file_status(path):
            modified_at_by_path = {
                api.LATEST_FILES["lineup_coverage_csv"]: "2099-05-08T20:01:00+00:00",
                api.LATEST_FILES["edge_report_csv"]: "2099-05-08T20:01:30+00:00",
                api.LATEST_FILES["recommended_picks_csv"]: "2099-05-08T18:00:00+00:00",
            }
            return {
                "exists": True,
                "path": str(path),
                "name": Path(path).name,
                "modified_at": modified_at_by_path.get(path),
                "size_bytes": 10,
            }

        try:
            api.read_csv = fake_read_csv
            api.get_file_status = fake_get_file_status

            health = api.build_automation_health(pd.DataFrame(), {"enabled": False, "running": False})
        finally:
            api.read_csv = original_read_csv
            api.get_file_status = original_get_file_status

        warning_titles = {warning["title"] for warning in health["warnings"]}
        self.assertNotIn("Board needs refresh", warning_titles)

    def test_automation_health_warns_when_edge_board_is_staler_than_lineups(self):
        original_read_csv = api.read_csv
        original_get_file_status = api.get_file_status

        def fake_read_csv(path):
            if path == api.LATEST_FILES["lineup_coverage_csv"]:
                return pd.DataFrame(
                    [
                        {
                            "game_date": "2099-05-08",
                            "away_team": "TOR",
                            "home_team": "NYY",
                            "first_pitch_time_utc": "2099-05-08T23:05:00Z",
                            "away_lineup_posted": True,
                            "home_lineup_posted": True,
                        }
                    ]
                )
            return pd.DataFrame()

        def fake_get_file_status(path):
            modified_at_by_path = {
                api.LATEST_FILES["lineup_coverage_csv"]: "2099-05-08T20:05:00+00:00",
                api.LATEST_FILES["edge_report_csv"]: "2099-05-08T20:00:00+00:00",
                api.LATEST_FILES["recommended_picks_csv"]: "2099-05-08T20:05:30+00:00",
            }
            return {
                "exists": True,
                "path": str(path),
                "name": Path(path).name,
                "modified_at": modified_at_by_path.get(path),
                "size_bytes": 10,
            }

        try:
            api.read_csv = fake_read_csv
            api.get_file_status = fake_get_file_status

            health = api.build_automation_health(pd.DataFrame(), {"enabled": False, "running": False})
        finally:
            api.read_csv = original_read_csv
            api.get_file_status = original_get_file_status

        self.assertIn(
            {
                "severity": "medium",
                "title": "Board needs refresh",
                "body": "Lineup coverage is newer than the model/odds board.",
            },
            health["warnings"],
        )

    def test_pipeline_status_reuses_recent_subprocess_result(self):
        original_run = api.subprocess.run
        calls = []

        class Result:
            returncode = 0
            stdout = "Status: healthy\n"
            stderr = ""

        def fake_run(*args, **kwargs):
            calls.append((args, kwargs))
            return Result()

        try:
            api.clear_pipeline_status_cache()
            api.subprocess.run = fake_run

            first_payload = api.get_pipeline_status_payload()
            second_payload = api.get_pipeline_status_payload()
            forced_payload = api.get_pipeline_status_payload(force=True)

            self.assertTrue(first_payload["healthy"])
            self.assertTrue(second_payload["healthy"])
            self.assertTrue(forced_payload["healthy"])
            self.assertEqual(len(calls), 2)
        finally:
            api.subprocess.run = original_run
            api.clear_pipeline_status_cache()

    def test_normalize_date_string_preserves_iso_dates_and_datetimes(self):
        self.assertEqual(api.normalize_date_string("2026-05-09"), "2026-05-09")
        self.assertEqual(api.normalize_date_string("2026-05-09T19:30:00Z"), "2026-05-09")
        self.assertEqual(api.normalize_date_string("May 9, 2026"), "2026-05-09")
        self.assertEqual(api.normalize_date_string("nan"), "")

    def test_bet_model_context_uses_dated_prediction_reports(self):
        with TemporaryDirectory() as temp_dir:
            reports_path = Path(temp_dir)
            original_reports_path = api.REPORTS_PATH

            try:
                api.REPORTS_PATH = reports_path
                pd.DataFrame(
                    [
                        {
                            "game_date": "2099-05-08",
                            "batter_id": "123",
                            "batter_name": "Context Batter",
                            "team": "TOR",
                            "opponent": "LAA",
                            "sportsbook": "fanduel",
                            "american_odds": -135,
                            "calibrated_hit_probability_pct": 52.0,
                            "blended_hit_probability_pct": 56.0,
                            "sportsbook_implied_probability_pct": 57.4,
                            "model_edge_pct": -1.4,
                            "data_quality_flag": "complete_matchup",
                            "batting_order": 9,
                            "opposing_starting_pitcher_name": "Reid Detmers",
                        }
                    ]
                ).to_csv(reports_path / "batter_hit_predictions_with_odds_2099-05-08.csv", index=False)

                context = api.find_bet_model_context(
                    "2099-05-08",
                    "123",
                    team="TOR",
                    opponent="LAA",
                    sportsbook="fanduel",
                )
            finally:
                api.REPORTS_PATH = original_reports_path

        self.assertIsNotNone(context)
        self.assertEqual(context["batting_order"], 9)
        self.assertEqual(context["opposing_starting_pitcher_name"], "Reid Detmers")
        self.assertEqual(context["model_edge_pct"], -1.4)

    def test_bet_log_enrichment_backfills_missing_model_snapshot(self):
        with TemporaryDirectory() as temp_dir:
            reports_path = Path(temp_dir)
            original_reports_path = api.REPORTS_PATH

            try:
                api.REPORTS_PATH = reports_path
                pd.DataFrame(
                    [
                        {
                            "game_date": "2099-05-08",
                            "batter_id": "456",
                            "batter_name": "Saved Batter",
                            "team": "MIA",
                            "opponent": "BAL",
                            "sportsbook": "draftkings",
                            "american_odds": -121,
                            "calibrated_hit_probability_pct": 61.0,
                            "blended_hit_probability_pct": 62.5,
                            "sportsbook_implied_probability_pct": 54.8,
                            "model_edge_pct": 7.7,
                            "data_quality_flag": "complete_matchup",
                            "batting_order": 1,
                            "opposing_starting_pitcher_name": "Example Starter",
                        }
                    ]
                ).to_csv(reports_path / "batter_hit_predictions_with_odds_2099-05-08.csv", index=False)

                enriched_df = api.enrich_bet_log_model_context(
                    pd.DataFrame(
                        [
                            {
                                "bet_date": "2099-05-08",
                                "game_date": "2099-05-08",
                                "batter_id": "456",
                                "batter_name": "Saved Batter",
                                "team": "MIA",
                                "opponent": "BAL",
                                "sportsbook": "draftkings",
                                "market": "over_hits",
                                "line": 0.5,
                                "american_odds": -121,
                                "stake_units": 1,
                                "stake_dollars": 10,
                                "status": "Pending",
                                "result": "Pending",
                                "profit_loss_dollars": 0,
                                "strategy_mode": "radar",
                                "notes": "",
                            }
                        ]
                    )
                )
            finally:
                api.REPORTS_PATH = original_reports_path

        self.assertEqual(float(enriched_df.loc[0, "model_edge_pct"]), 7.7)
        self.assertEqual(enriched_df.loc[0, "batting_order"], "1")
        self.assertEqual(enriched_df.loc[0, "opposing_starting_pitcher_name"], "Example Starter")

    def test_evidence_stat_merge_normalizes_numeric_ids(self):
        rows_df = pd.DataFrame([{"batter_id": 676439.0, "batter_name": "Hunter Feduccia"}])
        stats_df = pd.DataFrame([{"batter_id": "676439", "batter_season_batting_avg_before": 0.272727}])

        merged_df = api.merge_evidence_stats(
            rows_df,
            stats_df,
            "batter_id",
            ["batter_season_batting_avg_before"],
        )

        self.assertAlmostEqual(float(merged_df.loc[0, "batter_season_batting_avg_before"]), 0.272727)

    def test_statcast_name_lookup_includes_last_first_pitcher_names(self):
        values = api.statcast_player_name_lookup_values(["shohei ohtani", "gavin williams"])

        self.assertIn("shohei ohtani", values)
        self.assertIn("ohtani, shohei", values)
        self.assertIn("williams, gavin", values)

    def test_data_quality_recompute_handles_missing_evidence_columns(self):
        rows_df = pd.DataFrame([{"batter_name": "Example Player"}])

        updated_df = api.recompute_data_quality_flag(rows_df)

        self.assertEqual(updated_df.loc[0, "data_quality_flag"], "missing_batter_history")
        self.assertEqual(updated_df.loc[0, "data_quality_bucket"], "incomplete")

    def test_rebuild_creates_prediction_dependency_tables(self):
        rebuild_script = PROJECT_ROOT / "scripts" / "rebuild_derived_tables.py"
        script_text = rebuild_script.read_text()

        self.assertIn("scripts/create_batter_hit_matchup_training.py", script_text)
        self.assertIn("scripts/create_batter_pitcher_split_features.py", script_text)
        self.assertIn("write_storage_report", script_text)

    def test_recommended_picks_payload_exposes_shared_rules_and_benchmarks(self):
        payload = api.recommended_picks()

        self.assertIn("recommendation_rules", payload)
        self.assertIn("league_benchmarks", payload)
        self.assertIn("values", payload["league_benchmarks"])
        self.assertIn("barrelRate", payload["league_benchmarks"]["values"])
        self.assertIn("board_explainer", payload)
        self.assertIn("diagnostics", payload["board_explainer"])

    def test_pick_board_explainer_reports_missing_schema_columns(self):
        edge_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-08",
                    "batter_name": "Test Batter",
                    "team": "TOR",
                    "opponent": "TB",
                    "sportsbook": "betmgm",
                    "american_odds": -125,
                }
            ]
        )

        explainer = api.build_pick_board_explainer(edge_df, pd.DataFrame(), file_statuses={})
        failed_diagnostics = [
            diagnostic
            for diagnostic in explainer["diagnostics"]
            if diagnostic["status"] == "fail"
        ]

        self.assertTrue(
            any("model_edge_pct" in diagnostic["detail"] for diagnostic in failed_diagnostics)
        )

    def test_games_summary_rolls_team_rows_up_to_covered_games(self):
        coverage_df = pd.DataFrame(
            [
                {
                    "away_team": "CLE",
                    "home_team": "ATH",
                    "game_date": "2026-05-02",
                    "first_pitch_time_utc": "2026-05-02T20:05:00Z",
                },
                {
                    "away_team": "BAL",
                    "home_team": "NYY",
                    "game_date": "2026-05-02",
                    "first_pitch_time_utc": "2026-05-02T17:35:00Z",
                },
            ]
        )
        edge_df = pd.DataFrame(
            [
                {"team": "CLE", "opponent": "ATH", "game_date": "2026-05-02", "model_edge_pct": 4.0},
                {"team": "ATH", "opponent": "CLE", "game_date": "2026-05-02", "model_edge_pct": 6.0},
                {"team": "BAL", "opponent": "NYY", "game_date": "2026-05-01", "model_edge_pct": 20.0},
            ]
        )
        picks_df = pd.DataFrame(
            [
                {"team": "ATH", "opponent": "CLE", "game_date": "2026-05-02"},
                {"team": "BAL", "opponent": "NYY", "game_date": "2026-05-01"},
            ]
        )

        rows = api.build_games_summary(edge_df, picks_df, coverage_df)

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["matchup"], "CLE vs ATH")
        self.assertEqual(rows[0]["first_pitch_time_utc"], "2026-05-02T20:05:00Z")
        self.assertEqual(rows[0]["edge_rows"], 2)
        self.assertEqual(rows[0]["recommended_picks"], 1)
        self.assertEqual(rows[0]["max_edge_pct"], 6.0)
        self.assertEqual(rows[1]["matchup"], "BAL vs NYY")
        self.assertEqual(rows[1]["edge_rows"], 0)
        self.assertEqual(rows[1]["recommended_picks"], 0)
        self.assertIsNone(rows[1]["max_edge_pct"])

    def test_safe_games_summary_falls_back_to_coverage_rows(self):
        coverage_df = pd.DataFrame(
            [
                {
                    "away_team": "PIT",
                    "home_team": "WSH",
                    "away_lineup_posted": True,
                    "home_lineup_posted": True,
                    "first_pitch_time_utc": "2026-07-04T15:05:00Z",
                }
            ]
        )
        original_build_games_summary = api.build_games_summary

        try:
            api.build_games_summary = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("bad artifact"))

            rows = api.safe_games_summary(pd.DataFrame(), pd.DataFrame(), coverage_df)
        finally:
            api.build_games_summary = original_build_games_summary

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["matchup"], "PIT vs WSH")
        self.assertEqual(rows[0]["readiness_status"], "Lineups imported")
        self.assertIn("Summary fallback", rows[0]["readiness_detail"])

    def test_dashboard_endpoint_functions_load_latest_artifacts(self):
        overview = api.overview()
        recommended = api.recommended_picks()
        file_status = api.file_status()
        report = api.report_markdown("recommended-picks")
        model_quality_report = api.report_markdown("model-quality")
        feature_backtest_report = api.report_markdown("feature-backtest")
        portfolio_rule_report = api.report_markdown("portfolio-rule-tuning")

        self.assertIn("recommended_picks_count", overview)
        self.assertIn("rows", recommended)
        self.assertIsInstance(recommended["rows"], list)
        self.assertIn("radar_rows", recommended)
        self.assertIn("radar_bet_rows", recommended)
        self.assertIsInstance(recommended["radar_bet_rows"], list)
        self.assertIn("files", file_status)
        self.assertIn("markdown", report)
        self.assertGreater(len(report["markdown"]), 0)
        self.assertIn("markdown", model_quality_report)
        self.assertGreater(len(model_quality_report["markdown"]), 0)
        self.assertIn("markdown", feature_backtest_report)
        self.assertGreater(len(feature_backtest_report["markdown"]), 0)
        self.assertIn("markdown", portfolio_rule_report)
        self.assertGreater(len(portfolio_rule_report["markdown"]), 0)

    def test_guardrail_report_refresh_commands_use_pregame_odds(self):
        pregame_only_reports = [
            "high-confidence-calibration",
            "threshold-tuning",
            "portfolio-rule-tuning",
            "dynamic-gates",
        ]

        for report_name in pregame_only_reports:
            with self.subTest(report_name=report_name):
                self.assertNotIn("--include-live-odds", api.REPORT_REFRESH_COMMANDS[report_name])

    def test_recommended_picks_endpoint_fails_soft(self):
        original_builder = api.build_recommended_picks_payload

        try:
            api.build_recommended_picks_payload = lambda request=None: (_ for _ in ()).throw(RuntimeError("boom"))
            payload = api.recommended_picks()
        finally:
            api.build_recommended_picks_payload = original_builder

        self.assertEqual(payload["rows"], [])
        self.assertEqual(payload["watchlist_rows"], [])
        self.assertEqual(payload["radar_rows"], [])
        self.assertEqual(payload["radar_bet_rows"], [])
        self.assertIn("diagnostics", payload["board_explainer"])
        self.assertTrue(payload["degraded"])

    def test_legacy_user_state_is_not_reinitialized(self):
        calls = []
        original_save_bet_log = api.save_bet_log
        original_save_bankroll_settings = api.save_bankroll_settings

        try:
            api.save_bet_log = lambda *args, **kwargs: calls.append("bet_log")
            api.save_bankroll_settings = lambda *args, **kwargs: calls.append("bankroll")

            api.ensure_user_state(api.get_legacy_username())
        finally:
            api.save_bet_log = original_save_bet_log
            api.save_bankroll_settings = original_save_bankroll_settings

        self.assertEqual(calls, [])

    def test_dashboard_artifact_sync_skips_mutable_user_state_by_default(self):
        synced_keys = {artifact_key for artifact_key, _, _ in sync_dashboard_artifacts.ARTIFACTS}
        mutable_keys = {
            artifact_key for artifact_key, _, _ in sync_dashboard_artifacts.MUTABLE_USER_STATE_ARTIFACTS
        }

        self.assertNotIn("bet_log_csv", synced_keys)
        self.assertNotIn("bankroll_settings_json", synced_keys)
        self.assertIn("bet_log_csv", mutable_keys)
        self.assertIn("bankroll_settings_json", mutable_keys)

    def test_dashboard_artifact_sync_treats_run_log_as_optional(self):
        self.assertFalse(sync_dashboard_artifacts.is_required_artifact("run_if_ready_log_csv"))
        self.assertTrue(sync_dashboard_artifacts.is_required_artifact("recommended_picks_csv"))

        summary = sync_dashboard_artifacts.format_optional_artifact_summary(
            ["run_if_ready_log_csv"]
        )

        self.assertIn("Optional artifacts unavailable", summary)
        self.assertIn("run_if_ready_log_csv", summary)
        self.assertNotIn("Missing", summary)

    def test_dashboard_artifact_sync_counts_csv_data_rows(self):
        self.assertEqual(sync_dashboard_artifacts.csv_data_row_count("a,b\n"), 0)
        self.assertEqual(sync_dashboard_artifacts.csv_data_row_count("a,b\n,\n"), 0)
        self.assertEqual(sync_dashboard_artifacts.csv_data_row_count("a,b\n1,2\n"), 1)

    def test_dashboard_artifact_sync_replaces_stored_recs_with_old_schema(self):
        original_local_count = sync_dashboard_artifacts.local_csv_data_row_count
        original_read_artifact = sync_dashboard_artifacts.read_artifact_text
        try:
            sync_dashboard_artifacts.local_csv_data_row_count = lambda path: 0
            sync_dashboard_artifacts.read_artifact_text = lambda key: (
                "game_date,batter_id,batter_name,team,opponent,sportsbook,american_odds,model_edge_pct\n"
                "2026-05-02,1,Old Pick,TOR,TB,betmgm,-120,3.1\n"
            )

            self.assertFalse(sync_dashboard_artifacts.should_preserve_existing_artifact("recommended_picks_csv"))
        finally:
            sync_dashboard_artifacts.local_csv_data_row_count = original_local_count
            sync_dashboard_artifacts.read_artifact_text = original_read_artifact

    def test_dashboard_artifact_sync_preserves_valid_stored_recs_when_local_empty(self):
        original_local_count = sync_dashboard_artifacts.local_csv_data_row_count
        original_read_artifact = sync_dashboard_artifacts.read_artifact_text
        contract = sync_dashboard_artifacts.artifact_contract_for_path(
            sync_dashboard_artifacts.RECOMMENDED_PICK_CSV_PATH
        )
        self.assertIsNotNone(contract)
        valid_header = ",".join(contract.required_columns)
        valid_row = ",".join("1" for _ in contract.required_columns)
        try:
            sync_dashboard_artifacts.local_csv_data_row_count = lambda path: 0
            sync_dashboard_artifacts.read_artifact_text = lambda key: f"{valid_header}\n{valid_row}\n"

            self.assertTrue(sync_dashboard_artifacts.should_preserve_existing_artifact("recommended_picks_csv"))
        finally:
            sync_dashboard_artifacts.local_csv_data_row_count = original_local_count
            sync_dashboard_artifacts.read_artifact_text = original_read_artifact

    def test_dashboard_artifact_sync_preserves_valid_stored_edge_when_local_schema_is_invalid(self):
        original_local_count = sync_dashboard_artifacts.local_csv_data_row_count
        original_local_matches = sync_dashboard_artifacts.local_csv_matches_current_contract
        original_read_artifact = sync_dashboard_artifacts.read_artifact_text
        contract = sync_dashboard_artifacts.artifact_contract_for_path(
            sync_dashboard_artifacts.PRESERVE_ON_EMPTY_CSV_ARTIFACT_KEYS["edge_report_csv"]
        )
        self.assertIsNotNone(contract)
        valid_header = ",".join(contract.required_columns)
        valid_row = ",".join("1" for _ in contract.required_columns)
        try:
            sync_dashboard_artifacts.local_csv_data_row_count = lambda path: 1
            sync_dashboard_artifacts.local_csv_matches_current_contract = lambda path: False
            sync_dashboard_artifacts.read_artifact_text = lambda key: f"{valid_header}\n{valid_row}\n"

            self.assertTrue(sync_dashboard_artifacts.should_preserve_existing_artifact("edge_report_csv"))
        finally:
            sync_dashboard_artifacts.local_csv_data_row_count = original_local_count
            sync_dashboard_artifacts.local_csv_matches_current_contract = original_local_matches
            sync_dashboard_artifacts.read_artifact_text = original_read_artifact

    def test_edge_report_loader_ignores_base_prediction_fallback_without_odds_schema(self):
        original_read_csv = api.read_csv
        original_recent_files = api.read_recent_edge_report_files
        original_current_date = api.current_mlb_date_string
        try:
            api.current_mlb_date_string = lambda: "2026-05-10"
            api.read_csv = lambda path: pd.DataFrame(columns=["game_date"])
            api.read_recent_edge_report_files = lambda: [
                pd.DataFrame(
                    [
                        {
                            "game_date": "2026-05-10",
                            "batter_name": "Base Only",
                            "team": "TOR",
                            "opponent": "TB",
                            "calibrated_hit_probability_pct": 61.0,
                        }
                    ]
                )
            ]

            edge_df = api.read_edge_report_for_game_date()
        finally:
            api.read_csv = original_read_csv
            api.read_recent_edge_report_files = original_recent_files
            api.current_mlb_date_string = original_current_date

        self.assertTrue(edge_df.empty)

    def test_weekly_model_retrain_scheduler_due_window(self):
        monday_after_schedule = datetime(2026, 5, 4, 9, 16, tzinfo=ZoneInfo("America/Toronto"))
        monday_before_schedule = datetime(2026, 5, 4, 9, 14, tzinfo=ZoneInfo("America/Toronto"))
        tuesday = datetime(2026, 5, 5, 9, 16, tzinfo=ZoneInfo("America/Toronto"))

        should_run, reason = api.weekly_model_retrain_due(monday_after_schedule, None, 9, 15)
        self.assertTrue(should_run)
        self.assertIn("open", reason)

        should_run, reason = api.weekly_model_retrain_due(monday_before_schedule, None, 9, 15)
        self.assertFalse(should_run)
        self.assertIn("Waiting", reason)

        week_key = api.model_retrain_week_key(monday_after_schedule)
        should_run, reason = api.weekly_model_retrain_due(monday_after_schedule, week_key, 9, 15)
        self.assertFalse(should_run)
        self.assertIn("already", reason)

        should_run, reason = api.weekly_model_retrain_due(tuesday, None, 9, 15)
        self.assertFalse(should_run)
        self.assertIn("Monday", reason)

    def test_batter_game_story_builds_plate_appearance_timeline(self):
        statcast_df = pd.DataFrame(
            [
                {
                    "game_pk": 123,
                    "inning": 1,
                    "inning_topbot": "Top",
                    "at_bat_number": 4,
                    "pitch_number": 5,
                    "events": "strikeout",
                    "description": "swinging_strike",
                    "launch_speed": None,
                    "launch_angle": None,
                    "hit_distance_sc": None,
                    "hc_x": None,
                    "hc_y": None,
                },
                {
                    "game_pk": 123,
                    "inning": 4,
                    "inning_topbot": "Top",
                    "at_bat_number": 35,
                    "pitch_number": 2,
                    "events": "single",
                    "description": "hit_into_play",
                    "launch_speed": 94.2,
                    "launch_angle": 12.1,
                    "hit_distance_sc": 164,
                    "hc_x": 112.0,
                    "hc_y": 145.0,
                },
            ]
        )

        payload = api.build_batter_game_story_payload(statcast_df, bet_result="Win", game_pk="123")

        self.assertTrue(payload["available"])
        self.assertEqual(payload["totals"]["hits"], 1)
        self.assertEqual(payload["totals"]["at_bats"], 2)
        self.assertEqual([row["abbreviation"] for row in payload["plate_appearances"]], ["K", "1B"])
        self.assertEqual(len(payload["spray_points"]), 1)
        self.assertIn("Settled: Win", payload["summary"])

    def test_today_views_filter_stale_game_date_rows(self):
        df = pd.DataFrame(
            [
                {"game_date": "2026-05-02", "team": "BAL"},
                {"game_date": "2026-05-04", "team": "TOR"},
            ]
        )

        filtered_df = api.filter_to_game_date(df, "2026-05-04")

        self.assertEqual(filtered_df["team"].tolist(), ["TOR"])
        self.assertEqual(api.latest_artifact_date(df), "2026-05-04")


if __name__ == "__main__":
    unittest.main()
