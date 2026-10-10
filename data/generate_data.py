import csv
import os
import random
from collections import defaultdict

import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.annualise import annualise
from data.make_monthly import make_monthly_from_truth

# Fixed random seed for reproducibility
RANDOM_SEED = 42  # docs/RULES.md rule 5


def rule_1_calculate_floor_area(property_type):
    # Rule 1: floor_area_m2 depends on property_type with random spread
    base_areas = {
        "flat": 50.0,       # ASSUMPTION: prompt baseline
        "terraced": 80.0,   # ASSUMPTION: prompt baseline
        "semi": 95.0,       # ASSUMPTION: prompt baseline
        "detached": 140.0,  # ASSUMPTION: prompt baseline
    }
    stds = {
        "flat": 10.0,       # ASSUMPTION
        "terraced": 15.0,   # ASSUMPTION
        "semi": 18.0,       # ASSUMPTION
        "detached": 28.0,   # ASSUMPTION
    }
    area = random.gauss(base_areas[property_type], stds[property_type])
    return max(25.0, round(area, 1))  # ASSUMPTION: minimum floor area clamp


def rule_2_calculate_efficiency_index(loft_insulation, wall_insulation, glazing, heating_type, age_band):
    # Rule 2: efficiency_index (0-100) from fabric, heating and age plus noise
    score = 0.0

    # Age band points
    age_pts = {
        "pre1930": 4.0,     # ASSUMPTION
        "1930_1975": 10.0,  # ASSUMPTION
        "1976_2002": 18.0,  # ASSUMPTION
        "post2002": 25.0,   # ASSUMPTION
    }
    score += age_pts[age_band]

    # Wall insulation points
    wall_pts = {
        "none": 2.0,        # ASSUMPTION
        "partial": 10.0,    # ASSUMPTION
        "good": 20.0,       # ASSUMPTION
    }
    score += wall_pts[wall_insulation]

    # Loft insulation points
    loft_pts = {
        "none": 2.0,        # ASSUMPTION
        "partial": 10.0,    # ASSUMPTION
        "good": 20.0,       # ASSUMPTION
    }
    score += loft_pts[loft_insulation]

    # Glazing points
    glaze_pts = {
        "single": 2.0,      # ASSUMPTION
        "double": 10.0,     # ASSUMPTION
        "triple": 15.0,     # ASSUMPTION
    }
    score += glaze_pts[glazing]

    # Heating type points
    heat_pts = {
        "gas_boiler_old": 4.0,       # ASSUMPTION
        "oil": 8.0,                  # ASSUMPTION
        "electric": 10.0,            # ASSUMPTION
        "gas_boiler_modern": 15.0,   # ASSUMPTION
        "heat_pump": 20.0,           # ASSUMPTION
    }
    score += heat_pts[heating_type]

    # Small random noise
    score += random.uniform(-4.0, 4.0)  # ASSUMPTION
    return max(0.0, min(100.0, round(score, 1)))


def rule_3_determine_energy_rating(efficiency_index):
    # Rule 3: energy_rating band comes from efficiency_index
    if efficiency_index >= 85.0:  # ASSUMPTION: standard SAP-like band boundaries
        return "A"
    if efficiency_index >= 70.0:  # ASSUMPTION
        return "B"
    if efficiency_index >= 55.0:  # ASSUMPTION
        return "C"
    if efficiency_index >= 42.0:  # ASSUMPTION
        return "D"
    if efficiency_index >= 30.0:  # ASSUMPTION
        return "E"
    if efficiency_index >= 18.0:  # ASSUMPTION
        return "F"
    return "G"


