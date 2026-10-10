import csv
import json
from engine.score import score_property

example_home = {
    "property_id": "PROP_EX_01",
    "floor_area_m2": 100,
    "annual_electricity_kwh": 5000,
    "annual_gas_kwh": 23000,
    "energy_rating": "E",
    "loft_insulation": "none",
    "wall_insulation": "none",
    "heating_type": "gas_boiler_old",
    "glazing": "single",
    "solar_kwp": 0,
    "smart_controls": "none",
}

print("========================================")
print("SCORE RESULT: EXAMPLE HOME")
print("========================================")
print(json.dumps(dict(score_property(example_home)), indent=2))
print()

print("========================================")
print("SCORE RESULTS: FIRST 5 ROWS OF data/processed/properties.csv")
print("========================================")

with open("data/processed/properties.csv", mode="r", newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for idx, row in enumerate(reader):
        if idx >= 5:
            break
        print(f"\n--- Row {idx + 1} ({row.get('property_id')}) ---")
        print(json.dumps(dict(score_property(row)), indent=2))
