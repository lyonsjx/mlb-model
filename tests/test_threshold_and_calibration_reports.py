import unittest

import pandas as pd

from scripts.create_high_confidence_calibration_report import add_lineup_bucket, build_high_confidence_calibration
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


if __name__ == "__main__":
    unittest.main()
