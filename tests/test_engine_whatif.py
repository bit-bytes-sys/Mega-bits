"""Unit and integration tests for what-if scenario comparison engine.

Verifies:
1. Interaction gap: with loft_insulation and heat_pump both selected, package gas saving != sum_of_singles gas,
   and interaction_gap for gas is positive.
2. Heat pump electricity saving remains negative inside the package (uses more electricity).
3. Infeasible retrofit choices are skipped with an explanatory warning.
4. Selection order invariance: applying retrofits in different input orders yields identical outputs.
5. Empty selection returns baseline and warning 'No retrofit selected'.

Conforms to docs/RULES.md, docs/contract.json, and docs/schema.md.
"""

import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from engine.whatif import compare_packages

# Seed for reproducibility per Rule 5
random.seed(42)


def _create_sample_home(**kwargs):
    """Helper creating a standard gas-heated home with configurable attributes."""
    base = {
        "property_id": "TEST_HOME_WHATIF_01",
        "floor_area_m2": 110.0,
        "annual_electricity_kwh": 3600.0,
        "annual_gas_kwh": 16000.0,
        "heating_type": "gas_boiler_old",
        "loft_insulation": "none",
        "wall_insulation": "none",
        "glazing": "single",
        "smart_controls": "none",
        "roof_suitable_for_solar": "yes",
        "solar_kwp": 0.0,
        "current_value_estimate": 280000.0,
        "energy_rating": "E",
    }
    base.update(kwargs)
    return base


def test_interaction_gap_gas_positive_for_loft_and_heat_pump():
    """Loft insulation + heat pump produces an interaction gap where sum_of_singles != package gas."""
    home = _create_sample_home(heating_type="gas_boiler_old", loft_insulation="none")
    result = compare_packages(home, selected_retrofits=["loft_insulation", "heat_pump"])

    sum_gas = result["sum_of_singles"]["gas_saving_kwh"]
    pkg_gas = result["package"]["package"]["gas_saving_kwh"]
    gap_gas = result["interaction_gap"]["gas_saving_kwh"]

    # Package gas saving is NOT equal to sum_of_singles gas
    assert not math.isclose(pkg_gas, sum_gas, abs_tol=1e-3)

    # interaction_gap for gas is positive (sum_of_singles overstates savings)
    assert gap_gas > 0.0

    # Also check short-key fuel access
    assert result["interaction_gap"]["gas"] > 0.0
    assert result["sum_of_singles"]["gas"] == sum_gas

    # Gap equals sum minus package
    assert math.isclose(gap_gas, sum_gas - pkg_gas, abs_tol=0.1)


def test_heat_pump_electricity_stays_negative_inside_package():
    """Heat pump electricity saving stays NEGATIVE inside the package (increases electricity usage)."""
    home = _create_sample_home(heating_type="gas_boiler_old", loft_insulation="none")
    result = compare_packages(home, selected_retrofits=["loft_insulation", "heat_pump"])

    # In package, electricity saving must remain negative
    pkg_elec = result["package"]["package"]["elec_saving_kwh"]
    assert pkg_elec < 0.0

    # In single, heat pump electricity saving is also negative
    hp_single_elec = result["single"]["heat_pump"]["elec_saving_kwh"]
    assert hp_single_elec < 0.0

    # With prior loft insulation, heat pump added electricity is smaller than standalone heat pump
    # (i.e. pkg_elec is less negative / closer to zero than hp_single_elec)
    assert pkg_elec > hp_single_elec


def test_infeasible_choice_skipped_with_warning():
    """An infeasible choice is skipped with an explanatory warning."""
    # Home with unsuitable roof for solar and already triple glazed
    home = _create_sample_home(
        roof_suitable_for_solar="no",
        glazing="triple",
        solar_kwp=0.0,
    )

    # Request solar (infeasible due to roof) and double_glazing (infeasible due to existing triple glazing)
    result = compare_packages(home, selected_retrofits=["solar", "loft_insulation", "double_glazing"])

    # Feasible retrofit (loft_insulation) is applied
    assert "loft_insulation" in result["single"]
    applied_names = [r["name"] for r in result["package"]["retrofits"]]
    assert any("loft" in n.lower() for n in applied_names)

    # Infeasible retrofits are not in single or package retrofits
    assert "solar" not in result["single"]
    assert "double_glazing" not in result["single"]
    assert not any("solar" in n.lower() for n in applied_names)
    assert not any("glazing" in n.lower() for n in applied_names)

    # Warnings explicitly flag both infeasible choices
    warnings_str = " ".join(result["warnings"]).lower()
    assert "solar" in warnings_str and "not feasible" in warnings_str
    assert "double glazing" in warnings_str and "not feasible" in warnings_str


