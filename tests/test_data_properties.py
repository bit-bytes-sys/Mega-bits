import csv
import os
import unittest
from collections import Counter


class TestDataProperties(unittest.TestCase):
    def setUp(self):
        self.csv_path = os.path.join("data", "processed", "properties.csv")
        self.expected_columns = [
            "property_id",
            "customer_id",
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
            "roof_suitable_for_solar",
            "solar_kwp",
            "smart_controls",
            "current_value_estimate",
            "annual_electricity_kwh",
            "annual_gas_kwh",
            "months_available",
        ]

    def test_file_exists_and_row_count(self):
        self.assertTrue(os.path.exists(self.csv_path), f"{self.csv_path} does not exist.")
        with open(self.csv_path, "r", encoding="utf-8") as f:
            reader = list(csv.DictReader(f))
        self.assertEqual(len(reader), 1500, f"Expected 1500 rows, found {len(reader)}.")

    def test_columns_match_schema(self):
        with open(self.csv_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
        self.assertEqual(header, self.expected_columns, "Columns do not match docs/schema.md exactly.")

    def test_values_conform_to_schema(self):
        allowed_property_types = {"detached", "semi", "terraced", "flat"}
        allowed_age_bands = {"pre1930", "1930_1975", "1976_2002", "post2002"}
        allowed_regions = {"london", "south", "midlands", "north"}
        allowed_energy_ratings = {"A", "B", "C", "D", "E", "F", "G"}
        allowed_heating_types = {"gas_boiler_old", "gas_boiler_modern", "electric", "heat_pump", "oil"}
        allowed_insulation = {"none", "partial", "good", ""}
        allowed_glazing = {"single", "double", "triple"}
        allowed_yes_no = {"yes", "no"}
        allowed_smart_controls = {"none", "thermostat", "full", ""}

        with open(self.csv_path, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        seen_prop_ids = set()
        missing_count = 0

        for i, row in enumerate(rows):
            # Unique property_id
            self.assertTrue(row["property_id"], f"Row {i} has empty property_id")
            self.assertNotIn(row["property_id"], seen_prop_ids, f"Duplicate property_id: {row['property_id']}")
            seen_prop_ids.add(row["property_id"])

            # customer_id non-empty
            self.assertTrue(row["customer_id"], f"Row {i} has empty customer_id")

            # Categorical constraints
            self.assertIn(row["property_type"], allowed_property_types, f"Invalid property_type: {row['property_type']}")
            self.assertIn(row["age_band"], allowed_age_bands, f"Invalid age_band: {row['age_band']}")
            self.assertIn(row["region"], allowed_regions, f"Invalid region: {row['region']}")
            self.assertIn(row["energy_rating"], allowed_energy_ratings, f"Invalid energy_rating: {row['energy_rating']}")
            self.assertIn(row["heating_type"], allowed_heating_types, f"Invalid heating_type: {row['heating_type']}")
            self.assertIn(row["loft_insulation"], allowed_insulation, f"Invalid loft_insulation: {row['loft_insulation']}")
            self.assertIn(row["wall_insulation"], allowed_insulation, f"Invalid wall_insulation: {row['wall_insulation']}")
            self.assertIn(row["glazing"], allowed_glazing, f"Invalid glazing: {row['glazing']}")
            self.assertIn(row["roof_suitable_for_solar"], allowed_yes_no, f"Invalid roof_suitable_for_solar: {row['roof_suitable_for_solar']}")
            self.assertIn(row["smart_controls"], allowed_smart_controls, f"Invalid smart_controls: {row['smart_controls']}")

            # Check that missing data is never represented as 0
            if row["loft_insulation"] == "":
                missing_count += 1
            self.assertNotEqual(row["loft_insulation"], "0")
            self.assertNotEqual(row["wall_insulation"], "0")
            self.assertNotEqual(row["smart_controls"], "0")

            # Numerical constraints
            floor_area = float(row["floor_area_m2"])
            self.assertGreater(floor_area, 0, f"Floor area must be > 0: {floor_area}")

            bedrooms = int(row["bedrooms"])
            self.assertGreaterEqual(bedrooms, 0, f"Bedrooms must be >= 0: {bedrooms}")

            solar_kwp = float(row["solar_kwp"])
            self.assertGreaterEqual(solar_kwp, 0.0, f"Solar kWp must be >= 0: {solar_kwp}")

            value_est = float(row["current_value_estimate"])
            self.assertGreater(value_est, 0.0, f"Current value estimate must be > 0: {value_est}")

            months = int(row["months_available"])
            self.assertTrue(1 <= months <= 12, f"Months available must be between 1 and 12: {months}")

            if months < 9:
                # Homes with fewer than 9 months get None (empty string in CSV)
                self.assertEqual(row["annual_electricity_kwh"], "", f"Home with {months} months must have None for annual_electricity_kwh")
                self.assertEqual(row["annual_gas_kwh"], "", f"Home with {months} months must have None for annual_gas_kwh")
                missing_count += 1
            else:
                elec_kwh = float(row["annual_electricity_kwh"])
                self.assertGreater(elec_kwh, 0.0, f"Electricity kWh must be > 0: {elec_kwh}")

                gas_kwh = float(row["annual_gas_kwh"])
                self.assertGreaterEqual(gas_kwh, 0.0, f"Gas kWh must be >= 0: {gas_kwh}")

        self.assertGreater(missing_count, 0, "Expected missing values in non-critical columns per Rule 8.")

    def test_customer_sharing_rule(self):
        with open(self.csv_path, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        cust_counts = Counter(r["customer_id"] for r in rows)
        dual_owners = sum(1 for c, count in cust_counts.items() if count == 2)
        total_customers = len(cust_counts)
        pct_dual = dual_owners / total_customers
        self.assertAlmostEqual(pct_dual, 0.20, delta=0.03, msg=f"Dual owner percentage was {pct_dual:.2%}")


if __name__ == "__main__":
    unittest.main()
