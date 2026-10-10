"""Tests for engine/pipeline.py property analysis pipeline.

Verifies schema compliance with docs/contract.json, robust missing data handling,
and flag rule accuracy.
Compatible with pytest and python -m unittest.
"""

import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from engine.pipeline import analyse_property

CONTRACT_PATH = Path("docs/contract.json")


def test_pipeline_output_keys_match_contract_exactly():
    """Output dictionary must have exactly the same keys as docs/contract.json, no extra keys."""
    with open(CONTRACT_PATH, mode="r", encoding="utf-8") as f:
        contract_data = json.load(f)
    expected_keys = set(contract_data.keys())

    sample_home = {
        "property_id": "PROP_TEST_01",
        "floor_area_m2": 120.0,
        "annual_electricity_kwh": 3500.0,
        "annual_gas_kwh": 14000.0,
        "energy_rating": "D",
        "heating_type": "gas_boiler_modern",
        "loft_insulation": "partial",
        "wall_insulation": "partial",
        "glazing": "double",
        "smart_controls": "thermostat",
        "roof_suitable_for_solar": "yes",
        "solar_kwp": 0.0,
        "current_value_estimate": 350000.0,
    }

    result = analyse_property(sample_home)
    assert set(result.keys()) == expected_keys


def test_missing_energy_data_returns_unavailable_without_crash():
    """A home with missing energy data returns score None, classification 'unavailable', and warnings."""
    home_missing_energy = {
        "property_id": "PROP_MISSING_DATA",
        "floor_area_m2": 100.0,
        "annual_electricity_kwh": None,
        "annual_gas_kwh": "",
        "energy_rating": "E",
        "heating_type": "gas_boiler_old",
        "loft_insulation": "none",
        "wall_insulation": "none",
        "glazing": "single",
        "smart_controls": "none",
        "roof_suitable_for_solar": "yes",
        "solar_kwp": 0.0,
        "current_value_estimate": 250000.0,
    }

    result = analyse_property(home_missing_energy)

    # Must not crash and return unavailable
    assert result["score"] is None
    assert result["classification"] == "unavailable"
    assert result["improvement_potential_pct"] is None
    assert len(result["warnings"]) > 0
    assert any("energy" in w.lower() or "missing" in w.lower() for w in result["warnings"])

    # Ensure all contract keys are still present
    with open(CONTRACT_PATH, mode="r", encoding="utf-8") as f:
        contract_data = json.load(f)
    assert set(result.keys()) == set(contract_data.keys())


def test_large_house_low_energy_per_m2_not_flagged():
    """A large house with low energy consumption per m2 is not flagged."""
    large_efficient_home = {
        "property_id": "PROP_LARGE_EFFICIENT",
        "floor_area_m2": 260.0,
        "annual_electricity_kwh": 3000.0,
        "annual_gas_kwh": 12000.0,  # Total intensity: 15000 / 260 = 57.7 kWh/m2 (intensity subscore = 100)
        "energy_rating": "B",
        "heating_type": "heat_pump",
        "loft_insulation": "good",
        "wall_insulation": "good",
        "glazing": "triple",
        "smart_controls": "full",
        "roof_suitable_for_solar": "yes",
        "solar_kwp": 4.0,
        "current_value_estimate": 750000.0,
    }

    result = analyse_property(large_efficient_home)

    # Classification will be Good or Highly efficient, and energy intensity is low per m2
    assert result["classification"] in ("Good", "Highly efficient")
    # Must NOT have any flags
    assert result["flags"] == []


