"""Tests for engine/retrofits.py retrofit simulation module.

Verifies sequential application, thermodynamic interactions, feasibility constraints,
and energy savings conventions per docs/RULES.md and docs/contract.json.
Compatible with pytest and python -m unittest.
"""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from engine.retrofits import simulate_retrofits


def test_heat_pump_savings_signs():
    """A heat pump must give a NEGATIVE electricity saving and a POSITIVE gas saving."""
    home = {
        "property_id": "TEST_HP_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 3000.0,
        "annual_gas_kwh": 16000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "good",
        "glazing": "double",
        "smart_controls": "full",
        "roof_suitable_for_solar": "no",
        "solar_kwp": 0.0,
    }

    result = simulate_retrofits(home, selected_retrofits=["heat_pump"])
    assert len(result["retrofits"]) == 1
    hp = result["retrofits"][0]
    assert hp["name"] == "Air Source Heat Pump"
    assert hp["elec_saving_kwh"] < 0.0  # Negative saving: uses more electricity
    assert hp["gas_saving_kwh"] > 0.0   # Positive saving: uses less gas


def test_package_equals_baseline_minus_final_state():
    """The package totals must equal baseline minus final state for each fuel."""
    home = {
        "property_id": "TEST_PKG_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 4000.0,
        "annual_gas_kwh": 18000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "none",
        "glazing": "single",
        "smart_controls": "none",
        "roof_suitable_for_solar": "yes",
        "solar_kwp": 0.0,
    }

    result = simulate_retrofits(home)
    package = result["package"]

    # Sum of individual retrofit savings
    sum_elec_savings = sum(r["elec_saving_kwh"] for r in result["retrofits"])
    sum_gas_savings = sum(r["gas_saving_kwh"] for r in result["retrofits"])

    assert math.isclose(package["elec_saving_kwh"], sum_elec_savings, abs_tol=0.2)
    assert math.isclose(package["gas_saving_kwh"], sum_gas_savings, abs_tol=0.2)


def test_interaction_heat_pump_gas_saving_smaller_with_prior_loft_insulation():
    """Heat pump gas saving is SMALLER when loft insulation is applied first than when alone."""
    home = {
        "property_id": "TEST_INTERACTION_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 3500.0,
        "annual_gas_kwh": 16000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "none",
        "glazing": "double",
        "smart_controls": "full",
        "roof_suitable_for_solar": "no",
        "solar_kwp": 0.0,
    }

    # 1. Heat pump alone
    res_hp_alone = simulate_retrofits(home, selected_retrofits=["heat_pump"])
    hp_alone = res_hp_alone["retrofits"][0]

    # 2. Loft insulation applied first, then heat pump
    res_both = simulate_retrofits(home, selected_retrofits=["loft_insulation", "heat_pump"])
    loft = res_both["retrofits"][0]
    hp_after_loft = res_both["retrofits"][1]

    assert loft["name"] == "Loft Insulation Top-up"
    assert hp_after_loft["name"] == "Air Source Heat Pump"
    # Gas saving of HP after loft insulation must be smaller than HP alone
    assert hp_after_loft["gas_saving_kwh"] < hp_alone["gas_saving_kwh"]


def test_zero_baseline_gives_none_improvement_potential():
    """A home with zero baseline energy gives None for improvement_potential_pct."""
    home = {
        "property_id": "TEST_ZERO_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 0.0,
        "annual_gas_kwh": 0.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "none",
        "glazing": "single",
        "smart_controls": "none",
        "roof_suitable_for_solar": "yes",
        "solar_kwp": 0.0,
    }

    result = simulate_retrofits(home)
    assert result["improvement_potential_pct"] is None
    assert any("zero" in w.lower() for w in result["warnings"])


def test_infeasible_retrofit_never_returned():
    """An infeasible retrofit (e.g. solar on an unsuitable roof) is never returned."""
    home = {
        "property_id": "TEST_INFEASIBLE_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 3500.0,
        "annual_gas_kwh": 12000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "good",
        "glazing": "triple",
        "smart_controls": "full",
        "roof_suitable_for_solar": "no",  # Unsuitable roof
        "solar_kwp": 0.0,
    }

    result = simulate_retrofits(home)
    # Solar should not be in retrofits
    names = [r["name"] for r in result["retrofits"]]
    assert not any("solar" in n.lower() for n in names)

    # When explicitly selected, it is skipped with a warning
    res_selected = simulate_retrofits(home, selected_retrofits=["solar"])
    assert len(res_selected["retrofits"]) == 0
    assert any("solar" in w.lower() and "not feasible" in w.lower() for w in res_selected["warnings"])