def rule_4_calculate_annual_gas(floor_area_m2, efficiency_index, heating_type):
    # Rule 4: annual_gas_kwh = hot water (about 2500) + heating part; 0 for heat pump
    if heating_type == "heat_pump":
        return 0.0

    hot_water = 2500.0  # SOURCE NEEDED: typical domestic hot water consumption benchmark
    # Heating part grows with floor_area_m2 and shrinks as efficiency_index rises
    heat_intensity = max(15.0, 190.0 - (efficiency_index * 1.7))  # ASSUMPTION
    heating_part = floor_area_m2 * heat_intensity * random.uniform(0.95, 1.05)  # ASSUMPTION
    return round(hot_water + heating_part, 1)


def rule_5_calculate_annual_electricity(bedrooms, heating_type, solar_kwp, efficiency_index):
    # Rule 5: base use from bedrooms + heating extra - solar self-consumption
    base_elec = 1200.0 + (bedrooms * 550.0)  # SOURCE NEEDED: base domestic electricity scaling

    extra_heat = 0.0
    if heating_type == "heat_pump":
        # Heat pump electricity requirement is lower in well-insulated homes
        extra_heat = max(800.0, 2200.0 - (efficiency_index * 14.0))  # ASSUMPTION
    elif heating_type == "electric":
        # Direct electric resistance heating demand
        extra_heat = max(1800.0, 4500.0 - (efficiency_index * 25.0))  # ASSUMPTION

    # Solar self-consumption reduces grid import: 850 kWh/kWp * 0.4 domestic use
    solar_generation = solar_kwp * 850.0  # SOURCE NEEDED: UK average PV generation ~850 kWh/kWp/year
    solar_offset = solar_generation * 0.4  # ASSUMPTION: 40% domestic self-consumption fraction

    net_elec = max(400.0, base_elec + extra_heat - solar_offset)  # ASSUMPTION: positive minimum
    net_elec *= random.uniform(0.95, 1.05)  # ASSUMPTION
    return round(net_elec, 1)


def rule_6_calculate_current_value(region, property_type, floor_area_m2, energy_rating):
    # Rule 6: base price per m2 by region and property_type * area + rating effect + noise
    base_price_m2 = {
        "london": 6200.0,    # SOURCE NEEDED: regional baseline price per m2
        "south": 3800.0,     # SOURCE NEEDED
        "midlands": 2700.0,  # SOURCE NEEDED
        "north": 2200.0,     # SOURCE NEEDED
    }
    type_multiplier = {
        "detached": 1.15,    # ASSUMPTION
        "semi": 1.00,        # ASSUMPTION
        "terraced": 0.95,    # ASSUMPTION
        "flat": 0.90,        # ASSUMPTION
    }
    rating_factors = {
        "A": 1.15,  # ASSUMPTION: EPC uplift factor relative to D baseline
        "B": 1.10,  # ASSUMPTION
        "C": 1.05,  # ASSUMPTION
        "D": 1.00,  # ASSUMPTION
        "E": 0.95,  # ASSUMPTION
        "F": 0.90,  # ASSUMPTION
        "G": 0.82,  # ASSUMPTION
    }
    raw_val = base_price_m2[region] * type_multiplier[property_type] * floor_area_m2
    uplifted = raw_val * rating_factors[energy_rating]
    noisy_val = uplifted * random.uniform(0.94, 1.06)  # ASSUMPTION
    return round(noisy_val, 2)


def rule_7_assign_customer_ids(num_properties=1500):
    # Rule 7: about 20% of customers own 2 homes, rest own 1
    total_customers = int(round(num_properties / 1.2))  # ASSUMPTION: exact 20% dual-ownership ratio
    dual_owner_count = int(round(total_customers * 0.20))
    single_owner_count = total_customers - dual_owner_count

    cust_pool = []
    # Dual owners (2 properties each)
    for c in range(1, dual_owner_count + 1):
        cid = f"CUST_{10000 + c}"
        cust_pool.extend([cid, cid])
    # Single owners (1 property each)
    for c in range(dual_owner_count + 1, dual_owner_count + single_owner_count + 1):
        cid = f"CUST_{10000 + c}"
        cust_pool.append(cid)

    while len(cust_pool) < num_properties:
        cust_pool.append(f"CUST_{20000 + len(cust_pool)}")
    cust_pool = cust_pool[:num_properties]

    random.shuffle(cust_pool)
    return cust_pool


