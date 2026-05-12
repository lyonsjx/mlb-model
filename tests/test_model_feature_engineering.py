import unittest

import pandas as pd

from scripts.model_feature_engineering import (
    EXPECTED_STAT_DELTA_FEATURES,
    LEAGUE_ADJUSTED_WOBA_FEATURES,
    PARK_WEATHER_INTERACTION_FEATURES,
    add_expected_stat_delta_features,
    add_league_adjusted_woba_features,
    add_park_weather_interaction_features,
    direct_database_feature_columns,
)
from scripts.build_batter_hit_feature_table import add_context_features


class ModelFeatureEngineeringTest(unittest.TestCase):
    def test_add_park_weather_interaction_features_creates_expected_columns(self):
        df = pd.DataFrame(
            [
                {
                    "batter_stand": "L",
                    "temperature_f": 82,
                    "wind_speed_mph": 12,
                    "wind_out_to_field": 1,
                    "venue_elevation_ft": 500,
                    "right_line_ft": 302,
                    "right_center_ft": 380,
                    "center_ft": 420,
                    "left_line_ft": 310,
                    "left_center_ft": 379,
                    "batter_last_7_games_xwoba": 0.370,
                    "batter_last_7_games_barrel_rate": 0.100,
                    "batter_last_7_games_hard_hit_rate": 0.500,
                    "batter_last_7_games_avg_launch_angle": 16,
                    "batter_last_7_games_avg_exit_velocity": 91,
                    "pitcher_split_xwoba_allowed_before": 0.340,
                    "pitcher_split_barrel_rate_allowed_before": 0.080,
                    "pitcher_split_hard_hit_rate_allowed_before": 0.420,
                }
            ]
        )

        output = add_park_weather_interaction_features(df)

        for column in PARK_WEATHER_INTERACTION_FEATURES:
            self.assertIn(column, output.columns)

        self.assertEqual(output.iloc[0]["park_weather_wind_out_speed_mph"], 12)
        self.assertEqual(output.iloc[0]["park_weather_pull_side_line_ft"], 302)
        self.assertEqual(output.iloc[0]["park_weather_pull_side_shortness_ft"], 28)
        self.assertGreater(output.iloc[0]["park_weather_wind_out_x_air_contact"], 0)

    def test_add_expected_stat_delta_features_creates_regression_signals(self):
        df = pd.DataFrame(
            [
                {
                    "batter_season_at_bats_before": 100,
                    "batter_season_hits_before": 20,
                    "batter_season_total_bases_before": 35,
                    "batter_season_woba_before": 0.290,
                    "batter_season_xba_before": 0.260,
                    "batter_season_xslg_before": 0.430,
                    "batter_season_xwoba_before": 0.340,
                    "opp_pitcher_season_at_bats_against_before": 100,
                    "opp_pitcher_season_hits_allowed_before": 22,
                    "opp_pitcher_season_total_bases_allowed_before": 38,
                    "opp_pitcher_season_woba_allowed_before": 0.300,
                    "opp_pitcher_season_xba_allowed_before": 0.280,
                    "opp_pitcher_season_xslg_allowed_before": 0.460,
                    "opp_pitcher_season_xwoba_allowed_before": 0.360,
                }
            ]
        )

        output = add_expected_stat_delta_features(df)

        for column in EXPECTED_STAT_DELTA_FEATURES:
            self.assertIn(column, output.columns)

        self.assertAlmostEqual(output.iloc[0]["expected_delta_batter_season_xba_minus_avg"], 0.060)
        self.assertAlmostEqual(output.iloc[0]["expected_delta_batter_season_xslg_minus_slg"], 0.080)
        self.assertAlmostEqual(output.iloc[0]["expected_delta_batter_season_xwoba_minus_woba"], 0.050)
        self.assertAlmostEqual(output.iloc[0]["expected_delta_pitcher_season_xba_allowed_minus_avg"], 0.060)
        self.assertGreater(output.iloc[0]["expected_delta_matchup_regression_pressure"], 0)

    def test_direct_database_feature_columns_maps_expected_delta_sources(self):
        columns = direct_database_feature_columns(["expected_delta_batter_season_xwoba_minus_woba"])

        self.assertNotIn("expected_delta_batter_season_xwoba_minus_woba", columns)
        self.assertIn("batter_season_xwoba_before", columns)
        self.assertIn("batter_season_woba_before", columns)

    def test_add_league_adjusted_woba_features_creates_context_signals(self):
        df = pd.DataFrame(
            [
                {
                    "league_season_woba_before": 0.310,
                    "league_season_xwoba_before": 0.320,
                    "batter_season_woba_before": 0.340,
                    "batter_season_xwoba_before": 0.360,
                    "opp_pitcher_season_woba_allowed_before": 0.330,
                    "opp_pitcher_season_xwoba_allowed_before": 0.370,
                }
            ]
        )

        output = add_league_adjusted_woba_features(df)

        for column in LEAGUE_ADJUSTED_WOBA_FEATURES:
            self.assertIn(column, output.columns)

        self.assertAlmostEqual(output.iloc[0]["league_adjusted_batter_season_woba"], 0.030)
        self.assertAlmostEqual(output.iloc[0]["league_adjusted_batter_season_xwoba"], 0.040)
        self.assertAlmostEqual(output.iloc[0]["league_adjusted_pitcher_season_xwoba_allowed"], 0.050)
        self.assertAlmostEqual(output.iloc[0]["league_adjusted_matchup_xwoba_pressure"], 0.090)
        self.assertGreater(output.iloc[0]["league_adjusted_matchup_regression_pressure"], 0)

    def test_direct_database_feature_columns_maps_league_adjusted_sources(self):
        columns = direct_database_feature_columns(["league_adjusted_matchup_xwoba_pressure"])

        self.assertNotIn("league_adjusted_matchup_xwoba_pressure", columns)
        self.assertIn("batter_season_xwoba_before", columns)
        self.assertIn("opp_pitcher_season_xwoba_allowed_before", columns)
        self.assertNotIn("league_season_xwoba_before", columns)

    def test_context_features_use_actual_matchup_side_when_available(self):
        df = pd.DataFrame(
            [
                {
                    "batter_stand": "S",
                    "matchup_batter_stand": "L",
                    "opposing_starting_pitcher_throws": "R",
                }
            ]
        )

        output = add_context_features(df)

        self.assertEqual(output.iloc[0]["same_hand_matchup"], 0)
        self.assertEqual(output.iloc[0]["platoon_advantage"], 1)


if __name__ == "__main__":
    unittest.main()
