import csv
import os
import random

# Fixed random seed for reproducibility
RANDOM_SEED = 42  # docs/RULES.md rule 5


def generate_properties(num_records=200):  # ASSUMPTION: 200 sample homes requested
    random.seed(RANDOM_SEED)

    # Allowed categories from docs/schema.md
    property_types = ["detached", "semi", "terraced", "flat"]
    age_bands = ["pre1930", "1930_1975", "1976_2002", "post2002"]
    regions = ["london", "south", "midlands", "north"]
    energy_ratings = ["A", "B", "C", "D", "E", "F", "G"]
    heating_types = ["gas_boiler_old", "gas_boiler_modern", "electric", "heat_pump", "oil"]
    loft_insulations = ["none", "partial", "good"]
    wall_insulations = ["none", "partial", "good"]
    glazings = ["single", "double", "triple"]
    roof_suitables = ["yes", "no"]
    smart_controls_options = ["none", "thermostat", "full"]

    records = []
    for i in range(num_records):
        prop_id = f"PROP_{10001 + i}"
        cust_id = f"CUST_{10001 + i}"

        prop_type = random.choice(property_types)
        age = random.choice(age_bands)
        region = random.choice(regions)
        rating = random.choice(energy_ratings)
        heating = random.choice(heating_types)
        loft = random.choice(loft_insulations)
        wall = random.choice(wall_insulations)
        glazing = random.choice(glazings)
        roof_solar = random.choice(roof_suitables)

        # Floor area between 45 and 220 m2
        floor_area = round(random.uniform(45.0, 220.0), 1)  # ASSUMPTION

        # Bedrooms between 1 and 5
        bedrooms = random.randint(1, 5)  # ASSUMPTION

        # Solar peak capacity in kWp (0.0 if no solar)
        has_solar = random.random() < 0.25  # ASSUMPTION: 25% solar adoption rate
        solar_kwp = round(random.uniform(1.5, 5.0), 1) if (has_solar and roof_solar == "yes") else 0.0  # ASSUMPTION

        smart_controls = random.choice(smart_controls_options)

        # Estimated current property value in GBP
        current_val = round(random.uniform(150000.0, 750000.0), 2)  # ASSUMPTION

        # Plausible annual electricity consumption in kWh
        annual_elec = round(random.uniform(1800.0, 5500.0), 1)  # ASSUMPTION

        # Plausible annual gas consumption in kWh
        annual_gas = round(random.uniform(7000.0, 18000.0), 1)  # ASSUMPTION

        # Available monthly readings count
        months_avail = random.randint(1, 12)  # ASSUMPTION

        records.append({
            "property_id": prop_id,
            "customer_id": cust_id,
            "property_type": prop_type,
            "age_band": age,
            "floor_area_m2": floor_area,
            "bedrooms": bedrooms,
            "region": region,
            "energy_rating": rating,
            "heating_type": heating,
            "loft_insulation": loft,
            "wall_insulation": wall,
            "glazing": glazing,
            "roof_suitable_for_solar": roof_solar,
            "solar_kwp": solar_kwp,
            "smart_controls": smart_controls,
            "current_value_estimate": current_val,
            "annual_electricity_kwh": annual_elec,
            "annual_gas_kwh": annual_gas,
            "months_available": months_avail,
        })

    return records


def save_to_csv(records, output_path="data/processed/properties.csv"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fieldnames = [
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

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def main():
    records = generate_properties(200)
    output_path = "data/processed/properties.csv"
    save_to_csv(records, output_path)

    # Print confirmation, column names and first 5 rows
    fieldnames = list(records[0].keys())
    print(f"Generated {len(records)} records saved to {output_path}")
    print("\nColumns:")
    print(fieldnames)
    print("\nFirst 5 rows:")
    for row in records[:5]:
        print(row)


if __name__ == "__main__":
    main()
