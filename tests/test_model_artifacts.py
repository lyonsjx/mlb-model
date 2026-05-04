from pathlib import Path
import tempfile
import unittest

import joblib

from backend import model_artifacts


class ModelArtifactsTest(unittest.TestCase):
    def test_durable_model_newer_uses_trained_at_first(self):
        local_metadata = {
            "trained_at_utc": "2026-05-04T12:00:00+00:00",
            "training_max_game_date": "2026-05-03",
        }
        durable_metadata = {
            "trained_at_utc": "2026-05-04T13:00:00+00:00",
            "training_max_game_date": "2026-05-03",
        }

        self.assertTrue(model_artifacts.durable_model_is_newer(local_metadata, durable_metadata))
        self.assertFalse(model_artifacts.durable_model_is_newer(durable_metadata, local_metadata))

    def test_durable_model_newer_falls_back_to_training_date(self):
        local_metadata = {"training_max_game_date": "2026-05-02"}
        durable_metadata = {"training_max_game_date": "2026-05-03"}

        self.assertTrue(model_artifacts.durable_model_is_newer(local_metadata, durable_metadata))

    def test_load_local_model_metadata_handles_legacy_bundle(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            model_path = Path(tmp_dir) / "model.joblib"
            joblib.dump({"model": object()}, model_path)

            self.assertEqual(model_artifacts.load_local_model_metadata(model_path), {})

            joblib.dump({"metadata": {"training_max_game_date": "2026-05-03"}}, model_path)

            self.assertEqual(
                model_artifacts.load_local_model_metadata(model_path)["training_max_game_date"],
                "2026-05-03",
            )


if __name__ == "__main__":
    unittest.main()
