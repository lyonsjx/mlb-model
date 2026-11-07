import unittest

import pandas as pd

import webapp.backend.main as api
from webapp.backend.main import (
    BET_LOG_COLUMNS,
    add_bet_sizing,
    build_pick_board_explainer,
    build_pick_radar_rows,
    build_recommendation_candidate_df,
    build_strategy_recommendation_portfolio,
    build_strategy_recommendation_rows,
    build_watchlist_candidate_df,
    filter_pick_records_excluding_contexts,
    normalize_bet_log_df,
    pick_context_identity,
    row_recommendation_block_reason,
    strategy_thresholds,
)


class StrategyModeTest(unittest.TestCase):
    def test_lower_tier_pick_filter_uses_player_game_context(self):
        official_row = {
            "game_date": "2026-05-08",
            "batter_id": "123",
            "batter_name": "Same Player",
            "team": "COL",
            "opponent": "PHI",
            "market": "over_hits",
            "line": 0.5,
            "sportsbook": "espnbet",
            "american_odds": -150,
        }
        duplicate_lower_tier = {
            **official_row,
            "recommendation_tier": "Radar",
            "sportsbook": "draftkings",
            "american_odds": -145,
        }
        unique_lower_tier = {
            **official_row,
            "batter_id": "456",
            "batter_name": "Different Player",
            "recommendation_tier": "Radar",
        }

        filtered_rows = filter_pick_records_excluding_contexts(
            [duplicate_lower_tier, unique_lower_tier],
            {pick_context_identity(official_row)},
        )

        self.assertEqual(filtered_rows, [unique_lower_tier])

    def test_selective_strategy_uses_backtest_thresholds(self):
        thresholds = strategy_thresholds({"strategy_mode": "selective"})

        self.assertEqual(thresholds["min_edge_pct"], 3.0)
        self.assertEqual(thresholds["min_probability_pct"], 62.0)
        self.assertEqual(thresholds["max_implied_probability_pct"], 62.0)
        self.assertIsNone(thresholds["min_american_odds"])

    def test_recommendation_builder_rejects_prices_worse_than_strategy_floor(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Playable Price",
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 60.0,
                    "sportsbook": "betmgm",
                    "american_odds": -150,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Much Chalk",
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 68.0,
                    "sportsbook": "betmgm",
                    "american_odds": -220,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = build_recommendation_candidate_df(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Playable Price"])
        self.assertEqual(
            row_recommendation_block_reason(source_df.iloc[1], {"strategy_mode": "balanced"}),
            "Implied probability above 62%",
        )

    def test_price_blocked_rows_stay_available_as_watchlist_and_radar_price_targets(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Wait For Better Price",
                    "team": "BOS",
                    "opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 68.8,
                    "sportsbook": "betmgm",
                    "american_odds": -220,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        watchlist_df = build_watchlist_candidate_df(source_df, {"strategy_mode": "balanced"})
        radar_rows = build_pick_radar_rows(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(watchlist_df["batter_name"].tolist(), ["Wait For Better Price"])
        self.assertEqual(radar_rows[0]["radar_status"], "Wait for price")
        self.assertEqual(radar_rows[0]["target_american_odds"], -163)

    def test_watchlist_filters_stale_odds_rows(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Stale Watchlist",
                    "team": "BOS",
                    "opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "model_edge_pct": 2.2,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 68.8,
                    "sportsbook": "betmgm",
                    "american_odds": -220,
                    "odds_quality_flag": "stale_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Stale Watchlist",
                    "team": "BOS",
                    "opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 67.0,
                    "sportsbook": "fanduel",
                    "american_odds": -205,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        watchlist_df = build_watchlist_candidate_df(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(watchlist_df["sportsbook"].tolist(), ["fanduel"])

    def test_radar_filters_stale_odds_rows(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Fresh Radar",
                    "team": "BOS",
                    "opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 67.0,
                    "sportsbook": "fanduel",
                    "american_odds": -205,
                    "odds_quality_flag": "fresh_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "game_date": "2026-05-03",
                    "batter_id": "2",
                    "batter_name": "Stale Only",
                    "team": "ATL",
                    "opponent": "PHI",
                    "market": "over_hits",
                    "line": 0.5,
                    "model_edge_pct": 3.0,
                    "blended_hit_probability_pct": 70.0,
                    "sportsbook_implied_probability_pct": 66.0,
                    "sportsbook": "betmgm",
                    "american_odds": -200,
                    "odds_quality_flag": "stale_pregame",
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        radar_rows = build_pick_radar_rows(source_df, {"strategy_mode": "balanced"})

        self.assertEqual([row["batter_name"] for row in radar_rows], ["Fresh Radar"])

    def test_recommendation_portfolio_dedupes_sportsbook_name_variants(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Variant Book",
                    "team": "SEA",
                    "opponent": "LAA",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "DraftKings",
                    "american_odds": -120,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Variant Book",
                    "team": "SEA",
                    "opponent": "LAA",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": " draftkings ",
                    "american_odds": -118,
                    "model_edge_pct": 2.1,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Variant Book",
                    "team": "SEA",
                    "opponent": "LAA",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "fanduel",
                    "american_odds": -115,
                    "model_edge_pct": 2.05,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        official_df, _ = build_strategy_recommendation_portfolio(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(len(official_df), 1)
        self.assertEqual(str(official_df.iloc[0]["sportsbook"]).strip().lower(), "draftkings")
        self.assertEqual(int(official_df.iloc[0]["available_books_count"]), 2)
        self.assertIn("fanduel -115 edge 2.0%", str(official_df.iloc[0]["other_books"]))

    def test_recommendation_portfolio_dedupes_name_variants_for_same_batter_id(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "J. Player",
                    "team": "SEA",
                    "opponent": "LAA",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -120,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Jordan Player Jr.",
                    "team": "SEA",
                    "opponent": "LAA",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "fanduel",
                    "american_odds": -115,
                    "model_edge_pct": 2.1,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        official_df, _ = build_strategy_recommendation_portfolio(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(len(official_df), 1)
        self.assertEqual(official_df.iloc[0]["batter_name"], "Jordan Player Jr.")
        self.assertEqual(int(official_df.iloc[0]["available_books_count"]), 2)

    def test_strategy_filter_applies_tuned_edge_and_probability_gates(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Keep",
                    "model_edge_pct": 3.1,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 60.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Low Probability",
                    "model_edge_pct": 5.0,
                    "blended_hit_probability_pct": 61.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Low Edge",
                    "model_edge_pct": 1.0,
                    "blended_hit_probability_pct": 66.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = build_recommendation_candidate_df(source_df, {"strategy_mode": "selective"})

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Keep"])

    def test_strategy_filter_uses_segment_calibrated_gate_metrics_when_available(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Raw Edge Only",
                    "model_edge_pct": 5.0,
                    "blended_hit_probability_pct": 65.0,
                    "segment_calibrated_edge_pct": 1.5,
                    "segment_calibrated_probability_pct": 59.5,
                    "sportsbook_implied_probability_pct": 60.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Calibrated Keep",
                    "model_edge_pct": 5.0,
                    "blended_hit_probability_pct": 65.0,
                    "segment_calibrated_edge_pct": 2.5,
                    "segment_calibrated_probability_pct": 62.5,
                    "sportsbook_implied_probability_pct": 60.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = build_recommendation_candidate_df(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Calibrated Keep"])

    def test_strategy_filter_falls_back_when_segment_gate_metrics_are_empty(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-09",
                    "batter_id": "1",
                    "batter_name": "Fallback Keep",
                    "team": "TOR",
                    "opponent": "TB",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -120,
                    "model_edge_pct": 3.0,
                    "blended_hit_probability_pct": 62.0,
                    "segment_calibrated_edge_pct": None,
                    "segment_calibrated_probability_pct": None,
                    "sportsbook_implied_probability_pct": 54.5,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "game_date": "2026-05-09",
                    "batter_id": "2",
                    "batter_name": "Fallback Drop",
                    "team": "TOR",
                    "opponent": "TB",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -120,
                    "model_edge_pct": 1.0,
                    "blended_hit_probability_pct": 62.0,
                    "segment_calibrated_edge_pct": None,
                    "segment_calibrated_probability_pct": None,
                    "sportsbook_implied_probability_pct": 54.5,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        official_df, _ = build_strategy_recommendation_portfolio(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(official_df["batter_name"].tolist(), ["Fallback Keep"])

    def test_radar_rows_fall_back_when_segment_gate_metrics_are_empty(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-09",
                    "batter_id": "1",
                    "batter_name": "Radar Fallback",
                    "team": "TOR",
                    "opponent": "TB",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -120,
                    "model_edge_pct": 3.0,
                    "blended_hit_probability_pct": 62.0,
                    "segment_calibrated_edge_pct": None,
                    "segment_calibrated_probability_pct": None,
                    "sportsbook_implied_probability_pct": 54.5,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            ]
        )

        rows = build_pick_radar_rows(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["radar_status"], "Green light")
        self.assertEqual(rows[0]["target_implied_probability_pct"], 60.0)

    def test_high_probability_rows_need_extra_calibrated_edge_cushion(self):
        row = pd.Series(
            {
                "model_edge_pct": 8.0,
                "blended_hit_probability_pct": 76.0,
                "segment_calibrated_edge_pct": 5.9,
                "segment_calibrated_probability_pct": 75.0,
                "sportsbook_implied_probability_pct": 60.0,
                "american_odds": -150,
            }
        )

        self.assertEqual(
            row_recommendation_block_reason(row, {"strategy_mode": "balanced"}),
            "75%+ probability needs 6.0%+ calibrated edge",
        )

    def test_lower_lineup_slots_need_edge_and_probability_together(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Seventh Low Edge",
                    "batting_order": 7,
                    "model_edge_pct": 2.5,
                    "blended_hit_probability_pct": 64.0,
                    "sportsbook_implied_probability_pct": 60.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Seventh Keep",
                    "batting_order": 7,
                    "model_edge_pct": 3.1,
                    "blended_hit_probability_pct": 61.0,
                    "sportsbook_implied_probability_pct": 58.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        filtered_df = build_recommendation_candidate_df(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(filtered_df["batter_name"].tolist(), ["Seventh Keep"])

    def test_lower_lineup_blocker_explains_segment_calibrated_edge_rows(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-07-07",
                    "batter_id": "lower-1",
                    "batter_name": "Lower Order",
                    "team": "LAA",
                    "opponent": "BOS",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "fanduel",
                    "american_odds": -135,
                    "model_edge_pct": 1.0,
                    "segment_calibrated_edge_pct": 2.5,
                    "blended_hit_probability_pct": 60.5,
                    "segment_calibrated_probability_pct": 61.0,
                    "sportsbook_implied_probability_pct": 57.4,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                    "batting_order": 8,
                },
            ]
        )

        rows = build_strategy_recommendation_rows(source_df, {"strategy_mode": "balanced"})
        explainer = build_pick_board_explainer(source_df, rows, {"strategy_mode": "balanced"})

        self.assertEqual(len(rows), 0)
        self.assertEqual(explainer["status"], "blocked")
        self.assertEqual(explainer["detail"], "Batting 8-9 needs 4.0%+ edge")
        self.assertNotEqual(explainer["status"], "error")

    def test_missing_edge_column_does_not_break_empty_board_explainer(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Missing Edge",
                    "team": "TOR",
                    "opponent": "TB",
                    "blended_hit_probability_pct": 60.0,
                    "sportsbook_implied_probability_pct": 55.0,
                },
            ]
        )

        rows = build_strategy_recommendation_rows(source_df, {"strategy_mode": "balanced"})
        explainer = build_pick_board_explainer(source_df, rows, {"strategy_mode": "balanced"})

        self.assertEqual(len(rows), 0)
        self.assertEqual(explainer["status"], "blocked")
        self.assertEqual(explainer["detail"], "Missing edge values")
        self.assertEqual(explainer["rows_evaluated"], 1)

    def test_prediction_rows_without_odds_explain_matched_odds_gap(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "No Odds",
                    "team": "TOR",
                    "opponent": "TB",
                    "calibrated_hit_probability_pct": 60.0,
                },
            ]
        )

        rows = build_strategy_recommendation_rows(source_df, {"strategy_mode": "balanced"})
        explainer = build_pick_board_explainer(source_df, rows, {"strategy_mode": "balanced"})

        self.assertEqual(len(rows), 0)
        self.assertEqual(explainer["detail"], "No matched odds available")

    def test_strategy_recommendation_rows_are_tagged(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": "1",
                    "batter_name": "Tagged",
                    "team": "BOS",
                    "opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "fanduel",
                    "american_odds": 120,
                    "model_edge_pct": 3.2,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        rows = build_strategy_recommendation_rows(source_df, {"strategy_mode": "selective"})

        self.assertEqual(rows["strategy_mode"].tolist(), ["selective"])

    def test_portfolio_cap_keeps_best_three_same_team_game(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-03",
                    "batter_id": str(index),
                    "batter_name": name,
                    "team": "HOU",
                    "opponent": "LAD",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "betmgm",
                    "american_odds": -120,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": probability,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
                for index, (name, probability) in enumerate(
                    [
                        ("Fifth Best", 60.0),
                        ("Fourth Best", 63.0),
                        ("Third Best", 64.0),
                        ("Second Best", 65.0),
                        ("Best", 66.0),
                    ],
                    start=1,
                )
            ]
        )

        official_df, overflow_df = build_strategy_recommendation_portfolio(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(official_df["batter_name"].tolist(), ["Best", "Second Best", "Third Best"])
        self.assertEqual(len(overflow_df), 2)
        self.assertEqual(official_df.iloc[2]["portfolio_warning"], "3rd same-team pick")
        self.assertEqual(float(official_df.iloc[2]["portfolio_stake_multiplier"]), 0.75)
        self.assertTrue(overflow_df["watchlist_reason"].str.contains("4th+ hitter", regex=False).all())

    def test_portfolio_cap_limits_full_game_to_five_official_picks(self):
        rows = []
        for index in range(3):
            rows.append(
                {
                    "game_date": "2026-05-03",
                    "batter_id": f"H{index}",
                    "batter_name": f"Houston {index}",
                    "team": "HOU",
                    "opponent": "LAD",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "betmgm",
                    "american_odds": -120,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 66.0 - index,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            )
            rows.append(
                {
                    "game_date": "2026-05-03",
                    "batter_id": f"L{index}",
                    "batter_name": f"Dodger {index}",
                    "team": "LAD",
                    "opponent": "HOU",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "betmgm",
                    "american_odds": -120,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 65.5 - index,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            )

        official_df, overflow_df = build_strategy_recommendation_portfolio(pd.DataFrame(rows), {"strategy_mode": "balanced"})

        self.assertEqual(len(official_df), 5)
        self.assertEqual(len(overflow_df), 1)
        self.assertIn("6th+ hitter", overflow_df.iloc[0]["watchlist_reason"])

    def test_portfolio_stake_multiplier_trims_suggested_units(self):
        sized_df = add_bet_sizing(
            pd.DataFrame(
                [
                    {
                        "batter_name": "Trimmed",
                        "model_edge_pct": 1.0,
                        "batting_order": 2,
                        "portfolio_stake_multiplier": 0.75,
                    }
                ]
            ),
            {
                "current_bankroll": 1000,
                "unit_pct": 1,
                "standard_units": 1,
                "strong_edge_units": 1.5,
                "strong_edge_threshold_pct": 6,
                "max_units_per_pick": 2,
            },
        )

        self.assertEqual(float(sized_df.iloc[0]["suggested_units"]), 0.75)
        self.assertEqual(float(sized_df.iloc[0]["suggested_stake_dollars"]), 7.5)

    def test_watchlist_uses_softer_edge_gate_than_recommendations(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Near Miss",
                    "model_edge_pct": 1.8,
                    "blended_hit_probability_pct": 60.0,
                    "sportsbook_implied_probability_pct": 60.0,
                    "sportsbook": "betmgm",
                    "american_odds": -150,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
                {
                    "batter_name": "Too Thin",
                    "model_edge_pct": 1.6,
                    "blended_hit_probability_pct": 64.0,
                    "sportsbook_implied_probability_pct": 60.0,
                    "sportsbook": "betmgm",
                    "american_odds": -175,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                },
            ]
        )

        recommended_df = build_recommendation_candidate_df(source_df, {"strategy_mode": "balanced"})
        watchlist_df = build_watchlist_candidate_df(source_df, {"strategy_mode": "balanced"})

        self.assertEqual(len(recommended_df), 0)
        self.assertEqual(watchlist_df["batter_name"].tolist(), ["Near Miss"])

    def test_existing_bet_logs_get_untracked_strategy(self):
        bet_log_df = pd.DataFrame(
            [
                {
                    column: ""
                    for column in BET_LOG_COLUMNS
                    if column != "strategy_mode"
                }
            ]
        )

        normalized_df = normalize_bet_log_df(bet_log_df)

        self.assertEqual(normalized_df.iloc[0]["strategy_mode"], "untracked")

    def test_recommended_payload_does_not_promote_fallback_when_current_board_has_rows(self):
        current_edge_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-09",
                    "batter_id": "1",
                    "batter_name": "Current Near Miss",
                    "team": "SF",
                    "opponent": "PIT",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "betmgm",
                    "american_odds": -150,
                    "model_edge_pct": 0.2,
                    "blended_hit_probability_pct": 60.2,
                    "sportsbook_implied_probability_pct": 60.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            ]
        )
        fallback_picks_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-09",
                    "batter_id": "2",
                    "batter_name": "Stale Fallback",
                    "team": "DET",
                    "opponent": "KC",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "betmgm",
                    "american_odds": -175,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 65.0,
                    "sportsbook_implied_probability_pct": 63.0,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            ]
        )

        patches = {
            "current_username": lambda request=None: "test-user",
            "read_bankroll_settings": lambda username: api.DEFAULT_BANKROLL_SETTINGS,
            "read_dashboard_preferences": lambda username: {"strategy_mode": "balanced"},
            "read_pick_states": lambda username: {},
            "read_bet_log": lambda username: pd.DataFrame(columns=api.BET_LOG_COLUMNS),
            "get_current_file_statuses": lambda username: {},
            "read_edge_report_for_game_date": lambda: current_edge_df,
            "enrich_pick_evidence_from_statcast": lambda df: df,
            "read_csv": lambda path: fallback_picks_df
            if path == api.LATEST_FILES["recommended_picks_csv"]
            else pd.DataFrame(),
            "build_watchlist_rows_with_fallback": lambda edge_df, username, preferences: [],
            "build_pick_radar_rows": lambda edge_df, preferences: [],
            "build_pick_radar_bet_rows": lambda edge_df, username, preferences, radar_rows: [],
            "league_benchmarks_payload": lambda target_date=None: {},
            "evidence_metadata_payload": lambda: {},
        }
        originals = {name: getattr(api, name) for name in patches}

        try:
            for name, replacement in patches.items():
                setattr(api, name, replacement)

            payload = api.build_recommended_picks_payload()
        finally:
            for name, original in originals.items():
                setattr(api, name, original)

        self.assertEqual(payload["rows"], [])
        self.assertEqual(payload["board_explainer"]["status"], "blocked")

    def test_recommended_payload_uses_current_saved_picks_when_edge_board_schema_is_missing(self):
        fallback_game_date = api.current_mlb_date_string()
        fallback_picks_df = pd.DataFrame(
            [
                {
                    "game_date": fallback_game_date,
                    "batter_id": "1",
                    "batter_name": "Saved Pick",
                    "team": "TEX",
                    "opponent": "CHC",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "draftkings",
                    "american_odds": -150,
                    "sportsbook_implied_probability_pct": 60.0,
                    "model_edge_pct": 2.0,
                    "blended_hit_probability_pct": 64.0,
                    "calibrated_hit_probability_pct": 66.3,
                    "data_quality_flag": "complete_matchup",
                    "event_matchup_matches_prediction": True,
                    "missing_batter_features": False,
                    "missing_pitcher_features": False,
                }
            ]
        )

        patches = {
            "current_username": lambda request=None: "test-user",
            "read_bankroll_settings": lambda username: api.DEFAULT_BANKROLL_SETTINGS,
            "read_dashboard_preferences": lambda username: {"strategy_mode": "balanced"},
            "read_pick_states": lambda username: {},
            "read_bet_log": lambda username: pd.DataFrame(columns=api.BET_LOG_COLUMNS),
            "get_current_file_statuses": lambda username: {"edge_report_csv": {"exists": True}},
            "read_edge_report_for_game_date": lambda: pd.DataFrame(),
            "enrich_pick_evidence_from_statcast": lambda df: df,
            "read_csv": lambda path: fallback_picks_df
            if path == api.LATEST_FILES["recommended_picks_csv"]
            else pd.DataFrame(),
            "build_watchlist_rows_with_fallback": lambda edge_df, username, preferences: [],
            "build_pick_radar_rows": lambda edge_df, preferences: [],
            "build_pick_radar_bet_rows": lambda edge_df, username, preferences, radar_rows: [],
            "league_benchmarks_payload": lambda target_date=None: {},
            "evidence_metadata_payload": lambda: {},
        }
        originals = {name: getattr(api, name) for name in patches}

        try:
            for name, replacement in patches.items():
                setattr(api, name, replacement)

            payload = api.build_recommended_picks_payload()
        finally:
            for name, original in originals.items():
                setattr(api, name, original)

        self.assertEqual([row["batter_name"] for row in payload["rows"]], ["Saved Pick"])
        self.assertEqual(payload["board_explainer"]["status"], "ready")


if __name__ == "__main__":
    unittest.main()
