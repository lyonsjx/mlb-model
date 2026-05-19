import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

import scripts.add_odds_to_batter_hit_predictions as odds_join
import scripts.create_daily_batter_hit_card as daily_card
import scripts.create_recommended_batter_hit_picks as recommended_picks
import webapp.backend.main as backend_main
from backend.pick_evidence_columns import PICK_DRAWER_CONTEXT_COLUMNS, PICK_EVIDENCE_COLUMNS
from scripts.add_odds_to_batter_hit_predictions import (
    american_odds_to_implied_probability,
    normalize_name,
    normalize_team,
)
from scripts.create_recommended_batter_hit_picks import (
    apply_recommended_filters,
    dedupe_to_best_pick_rows,
)


class OddsJoinHelpersTest(unittest.TestCase):
    def test_american_odds_to_implied_probability(self):
        self.assertAlmostEqual(american_odds_to_implied_probability(-250), 0.7142857)
        self.assertAlmostEqual(american_odds_to_implied_probability(150), 0.4)
        self.assertAlmostEqual(american_odds_to_implied_probability(100), 0.5)

    def test_normalize_name_removes_join_noise(self):
        self.assertEqual(normalize_name("  O'Neil Cruz Jr. "), "oneil cruz jr")
        self.assertEqual(normalize_name("D'Arnaud"), "darnaud")
        self.assertIsNone(normalize_name(float("nan")))

    def test_normalize_team_handles_source_aliases(self):
        aliases = {
            "WSN": "WSH",
            "WAS": "WSH",
            "OAK": "ATH",
            "CHW": "CWS",
            "Tampa Bay Rays": "TBR",
            "St. Louis Cardinals": "STL",
        }

        for raw_team, expected_team in aliases.items():
            with self.subTest(raw_team=raw_team):
                self.assertEqual(normalize_team(raw_team), expected_team)

    def test_add_odds_writes_blended_edge_columns(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            reports_path = temp_root / "reports"
            data_path = temp_root / "data"
            reports_path.mkdir()
            data_path.mkdir()

            original_project_root = odds_join.project_root
            original_reports_path = odds_join.REPORTS_PATH

            try:
                odds_join.project_root = temp_root
                odds_join.REPORTS_PATH = reports_path

                report_date = "2099-04-02"
                prediction_row = {
                    "game_date": report_date,
                    "batter_id": 1,
                    "batter_name": "Blend Batter",
                    "team": "TOR",
                    "opponent": "NYY",
                    "batting_order": 2,
                    "opposing_starting_pitcher_name": "Test Pitcher",
                    "batter_stand": "L",
                    "matchup_batter_stand": "L",
                    "opposing_starting_pitcher_throws": "R",
                    "calibrated_hit_probability_pct": 74.0,
                    "raw_hit_probability_pct": 74.0,
                }
                for column in [
                    "batter_season_xba_before",
                    "batter_last_7_games_xba",
                    "batter_season_xwoba_before",
                    "batter_last_7_games_xwoba",
                    "batter_season_hard_hit_rate_before",
                    "batter_last_7_games_hard_hit_rate",
                    "batter_season_barrel_rate_before",
                    "batter_last_7_games_barrel_rate",
                    "batter_season_avg_exit_velocity_before",
                    "batter_last_7_games_avg_exit_velocity",
                    "opp_pitcher_season_xba_allowed_before",
                    "opp_pitcher_season_xwoba_allowed_before",
                    "opp_pitcher_season_hard_hit_rate_allowed_before",
                    "opp_pitcher_season_barrel_rate_allowed_before",
                    "opp_pitcher_season_avg_exit_velocity_allowed_before",
                    "pitcher_split_xba_allowed_before",
                    "pitcher_split_xwoba_allowed_before",
                    "pitcher_split_hard_hit_rate_allowed_before",
                    "pitcher_split_barrel_rate_allowed_before",
                    "pitcher_split_avg_exit_velocity_allowed_before",
                ]:
                    prediction_row[column] = 0.300

                pd.DataFrame([prediction_row]).to_csv(
                    reports_path / f"batter_hit_predictions_{report_date}.csv",
                    index=False,
                )
                odds_path = data_path / "odds.csv"
                pd.DataFrame(
                    [
                        {
                            "game_date": report_date,
                            "batter_name": "Blend Batter",
                            "team": "TOR",
                            "market": "over_hits",
                            "line": 0.5,
                            "american_odds": -150,
                            "sportsbook": "testbook",
                            "home_team": "TOR",
                            "away_team": "NYY",
                        }
                    ]
                ).to_csv(odds_path, index=False)

                odds_join.add_odds_to_predictions(report_date, odds_path)
                output_df = pd.read_csv(reports_path / f"batter_hit_predictions_with_odds_{report_date}.csv")

                self.assertAlmostEqual(output_df.iloc[0]["sportsbook_implied_probability_pct"], 60.0)
                self.assertAlmostEqual(output_df.iloc[0]["raw_model_edge_pct"], 14.0)
                self.assertAlmostEqual(output_df.iloc[0]["blended_hit_probability_pct"], 70.5)
                self.assertAlmostEqual(output_df.iloc[0]["model_edge_pct"], 10.5)
            finally:
                odds_join.project_root = original_project_root
                odds_join.REPORTS_PATH = original_reports_path


class RecommendedPickFiltersTest(unittest.TestCase):
    def test_apply_recommended_filters_removes_low_quality_rows(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Keep Me",
                    "model_edge_pct": 7.0,
                    "calibrated_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Low Edge",
                    "model_edge_pct": 2.9,
                    "calibrated_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Missing Batter",
                    "model_edge_pct": 8.0,
                    "calibrated_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": True,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Wrong Event",
                    "model_edge_pct": 8.0,
                    "calibrated_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": False,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = apply_recommended_filters(
            source_df,
            min_edge=3.0,
            min_probability=55.0,
            max_implied_probability=60.0,
        )

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Keep Me"])

    def test_apply_recommended_filters_prefers_blended_probability(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Raw Only",
                    "model_edge_pct": 4.0,
                    "calibrated_hit_probability_pct": 62.0,
                    "blended_hit_probability_pct": 54.9,
                    "sportsbook_implied_probability_pct": 51.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Blended Keep",
                    "model_edge_pct": 4.0,
                    "calibrated_hit_probability_pct": 62.0,
                    "blended_hit_probability_pct": 56.0,
                    "sportsbook_implied_probability_pct": 52.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = apply_recommended_filters(
            source_df,
            min_edge=3.0,
            min_probability=55.0,
            max_implied_probability=None,
        )

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Blended Keep"])

    def test_apply_recommended_filters_preserves_columns_when_probability_filter_empties_rows(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Near Miss",
                    "model_edge_pct": 5.0,
                    "segment_calibrated_edge_pct": 5.0,
                    "calibrated_hit_probability_pct": 59.0,
                    "blended_hit_probability_pct": 59.0,
                    "segment_calibrated_probability_pct": 59.0,
                    "sportsbook_implied_probability_pct": 52.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            ]
        )

        filtered_df = apply_recommended_filters(
            source_df,
            min_edge=2.0,
            min_probability=60.0,
            max_implied_probability=62.0,
        )

        self.assertEqual(len(filtered_df), 0)
        self.assertIn("sportsbook_implied_probability_pct", filtered_df.columns)

    def test_apply_recommended_filters_rejects_untrusted_odds(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Stale Price",
                    "model_edge_pct": 10.0,
                    "blended_hit_probability_pct": 60.0,
                    "sportsbook_implied_probability_pct": 50.0,
                    "odds_quality_flag": "stale_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Fresh Price",
                    "model_edge_pct": 4.0,
                    "blended_hit_probability_pct": 56.0,
                    "sportsbook_implied_probability_pct": 52.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = apply_recommended_filters(
            source_df,
            min_edge=3.0,
            min_probability=55.0,
            max_implied_probability=None,
        )

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Fresh Price"])

    def test_apply_recommended_filters_rejects_prices_worse_than_floor(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Playable",
                    "model_edge_pct": 3.0,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 60.0,
                    "american_odds": -190,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Chalky",
                    "model_edge_pct": 3.0,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 67.0,
                    "american_odds": -220,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = apply_recommended_filters(
            source_df,
            min_edge=3.0,
            min_probability=55.0,
            max_implied_probability=None,
            min_american_odds=-200,
        )

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Playable"])

    def test_backend_recommendation_builder_rejects_untrusted_odds(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Stale UI Pick",
                    "model_edge_pct": 8.0,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 54.0,
                    "odds_quality_flag": "stale_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Fresh UI Pick",
                    "model_edge_pct": 3.0,
                    "blended_hit_probability_pct": 61.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = backend_main.build_recommendation_candidate_df(source_df)

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Fresh UI Pick"])

    def test_dedupe_to_best_pick_rows_keeps_best_unique_book(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-02",
                    "batter_id": 1,
                    "batter_name": "Best Batter",
                    "team": "TOR",
                    "opponent": "MIN",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -130,
                    "model_edge_pct": 4.0,
                },
                {
                    "game_date": "2026-05-02",
                    "batter_id": 1,
                    "batter_name": "Best Batter",
                    "team": "TOR",
                    "opponent": "MIN",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -120,
                    "model_edge_pct": 5.0,
                },
                {
                    "game_date": "2026-05-02",
                    "batter_id": 1,
                    "batter_name": "Best Batter",
                    "team": "TOR",
                    "opponent": "MIN",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "DraftKings ",
                    "american_odds": -118,
                    "model_edge_pct": 4.5,
                },
                {
                    "game_date": "2026-05-02",
                    "batter_id": 1,
                    "batter_name": "Best Batter",
                    "team": "TOR",
                    "opponent": "MIN",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "fanduel",
                    "american_odds": -115,
                    "model_edge_pct": 6.0,
                },
            ]
        )

        picks_df = dedupe_to_best_pick_rows(source_df)

        self.assertEqual(len(picks_df), 1)
        self.assertEqual(picks_df.iloc[0]["sportsbook"], "fanduel")
        self.assertEqual(picks_df.iloc[0]["available_books_count"], 2)
        self.assertIn("draftkings -120 edge 5.0%", picks_df.iloc[0]["other_books"])


class EmptyPregameWorkflowTest(unittest.TestCase):
    def test_recommended_report_preserves_drawer_evidence_columns(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            reports_path = temp_root / "reports"
            reports_path.mkdir()

            original_picks_project_root = recommended_picks.project_root
            original_picks_reports_path = recommended_picks.reports_path

            try:
                recommended_picks.project_root = temp_root
                recommended_picks.reports_path = reports_path

                report_date = "2099-04-04"
                pd.DataFrame(
                    [
                        {
                            "game_date": report_date,
                            "batter_id": 42,
                            "batter_name": "Evidence Batter",
                            "team": "TOR",
                            "opponent": "NYY",
                            "market": "over_hits",
                            "line": 0.5,
                            "batting_order": 2,
                            "opposing_starting_pitcher_name": "Evidence Pitcher",
                            "batter_stand": "S",
                            "matchup_batter_stand": "L",
                            "opposing_starting_pitcher_throws": "R",
                            "sportsbook": "testbook",
                            "american_odds": -110,
                            "sportsbook_implied_probability_pct": 52.4,
                            "calibrated_hit_probability_pct": 66.0,
                            "blended_hit_probability_pct": 60.0,
                            "raw_hit_probability_pct": 66.0,
                            "raw_model_edge_pct": 13.6,
                            "model_edge_pct": 7.6,
                            "odds_quality_flag": "fresh_pregame",
                            "data_quality_flag": "complete_matchup",
                            "event_matchup_matches_prediction": True,
                            "missing_batter_features": False,
                            "missing_pitcher_features": False,
                            "batter_season_xwoba_before": 0.345,
                            "batter_season_hard_hit_rate_before": 0.470,
                            "batter_season_barrel_rate_before": 0.120,
                            "opp_pitcher_season_xwoba_allowed_before": 0.330,
                            "pitcher_split_xwoba_allowed_before": 0.315,
                        }
                    ]
                ).to_csv(reports_path / f"batter_hit_predictions_with_odds_{report_date}.csv", index=False)

                recommended_picks.create_recommended_batter_hit_picks(
                    report_date,
                    min_edge=3.0,
                    min_probability=55.0,
                    max_implied_probability=None,
                    min_american_odds=-200,
                )

                picks_df = pd.read_csv(reports_path / f"recommended_batter_hit_picks_{report_date}.csv")

                self.assertEqual(len(picks_df), 1)
                for column in [*PICK_DRAWER_CONTEXT_COLUMNS, *PICK_EVIDENCE_COLUMNS]:
                    self.assertIn(column, picks_df.columns)
                self.assertEqual(picks_df.iloc[0]["matchup_batter_stand"], "L")
                self.assertAlmostEqual(picks_df.iloc[0]["batter_season_xwoba_before"], 0.345)
                self.assertAlmostEqual(picks_df.iloc[0]["pitcher_split_xwoba_allowed_before"], 0.315)
            finally:
                recommended_picks.project_root = original_picks_project_root
                recommended_picks.reports_path = original_picks_reports_path

    def test_empty_prediction_join_writes_empty_downstream_artifacts(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            reports_path = temp_root / "reports"
            data_path = temp_root / "data"
            reports_path.mkdir()
            data_path.mkdir()

            original_odds_project_root = odds_join.project_root
            original_odds_reports_path = odds_join.REPORTS_PATH
            original_card_project_root = daily_card.project_root
            original_picks_project_root = recommended_picks.project_root
            original_picks_reports_path = recommended_picks.reports_path

            try:
                odds_join.project_root = temp_root
                odds_join.REPORTS_PATH = reports_path
                daily_card.project_root = temp_root
                recommended_picks.project_root = temp_root
                recommended_picks.reports_path = reports_path

                report_date = "2099-04-01"
                pd.DataFrame(
                    columns=[
                        "game_date",
                        "batter_id",
                        "batter_name",
                        "team",
                        "opponent",
                        "batting_order",
                        "opposing_starting_pitcher_name",
                        "batter_stand",
                        "matchup_batter_stand",
                        "opposing_starting_pitcher_throws",
                        "calibrated_hit_probability_pct",
                        "raw_hit_probability_pct",
                    ]
                ).to_csv(reports_path / f"batter_hit_predictions_{report_date}.csv", index=False)

                odds_path = data_path / "odds.csv"
                pd.DataFrame(
                    [
                        {
                            "game_date": report_date,
                            "batter_name": "Test Batter",
                            "team": "TOR",
                            "market": "over_hits",
                            "line": 0.5,
                            "american_odds": -110,
                            "sportsbook": "testbook",
                            "home_team": "TOR",
                            "away_team": "NYY",
                        }
                    ]
                ).to_csv(odds_path, index=False)

                odds_join.add_odds_to_predictions(report_date, odds_path)
                daily_card.create_daily_batter_hit_card(report_date, min_edge=3.0)
                recommended_picks.create_recommended_batter_hit_picks(
                    report_date,
                    min_edge=3.0,
                    min_probability=55.0,
                    max_implied_probability=None,
                )

                edge_df = pd.read_csv(
                    reports_path / f"batter_hit_predictions_with_odds_{report_date}.csv"
                )
                picks_df = pd.read_csv(
                    reports_path / f"recommended_batter_hit_picks_{report_date}.csv"
                )

                self.assertEqual(len(edge_df), 0)
                self.assertEqual(len(picks_df), 0)
                self.assertIn("model_edge_pct", edge_df.columns)
                self.assertIn("batter_season_xwoba_before", picks_df.columns)
                self.assertIn("pitcher_split_xwoba_allowed_before", picks_df.columns)
                self.assertTrue((reports_path / f"daily_batter_hit_card_{report_date}.md").exists())
                self.assertTrue(
                    (reports_path / f"recommended_batter_hit_picks_{report_date}.md").exists()
                )
            finally:
                odds_join.project_root = original_odds_project_root
                odds_join.REPORTS_PATH = original_odds_reports_path
                daily_card.project_root = original_card_project_root
                recommended_picks.project_root = original_picks_project_root
                recommended_picks.reports_path = original_picks_reports_path

    def test_empty_recommended_run_updates_latest_when_source_rows_exist(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            reports_path = temp_root / "reports"
            reports_path.mkdir()

            original_picks_project_root = recommended_picks.project_root
            original_picks_reports_path = recommended_picks.reports_path

            try:
                recommended_picks.project_root = temp_root
                recommended_picks.reports_path = reports_path

                report_date = "2099-04-03"
                latest_path = reports_path / "latest_recommended_batter_hit_picks.csv"
                pd.DataFrame(
                    [
                        {
                            "game_date": report_date,
                            "batter_id": 99,
                            "batter_name": "Existing Pick",
                            "team": "NYM",
                            "opponent": "COL",
                            "sportsbook": "betmgm",
                            "american_odds": -125,
                            "model_edge_pct": 5.5,
                        }
                    ]
                ).to_csv(latest_path, index=False)
                (reports_path / "latest_recommended_batter_hit_picks.md").write_text("Existing pick")

                pd.DataFrame(
                    [
                        {
                            "game_date": report_date,
                            "batter_id": 1,
                            "batter_name": "Low Edge",
                            "team": "TOR",
                            "opponent": "NYY",
                            "sportsbook": "testbook",
                            "american_odds": -300,
                            "sportsbook_implied_probability_pct": 75.0,
                            "calibrated_hit_probability_pct": 55.0,
                            "blended_hit_probability_pct": 55.0,
                            "raw_hit_probability_pct": 55.0,
                            "raw_model_edge_pct": -20.0,
                            "model_edge_pct": -20.0,
                            "odds_quality_flag": "fresh_pregame",
                            "data_quality_flag": "complete_matchup",
                            "event_matchup_matches_prediction": True,
                            "missing_batter_features": False,
                            "missing_pitcher_features": False,
                        }
                    ]
                ).to_csv(reports_path / f"batter_hit_predictions_with_odds_{report_date}.csv", index=False)

                recommended_picks.create_recommended_batter_hit_picks(
                    report_date,
                    min_edge=3.0,
                    min_probability=55.0,
                    max_implied_probability=None,
                )

                latest_df = pd.read_csv(latest_path)
                dated_df = pd.read_csv(reports_path / f"recommended_batter_hit_picks_{report_date}.csv")

                self.assertEqual(len(latest_df), 0)
                self.assertEqual(len(dated_df), 0)
            finally:
                recommended_picks.project_root = original_picks_project_root
                recommended_picks.reports_path = original_picks_reports_path

    def test_empty_recommended_run_preserves_latest_when_source_board_empty(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            reports_path = temp_root / "reports"
            reports_path.mkdir()

            original_picks_project_root = recommended_picks.project_root
            original_picks_reports_path = recommended_picks.reports_path

            try:
                recommended_picks.project_root = temp_root
                recommended_picks.reports_path = reports_path

                report_date = "2099-04-04"
                latest_path = reports_path / "latest_recommended_batter_hit_picks.csv"
                pd.DataFrame(
                    [
                        {
                            "game_date": report_date,
                            "batter_id": 99,
                            "batter_name": "Existing Pick",
                            "team": "NYM",
                            "opponent": "COL",
                            "sportsbook": "betmgm",
                            "american_odds": -125,
                            "model_edge_pct": 5.5,
                        }
                    ]
                ).to_csv(latest_path, index=False)
                (reports_path / "latest_recommended_batter_hit_picks.md").write_text("Existing pick")

                pd.DataFrame(
                    columns=[
                        "game_date",
                        "batter_id",
                        "batter_name",
                        "team",
                        "opponent",
                        "sportsbook",
                        "american_odds",
                        "sportsbook_implied_probability_pct",
                        "calibrated_hit_probability_pct",
                        "blended_hit_probability_pct",
                        "raw_hit_probability_pct",
                        "raw_model_edge_pct",
                        "model_edge_pct",
                        "odds_quality_flag",
                        "data_quality_flag",
                        "event_matchup_matches_prediction",
                        "missing_batter_features",
                        "missing_pitcher_features",
                    ]
                ).to_csv(reports_path / f"batter_hit_predictions_with_odds_{report_date}.csv", index=False)

                recommended_picks.create_recommended_batter_hit_picks(
                    report_date,
                    min_edge=3.0,
                    min_probability=55.0,
                    max_implied_probability=None,
                )

                latest_df = pd.read_csv(latest_path)
                dated_df = pd.read_csv(reports_path / f"recommended_batter_hit_picks_{report_date}.csv")

                self.assertEqual(latest_df["batter_name"].tolist(), ["Existing Pick"])
                self.assertEqual(len(dated_df), 0)
            finally:
                recommended_picks.project_root = original_picks_project_root
                recommended_picks.reports_path = original_picks_reports_path


if __name__ == "__main__":
    unittest.main()