def rule_8_inject_missing_values(records, missing_prob=0.03):
    # Rule 8: about 3% missing in non-critical columns; never turn missing into zero
    non_critical_cols = ["loft_insulation", "wall_insulation", "smart_controls"]
    for row in records:
        for col in non_critical_cols:
            if random.random() < missing_prob:  # ASSUMPTION: 3% survey missingness rate
                row[col] = None  # None translates to empty string in CSV, never 0


def generate_properties_base(num_records=1500):
    # Generates baseline properties with true annual numbers
    random.seed(RANDOM_SEED)

    property_types = ["detached", "semi", "terraced", "flat"]
    age_bands = ["pre1930", "1930_1975", "1976_2002", "post2002"]
    regions = ["london", "south", "midlands", "north"]
    smart_controls_options = ["none", "thermostat", "full"]

    customer_ids = rule_7_assign_customer_ids(num_records)
    records = []

    for i in range(num_records):
        prop_id = f"PROP_{10001 + i}"
        cust_id = customer_ids[i]

        prop_type = random.choice(property_types)
        age = random.choice(age_bands)
        region = random.choice(regions)

        if age == "post2002":
            heating = random.choices(["gas_boiler_modern", "heat_pump", "electric"], [0.55, 0.35, 0.10])[0]  # ASSUMPTION
            loft = random.choices(["good", "partial"], [0.85, 0.15])[0]  # ASSUMPTION
            wall = random.choices(["good", "partial"], [0.85, 0.15])[0]  # ASSUMPTION
            glazing = random.choices(["double", "triple"], [0.75, 0.25])[0]  # ASSUMPTION
            solar_prob = 0.65  # ASSUMPTION
        elif age == "1976_2002":
            heating = random.choices(["gas_boiler_modern", "electric", "gas_boiler_old", "oil"], [0.65, 0.15, 0.10, 0.10])[0]  # ASSUMPTION
            loft = random.choices(["good", "partial", "none"], [0.50, 0.40, 0.10])[0]  # ASSUMPTION
            wall = random.choices(["good", "partial", "none"], [0.50, 0.40, 0.10])[0]  # ASSUMPTION
            glazing = random.choices(["double", "single"], [0.85, 0.15])[0]  # ASSUMPTION
            solar_prob = 0.30  # ASSUMPTION
        elif age == "1930_1975":
            heating = random.choices(["gas_boiler_modern", "gas_boiler_old", "electric", "oil"], [0.50, 0.30, 0.10, 0.10])[0]  # ASSUMPTION
            loft = random.choices(["good", "partial", "none"], [0.30, 0.50, 0.20])[0]  # ASSUMPTION
            wall = random.choices(["partial", "none", "good"], [0.45, 0.40, 0.15])[0]  # ASSUMPTION
            glazing = random.choices(["double", "single"], [0.70, 0.30])[0]  # ASSUMPTION
            solar_prob = 0.15  # ASSUMPTION
        else:  # pre1930
            heating = random.choices(["gas_boiler_old", "gas_boiler_modern", "oil", "electric"], [0.45, 0.35, 0.10, 0.10])[0]  # ASSUMPTION
            loft = random.choices(["none", "partial", "good"], [0.50, 0.40, 0.10])[0]  # ASSUMPTION
            wall = random.choices(["none", "partial"], [0.70, 0.30])[0]  # ASSUMPTION
            glazing = random.choices(["single", "double"], [0.60, 0.40])[0]  # ASSUMPTION
            solar_prob = 0.05  # ASSUMPTION

        floor_area = rule_1_calculate_floor_area(prop_type)
        bedrooms = max(1, min(5, int(round(floor_area / 35.0))))  # ASSUMPTION: bedroom count scaling

        roof_solar = "yes" if random.random() < 0.70 else "no"  # ASSUMPTION: 70% roof suitability
        solar_kwp = round(random.uniform(2.5, 5.0), 1) if (roof_solar == "yes" and random.random() < solar_prob) else 0.0  # ASSUMPTION

        smart_controls = random.choice(smart_controls_options)

        eff_index = rule_2_calculate_efficiency_index(loft, wall, glazing, heating, age)
        energy_rating = rule_3_determine_energy_rating(eff_index)

        true_gas = rule_4_calculate_annual_gas(floor_area, eff_index, heating)
        true_elec = rule_5_calculate_annual_electricity(bedrooms, heating, solar_kwp, eff_index)
        value_est = rule_6_calculate_current_value(region, prop_type, floor_area, energy_rating)

        records.append({
            "property_id": prop_id,
            "customer_id": cust_id,
            "property_type": prop_type,
            "age_band": age,
            "floor_area_m2": floor_area,
            "bedrooms": bedrooms,
            "region": region,
            "energy_rating": energy_rating,
            "heating_type": heating,
            "loft_insulation": loft,
            "wall_insulation": wall,
            "glazing": glazing,
            "roof_suitable_for_solar": roof_solar,
            "solar_kwp": solar_kwp,
            "smart_controls": smart_controls,
            "current_value_estimate": value_est,
            "true_electricity_kwh": true_elec,
            "true_gas_kwh": true_gas,
            "annual_electricity_kwh": None,
            "annual_gas_kwh": None,
            "months_available": None,
        })

    # Rule 8: deliberate survey missing values injection
    rule_8_inject_missing_values(records)
    return records


