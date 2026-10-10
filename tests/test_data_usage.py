import csv
import os
import unittest


class TestDataUsage(unittest.TestCase):
    def setUp(self):
        self.usage_path = os.path.join("data", "processed", "energy_usage.csv")
        self.truth_path = os.path.join("data", "processed", "_truth_annual.csv")
        self.prop_path = os.path.join("data", "processed", "properties.csv")

    def test_truth_annual_schema_and_count(self):
        self.assertTrue(os.path.exists(self.truth_path), f"{self.truth_path} does not exist.")
        with open(self.truth_path, "r", encoding="utf-8") as f:
            reader = list(csv.DictReader(f))
        self.assertEqual(len(reader), 1500)
        self.assertEqual(list(reader[0].keys()), ["property_id", "electricity_kwh", "gas_kwh"])

    def test_usage_schema_and_constraints(self):
        self.assertTrue(os.path.exists(self.usage_path), f"{self.usage_path} does not exist.")
        with open(self.prop_path, "r", encoding="utf-8") as f:
            valid_prop_ids = {r["property_id"] for r in csv.DictReader(f)}

        with open(self.usage_path, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        self.assertEqual(list(rows[0].keys()), ["property_id", "month", "electricity_kwh", "gas_kwh"])

        dec_gas = []
        jul_gas = []

        for row in rows:
            self.assertIn(row["property_id"], valid_prop_ids)
            month = int(row["month"])
            self.assertTrue(1 <= month <= 12)
            elec = float(row["electricity_kwh"])
            gas = float(row["gas_kwh"])
            self.assertGreaterEqual(elec, 0.0)
            self.assertGreaterEqual(gas, 0.0)

            if month == 12 and gas > 0:
                dec_gas.append(gas)
            elif month == 7 and gas > 0:
                jul_gas.append(gas)

        # Gas follows a winter-high pattern (about 3 times higher in December than July)
        avg_dec = sum(dec_gas) / len(dec_gas)
        avg_jul = sum(jul_gas) / len(jul_gas)
        ratio = avg_dec / avg_jul
        self.assertAlmostEqual(ratio, 3.0, delta=0.4, msg=f"Dec/Jul gas ratio was {ratio:.2f}")


if __name__ == "__main__":
    unittest.main()
