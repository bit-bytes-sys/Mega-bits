import csv
import datetime
import os
import unittest
from collections import Counter


class TestDataSales(unittest.TestCase):
    def setUp(self):
        self.sales_path = os.path.join("data", "processed", "sales_history.csv")
        self.prop_path = os.path.join("data", "processed", "properties.csv")
        self.expected_columns = [
            "property_id",
            "date",
            "price",
            "energy_rating_at_sale",
        ]

    def test_sales_file_exists(self):
        self.assertTrue(os.path.exists(self.sales_path), f"{self.sales_path} does not exist.")

    def test_columns_match_schema(self):
        with open(self.sales_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
        self.assertEqual(header, self.expected_columns, "Sales history columns do not match docs/schema.md.")

    def test_sales_conform_to_schema(self):
        with open(self.prop_path, "r", encoding="utf-8") as f:
            valid_prop_ids = {row["property_id"] for row in csv.DictReader(f)}

        with open(self.sales_path, "r", encoding="utf-8") as f:
            sales_rows = list(csv.DictReader(f))

        allowed_ratings = {"A", "B", "C", "D", "E", "F", "G"}
        sales_per_home = Counter()

        for i, row in enumerate(sales_rows):
            # Valid property_id
            self.assertIn(row["property_id"], valid_prop_ids, f"Row {i} references invalid property_id {row['property_id']}")
            sales_per_home[row["property_id"]] += 1

            # Valid ISO date
            try:
                sale_date = datetime.date.fromisoformat(row["date"])
            except ValueError:
                self.fail(f"Row {i} date {row['date']} is not valid ISO date format YYYY-MM-DD")

            # Positive price
            price = float(row["price"])
            self.assertGreater(price, 0.0, f"Row {i} price must be > 0: {price}")

            # Valid energy rating
            self.assertIn(row["energy_rating_at_sale"], allowed_ratings, f"Row {i} invalid rating {row['energy_rating_at_sale']}")

        # Every home in properties has between 1 and 3 sales
        for prop_id in valid_prop_ids:
            count = sales_per_home[prop_id]
            self.assertTrue(1 <= count <= 3, f"Property {prop_id} has {count} sales (expected 1 to 3)")


if __name__ == "__main__":
    unittest.main()
