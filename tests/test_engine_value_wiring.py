"""Tests for wiring models/value_api.py estimate_value_range into engine/pipeline.py.

Uses pytest's monkeypatch to verify:
1. The model result is used when available (contract format, indicative label).
2. The fallback (uplift_by_band.csv) is used when the model function raises an error.
3. The warning 'Value model unavailable, using uplift only' appears in the fallback case.
4. The single-figure warning ('Value uplift is a single average figure...') is absent when the model value is used.
"""

import os
import sys
from pathlib import Path
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import engine.pipeline as pipeline
from engine.pipeline import analyse_property

SAMPLE_HOME = {
    "property_id": "TEST_PROP_WIRING",
    "property_type": "semi",
    "age_band": "1930_1975",
    "floor_area_m2": 110.0,
    "bedrooms": 3,
    "region": "midlands",
    "energy_rating": "D",
    "heating_type": "gas_boiler_old",
    "loft_insulation": "partial",
    "wall_insulation": "partial",
    "glazing": "double",
    "smart_controls": "thermostat",
    "roof_suitable_for_solar": "yes",
    "solar_kwp": 0.0,
    "current_value_estimate": 300000.0,
    "annual_electricity_kwh": 3500.0,
    "annual_gas_kwh": 14000.0,
}


def test_model_result_used_when_available(monkeypatch):
    """The model result is used when it is available, with correct label and no fallback warning."""
    mock_val = {
        "low": 320000.0,
        "high": 360000.0,
        "label": "Indicative estimate, not a guarantee",
    }
    mock_warnings = ["Sample model notice"]

    def mock_estimate(row, bands_improved=0):
        return (mock_val, mock_warnings)

    monkeypatch.setattr(pipeline, "estimate_value_range", mock_estimate)

    result = analyse_property(SAMPLE_HOME)

    # 1. Model result is used
    assert result["value"] is not None
    assert result["value"]["low"] == 320000.0
    assert result["value"]["high"] == 360000.0
    assert result["value"]["label"] == "Indicative estimate, not a guarantee"

    # Function warnings forwarded
    assert "Sample model notice" in result["warnings"]

    # Fallback warning must NOT be present
    assert "Value model unavailable, using uplift only" not in result["warnings"]


def test_fallback_used_when_model_raises_error(monkeypatch):
    """Fallback to uplift calculation is used when the model function raises an error."""
    def mock_failing_estimate(row, bands_improved=0):
        raise RuntimeError("Model weight loading failed")

    monkeypatch.setattr(pipeline, "estimate_value_range", mock_failing_estimate)

    result = analyse_property(SAMPLE_HOME)

    # Fallback uplift calculation succeeded
    assert result["value"] is not None
    assert result["value"]["label"] == "Indicative estimate, not a guarantee"

    # Fallback warning must be present
    assert "Value model unavailable, using uplift only" in result["warnings"]


def test_fallback_warning_appears_when_model_returns_none(monkeypatch):
    """Fallback warning appears when the model function returns None."""
    def mock_none_estimate(row, bands_improved=0):
        return (None, ["Not enough data to estimate value"])

    monkeypatch.setattr(pipeline, "estimate_value_range", mock_none_estimate)

    result = analyse_property(SAMPLE_HOME)

    # Fallback warning is present
    assert "Value model unavailable, using uplift only" in result["warnings"]
    assert "Not enough data to estimate value" in result["warnings"]
    assert result["value"] is not None


def test_single_figure_warning_absent_when_model_value_used(monkeypatch):
    """The single-figure warning is absent when the model value is used."""
    mock_val = {
        "low": 315000.0,
        "high": 355000.0,
        "label": "Indicative estimate, not a guarantee",
    }

    def mock_estimate(row, bands_improved=0):
        return (mock_val, [])

    monkeypatch.setattr(pipeline, "estimate_value_range", mock_estimate)

    result = analyse_property(SAMPLE_HOME)

    single_figure_warning = (
        "Value uplift is a single average figure from the source, so low and high are the same; "
        "treat it as an indicative estimate"
    )
    assert single_figure_warning not in result["warnings"]
