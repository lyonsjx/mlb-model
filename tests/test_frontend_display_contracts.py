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


if __name__ == "__main__":
    unittest.main()
