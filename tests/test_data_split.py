import csv
import os
import unittest
from collections import defaultdict


class TestDataSplit(unittest.TestCase):
    def setUp(self):
        self.split_path = os.path.join("data", "processed", "split.csv")
        self.prop_path = os.path.join("data", "processed", "properties.csv")

    def test_file_exists_and_columns_match(self):
        self.assertTrue(os.path.exists(self.split_path), f"{self.split_path} does not exist.")
        with open(self.split_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
        self.assertEqual(header, ["property_id", "customer_id", "split"])

    def test_all_properties_accounted_for(self):
        with open(self.prop_path, "r", encoding="utf-8") as f:
            prop_ids = {r["property_id"] for r in csv.DictReader(f)}
        with open(self.split_path, "r", encoding="utf-8") as f:
            split_prop_ids = [r["property_id"] for r in csv.DictReader(f)]

        self.assertEqual(len(split_prop_ids), len(prop_ids), "Row counts do not match properties.csv")
        self.assertEqual(set(split_prop_ids), prop_ids, "Property IDs do not match properties.csv")

    def test_no_customer_and_no_property_in_two_splits(self):
        cust_splits = defaultdict(set)
        prop_splits = defaultdict(set)

        with open(self.split_path, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pid = row["property_id"]
                cid = row["customer_id"]
                s = row["split"]
                cust_splits[cid].add(s)
                prop_splits[pid].add(s)

        # Prove no customer_id appears in two splits
        for cid, splits in cust_splits.items():
            self.assertEqual(
                len(splits),
                1,
                f"Customer {cid} appears in multiple splits: {splits}",
            )

        # Prove no property_id appears in two splits
        for pid, splits in prop_splits.items():
            self.assertEqual(
                len(splits),
                1,
                f"Property {pid} appears in multiple splits: {splits}",
            )

    def test_split_proportions_close_to_70_15_15(self):
        split_counts = defaultdict(int)
        with open(self.split_path, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                split_counts[row["split"]] += 1

        total = sum(split_counts.values())
        train_pct = split_counts["train"] / total
        val_pct = split_counts["validation"] / total
        test_pct = split_counts["test"] / total

        # Check proportions close to 70% / 15% / 15% (within 3 percentage points delta)
        self.assertAlmostEqual(train_pct, 0.70, delta=0.03, msg=f"Train proportion {train_pct:.2%} not close to 70%")
        self.assertAlmostEqual(val_pct, 0.15, delta=0.03, msg=f"Validation proportion {val_pct:.2%} not close to 15%")
        self.assertAlmostEqual(test_pct, 0.15, delta=0.03, msg=f"Test proportion {test_pct:.2%} not close to 15%")


if __name__ == "__main__":
    unittest.main()
