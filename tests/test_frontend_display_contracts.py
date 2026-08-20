from pathlib import Path
import re
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class FrontendDisplayContractsTest(unittest.TestCase):
    def test_bet_tracking_skips_expensive_history_payloads(self):
        source = (PROJECT_ROOT / "webapp/frontend/src/App.tsx").read_text()

        self.assertIn(
            "const shouldLoadBetLog = showFullScreen || ['bankroll', 'bet-tracking'].includes(activePageForLoad)",
            source,
        )
        self.assertIn(
            "const shouldLoadPerformance = ['performance', 'bankroll'].includes(activePageForLoad)",
            source,
        )
        self.assertIn(
            "if (['performance', 'bankroll'].includes(activePage))",
            source,
        )

    def test_bet_detail_model_tile_uses_blended_probability_snapshot(self):
        source = (PROJECT_ROOT / "webapp/frontend/src/components/BetDetailDrawer.tsx").read_text()

        self.assertIn(
            "const blendedProbability = enrichedModel?.blended_hit_probability_pct ?? enrichedModel?.calibrated_hit_probability_pct",
            source,
        )
        self.assertRegex(
            source,
            re.compile(
                r'label="Model"\s+value=\{formatPercent\(blendedProbability\)\}\s+detail="Blended hit probability"',
                re.DOTALL,
            ),
        )
        self.assertNotIn("value={formatPercent(modelProbability)}", source)

    def test_performance_endpoint_skips_bet_log_enrichment_on_read(self):
        source = (PROJECT_ROOT / "webapp/backend/main.py").read_text()
        match = re.search(
            r"def build_performance_payload\(username: str\) -> dict\[str, Any\]:(.*?)\n\ndef ",
            source,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        function_source = match.group(1)

        self.assertIn("normalize_bet_log_df(read_bet_log(username))", function_source)
        self.assertNotIn("enrich_bet_log_model_context", function_source)
        self.assertNotIn('"by_game"', function_source)
        self.assertNotIn('"by_team_game"', function_source)
        self.assertNotIn('"by_strategy_team"', function_source)

    def test_weekly_retrain_scheduler_does_not_shadow_utc_timezone(self):
        source = (PROJECT_ROOT / "webapp/backend/main.py").read_text()
        match = re.search(
            r"def weekly_model_retrain_scheduler_loop\(interval_seconds: int, initial_delay_seconds: int\) -> None:(.*?)\n\ndef ",
            source,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        function_source = match.group(1)

        self.assertIn("local_timezone = get_weekly_model_retrain_timezone()", function_source)
        self.assertNotRegex(
            function_source,
            re.compile(r"^\s+timezone = get_weekly_model_retrain_timezone\(\)", re.MULTILINE),
        )
        self.assertIn("datetime.now(timezone.utc)", function_source)


if __name__ == "__main__":
    unittest.main()
