import unittest

import pandas as pd

from scripts.create_high_confidence_calibration_report import add_lineup_bucket, build_high_confidence_calibration
from scripts.tune_portfolio_rules import apply_portfolio_rule, choose_recommended_rule, summarize_selection
from scripts.tune_recommendation_thresholds import add_threshold_columns, apply_rule, prepare_threshold_rows


class ThresholdAndCalibrationReportsTest(unittest.TestCase):
    def test_add_lineup_bucket_labels_top_middle_lower(self):
        rows = pd.DataFrame({"batting_order": [1, 4, 8, None]})

        bucketed = add_lineup_bucket(rows)

        self.assertEqual(bucketed["lineup_bucket"].tolist(), ["top_1_3", "middle_4_6", "lower_7_9", "unknown"])

    def test_high_confidence_summary_dedupes_and_reports_sources(self):
        rows = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-01",
                    "game_pk": 1,
                    "batter_id": 10,
                    "join_batter_name": "one",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "model_probability": 0.70,
                    "market_probability": 0.60,
                    "blended_probability": 0.675,
                    "actual_hit": 1,
                    "american_odds": -150,
                    "batting_order": 2,
                },
                {
                    "game_date": "2026-05-01",
                    "game_pk": 1,
                    "batter_id": 10,
                    "join_batter_name": "one",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_b",
                    "model_probability": 0.70,
                    "market_probability": 0.55,
                    "blended_probability": 0.6625,
                    "actual_hit": 1,
                    "american_odds": -120,
                    "batting_order": 2,
                },
            ]
        )

        summary_df, detail_df = build_high_confidence_calibration(rows)

        self.assertIn("model", set(summary_df["source"]))
        self.assertIn("model_market_blend", set(summary_df["source"]))
        self.assertIn("sportsbook_implied", set(summary_df["source"]))
        self.assertGreaterEqual(len(detail_df), 3)

    def test_threshold_rule_applies_edge_probability_books_and_lineup_filters(self):
        rows = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-01",
                    "game_pk": 1,
                    "batter_id": 10,
                    "join_batter_name": "one",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "american_odds": -120,
                    "market_probability": 0.54,
                    "blended_probability": 0.60,
                    "actual_hit": 1,
                    "unit_profit": 0.83,
                    "batting_order": 8,
                    "opp_pitcher_games_before": 5,
                },
                {
                    "game_date": "2026-05-01",
                    "game_pk": 2,
                    "batter_id": 20,
                    "join_batter_name": "two",
                    "join_team": "BOS",
                    "join_opponent": "BAL",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "american_odds": -140,
                    "market_probability": 0.56,
                    "blended_probability": 0.58,
                    "actual_hit": 0,
                    "unit_profit": -1.0,
                    "batting_order": 8,
                    "opp_pitcher_games_before": 5,
                },
            ]
        )
        rows = add_threshold_columns(rows)

        selected = apply_rule(
            rows,
            min_edge_pct=3,
            min_probability_pct=58,
            max_implied_pct=None,
            min_american_odds=None,
            min_books=1,
            max_batting_order=None,
            strict_lineup_slots=True,
            require_pitcher_history=True,
        )

        self.assertEqual(len(selected), 1)
        self.assertEqual(selected.iloc[0]["batter_id"], 10)

    def test_prepare_threshold_rows_removes_untrusted_odds(self):
        source_df = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-04",
                    "game_pk": 1,
                    "batter_id": 1,
                    "join_batter_name": "fresh",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "american_odds": -120,
                    "model_probability": 0.60,
                    "market_probability": 0.54,
                    "blended_probability": 0.552,
                    "unit_profit": 0.83,
                    "actual_hit": 1,
                    "batting_order": 2,
                    "odds_quality_flag": "fresh_pregame",
                },
                {
                    "game_date": "2026-05-04",
                    "game_pk": 1,
                    "batter_id": 2,
                    "join_batter_name": "stale",
                    "join_team": "TOR",
                    "join_opponent": "NYY",
                    "market": "over_hits",
                    "line": 0.5,
                    "sportsbook": "book_a",
                    "american_odds": -120,
                    "model_probability": 0.70,
                    "market_probability": 0.50,
                    "blended_probability": 0.54,
                    "unit_profit": 0.83,
                    "actual_hit": 1,
                    "batting_order": 2,
                    "odds_quality_flag": "stale_pregame",
                },
            ]
        )

        output = prepare_threshold_rows(source_df)

        self.assertEqual(output["join_batter_name"].tolist(), ["fresh"])

    def test_portfolio_rule_keeps_best_value_rows_and_discounts_third_same_team_pick(self):
        rows = pd.DataFrame(
            [
                {
                    "game_date": "2026-05-04",
                    "game_pk": 1,
                    "batter_id": index,
                    "join_batter_name": name,
                    "join_team": "HOU",
                    "join_opponent": "LAD",
                    "market": "over_hits",
                    "line": 0.5,
                    "blended_probability_pct": probability,
                    "blended_edge_pct": edge,
                    "market_probability": 0.55,
                    "american_odds": -120,
                    "actual_hit": actual_hit,
                    "unit_profit": 0.83 if actual_hit else -1.0,
                }
                for index, name, probability, edge, actual_hit in [
                    (1, "Fourth", 62.0, 1.0, 1),
                    (2, "Third", 63.0, 1.0, 1),
                    (3, "Second", 64.0, 1.0, 1),
                    (4, "Best", 65.0, 1.0, 1),
                ]
            ]
        )

        selected = apply_portfolio_rule(
            rows,
            max_per_team_game=3,
            max_per_game=5,
            third_plus_stake_multiplier=0.75,
            edge_score_weight=2.0,
        )

        self.assertEqual(selected["join_batter_name"].tolist(), ["Best", "Second", "Third"])
        self.assertEqual(float(selected.iloc[2]["portfolio_stake_multiplier"]), 0.75)
        self.assertAlmostEqual(float(selected.iloc[2]["portfolio_sized_unit_profit"]), 0.6225)

    def test_portfolio_summary_tracks_drawdown_and_excluded_bets(self):
        source_rows = pd.DataFrame({"row": range(3)})
        selected_rows = pd.DataFrame(
            {
                "game_date": pd.to_datetime(["2026-05-01", "2026-05-02"]),
                "game_pk": [1, 2],
                "join_team": ["TOR", "BOS"],
                "join_opponent": ["NYY", "BAL"],
                "actual_hit": [1, 0],
                "blended_probability_pct": [62.0, 60.0],
                "blended_edge_pct": [4.0, 3.0],
                "unit_profit": [0.8, -1.0],
                "portfolio_staked_units": [1.0, 1.0],
                "portfolio_sized_unit_profit": [0.8, -1.0],
            }
        )

        summary = summarize_selection(source_rows, selected_rows)

        self.assertEqual(summary["bets"], 2)
        self.assertEqual(summary["portfolio_excluded_bets"], 1)
        self.assertEqual(summary["max_drawdown_units"], 1.0)
        self.assertEqual(summary["worst_day_units"], -1.0)

    def test_portfolio_recommendation_requires_material_validation_improvement(self):
        summary_df = pd.DataFrame(
            [
                {
                    "max_per_team_game": 3,
                    "max_per_game": 5,
                    "third_plus_stake_multiplier": 0.75,
                    "edge_score_weight": 2.0,
                    "is_current_rule": True,
                    "train_bets": 100,
                    "validation_bets": 50,
                    "train_sized_roi_pct": 5.0,
                    "validation_sized_roi_pct": 10.0,
                    "validation_sized_unit_profit": 5.0,
                    "validation_max_drawdown_units": 3.0,
                },
                {
                    "max_per_team_game": 4,
                    "max_per_game": 6,
                    "third_plus_stake_multiplier": 0.75,
                    "edge_score_weight": 2.0,
                    "is_current_rule": False,
                    "train_bets": 100,
                    "validation_bets": 50,
                    "train_sized_roi_pct": 5.0,
                    "validation_sized_roi_pct": 11.0,
                    "validation_sized_unit_profit": 6.0,
                    "validation_max_drawdown_units": 3.0,
                },
            ]
        )

        recommendation = choose_recommended_rule(
            summary_df,
            min_train_bets=25,
            min_validation_bets=25,
            min_roi_improvement_pct=2.5,
            max_drawdown_worse_multiplier=1.25,
            max_train_roi_drop_pct=0.5,
        )

        self.assertEqual(recommendation["action"], "keep_current")


if __name__ == "__main__":
    unittest.main()