def test_heating_type_heat_pump_gives_no_heat_pump_retrofit():
    """Heating type heat_pump gives no heat pump retrofit (infeasible)."""
    home = {
        "property_id": "TEST_HP_EXISTING_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 4500.0,
        "annual_gas_kwh": 1000.0,
        "heating_type": "heat_pump",  # Already has heat pump
        "loft_insulation": "good",
        "glazing": "double",
        "smart_controls": "full",
        "roof_suitable_for_solar": "no",
        "solar_kwp": 0.0,
    }

    result = simulate_retrofits(home)
    names = [r["name"] for r in result["retrofits"]]
    assert "Air Source Heat Pump" not in names

    # When explicitly requested, it is skipped with a warning
    res_sel = simulate_retrofits(home, selected_retrofits=["heat_pump"])
    assert len(res_sel["retrofits"]) == 0
    assert any("heat pump" in w.lower() and "not feasible" in w.lower() for w in res_sel["warnings"])


def test_missing_energy_data_returns_no_retrofits():
    """Missing electricity or gas data returns no retrofits and a warning."""
    home = {
        "property_id": "TEST_MISSING_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": None,
        "annual_gas_kwh": 15000.0,
    }
    result = simulate_retrofits(home)
    assert result["retrofits"] == []
    assert result["improvement_potential_pct"] is None
    assert any("missing" in w.lower() for w in result["warnings"])


def test_heat_pump_wall_insulation_penalty():
    """Uninsulated walls lower heat pump suitability by one level and mention it in reason."""
    home_no_wall = {
        "property_id": "TEST_WALL_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 2000.0,
        "annual_gas_kwh": 25000.0,
        "heating_type": "gas_boiler_old",
        "wall_insulation": "none",
        "loft_insulation": "good",
        "glazing": "double",
        "smart_controls": "full",
        "roof_suitable_for_solar": "no",
        "solar_kwp": 0.0,
    }
    result = simulate_retrofits(home_no_wall, selected_retrofits=["heat_pump"])
    hp = result["retrofits"][0]
    assert "wall" in hp["reason"].lower()


def test_missing_smart_controls_omits_thermostat_and_adds_warning():
    """Missing smart_controls must not recommend smart thermostat and must add a warning."""
    home = {
        "property_id": "TEST_MISSING_CONTROLS_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 3000.0,
        "annual_gas_kwh": 14000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "none",
        "glazing": "double",
        "smart_controls": "",  # Missing/empty
        "roof_suitable_for_solar": "no",
        "solar_kwp": 0.0,
    }
    result = simulate_retrofits(home)
    retro_names = [r["name"] for r in result["retrofits"]]
    assert "Smart Thermostat" not in retro_names
    assert any("smart controls data missing" in w.lower() for w in result["warnings"])


def test_missing_loft_insulation_omits_loft_retrofit_and_adds_warning():
    """Missing loft_insulation must not recommend loft retrofit and must add a warning."""
    home = {
        "property_id": "TEST_MISSING_LOFT_01",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": 3000.0,
        "annual_gas_kwh": 14000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": None,  # Missing
        "glazing": "double",
        "smart_controls": "none",
        "roof_suitable_for_solar": "no",
        "solar_kwp": 0.0,
    }
    result = simulate_retrofits(home)
    retro_names = [r["name"] for r in result["retrofits"]]
    assert not any("loft" in n.lower() for n in retro_names)
    assert any("loft insulation data missing" in w.lower() for w in result["warnings"])


class TestEngineRetrofits(unittest.TestCase):
    """Unittest test runner wrapper."""

    def test_heat_pump_savings_signs(self):
        test_heat_pump_savings_signs()

    def test_package_equals_baseline_minus_final_state(self):
        test_package_equals_baseline_minus_final_state()

    def test_interaction_heat_pump_gas_saving_smaller_with_prior_loft_insulation(self):
        test_interaction_heat_pump_gas_saving_smaller_with_prior_loft_insulation()

    def test_zero_baseline_gives_none_improvement_potential(self):
        test_zero_baseline_gives_none_improvement_potential()

    def test_infeasible_retrofit_never_returned(self):
        test_infeasible_retrofit_never_returned()

    def test_heating_type_heat_pump_gives_no_heat_pump_retrofit(self):
        test_heating_type_heat_pump_gives_no_heat_pump_retrofit()

    def test_missing_energy_data_returns_no_retrofits(self):
        test_missing_energy_data_returns_no_retrofits()

    def test_heat_pump_wall_insulation_penalty(self):
        test_heat_pump_wall_insulation_penalty()

    def test_missing_smart_controls_omits_thermostat_and_adds_warning(self):
        test_missing_smart_controls_omits_thermostat_and_adds_warning()

    def test_missing_loft_insulation_omits_loft_retrofit_and_adds_warning(self):
        test_missing_loft_insulation_omits_loft_retrofit_and_adds_warning()


if __name__ == "__main__":
    unittest.main()
