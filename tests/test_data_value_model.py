"""Tests for property value prediction model and pipeline integrity.

Verifies model artifact persistence, ensures no data leakage from the test split,
and confirms that no banned columns are used as features.
Follows docs/RULES.md (Rule 5 seed 42, Rule 7 scope discipline, Rule 8 testing honesty).
"""

import csv
import json
import os
import unittest
import joblib


class TestDataValueModel(unittest.TestCase):
    def setUp(self):
        self.saved_dir = os.path.join("models", "saved")
        self.value_model_path = os.path.join(self.saved_dir, "value_model.joblib")
        self.metadata_path = os.path.join(self.saved_dir, "value_model_metadata.json")
        self.split_path = os.path.join("data", "processed", "split.csv")
        self.properties_path = os.path.join("data", "processed", "properties.csv")

    def test_saved_model_file_exists(self):
        """Checks that value model artifact and metadata file exist and can be loaded."""
        self.assertTrue(
            os.path.exists(self.value_model_path),
            f"Value model file missing: {self.value_model_path}",
        )
        self.assertTrue(
            os.path.exists(self.metadata_path),
            f"Value model metadata file missing: {self.metadata_path}",
        )

        model = joblib.load(self.value_model_path)
        self.assertTrue(hasattr(model, "predict"), "Value model missing predict method")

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

    def test_feature_list_contains_none_of_banned_columns(self):
        """Checks that IDs, sales history, annual energy columns, and ground truth are not features."""
        with open(self.metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

        features = metadata.get("features", [])
        self.assertGreater(len(features), 0, "Feature list in metadata is empty")

        banned_columns = [
            "property_id",
            "customer_id",
            "current_value_estimate",
            "price",
            "date",
            "energy_rating_at_sale",
            "annual_electricity_kwh",
            "annual_gas_kwh",
            "electricity_kwh",
            "gas_kwh",
            "months_available",
        ]
        for col in banned_columns:
            self.assertNotIn(col, features, f"Banned column '{col}' found in feature list")

        # Verify feature list matches exactly the allowed 13 features from models/train_energy.py
        expected_features = [
            "property_type",
            "age_band",
            "floor_area_m2",
            "bedrooms",
            "region",
            "energy_rating",
            "heating_type",
            "loft_insulation",
            "wall_insulation",
            "glazing",
            "solar_kwp",
            "smart_controls",
            "roof_suitable_for_solar",
        ]
        self.assertEqual(
            features,
            expected_features,
            f"Features do not match expected list from train_energy.py: {features} != {expected_features}",
        )

        # Check loaded model's internal feature names if available (e.g. LightGBM)
        model = joblib.load(self.value_model_path)
        if hasattr(model, "feature_name_"):
            for col in banned_columns:
                self.assertNotIn(col, model.feature_name_, f"Banned column '{col}' found in model.feature_name_")


if __name__ == "__main__":
    unittest.main()
