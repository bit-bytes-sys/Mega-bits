import csv
import os
import random

# Fixed random seed for reproducibility (docs/RULES.md rule 5)
RANDOM_SEED = 42

# Target split proportions (docs/RULES.md rule 6)
TRAIN_RATIO = 0.70  # ASSUMPTION: 70% train split
VAL_RATIO = 0.15    # ASSUMPTION: 15% validation split
TEST_RATIO = 0.15   # ASSUMPTION: 15% test split


def split_by_customer(
    properties_path="data/processed/properties.csv",
    output_path="data/processed/split.csv",
    seed=RANDOM_SEED,
):
    """Splits properties by customer_id to avoid data leakage across splits."""
    with open(properties_path, "r", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))

    # Deterministically extract unique customer IDs
    unique_customers = sorted(list(set(row["customer_id"] for row in reader)))

    # Shuffle customer IDs with fixed seed
    random.seed(seed)
    random.shuffle(unique_customers)

    # Compute customer split cutoffs
    num_custs = len(unique_customers)
    num_train = int(round(num_custs * TRAIN_RATIO))
    num_val = int(round(num_custs * VAL_RATIO))

    train_custs = set(unique_customers[:num_train])
    val_custs = set(unique_customers[num_train:num_train + num_val])
    test_custs = set(unique_customers[num_train + num_val:])

    # Map each property to its customer's assigned split
    split_records = []
    for row in reader:
        cid = row["customer_id"]
        pid = row["property_id"]
        if cid in train_custs:
            split_label = "train"
        elif cid in val_custs:
            split_label = "validation"
        else:
            split_label = "test"

        split_records.append({
            "property_id": pid,
            "customer_id": cid,
            "split": split_label,
        })

    # Save to data/processed/split.csv
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["property_id", "customer_id", "split"])
        writer.writeheader()
        writer.writerows(split_records)

    # Print summary statistics
    train_count = sum(1 for r in split_records if r["split"] == "train")
    val_count = sum(1 for r in split_records if r["split"] == "validation")
    test_count = sum(1 for r in split_records if r["split"] == "test")
    total = len(split_records)

    print(f"Total properties: {total}")
    print(f"Train:      {train_count} ({train_count / total:.2%})")
    print(f"Validation: {val_count} ({val_count / total:.2%})")
    print(f"Test:       {test_count} ({test_count / total:.2%})")

    return split_records


def main():
    split_by_customer()


if __name__ == "__main__":
    main()
