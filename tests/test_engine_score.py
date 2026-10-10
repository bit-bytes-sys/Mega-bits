"""Tests for engine/score.py property scoring module.

Compatible with pytest and python -m unittest.
"""

import json
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from engine.score import (
    CLASS_GOOD_MIN,
    CLASS_HIGHLY_EFFICIENT_MIN,
    CLASS_MODERATE_MIN,
    CLASS_POOR_MIN,
    CLASS_VERY_POOR_MIN,
    RANDOM_SEED,
    WEIGHT_ENERGY_EFFICIENCY,
    WEIGHT_ENERGY_INTENSITY,
    WEIGHT_GLAZING,
    WEIGHT_HEATING,
    WEIGHT_INSULATION,
    WEIGHT_RENEWABLE,
    WEIGHT_SMART_CONTROLS,
    calculate_energy_efficiency,
    calculate_energy_intensity,
    calculate_glazing,
    calculate_heating,
    calculate_insulation,
    calculate_renewable,
    calculate_smart_controls,
    classify_score,
    score_property,
)


def test_weights_add_up_to_one():
    """Weights must add up to exactly 1.0."""
    total_weight = (
        WEIGHT_ENERGY_EFFICIENCY
        + WEIGHT_ENERGY_INTENSITY
        + WEIGHT_INSULATION
        + WEIGHT_HEATING
        + WEIGHT_GLAZING
        + WEIGHT_RENEWABLE
        + WEIGHT_SMART_CONTROLS
    )
    assert math.isclose(total_weight, 1.0, rel_tol=1e-9)


def test_every_mapping_is_monotonic():
    """Every sub-score mapping must never decrease when property state improves."""
    # 1. Energy Efficiency EPC Rating (G worst to A best)
    ratings_ordered = ["G", "F", "E", "D", "C", "B", "A"]
    ee_scores = [calculate_energy_efficiency(r) for r in ratings_ordered]
    assert all(ee_scores[i] < ee_scores[i + 1] for i in range(len(ee_scores) - 1))

    # 2. Energy Intensity (lower kWh/m2 is better)
    intensities_improving = [500.0, 450.0, 350.0, 250.0, 150.0, 80.0, 40.0]
    ei_scores = [
        calculate_energy_intensity(intensity * 100.0, 0.0, 100.0)
        for intensity in intensities_improving
    ]
    assert all(ei_scores[i] <= ei_scores[i + 1] for i in range(len(ei_scores) - 1))

    # 3. Insulation (none to good)
    insulation_levels = ["none", "partial", "good"]
    ins_scores = [calculate_insulation(lvl, lvl) for lvl in insulation_levels]
    assert all(ins_scores[i] < ins_scores[i + 1] for i in range(len(ins_scores) - 1))

    # 4. Heating system (oil to heat pump)
    heating_ordered = ["oil", "gas_boiler_old", "electric", "gas_boiler_modern", "heat_pump"]
    heat_scores = [calculate_heating(h) for h in heating_ordered]
    assert all(heat_scores[i] < heat_scores[i + 1] for i in range(len(heat_scores) - 1))

    # 5. Glazing (single to triple)
    glazing_ordered = ["single", "double", "triple"]
    glaze_scores = [calculate_glazing(g) for g in glazing_ordered]
    assert all(glaze_scores[i] < glaze_scores[i + 1] for i in range(len(glaze_scores) - 1))

    # 6. Renewable solar PV capacity (increasing kWp)
    solar_capacities = [0.0, 1.0, 2.0, 3.5, 5.0, 8.0]
    ren_scores = [calculate_renewable(kwp, 100.0) for kwp in solar_capacities]
    assert all(ren_scores[i] <= ren_scores[i + 1] for i in range(len(ren_scores) - 1))

    # 7. Smart controls (none to full)
    controls_ordered = ["none", "thermostat", "full"]
    sc_scores = [calculate_smart_controls(c) for c in controls_ordered]
    assert all(sc_scores[i] < sc_scores[i + 1] for i in range(len(sc_scores) - 1))

    # 8. Score classifications monotonically increase
    class_order = ["Very poor", "Poor", "Moderate", "Good", "Highly efficient"]
    score_samples = [15, 35, 55, 72, 90]
    classes = [classify_score(s) for s in score_samples]
    class_ranks = [class_order.index(c) for c in classes]
    assert all(class_ranks[i] < class_ranks[i + 1] for i in range(len(class_ranks) - 1))