def test_value_low_less_than_high_when_different():
    """Verify that value.low < value.high when the uplift file has different low and high percentages."""
    import tempfile

    csv_content = (
        "rating_bands_improved,uplift_low_pct,uplift_high_pct,source_url\n"
        "0,0.0,0.0,https://example.com\n"
        "1,2.5,5.5,https://example.com\n"
        "2,6.0,10.0,https://example.com\n"
        "3,12.0,18.0,https://example.com\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        f.write(csv_content)
        tmp_csv_path = Path(f.name)

    try:
        home = {
            "property_id": "PROP_TEST_UPLIFT",
            "floor_area_m2": 100.0,
            "annual_electricity_kwh": 3500.0,
            "annual_gas_kwh": 14000.0,
            "energy_rating": "E",
            "heating_type": "gas_boiler_old",
            "loft_insulation": "none",
            "wall_insulation": "none",
            "glazing": "single",
            "smart_controls": "none",
            "roof_suitable_for_solar": "yes",
            "solar_kwp": 0.0,
            "current_value_estimate": 100000.0,
        }

        result = analyse_property(home, uplift_path=tmp_csv_path)

        assert result["value"] is not None
        low = result["value"]["low"]
        high = result["value"]["high"]
        assert low < high
        # With all retrofits feasible, this home gets band jump 3 (low 12.0%, high 18.0%)
        # 100000 * 1.12 = 112000.0, 100000 * 1.18 = 118000.0
        assert low == 112000.0
        assert high == 118000.0

        # Also test with selected_retrofits to achieve a 1-band improvement (e.g. 10% to 25%)
        result_band1 = analyse_property(
            home,
            selected_retrofits=["Loft insulation", "Double glazing"],
            uplift_path=tmp_csv_path,
        )
        assert result_band1["value"] is not None
        low1 = result_band1["value"]["low"]
        high1 = result_band1["value"]["high"]
        assert low1 < high1
        assert low1 == 102500.0
        assert high1 == 105500.0

        single_warning = (
            "Value uplift is a single average figure from the source, "
            "so low and high are the same; treat it as an indicative estimate"
        )
        assert single_warning not in result["warnings"]
        assert single_warning not in result_band1["warnings"]
    finally:
        if tmp_csv_path.exists():
            tmp_csv_path.unlink()


def test_value_equal_low_and_high_gives_single_figure_warning():
    """Equal low and high gives value.low == value.high and the single-figure warning."""
    import tempfile

    csv_content = (
        "rating_bands_improved,uplift_low_pct,uplift_high_pct,source_url\n"
        "1,3.0,3.0,https://example.com\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        f.write(csv_content)
        tmp_csv_path = Path(f.name)

    try:
        home = {
            "property_id": "PROP_TEST_EQUAL",
            "floor_area_m2": 100.0,
            "annual_electricity_kwh": 3500.0,
            "annual_gas_kwh": 14000.0,
            "energy_rating": "E",
            "heating_type": "gas_boiler_old",
            "loft_insulation": "none",
            "wall_insulation": "none",
            "glazing": "single",
            "smart_controls": "none",
            "roof_suitable_for_solar": "yes",
            "solar_kwp": 0.0,
            "current_value_estimate": 100000.0,
        }
        result = analyse_property(
            home,
            selected_retrofits=["Loft insulation", "Double glazing"],
            uplift_path=tmp_csv_path,
        )
        assert result["value"] is not None
        assert result["value"]["low"] == result["value"]["high"] == 103000.0
        expected_warning = (
            "Value uplift is a single average figure from the source, "
            "so low and high are the same; treat it as an indicative estimate"
        )
        assert expected_warning in result["warnings"]
    finally:
        if tmp_csv_path.exists():
            tmp_csv_path.unlink()


def test_value_band_missing_from_reference_gives_none_and_warning():
    """A band missing from reference file gives value None and the specific warning."""
    import tempfile

    # Fake file only has band 1, but this property achieves band 3 (improvement >= 40%)
    csv_content = (
        "rating_bands_improved,uplift_low_pct,uplift_high_pct,source_url\n"
        "1,3.0,3.0,https://example.com\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        f.write(csv_content)
        tmp_csv_path = Path(f.name)

    try:
        home = {
            "property_id": "PROP_TEST_MISSING_BAND",
            "floor_area_m2": 100.0,
            "annual_electricity_kwh": 3500.0,
            "annual_gas_kwh": 14000.0,
            "energy_rating": "E",
            "heating_type": "gas_boiler_old",
            "loft_insulation": "none",
            "wall_insulation": "none",
            "glazing": "single",
            "smart_controls": "none",
            "roof_suitable_for_solar": "yes",
            "solar_kwp": 0.0,
            "current_value_estimate": 100000.0,
        }
        result = analyse_property(home, uplift_path=tmp_csv_path)
        assert result["value"] is None
        expected_warning = "Value range unavailable: no uplift figure for 3 bands in the reference file"
        assert expected_warning in result["warnings"]
    finally:
        if tmp_csv_path.exists():
            tmp_csv_path.unlink()


class TestEnginePipeline(unittest.TestCase):
    """Unittest runner wrapper."""

    def test_pipeline_output_keys_match_contract_exactly(self):
        test_pipeline_output_keys_match_contract_exactly()

    def test_missing_energy_data_returns_unavailable_without_crash(self):
        test_missing_energy_data_returns_unavailable_without_crash()

    def test_large_house_low_energy_per_m2_not_flagged(self):
        test_large_house_low_energy_per_m2_not_flagged()

    def test_value_low_less_than_high_when_different(self):
        test_value_low_less_than_high_when_different()

    def test_value_equal_low_and_high_gives_single_figure_warning(self):
        test_value_equal_low_and_high_gives_single_figure_warning()

    def test_value_band_missing_from_reference_gives_none_and_warning(self):
        test_value_band_missing_from_reference_gives_none_and_warning()


if __name__ == "__main__":
    unittest.main()

