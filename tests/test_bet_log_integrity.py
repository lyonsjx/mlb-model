"""
Bet log schema integrity tests.

These guard against the silent regression where /api/bet-log writers persisted
rows to bet_log.csv without enriching the model-context fields (model_edge_pct,
lineup_bucket, segment_calibrated_*, portfolio_*, opposing_starting_pitcher_name,
batting_order, data_quality_flag, etc.). The dashboard read path enriched
in memory, but downstream audits (loss attribution, CLV, model quality) read
the CSV directly and silently lost segmentation.

If the strict tests below fail on existing rows, run:
    python scripts/backfill_bet_log_model_context.py
to backfill from reports/batter_hit_predictions_with_odds_<date>.csv files.
The /api/bet-log/add, /api/bet-log (PUT), and /api/bet-log/settle endpoints
now enrich before persisting so future rows will not regress.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from webapp.backend import main as api

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class BetLogSchemaIntegrityTest(unittest.TestCase):
    """Checks the on-disk bet log carries model context for settled rows."""

    # If a settled row has fewer than this many of the model-context columns
    # filled, the writer regressed (or the row predates the writer fix and
    # needs `scripts/backfill_bet_log_model_context.py`).
    MIN_MODEL_CONTEXT_COLUMNS_FOR_SETTLED = 25
    # If a settled row has fewer than this many of the "core" identification
    # columns filled, the row is unusable for segmented analysis regardless
    # of context. Stricter floor.
    REQUIRED_CORE_CONTEXT_COLUMNS = (
        "model_edge_pct",
        "calibrated_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "lineup_bucket",
        "batting_order",
        "opposing_starting_pitcher_name",
    )

    @classmethod
    def setUpClass(cls):
        cls.bet_log_df = api.normalize_bet_log_df(api.read_bet_log())
        cls.settled_df = (
            cls.bet_log_df[cls.bet_log_df["status"].astype(str).str.lower().eq("settled")]
            if len(cls.bet_log_df)
            else cls.bet_log_df
        )
        if len(cls.settled_df) > 0:
            # Exclude legacy manual entries that predate the rich predictions
            # schema. These rows have either an empty game_date or
            # strategy_mode == "untracked" and cannot be enriched from the
            # historical reports/ files because the columns simply weren't
            # written then (e.g. 2026-04-27 with_odds CSV had 27 columns;
            # today's has 188). Going forward, every API-written bet has
            # both a game_date and a real strategy_mode, so the strict
            # checks below apply to every non-legacy row.
            game_date_filled = (
                cls.settled_df["game_date"].notna()
                & cls.settled_df["game_date"].astype(str).str.strip().ne("")
            )
            strategy_mode_real = (
                cls.settled_df["strategy_mode"]
                .astype(str)
                .str.lower()
                .ne("untracked")
            )
            cls.non_legacy_df = cls.settled_df[game_date_filled & strategy_mode_real]
            cls.legacy_count = int(len(cls.settled_df) - len(cls.non_legacy_df))
        else:
            cls.non_legacy_df = cls.settled_df
            cls.legacy_count = 0

    def test_required_columns_present(self):
        """The full BET_LOG_COLUMNS schema lives on every persisted bet log."""
        for column in api.BET_LOG_COLUMNS:
            with self.subTest(column=column):
                self.assertIn(
                    column,
                    self.bet_log_df.columns,
                    f"Column missing from bet log schema: {column}",
                )

    def test_settled_rows_have_minimum_model_context(self):
        """
        Every non-legacy settled row should have at least
        MIN_MODEL_CONTEXT_COLUMNS_FOR_SETTLED non-null model-context fields.
        Legacy manual entries (empty game_date or strategy_mode=='untracked')
        are excluded because the historical reports/ files predate the rich
        schema and cannot be retroactively populated.
        """
        if len(self.non_legacy_df) == 0:
            self.skipTest(
                f"no non-legacy settled bets present; "
                f"{self.legacy_count} legacy row(s) skipped"
            )

        context_columns = list(api.BET_LOG_MODEL_CONTEXT_COLUMNS)
        deficient_rows: list[dict[str, object]] = []
        for index, row in self.non_legacy_df.iterrows():
            filled = sum(
                1
                for column in context_columns
                if column in row and pd.notna(row[column]) and str(row[column]).strip() != ""
            )
            if filled < self.MIN_MODEL_CONTEXT_COLUMNS_FOR_SETTLED:
                deficient_rows.append(
                    {
                        "index": int(index),
                        "game_date": str(row.get("game_date", "")),
                        "batter_name": str(row.get("batter_name", "")),
                        "sportsbook": str(row.get("sportsbook", "")),
                        "filled_context_cols": filled,
                    }
                )

        if deficient_rows:
            preview = deficient_rows[:5]
            self.fail(
                f"{len(deficient_rows)} settled bet(s) have fewer than "
                f"{self.MIN_MODEL_CONTEXT_COLUMNS_FOR_SETTLED} model-context columns "
                "populated. Run `python scripts/backfill_bet_log_model_context.py`. "
                f"First {len(preview)} deficient rows: {preview}"
            )

    def test_settled_rows_have_core_context(self):
        """
        Tighter floor: the core ID columns must be populated for every
        non-legacy settled row so segmented audits (loss attribution, CLV,
        segment calibration) can group by them. Legacy manual entries
        (empty game_date or strategy_mode=='untracked') are excluded.
        """
        if len(self.non_legacy_df) == 0:
            self.skipTest(
                f"no non-legacy settled bets present; "
                f"{self.legacy_count} legacy row(s) skipped"
            )

        deficient_rows: list[dict[str, object]] = []
        for index, row in self.non_legacy_df.iterrows():
            missing = [
                column
                for column in self.REQUIRED_CORE_CONTEXT_COLUMNS
                if column not in row
                or pd.isna(row[column])
                or str(row[column]).strip() == ""
            ]
            if missing:
                deficient_rows.append(
                    {
                        "index": int(index),
                        "game_date": str(row.get("game_date", "")),
                        "batter_name": str(row.get("batter_name", "")),
                        "missing": missing,
                    }
                )

        if deficient_rows:
            preview = deficient_rows[:5]
            self.fail(
                f"{len(deficient_rows)} settled bet(s) missing core context. "
                "Run `python scripts/backfill_bet_log_model_context.py`. "
                f"First {len(preview)} deficient rows: {preview}"
            )


class BetLogWriteEnrichmentRegressionTest(unittest.TestCase):
    """
    Pure unit test that asserts the API write paths call
    enrich_bet_log_model_context before persisting. Source-level guard against
    a future refactor accidentally dropping the enrichment step.
    """

    def test_add_bets_handler_calls_enrichment(self):
        import inspect

        source = inspect.getsource(api.add_bets)
        self.assertIn(
            "enrich_bet_log_model_context",
            source,
            "add_bets() must enrich bet rows before persisting",
        )

    def test_add_bets_only_enriches_new_rows(self):
        """
        The interactive add path must not re-enrich the full historical log.
        On self-hosted hardware, topping up hundreds of old rows can push the
        mobile request past the client timeout even though the write succeeds.
        """

        def row(**overrides):
            data = {
                "bet_date": "2026-08-21",
                "game_date": "2026-08-21",
                "batter_id": "100",
                "batter_name": "Existing Batter",
                "team": "TOR",
                "opponent": "NYY",
                "sportsbook": "betmgm",
                "market": "over_hits",
                "line": 0.5,
                "american_odds": -120,
                "stake_units": 1,
                "stake_dollars": 10,
                "status": "Pending",
                "result": "Pending",
                "profit_loss_dollars": 0,
                "strategy_mode": "balanced",
            }
            data.update(overrides)
            return data

        existing_df = api.normalize_bet_log_df(pd.DataFrame([row()]))
        payload = api.BetLogUpdate(
            rows=[
                api.BetLogRow(**row()),
                api.BetLogRow(**row(batter_id="101", batter_name="New Batter One")),
                api.BetLogRow(**row(batter_id="102", batter_name="New Batter Two")),
            ]
        )
        enrich_call_lengths: list[int] = []
        saved_frames: list[pd.DataFrame] = []

        def fake_enrich(df: pd.DataFrame) -> pd.DataFrame:
            enrich_call_lengths.append(len(df))
            enriched = df.copy()
            if len(enriched) > 0:
                enriched["prediction_model_variant"] = "test-enriched"
            return api.normalize_bet_log_df(enriched)

        def fake_save(df: pd.DataFrame, username: str | None = None) -> None:
            saved_frames.append(api.normalize_bet_log_df(df))

        with patch.object(api, "current_username", return_value="test-user"), patch.object(
            api, "read_bet_log", return_value=existing_df
        ), patch.object(api, "enrich_bet_log_model_context", side_effect=fake_enrich), patch.object(
            api, "save_bet_log", side_effect=fake_save
        ):
            result = api.add_bets(payload)

        self.assertEqual(enrich_call_lengths, [2])
        self.assertEqual(result["added_rows"], 2)
        self.assertEqual(result["skipped_duplicate_rows"], 1)
        self.assertEqual(len(saved_frames), 1)
        self.assertEqual(len(saved_frames[0]), 3)
        new_rows = saved_frames[0][saved_frames[0]["batter_id"].astype(str).isin({"101", "102"})]
        self.assertTrue((new_rows["prediction_model_variant"] == "test-enriched").all())

    def test_update_bet_log_handler_calls_enrichment(self):
        import inspect

        source = inspect.getsource(api.update_bet_log)
        self.assertIn(
            "enrich_bet_log_model_context",
            source,
            "update_bet_log() must enrich bet rows before persisting",
        )

    def test_settle_bet_log_for_user_calls_enrichment(self):
        import inspect

        source = inspect.getsource(api.settle_bet_log_for_user)
        self.assertIn(
            "enrich_bet_log_model_context",
            source,
            "settle_bet_log_for_user() must enrich bet rows after settlement",
        )


if __name__ == "__main__":
    unittest.main()
