import unittest

import pandas as pd

from scripts.model_feature_engineering import (
    PARK_WEATHER_INTERACTION_FEATURES,
    add_park_weather_interaction_features,
)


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


if __name__ == "__main__":
    unittest.main()