def test_score_is_always_between_0_and_100():
    """Final score must always be bounded between 0 and 100."""
    random.seed(RANDOM_SEED)

    worst_home = {
        "property_id": "WORST_001",
        "energy_rating": "G",
        "annual_electricity_kwh": 30000,
        "annual_gas_kwh": 30000,
        "floor_area_m2": 50,
        "loft_insulation": "none",
        "wall_insulation": "none",
        "heating_type": "oil",
        "glazing": "single",
        "solar_kwp": 0,
        "smart_controls": "none",
    }
    res_worst = score_property(worst_home)
    assert 0 <= res_worst["score"] <= 100

    best_home = {
        "property_id": "BEST_001",
        "energy_rating": "A",
        "annual_electricity_kwh": 1000,
        "annual_gas_kwh": 0,
        "floor_area_m2": 150,
        "loft_insulation": "good",
        "wall_insulation": "good",
        "heating_type": "heat_pump",
        "glazing": "triple",
        "solar_kwp": 10,
        "smart_controls": "full",
    }
    res_best = score_property(best_home)
    assert 0 <= res_best["score"] <= 100

    # Test 100 randomized homes
    ratings = ["A", "B", "C", "D", "E", "F", "G"]
    insulations = ["none", "partial", "good"]
    heatings = ["heat_pump", "gas_boiler_modern", "electric", "gas_boiler_old", "oil"]
    glazings = ["single", "double", "triple"]
    controls = ["none", "thermostat", "full"]

    for idx in range(100):
        mock_home = {
            "property_id": f"RAND_{idx}",
            "energy_rating": random.choice(ratings),
            "annual_electricity_kwh": random.uniform(500, 15000),
            "annual_gas_kwh": random.uniform(0, 35000),
            "floor_area_m2": random.uniform(30, 300),
            "loft_insulation": random.choice(insulations),
            "wall_insulation": random.choice(insulations),
            "heating_type": random.choice(heatings),
            "glazing": random.choice(glazings),
            "solar_kwp": random.choice([0, random.uniform(1.0, 8.0)]),
            "smart_controls": random.choice(controls),
        }
        res = score_property(mock_home)
        assert res["score"] is not None
        assert 0 <= res["score"] <= 100


def test_example_home_lands_in_poor_class():
    """Example home lands in the Poor class with score 32."""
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

    result = score_property(example_home)
    assert result["score"] == 32
    assert result["classification"] == "Poor"
    assert result["class"] == "Poor"
    assert len(result["components"]) == 7


def test_missing_data_handled_with_warning():
    """Missing annual consumption marks final score unavailable with warning."""
    missing_home = {
        "property_id": "PROP_MISSING_01",
        "floor_area_m2": 100,
        "annual_electricity_kwh": None,
        "annual_gas_kwh": 23000,
        "energy_rating": "E",
        "loft_insulation": "none",
        "wall_insulation": "none",
        "heating_type": "gas_boiler_old",
        "glazing": "single",
        "solar_kwp": 0,
        "smart_controls": "none",
    }

    result = score_property(missing_home)
    assert result["score"] is None
    assert result["classification"] == "unavailable"
    assert len(result["warnings"]) > 0


class TestEngineScore(unittest.TestCase):
    """Unittest wrapper for runners executing through unittest."""

    def test_weights_add_up_to_one(self):
        test_weights_add_up_to_one()

    def test_every_mapping_is_monotonic(self):
        test_every_mapping_is_monotonic()

    def test_score_is_always_between_0_and_100(self):
        test_score_is_always_between_0_and_100()

    def test_example_home_lands_in_poor_class(self):
        test_example_home_lands_in_poor_class()

    def test_missing_data_handled_with_warning(self):
        test_missing_data_handled_with_warning()


if __name__ == "__main__":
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
    result = score_property(example_home)
    print("Full scoring result for example home:")
    print(json.dumps(dict(result), indent=2))
    unittest.main()
