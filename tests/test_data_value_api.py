"""Tests for property valuation API and range estimation.

Verifies that normal properties produce valid bounds (low < high),
missing features yield None with appropriate warnings,
bands_improved=0 corresponds to the plain model range,
and positive band improvements produce equal or higher valuations.
Follows docs/RULES.md (Rule 5 seed 42, Rule 8 testing honesty, Rule 10 estimates not guarantees).
"""

import os
import sys
import unittest

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure workspace root is in sys.path when running script directly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
from models.value_api import estimate_value_range, FEATURE_COLUMNS


class TestDataValueApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.properties_path = os.path.join("data", "processed", "properties.csv")
        cls.props_df = pd.read_csv(cls.properties_path)

        # Standard test home: PROP_10001
        cls.sample_home = cls.props_df.iloc[0].to_dict()

    def test_normal_home_gives_low_less_than_high(self):
        """A normal home gives valid low < high rounded to nearest 1000 GBP."""
        value, warnings = estimate_value_range(self.sample_home)

        self.assertIsNotNone(value, "Expected non-None value dictionary for a normal home")
        self.assertEqual(warnings, [], "Expected empty warnings list for valid input")

        self.assertIn("low", value)
        self.assertIn("high", value)
        self.assertIn("label", value)
        self.assertEqual(set(value.keys()), {"low", "high", "label"})

        self.assertLess(
            value["low"],
            value["high"],
            f"Expected low < high, got low={value['low']}, high={value['high']}",
        )
        self.assertEqual(
            value["label"],
            "Indicative estimate, not a guarantee",
        )

        # Check rounded to nearest 1,000 GBP
        self.assertEqual(value["low"] % 1000, 0, f"low {value['low']} is not rounded to 1000 GBP")
        self.assertEqual(value["high"] % 1000, 0, f"high {value['high']} is not rounded to 1000 GBP")

    def test_home_with_missing_feature_gives_none_and_warning(self):
        """A home with any missing feature (None, NaN, or deleted key) gives None and a warning."""
        expected_warning = ["Not enough data to estimate value"]

        # Case 1: Feature is None
        bad_home_none = dict(self.sample_home)
        bad_home_none["bedrooms"] = None
        val, warn = estimate_value_range(bad_home_none)
        self.assertIsNone(val)
        self.assertEqual(warn, expected_warning)

        # Case 2: Feature is NaN
        bad_home_nan = dict(self.sample_home)
        bad_home_nan["floor_area_m2"] = float("nan")
        val, warn = estimate_value_range(bad_home_nan)
        self.assertIsNone(val)
        self.assertEqual(warn, expected_warning)

        # Case 3: Feature key missing completely
        bad_home_missing_key = dict(self.sample_home)
        del bad_home_missing_key["energy_rating"]
        val, warn = estimate_value_range(bad_home_missing_key)
        self.assertIsNone(val)
        self.assertEqual(warn, expected_warning)

    def test_bands_improved_zero_matches_plain_model_range(self):
        """bands_improved=0 matches the plain baseline model range without uplift."""
        val_default, warn_default = estimate_value_range(self.sample_home)
        val_zero, warn_zero = estimate_value_range(self.sample_home, bands_improved=0)

        self.assertIsNotNone(val_default)
        self.assertEqual(warn_default, [])
        self.assertEqual(val_default, val_zero)

    def test_bands_improved_two_gives_values_at_least_as_high_as_zero(self):
        """bands_improved=2 gives values at least as high as bands_improved=0."""
        val_zero, warn_zero = estimate_value_range(self.sample_home, bands_improved=0)
        val_two, warn_two = estimate_value_range(self.sample_home, bands_improved=2)

        self.assertIsNotNone(val_zero)
        self.assertIsNotNone(val_two)
        self.assertEqual(warn_two, [])

        self.assertGreaterEqual(
            val_two["low"],
            val_zero["low"],
            f"Expected uplift low >= baseline low, got {val_two['low']} < {val_zero['low']}",
        )
        self.assertGreaterEqual(
            val_two["high"],
            val_zero["high"],
            f"Expected uplift high >= baseline high, got {val_two['high']} < {val_zero['high']}",
        )

    def test_missing_uplift_row_or_file_returns_none_and_warning(self):
        """If uplift lookup row or reference file is missing, return (None, ['Uplift data unavailable'])."""
        # Row missing: home with rating G allows up to 6 bands, so bands_improved=5 is not capped
        home_g = dict(self.sample_home)
        home_g["energy_rating"] = "G"
        val, warn = estimate_value_range(home_g, bands_improved=5)
        self.assertIsNone(val)
        self.assertEqual(warn, ["Uplift data unavailable"])

        # File missing
        val, warn = estimate_value_range(
            self.sample_home,
            bands_improved=1,
            uplift_path="data/reference/non_existent_uplift.csv",
        )
        self.assertIsNone(val)
        self.assertEqual(warn, ["Uplift data unavailable"])

    def test_print_output_for_three_different_homes(self):
        """Evaluates and prints value range outputs for 3 distinct properties."""
        indices = [0, 3, 4]  # PROP_10001 (detached), PROP_10004 (flat), PROP_10005 (terraced)
        print("\n" + "=" * 70)
        print("ESTIMATED TOTAL VALUE RANGES FOR 3 DIFFERENT HOMES")
        print("=" * 70)
        for idx in indices:
            home = self.props_df.iloc[idx].to_dict()
            pid = home.get("property_id", f"Row_{idx}")
            ptype = home.get("property_type", "unknown")
            region = home.get("region", "unknown")
            rating = home.get("energy_rating", "unknown")
            area = home.get("floor_area_m2", 0.0)

            range_today, warn_today = estimate_value_range(home, bands_improved=0)
            range_plus2, warn_plus2 = estimate_value_range(home, bands_improved=2)

            self.assertIsNotNone(range_today)
            self.assertIsNotNone(range_plus2)

            print(f"\nProperty: {pid} | Type: {ptype} | Region: {region} | Area: {area} m² | Current EPC: {rating}")
            print(f"  - Today's range (bands_improved=0): Low: £{range_today['low']:,.0f} | High: £{range_today['high']:,.0f}")
            print(f"    Label: '{range_today['label']}'")
            print(f"  - Uplifted range (+2 EPC bands):    Low: £{range_plus2['low']:,.0f} | High: £{range_plus2['high']:,.0f}")
            print(f"    Label: '{range_plus2['label']}'")
        print("=" * 70 + "\n")

    def test_rating_a_home_with_bands_improved_two_gives_same_range_as_zero_with_warning(self):
        """A rating A home with bands_improved=2 gives the same range as bands_improved=0, plus cap warning."""
        home_a = dict(self.sample_home)
        home_a["energy_rating"] = "A"

        val_zero, warn_zero = estimate_value_range(home_a, bands_improved=0)
        val_two, warn_two = estimate_value_range(home_a, bands_improved=2)

        self.assertIsNotNone(val_zero)
        self.assertIsNotNone(val_two)
        self.assertEqual(val_two, val_zero)
        self.assertEqual(warn_zero, [])
        self.assertEqual(warn_two, ["Uplift capped because the home cannot improve beyond rating A"])

    def test_rating_c_home_with_bands_improved_two_is_not_capped_and_has_no_cap_warning(self):
        """A rating C home with bands_improved=2 is not capped and has no cap warning."""
        home_c = dict(self.sample_home)
        home_c["energy_rating"] = "C"

        val_zero, _ = estimate_value_range(home_c, bands_improved=0)
        val_two, warn_two = estimate_value_range(home_c, bands_improved=2)

        self.assertIsNotNone(val_two)
        self.assertEqual(warn_two, [])
        self.assertGreater(val_two["low"], val_zero["low"])
        self.assertGreater(val_two["high"], val_zero["high"])

    def test_rating_b_home_with_bands_improved_three_is_capped_to_one_band(self):
        """A rating B home with bands_improved=3 is capped to 1 band."""
        home_b = dict(self.sample_home)
        home_b["energy_rating"] = "B"

        val_three, warn_three = estimate_value_range(home_b, bands_improved=3)
        val_one, warn_one = estimate_value_range(home_b, bands_improved=1)

        self.assertIsNotNone(val_three)
        self.assertIsNotNone(val_one)
        self.assertEqual(val_three, val_one)
        self.assertEqual(warn_one, [])
        self.assertEqual(warn_three, ["Uplift capped because the home cannot improve beyond rating A"])


if __name__ == "__main__":
    unittest.main()