def save_truth_annual(records, output_path="data/processed/_truth_annual.csv"):
    # Step 1: save ground-truth annual consumption (unavailable at prediction time)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fieldnames = ["property_id", "electricity_kwh", "gas_kwh"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in records:
            writer.writerow({
                "property_id": r["property_id"],
                "electricity_kwh": r["true_electricity_kwh"],
                "gas_kwh": r["true_gas_kwh"],
            })


def apply_annualised_readings(properties, energy_usage_path="data/processed/energy_usage.csv"):
    # Step 4: rebuild properties annual numbers from annualise()
    usage_by_prop = defaultdict(lambda: {"elec": [], "gas": []})
    with open(energy_usage_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pid = row["property_id"]
            usage_by_prop[pid]["elec"].append(float(row["electricity_kwh"]))
            usage_by_prop[pid]["gas"].append(float(row["gas_kwh"]))

    none_count = 0
    for p in properties:
        pid = p["property_id"]
        elec_months = usage_by_prop[pid]["elec"]
        gas_months = usage_by_prop[pid]["gas"]
        months_count = len(elec_months)

        p["months_available"] = months_count

        ann_elec = annualise(elec_months)
        ann_gas = annualise(gas_months)

        if ann_elec is None or ann_gas is None:
            p["annual_electricity_kwh"] = None
            p["annual_gas_kwh"] = None
            none_count += 1
        else:
            p["annual_electricity_kwh"] = round(ann_elec, 1)
            p["annual_gas_kwh"] = round(ann_gas, 1)

    return none_count


def generate_sales_history(properties_records):
    # Generates 1 to 3 past sales per home with gentle market trend
    sales = []
    for prop in properties_records:
        prop_id = prop["property_id"]
        current_val = prop["current_value_estimate"]
        current_rating = prop["energy_rating"]

        num_sales = random.randint(1, 3)  # ASSUMPTION: 1 to 3 historical transactions
        sale_years = sorted(random.sample(range(2005, 2025), num_sales))  # ASSUMPTION

        for yr in sale_years:
            month = random.randint(1, 12)
            day = random.randint(1, 28)
            date_str = f"{yr:04d}-{month:02d}-{day:02d}"

            years_ago = 2025 - yr
            trend_factor = (1.0 + 0.03) ** (-years_ago)  # SOURCE NEEDED: long-term UK price appreciation rate
            sale_price = round(current_val * trend_factor * random.uniform(0.95, 1.05), 2)  # ASSUMPTION

            rating_at_sale = current_rating
            if years_ago > 8 and random.random() < 0.40:  # ASSUMPTION: historic EPC upgrade probability
                epc_bands = ["A", "B", "C", "D", "E", "F", "G"]
                idx = epc_bands.index(current_rating)
                if idx < len(epc_bands) - 1:
                    rating_at_sale = epc_bands[idx + 1]

            sales.append({
                "property_id": prop_id,
                "date": date_str,
                "price": sale_price,
                "energy_rating_at_sale": rating_at_sale,
            })

    return sales


def save_properties_csv(records, output_path="data/processed/properties.csv"):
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
        writer = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        writer.writeheader()
        for row in records:
            clean_row = {k: ("" if row.get(k) is None else row[k]) for k in fieldnames}
            writer.writerow(clean_row)


def save_sales_history_csv(sales, output_path="data/processed/sales_history.csv"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fieldnames = ["property_id", "date", "price", "energy_rating_at_sale"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sales)


def print_summary_by_rating(records):
    data = defaultdict(lambda: {"gas": [], "elec": [], "val": []})
    for r in records:
        rating = r["energy_rating"]
        if r["annual_gas_kwh"] is not None:
            data[rating]["gas"].append(r["annual_gas_kwh"])
        if r["annual_electricity_kwh"] is not None:
            data[rating]["elec"].append(r["annual_electricity_kwh"])
        data[rating]["val"].append(r["current_value_estimate"])

    print("\nAverage Gas, Electricity and Value by Energy Rating (from annualized values):")
    print(f"{'Rating':<8} {'Count':<8} {'Avg Gas (kWh)':<16} {'Avg Elec (kWh)':<16} {'Avg Value (GBP)':<18}")
    print("-" * 68)
    for rating in ["A", "B", "C", "D", "E", "F", "G"]:
        cnt = len(data[rating]["val"])
        gas_cnt = len(data[rating]["gas"])
        elec_cnt = len(data[rating]["elec"])
        if cnt > 0:
            avg_gas = sum(data[rating]["gas"]) / gas_cnt if gas_cnt else 0.0
            avg_elec = sum(data[rating]["elec"]) / elec_cnt if elec_cnt else 0.0
            avg_val = sum(data[rating]["val"]) / cnt
            print(f"{rating:<8} {cnt:<8} {avg_gas:<16.1f} {avg_elec:<16.1f} £{avg_val:<17.2f}")


def main():
    print("1. Generating 1500 property profiles and true ground-truth annual values...")
    properties = generate_properties_base(1500)
    save_truth_annual(properties, "data/processed/_truth_annual.csv")
    print("   Saved data/processed/_truth_annual.csv")

    print("2. Generating monthly meter records (data/processed/energy_usage.csv)...")
    make_monthly_from_truth("data/processed/_truth_annual.csv", "data/processed/energy_usage.csv", drop_rate=0.08)
    print("   Saved data/processed/energy_usage.csv")

    print("3. Annualising monthly values and rebuilding properties.csv...")
    none_count = apply_annualised_readings(properties, "data/processed/energy_usage.csv")
    save_properties_csv(properties, "data/processed/properties.csv")
    print("   Saved data/processed/properties.csv")

    print("4. Generating sales history...")
    sales = generate_sales_history(properties)
    save_sales_history_csv(sales, "data/processed/sales_history.csv")
    print(f"   Saved {len(sales)} sales records to data/processed/sales_history.csv")

    print_summary_by_rating(properties)
    print(f"\nHomes with fewer than 9 months (ended up with None in annual columns): {none_count}")


if __name__ == "__main__":
    main()
