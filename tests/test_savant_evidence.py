import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import webapp.backend.main as backend_main
from webapp.backend.main import savant_percentage_rate


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class SavantEvidenceTest(unittest.TestCase):
    class DummyConnection:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

    def test_barrel_rate_prefers_batted_ball_rate_over_pa_rate(self):
        source_df = pd.DataFrame(
            [
                {
                    "barrel_batted_rate": 9.7,
                    "brl_percent": 5.7,
                    "brl_pa": 5.7,
                    "barrels": 3,
                    "attempts": 31,
                }
            ]
        )

        result = savant_percentage_rate(
            source_df,
            ["barrel_batted_rate", "brl_percent"],
            "barrels",
            "attempts",
        )

        self.assertAlmostEqual(result.iloc[0], 0.097)

    def test_barrel_rate_falls_back_to_barrels_per_batted_ball(self):
        source_df = pd.DataFrame(
            [
                {
                    "brl_pa": 5.7,
                    "barrels": 3,
                    "attempts": 31,
                }
            ]
        )

        result = savant_percentage_rate(
            source_df,
            ["barrel_batted_rate", "brl_percent"],
            "barrels",
            "attempts",
        )

        self.assertAlmostEqual(result.iloc[0], 3 / 31)

    def test_model_feature_sql_uses_statcast_barrel_flag(self):
        feature_builders = [
            PROJECT_ROOT / "scripts/create_batter_rolling_features.py",
            PROJECT_ROOT / "scripts/create_pitcher_rolling_features.py",
            PROJECT_ROOT / "scripts/create_batter_pitcher_split_features.py",
        ]

        for path in feature_builders:
            with self.subTest(path=path.name):
                source = path.read_text()
                self.assertIn("launch_speed_angle = 6", source)
                self.assertNotIn("BETWEEN 26 AND 30", source)

    def test_training_sql_uses_starter_matchup_handedness(self):
        training_source = (PROJECT_ROOT / "scripts/create_batter_hit_matchup_training.py").read_text()
        split_source = (PROJECT_ROOT / "scripts/create_batter_pitcher_split_features.py").read_text()

        self.assertIn("batter_starting_pitcher_stand", training_source)
        self.assertIn("matchup_batter_stand", training_source)
        self.assertIn("gbo.batting_order IS NOT NULL", training_source)
        self.assertIn("m.matchup_batter_stand = b.batter_stand", split_source)
        self.assertIn("m.matchup_batter_stand = p.batter_stand", split_source)

    def test_expected_stats_are_not_raw_batted_ball_averages(self):
        sources = [
            PROJECT_ROOT / "scripts/create_batter_rolling_features.py",
            PROJECT_ROOT / "scripts/create_pitcher_rolling_features.py",
            PROJECT_ROOT / "scripts/create_batter_pitcher_split_features.py",
            PROJECT_ROOT / "webapp/backend/main.py",
        ]

        for path in sources:
            with self.subTest(path=path.name):
                source = path.read_text()
                self.assertNotIn("AVG(estimated_ba_using_speedangle)", source)
                self.assertNotIn("AVG(estimated_slg_using_speedangle)", source)
                self.assertNotIn("AVG(estimated_woba_using_speedangle)", source)

    def test_live_evidence_recent_pitcher_stats_are_weighted(self):
        backend_source = (PROJECT_ROOT / "webapp/backend/main.py").read_text()

        self.assertNotIn("AVG(CASE WHEN recent_order <= 3 THEN game_xba_allowed", backend_source)
        self.assertNotIn("COUNT(launch_speed_angle)", backend_source)
        self.assertIn("game_xba_allowed * game_xstat_at_bats_allowed", backend_source)
        self.assertIn("game_barrels_allowed ELSE 0 END)::numeric", backend_source)

    def test_live_batter_evidence_preserves_raw_statcast_when_savant_is_empty(self):
        picks_df = pd.DataFrame(
            [
                {
                    "game_date": "2099-05-01",
                    "batter_id": 123,
                    "batter_name": "Raw Hitter",
                }
            ]
        )
        raw_stats = pd.DataFrame(
            [
                {
                    "batter_id": "123",
                    "batter_season_batting_avg_before": 0.300,
                    "batter_season_woba_before": 0.360,
                    "batter_season_xba_before": 0.310,
                    "batter_season_xslg_before": 0.520,
                    "batter_season_xwoba_before": 0.370,
                    "batter_season_hard_hit_rate_before": 0.440,
                    "batter_season_barrel_rate_before": 0.110,
                    "batter_season_avg_exit_velocity_before": 91.2,
                    "batter_season_avg_launch_angle_before": 14.5,
                    "batter_last_7_games_hit_rate": 0.714,
                    "batter_last_14_games_hit_rate": 0.643,
                }
            ]
        )

        with (
            patch.object(backend_main.engine, "connect", return_value=self.DummyConnection()),
            patch.object(backend_main.pd, "read_sql", return_value=raw_stats),
            patch.object(backend_main, "fetch_savant_batter_season_evidence", return_value=pd.DataFrame()),
            patch.object(backend_main, "fetch_official_batter_season_stats", return_value=pd.DataFrame()),
        ):
            enriched = backend_main.enrich_pick_evidence_from_statcast(picks_df)

        self.assertAlmostEqual(enriched.iloc[0]["batter_season_xwoba_before"], 0.370)
        self.assertAlmostEqual(enriched.iloc[0]["batter_season_barrel_rate_before"], 0.110)
        self.assertAlmostEqual(enriched.iloc[0]["batter_season_avg_exit_velocity_before"], 91.2)
        self.assertAlmostEqual(enriched.iloc[0]["batter_last_7_games_hit_rate"], 0.714)

    def test_live_pitcher_evidence_preserves_raw_statcast_when_savant_is_empty(self):
        picks_df = pd.DataFrame(
            [
                {
                    "game_date": "2099-05-02",
                    "opposing_starting_pitcher_id": 456,
                    "batter_stand": "L",
                    "opposing_starting_pitcher_throws": "R",
                }
            ]
        )
        raw_stats = pd.DataFrame(
            [
                {
                    "pitcher_id": "456",
                    "matchup_batter_stand": "L",
                    "opp_pitcher_season_batting_avg_allowed_before": 0.250,
                    "opp_pitcher_season_woba_allowed_before": 0.320,
                    "opp_pitcher_season_xba_allowed_before": 0.245,
                    "opp_pitcher_season_xslg_allowed_before": 0.430,
                    "opp_pitcher_season_xwoba_allowed_before": 0.325,
                    "opp_pitcher_season_hard_hit_rate_allowed_before": 0.410,
                    "opp_pitcher_season_barrel_rate_allowed_before": 0.090,
                    "opp_pitcher_season_avg_exit_velocity_allowed_before": 88.7,
                    "opp_pitcher_season_avg_launch_angle_allowed_before": 13.2,
                    "opp_pitcher_last_3_games_xba_allowed": 0.255,
                    "opp_pitcher_last_3_games_xslg_allowed": 0.450,
                    "opp_pitcher_last_3_games_xwoba_allowed": 0.340,
                    "opp_pitcher_last_3_games_hard_hit_rate_allowed": 0.420,
                    "opp_pitcher_last_3_games_barrel_rate_allowed": 0.100,
                    "pitcher_split_xba_allowed_before": 0.235,
                    "pitcher_split_xslg_allowed_before": 0.410,
                    "pitcher_split_xwoba_allowed_before": 0.315,
                    "pitcher_split_hard_hit_rate_allowed_before": 0.400,
                    "pitcher_split_barrel_rate_allowed_before": 0.080,
                }
            ]
        )

        with (
            patch.object(backend_main.engine, "connect", return_value=self.DummyConnection()),
            patch.object(backend_main.pd, "read_sql", return_value=raw_stats),
            patch.object(backend_main, "fetch_savant_pitcher_season_evidence", return_value=pd.DataFrame()),
        ):
            enriched = backend_main.enrich_pick_evidence_from_statcast(picks_df)

        self.assertAlmostEqual(enriched.iloc[0]["opp_pitcher_season_xwoba_allowed_before"], 0.325)
        self.assertAlmostEqual(enriched.iloc[0]["opp_pitcher_season_barrel_rate_allowed_before"], 0.090)
        self.assertAlmostEqual(enriched.iloc[0]["opp_pitcher_season_avg_exit_velocity_allowed_before"], 88.7)
        self.assertAlmostEqual(enriched.iloc[0]["pitcher_split_xwoba_allowed_before"], 0.315)


if __name__ == "__main__":
    unittest.main()
