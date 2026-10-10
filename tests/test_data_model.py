"""Tests for energy prediction models and training pipeline integrity.

Verifies model artifact persistence and ensures no data leakage from the test split.
Follows docs/RULES.md (Rule 5 seed 42, Rule 7 scope discipline, Rule 8 testing honesty).
"""

import csv
import json
import os
import unittest
import joblib


class TestDataModel(unittest.TestCase):
    def setUp(self):
        self.saved_dir = os.path.join("models", "saved")
        self.elec_model_path = os.path.join(self.saved_dir, "electricity_model.joblib")
        self.gas_model_path = os.path.join(self.saved_dir, "gas_model.joblib")
        self.metadata_path = os.path.join(self.saved_dir, "model_metadata.json")
        self.split_path = os.path.join("data", "processed", "split.csv")

    def test_saved_model_artifacts_exist(self):
        """Checks that model files and training metadata are saved."""
        self.assertTrue(
            os.path.exists(self.elec_model_path),
            f"Electricity model file missing: {self.elec_model_path}",
        )
        self.assertTrue(
            os.path.exists(self.gas_model_path),
            f"Gas model file missing: {self.gas_model_path}",
        )
        self.assertTrue(
            os.path.exists(self.metadata_path),
            f"Model metadata file missing: {self.metadata_path}",
        )

    def test_saved_models_can_be_loaded_and_predict(self):
        """Checks that saved models can be loaded and have predict capability."""
        elec_model = joblib.load(self.elec_model_path)
        gas_model = joblib.load(self.gas_model_path)

        self.assertTrue(hasattr(elec_model, "predict"), "Electricity model missing predict method")
        self.assertTrue(hasattr(gas_model, "predict"), "Gas model missing predict method")

    def test_no_test_split_property_id_used_in_training(self):
        """Verifies strictly that no property_id from the test split was used in training."""
        self.assertTrue(os.path.exists(self.split_path), f"Split file missing: {self.split_path}")
        self.assertTrue(os.path.exists(self.metadata_path), f"Metadata file missing: {self.metadata_path}")

        # Extract test split property IDs from split.csv
        test_property_ids = set()
        with open(self.split_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row["split"] == "test":
                    test_property_ids.add(row["property_id"])

        self.assertGreater(len(test_property_ids), 0, "No test properties found in split.csv")

        # Load trained property IDs from saved metadata
        with open(self.metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

        trained_property_ids = set(metadata.get("train_property_ids", []))
        self.assertGreater(len(trained_property_ids), 0, "No trained property IDs found in metadata")

        # Prove zero intersection between test split and training set
        leakage = test_property_ids.intersection(trained_property_ids)
        self.assertEqual(
            len(leakage),
            0,
            f"Data leakage detected! {len(leakage)} test properties were used in training: {list(leakage)[:5]}",
        )

    def test_disallowed_features_not_used(self):
        """Checks that IDs, valuation estimates, sales history, and true annual consumption are not features."""
        with open(self.metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

        features = metadata.get("features", [])
        forbidden = [
            "property_id",
            "customer_id",
            "current_value_estimate",
            "price",
            "date",
            "annual_electricity_kwh",
            "annual_gas_kwh",
        ]
        for f in forbidden:
            self.assertNotIn(f, features, f"Forbidden feature '{f}' was included in feature list")


if __name__ == "__main__":
    unittest.main()
