import unittest

import pandas as pd

from scripts.backtest_batter_hit_feature_groups import (
    evaluate_global_hit_rate_baseline,
    metrics_to_dataframe,
    rolling_date_folds,
    select_feature_groups,
)


class FeatureGroupBacktestTest(unittest.TestCase):
    def test_select_feature_groups_keeps_expected_columns(self):
        groups = select_feature_groups(
            [
                "batting_order",
                "batter_season_xwoba_before",
                "batter_recent_weighted_xwoba",
                "opp_pitcher_season_xwoba_allowed_before",
                "pitcher_split_xwoba_allowed_before",
                "matchup_batter_recent_vs_pitcher_season_xwoba_plus",
                "temperature_f",
                "wind_speed_mph",
                "park_weather_wind_out_x_air_contact",
                "platoon_advantage",
            ]
        )

        self.assertIn("lineup_context", groups)
        self.assertIn("batter_season", groups)
        self.assertIn("batter_recent", groups)
        self.assertIn("pitcher_season", groups)
        self.assertIn("pitcher_split", groups)
        self.assertIn("matchup_engineered", groups)
        self.assertIn("park_weather_context", groups)
        self.assertIn("park_weather_interactions", groups)
        self.assertIn("all_numeric", groups)

    def test_rolling_date_folds_use_prior_dates_only(self):
        df = pd.DataFrame(
            {
                "game_date": pd.to_datetime(["2026-05-01", "2026-05-01", "2026-05-02", "2026-05-03"]),
                "batter_id": [1, 2, 3, 4],
                "actual_hit": [1, 0, 1, 0],
            }
        )

        folds = rolling_date_folds(df, min_train_dates=1)

        self.assertEqual(len(folds), 2)
        self.assertEqual(folds[0][2], "2026-05-02")
        self.assertEqual(len(folds[0][0]), 2)
        self.assertEqual(len(folds[0][1]), 1)

    def test_baseline_summary_sorts_by_brier(self):
        df = pd.DataFrame(
            {
                "game_date": pd.to_datetime(["2026-05-01", "2026-05-01", "2026-05-02", "2026-05-02"]),
                "batter_id": [1, 2, 3, 4],
                "actual_hit": [1, 0, 1, 0],
            }
        )

        metric = evaluate_global_hit_rate_baseline(rolling_date_folds(df, min_train_dates=1))
        summary_df = metrics_to_dataframe([metric])

        self.assertEqual(summary_df.iloc[0]["model_name"], "baseline_global_train_hit_rate")
        self.assertEqual(summary_df.iloc[0]["rows"], 2)
        self.assertEqual(summary_df.iloc[0]["folds"], 1)


if __name__ == "__main__":
    unittest.main()
