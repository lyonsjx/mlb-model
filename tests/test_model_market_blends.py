import unittest

import pandas as pd

from scripts.backtest_model_market_blends import (
    build_blend_weight_validation_summary,
    best_edge_rows,
    blend_probability,
    choose_probability_weight,
    optimize_blend_weight,
    prepare_backtest_rows,
    summarize_betting_strategy,
)
from scripts.backtest_historical_sgo_model_market import (
    american_odds_to_profit,
    join_odds_to_scored_rows,
)


class ModelMarketBlendTest(unittest.TestCase):
    def test_blend_probability_uses_model_weight(self):
        model = pd.Series([0.7])
        market = pd.Series([0.5])

        self.assertAlmostEqual(blend_probability(model, market, 0.25).iloc[0], 0.55)
        self.assertAlmostEqual(blend_probability(model, market, 1.0).iloc[0], 0.70)

    def test_prepare_backtest_rows_derives_probabilities(self):
        df = pd.DataFrame(
            {
                "evaluation_date": ["2026-05-01"],
                "actual_hit": [1],
                "unit_profit": [1.2],
                "calibrated_hit_probability_pct": [62],
                "sportsbook_implied_probability_pct": [55],
            }
        )

        rows = prepare_backtest_rows(df)

        self.assertAlmostEqual(rows.iloc[0]["model_probability"], 0.62)
        self.assertAlmostEqual(rows.iloc[0]["market_probability"], 0.55)

    def test_prepare_backtest_rows_accepts_historical_rows(self):
        df = pd.DataFrame(
            {
                "game_date": ["2026-05-01"],
                "actual_hit": [1],
                "unit_profit": [1.2],
                "model_probability": [0.62],
                "market_probability": [0.55],
            }
        )

        rows = prepare_backtest_rows(df)

        self.assertEqual(rows.iloc[0]["evaluation_date"].date().isoformat(), "2026-05-01")
        self.assertAlmostEqual(rows.iloc[0]["model_probability"], 0.62)
        self.assertAlmostEqual(rows.iloc[0]["market_probability"], 0.55)

    def test_optimize_blend_weight_can_choose_market(self):
        train_df = pd.DataFrame(
            {
                "actual_hit": [1, 0, 1, 0],
                "model_probability": [0.1, 0.9, 0.2, 0.8],
                "market_probability": [0.9, 0.1, 0.8, 0.2],
            }
        )

        self.assertEqual(optimize_blend_weight(train_df, weights=[0.0, 0.5, 1.0]), 0.0)

    def test_validation_summary_can_choose_nonzero_probability_weight(self):
        df = pd.DataFrame(
            {
                "evaluation_date": pd.to_datetime(
                    ["2026-03-01", "2026-03-02", "2026-04-01", "2026-04-02"]
                ),
                "actual_hit": [1, 0, 1, 0],
                "unit_profit": [1.0, -1.0, 1.0, -1.0],
                "model_probability": [0.9, 0.1, 0.9, 0.1],
                "market_probability": [0.6, 0.4, 0.6, 0.4],
                "game_date": ["2026-03-01", "2026-03-02", "2026-04-01", "2026-04-02"],
                "game_pk": [1, 2, 3, 4],
                "join_batter_name": ["a", "b", "c", "d"],
                "join_team": ["A", "B", "C", "D"],
                "join_opponent": ["E", "F", "G", "H"],
                "market": ["over_hits"] * 4,
                "line": [0.5] * 4,
            }
        )

        summary = build_blend_weight_validation_summary(
            df,
            validation_start="2026-04-01",
            weights=[0.0, 0.5, 1.0],
        )
        chosen = choose_probability_weight(summary)

        self.assertEqual(chosen["model_weight"], 1.0)

    def test_best_edge_rows_keeps_best_book_per_batter(self):
        df = pd.DataFrame(
            {
                "evaluation_date": pd.to_datetime(["2026-05-01", "2026-05-01"]),
                "game_date": ["2026-05-01", "2026-05-01"],
                "join_batter_id": ["1", "1"],
                "join_batter_name": ["test hitter", "test hitter"],
                "join_team": ["TOR", "TOR"],
                "join_opponent": ["NYY", "NYY"],
                "join_market": ["over_hits", "over_hits"],
                "join_line": [0.5, 0.5],
                "model_probability": [0.65, 0.65],
                "market_probability": [0.55, 0.50],
            }
        )

        rows = best_edge_rows(df, "model_probability")

        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows.iloc[0]["_strategy_edge_pct"], 15.0)

    def test_summarize_betting_strategy_uses_edge_threshold(self):
        df = pd.DataFrame(
            {
                "evaluation_date": pd.to_datetime(["2026-05-01", "2026-05-01"]),
                "game_date": ["2026-05-01", "2026-05-01"],
                "join_batter_id": ["1", "2"],
                "join_batter_name": ["one", "two"],
                "join_team": ["TOR", "BOS"],
                "join_opponent": ["NYY", "BAL"],
                "join_market": ["over_hits", "over_hits"],
                "join_line": [0.5, 0.5],
                "actual_hit": [1, 0],
                "unit_profit": [1.0, -1.0],
                "model_probability": [0.65, 0.54],
                "market_probability": [0.55, 0.52],
            }
        )

        summary = summarize_betting_strategy(df, "model_probability", "model", 3)

        self.assertEqual(summary["rows"], 1)
        self.assertEqual(summary["unit_profit"], 1.0)

    def test_american_odds_to_profit_scores_one_unit_bets(self):
        self.assertEqual(american_odds_to_profit(150, 0), -1.0)
        self.assertAlmostEqual(american_odds_to_profit(150, 1), 1.5)
        self.assertAlmostEqual(american_odds_to_profit(-200, 1), 0.5)

    def test_historical_sgo_join_filters_wrong_team_match(self):
        scored_rows = pd.DataFrame(
            {
                "game_date": pd.to_datetime(["2026-05-01", "2026-05-01"]),
                "game_pk": [1, 2],
                "batter_id": [10, 11],
                "batter_name": ["Same Name", "Same Name"],
                "team": ["TOR", "BOS"],
                "opponent": ["NYY", "BAL"],
                "join_batter_name": ["same name", "same name"],
                "join_team": ["TOR", "BOS"],
                "join_opponent": ["NYY", "BAL"],
                "target_had_hit": [1, 0],
                "model_probability": [0.65, 0.65],
                "model_probability_pct": [65.0, 65.0],
            }
        )
        odds = pd.DataFrame(
            {
                "game_date": pd.to_datetime(["2026-05-01"]),
                "batter_name": ["Same Name"],
                "join_batter_name": ["same name"],
                "team": ["TOR"],
                "join_team": ["TOR"],
                "join_home_team": ["TOR"],
                "join_away_team": ["NYY"],
                "sportsbook_implied_probability_pct": [55.0],
                "american_odds": [-122],
                "sportsbook": ["testbook"],
                "market": ["over_hits"],
                "line": [0.5],
            }
        )

        joined = join_odds_to_scored_rows(odds, scored_rows)

        self.assertEqual(len(joined), 1)
        self.assertEqual(joined.iloc[0]["team"], "TOR")
        self.assertEqual(joined.iloc[0]["actual_hit"], 1)


if __name__ == "__main__":
    unittest.main()