def test_order_independence_gives_identical_results():
    """Selecting the same set of retrofits in a different order gives identical results."""
    home = _create_sample_home()

    order_a = ["heat_pump", "loft_insulation", "solar", "smart_thermostat"]
    order_b = ["solar", "smart_thermostat", "heat_pump", "loft_insulation"]
    order_c = ["loft_insulation", "smart_thermostat", "heat_pump", "solar"]

    res_a = compare_packages(home, selected_retrofits=order_a)
    res_b = compare_packages(home, selected_retrofits=order_b)
    res_c = compare_packages(home, selected_retrofits=order_c)

    # Sum of singles are identical
    assert res_a["sum_of_singles"] == res_b["sum_of_singles"] == res_c["sum_of_singles"]

    # Package savings are identical
    assert res_a["package"]["package"] == res_b["package"]["package"] == res_c["package"]["package"]

    # Interaction gaps are identical
    assert res_a["interaction_gap"] == res_b["interaction_gap"] == res_c["interaction_gap"]

    # Internal sequence in package retrofits conforms to fixed APPLY_ORDER
    names_a = [r["name"] for r in res_a["package"]["retrofits"]]
    names_b = [r["name"] for r in res_b["package"]["retrofits"]]
    assert names_a == names_b


def test_empty_selection_returns_warning():
    """An empty selection returns baseline analysis with warning 'No retrofit selected'."""
    home = _create_sample_home()

    # Empty list
    res_empty_list = compare_packages(home, selected_retrofits=[])
    assert any("No retrofit selected" in w for w in res_empty_list["warnings"])
    assert any("No retrofit selected" in w for w in res_empty_list["package"]["warnings"])
    assert len(res_empty_list["package"]["retrofits"]) == 0
    assert len(res_empty_list["single"]) == 0
    assert res_empty_list["sum_of_singles"]["elec_saving_kwh"] == 0.0
    assert res_empty_list["sum_of_singles"]["gas_saving_kwh"] == 0.0
    assert res_empty_list["interaction_gap"]["elec_saving_kwh"] == 0.0
    assert res_empty_list["interaction_gap"]["gas_saving_kwh"] == 0.0

    # None selection
    res_none = compare_packages(home, selected_retrofits=None)
    assert any("No retrofit selected" in w for w in res_none["warnings"])
    assert len(res_none["package"]["retrofits"]) == 0


def test_display_name_recognition():
    """Display names such as 'Solar PV (4.0 kWp)' and 'Loft Insulation Top-up' are properly recognized."""
    home = _create_sample_home()
    result = compare_packages(home, selected_retrofits=["Loft Insulation Top-up", "Solar PV (4.0 kWp)"])
    assert "loft_insulation" in result["single"]
    assert "solar" in result["single"]
    assert result["package"]["package"]["elec_saving_kwh"] > 0.0
    assert result["package"]["package"]["gas_saving_kwh"] > 0.0


class TestEngineWhatIf(unittest.TestCase):
    """Unittest wrapper for CI test discovery."""

    def test_interaction_gap_gas_positive_for_loft_and_heat_pump(self):
        test_interaction_gap_gas_positive_for_loft_and_heat_pump()

    def test_heat_pump_electricity_stays_negative_inside_package(self):
        test_heat_pump_electricity_stays_negative_inside_package()

    def test_infeasible_choice_skipped_with_warning(self):
        test_infeasible_choice_skipped_with_warning()

    def test_order_independence_gives_identical_results(self):
        test_order_independence_gives_identical_results()

    def test_empty_selection_returns_warning(self):
        test_empty_selection_returns_warning()

    def test_display_name_recognition(self):
        test_display_name_recognition()


if __name__ == "__main__":
    unittest.main()
