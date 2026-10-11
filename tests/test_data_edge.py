"""Edge case unit tests for data annualisation, property records, and generation reproducibility.

Checks:
1. annualise returns None when all months are missing, when 8 months are present, and never treats a missing month as zero.
2. A home with 8 months has None in the annual columns and months_available equal to 8 in properties.csv.
3. estimate_value_range returns None and a warning when a feature is missing.
4. Running data/generate_data.py twice gives byte-identical properties.csv (compare file hashes).
5. Running models/split.py twice gives an identical split.csv.
"""

import csv
import hashlib
import os
import tempfile
import unittest

from data.annualise import annualise
from data.generate_data import (
    apply_annualised_readings,
    generate_properties_base,
    save_properties_csv,
    save_truth_annual,
)
from data.make_monthly import make_monthly_from_truth
from models.split import split_by_customer
from models.value_api import estimate_value_range


class TestDataEdge(unittest.TestCase):
    def test_check_1_annualise_missing_and_zero_handling(self):
        """Check 1: annualise returns None when all months missing, when 8 months present, and never treats missing as zero."""
        # All months missing
        self.assertIsNone(annualise([None] * 12))
        self.assertIsNone(annualise([]))
        self.assertIsNone(annualise(None))

        # Exactly 8 months present
        eight_months = [100.0] * 8 + [None] * 4
        self.assertIsNone(annualise(eight_months))

        # Exactly 8 months with no None elements
        self.assertIsNone(annualise([100.0] * 8))

        # Never treats a missing month as zero:
        # If missing was treated as zero: (1100 + 0) / 12 * 12 = 1100.0
        # When missing is correctly omitted: (1100 / 11) * 12 = 1200.0
        eleven_with_missing = [100.0] * 11 + [None]
        result = annualise(eleven_with_missing)
        self.assertEqual(result, 1200.0)
        self.assertNotEqual(result, 1100.0)

    def test_check_2_eight_month_home_in_properties_csv(self):
        """Check 2: A home with 8 months has None in the annual columns and months_available equal to 8 in properties.csv."""
        props_path = os.path.join("data", "processed", "properties.csv")
        self.assertTrue(os.path.exists(props_path), f"File not found: {props_path}")

        with open(props_path, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        eight_month_homes = [r for r in rows if r["months_available"] == "8"]
        self.assertGreater(len(eight_month_homes), 0, "No homes with months_available == 8 found in properties.csv")

        for home in eight_month_homes:
            self.assertEqual(home["months_available"], "8")
            # In CSV, None values are serialized as empty strings
            self.assertEqual(home["annual_electricity_kwh"], "", f"Expected empty/None for {home['property_id']}")
            self.assertEqual(home["annual_gas_kwh"], "", f"Expected empty/None for {home['property_id']}")

    def test_check_3_estimate_value_range_missing_feature(self):
        """Check 3: estimate_value_range returns None and a warning when a feature is missing."""
        sample_home = {
            "property_type": "semi",
            "age_band": "1976_2002",
            "floor_area_m2": 95.0,
            "bedrooms": 3,
            "region": "midlands",
            "energy_rating": "C",
            "heating_type": "gas_boiler_modern",
            "loft_insulation": "good",
            "wall_insulation": "partial",
            "glazing": "double",
            "solar_kwp": 0.0,
            "smart_controls": "thermostat",
            "roof_suitable_for_solar": "yes",
        }

        # Case A: A required feature key is omitted entirely
        missing_key_home = dict(sample_home)
        del missing_key_home["floor_area_m2"]
        val, warnings = estimate_value_range(missing_key_home)
        self.assertIsNone(val)
        self.assertIn("Not enough data to estimate value", warnings)

        # Case B: A feature value is explicitly None
        none_feature_home = dict(sample_home)
        none_feature_home["energy_rating"] = None
        val, warnings = estimate_value_range(none_feature_home)
        self.assertIsNone(val)
        self.assertIn("Not enough data to estimate value", warnings)

        # Case C: A feature value is NaN
        nan_feature_home = dict(sample_home)
        nan_feature_home["solar_kwp"] = float("nan")
        val, warnings = estimate_value_range(nan_feature_home)
        self.assertIsNone(val)
        self.assertIn("Not enough data to estimate value", warnings)

    def test_check_4_generate_data_twice_gives_byte_identical_properties_csv(self):
        """Check 4: Running data/generate_data.py twice gives byte-identical properties.csv (compare file hashes)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            # Run 1
            run1_truth = os.path.join(tmp_dir, "run1_truth.csv")
            run1_monthly = os.path.join(tmp_dir, "run1_monthly.csv")
            run1_props = os.path.join(tmp_dir, "run1_properties.csv")
            p1 = generate_properties_base(1500)
            save_truth_annual(p1, run1_truth)
            make_monthly_from_truth(run1_truth, run1_monthly, drop_rate=0.08)
            apply_annualised_readings(p1, run1_monthly)
            save_properties_csv(p1, run1_props)

            # Run 2
            run2_truth = os.path.join(tmp_dir, "run2_truth.csv")
            run2_monthly = os.path.join(tmp_dir, "run2_monthly.csv")
            run2_props = os.path.join(tmp_dir, "run2_properties.csv")
            p2 = generate_properties_base(1500)
            save_truth_annual(p2, run2_truth)
            make_monthly_from_truth(run2_truth, run2_monthly, drop_rate=0.08)
            apply_annualised_readings(p2, run2_monthly)
            save_properties_csv(p2, run2_props)

            with open(run1_props, "rb") as f1, open(run2_props, "rb") as f2:
                h1 = hashlib.sha256(f1.read()).hexdigest()
                h2 = hashlib.sha256(f2.read()).hexdigest()

            self.assertEqual(h1, h2, f"Hashes differ between runs: {h1} != {h2}")

            # Verify it also matches existing processed properties.csv
            real_props_path = os.path.join("data", "processed", "properties.csv")
            if os.path.exists(real_props_path):
                with open(real_props_path, "rb") as fr:
                    real_hash = hashlib.sha256(fr.read()).hexdigest()
                self.assertEqual(h1, real_hash, f"Run hash does not match real properties.csv: {h1} != {real_hash}")

    def test_check_5_split_twice_gives_identical_split_csv(self):
        """Check 5: Running models/split.py twice gives an identical split.csv."""
        real_props_path = os.path.join("data", "processed", "properties.csv")
        self.assertTrue(os.path.exists(real_props_path), f"File not found: {real_props_path}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            run1_split = os.path.join(tmp_dir, "run1_split.csv")
            run2_split = os.path.join(tmp_dir, "run2_split.csv")

            split_by_customer(properties_path=real_props_path, output_path=run1_split, seed=42)
            split_by_customer(properties_path=real_props_path, output_path=run2_split, seed=42)

            with open(run1_split, "rb") as f1, open(run2_split, "rb") as f2:
                h1 = hashlib.sha256(f1.read()).hexdigest()
                h2 = hashlib.sha256(f2.read()).hexdigest()

            self.assertEqual(h1, h2, f"Split hashes differ between runs: {h1} != {h2}")

            # Verify it also matches existing processed split.csv
            real_split_path = os.path.join("data", "processed", "split.csv")
            if os.path.exists(real_split_path):
                with open(real_split_path, "rb") as fr:
                    real_hash = hashlib.sha256(fr.read()).hexdigest()
                self.assertEqual(h1, real_hash, f"Split hash does not match real split.csv: {h1} != {real_hash}")


if __name__ == "__main__":
    unittest.main()
