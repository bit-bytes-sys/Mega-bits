import json
from engine.retrofits import simulate_retrofits

home = {
    "property_id": "PROP_EXAMPLE_RETROFIT",
    "floor_area_m2": 100.0,
    "annual_electricity_kwh": 5000.0,
    "annual_gas_kwh": 23000.0,
    "heating_type": "gas_boiler_old",
    "glazing": "single",
    "loft_insulation": "none",
    "roof_suitable_for_solar": "yes",
    "solar_kwp": 0.0,
    "smart_controls": "none",
    "wall_insulation": "none",
}

print(json.dumps(simulate_retrofits(home), indent=2))
