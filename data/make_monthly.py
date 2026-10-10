import csv
import os
import random

# Fixed random seed for reproducibility (docs/RULES.md rule 5)
RANDOM_SEED = 42

# Normalized monthly distribution profiles
# Gas: winter-high pattern (~3x higher in December than July)
# SOURCE NEEDED: typical UK seasonal heating degree day gas profile
GAS_MONTH_RATIOS = [3.1, 2.8, 2.2, 1.6, 1.2, 1.0, 1.0, 1.0, 1.2, 1.7, 2.5, 3.0]
GAS_WEIGHTS = [r / sum(GAS_MONTH_RATIOS) for r in GAS_MONTH_RATIOS]  # ASSUMPTION: December is exactly 3.0x July

# Electricity: flatter profile with slight winter lighting/baseload bump
# SOURCE NEEDED: typical UK domestic electricity baseload profile
ELEC_MONTH_RATIOS = [1.10, 1.05, 1.00, 0.95, 0.92, 0.90, 0.90, 0.90, 0.95, 1.02, 1.10, 1.15]
ELEC_WEIGHTS = [r / sum(ELEC_MONTH_RATIOS) for r in ELEC_MONTH_RATIOS]  # ASSUMPTION: mild seasonal variation


def generate_monthly_usage(truth_records, drop_rate=0.08):
    # Generates monthly records (1-12) and drops drop_rate fraction of rows (seed 42)
    random.seed(RANDOM_SEED)
    monthly_rows = []

    for prop in truth_records:
        prop_id = prop["property_id"]
        true_elec = float(prop["electricity_kwh"])
        true_gas = float(prop["gas_kwh"])

        for month in range(1, 13):
            # Drop about 8% of rows at random so some homes miss months
            if random.random() < drop_rate:  # ASSUMPTION: 8% meter reading missingness
                continue

            g_weight = GAS_WEIGHTS[month - 1]
            e_weight = ELEC_WEIGHTS[month - 1]

            if true_gas == 0.0:
                month_gas = 0.0
            else:
                month_gas = round(true_gas * g_weight * random.uniform(0.98, 1.02), 1)  # ASSUMPTION: small monthly noise

            month_elec = round(true_elec * e_weight * random.uniform(0.98, 1.02), 1)  # ASSUMPTION: small monthly noise

            monthly_rows.append({
                "property_id": prop_id,
                "month": month,
                "electricity_kwh": month_elec,
                "gas_kwh": month_gas,
            })

    return monthly_rows


def save_energy_usage(monthly_rows, output_path="data/processed/energy_usage.csv"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fieldnames = ["property_id", "month", "electricity_kwh", "gas_kwh"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(monthly_rows)


def make_monthly_from_truth(
    truth_path="data/processed/_truth_annual.csv",
    output_path="data/processed/energy_usage.csv",
    drop_rate=0.08
):
    truth_records = []
    with open(truth_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            truth_records.append(row)

    usage_rows = generate_monthly_usage(truth_records, drop_rate=drop_rate)
    save_energy_usage(usage_rows, output_path)
    return usage_rows


def main():
    truth_path = "data/processed/_truth_annual.csv"
    output_path = "data/processed/energy_usage.csv"
    usage_rows = make_monthly_from_truth(truth_path, output_path)
    print(f"Generated {len(usage_rows)} monthly usage records saved to {output_path}")


if __name__ == "__main__":
    main()
