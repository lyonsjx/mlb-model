import unittest

import pandas as pd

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


class RecommendedPickFiltersTest(unittest.TestCase):
    def test_apply_recommended_filters_removes_low_quality_rows(self):
        source_df = pd.DataFrame(
            [
                {
                    "batter_name": "Keep Me",
                    "model_edge_pct": 7.0,
                    "calibrated_hit_probability_pct": 62.0,
                    "sportsbook_implied_probability_pct": 55.0,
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


if __name__ == "__main__":
    unittest.main()
