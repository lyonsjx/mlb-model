import unittest

import pandas as pd

from scripts.segment_calibration import (
    add_segment_columns,
    apply_segment_calibration,
    build_segment_calibration_map,
)


class SegmentCalibrationTest(unittest.TestCase):
    def test_add_segment_columns_buckets_lineup_probability_and_quality(self):
        df = pd.DataFrame(
            [
                {
                    "batting_order": 2,
                    "blended_hit_probability_pct": 62.4,
                    "data_quality_flag": "complete_matchup",
                },
                {
                    "batting_order": 8,
                    "blended_hit_probability_pct": 48.2,
                    "data_quality_flag": "missing_pitcher_history",
                },
            ]
        )

        output = add_segment_columns(df)

        self.assertEqual(output.iloc[0]["lineup_bucket"], "top_1_3")
        self.assertEqual(output.iloc[0]["probability_bucket"], "60-65")
        self.assertEqual(output.iloc[0]["data_quality_bucket"], "complete")
        self.assertEqual(output.iloc[1]["lineup_bucket"], "bottom_7_9")
        self.assertEqual(output.iloc[1]["probability_bucket"], "45-50")
        self.assertEqual(output.iloc[1]["data_quality_bucket"], "incomplete")

    def test_build_segment_calibration_map_stores_global_and_specific_rows(self):
        df = pd.DataFrame(
            [
                {
                    "batting_order": 1,
                    "blended_probability_pct": 62.0,
                    "data_quality_flag": "complete_matchup",
                    "actual_hit": 1,
                },
                {
                    "batting_order": 2,
                    "blended_probability_pct": 62.0,
                    "data_quality_flag": "complete_matchup",
                    "actual_hit": 0,
                },
            ]
        )

        output = build_segment_calibration_map(df, min_rows=1)

        global_row = output[output["scope"] == "global"].iloc[0]
        self.assertEqual(global_row["rows"], 2)
        self.assertAlmostEqual(global_row["avg_probability_pct"], 62.0)
        self.assertAlmostEqual(global_row["actual_hit_rate_pct"], 50.0)

        specific_rows = output[output["scope"] == "lineup_bucket+probability_bucket+data_quality_bucket"]
        self.assertEqual(len(specific_rows), 1)
        self.assertEqual(specific_rows.iloc[0]["segment_key"], "top_1_3|60-65|complete")

    def test_apply_segment_calibration_uses_shrunk_specific_adjustment(self):
        df = pd.DataFrame(
            [
                {
                    "batting_order": 1,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                }
            ]
        )
        calibration_map = pd.DataFrame(
            [
                {
                    "scope": "lineup_bucket+probability_bucket+data_quality_bucket",
                    "segment_key": "top_1_3|60-65|complete",
                    "rows": 250,
                    "actual_hit_rate_pct": 65.0,
                    "calibration_adjustment_pct": 5.0,
                },
                {
                    "scope": "global",
                    "segment_key": "global",
                    "rows": 1000,
                    "actual_hit_rate_pct": 58.0,
                    "calibration_adjustment_pct": -2.0,
                },
            ]
        )

        # Explicit min_rows=200 so the 250-row specific cell qualifies even
        # though the production default min_rows is 500.
        output = apply_segment_calibration(
            df, calibration_map=calibration_map, min_rows=200, shrink_rows=250
        )

        self.assertEqual(output.iloc[0]["segment_calibration_scope"], "lineup_bucket+probability_bucket+data_quality_bucket")
        self.assertEqual(output.iloc[0]["segment_calibration_sample_size"], 250)
        self.assertAlmostEqual(output.iloc[0]["segment_calibration_adjustment_pct"], 2.5)
        self.assertAlmostEqual(output.iloc[0]["segment_calibrated_probability_pct"], 64.5)

    def test_apply_segment_calibration_falls_back_when_segment_below_min_rows(self):
        """
        With the production default min_rows=500, a 250-row specific cell is
        rejected and the live row falls back to a broader scope that clears
        the floor. Guard against regression of the segment-cal floor lift.
        """
        df = pd.DataFrame(
            [
                {
                    "batting_order": 1,
                    "blended_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
                    "data_quality_flag": "complete_matchup",
                }
            ]
        )
        calibration_map = pd.DataFrame(
            [
                {
                    "scope": "lineup_bucket+probability_bucket+data_quality_bucket",
                    "segment_key": "top_1_3|60-65|complete",
                    "rows": 250,
                    "actual_hit_rate_pct": 65.0,
                    "calibration_adjustment_pct": 5.0,
                },
                {
                    "scope": "global",
                    "segment_key": "global",
                    "rows": 1000,
                    "actual_hit_rate_pct": 58.0,
                    "calibration_adjustment_pct": -2.0,
                },
            ]
        )

        output = apply_segment_calibration(
            df, calibration_map=calibration_map, shrink_rows=250
        )

        self.assertEqual(output.iloc[0]["segment_calibration_scope"], "global")
        self.assertEqual(output.iloc[0]["segment_calibration_sample_size"], 1000)
        # global adjustment -2.0 pp shrunk by 1000/(1000+250) = 0.8 => -1.6 pp
        self.assertAlmostEqual(
            output.iloc[0]["segment_calibration_adjustment_pct"], -1.6
        )
        self.assertAlmostEqual(
            output.iloc[0]["segment_calibrated_probability_pct"], 60.4
        )


if __name__ == "__main__":
    unittest.main()
