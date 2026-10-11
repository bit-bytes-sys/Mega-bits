"""Tests for llm/check_numbers.py and llm/explain.py fallback mechanisms.

Verifies:
1. Explanations with only supported numbers pass.
2. Explanations containing invented numbers are caught.
3. template_explanation generates text strictly grounded in JSON numbers.
4. explain() falls back gracefully on missing key or API errors without calling live AI.

Conforms to docs/RULES.md: Do not call the AI in any test.
"""

import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

from llm.check_numbers import check_numbers
from llm.explain import _EXPLANATION_CACHE, explain, prune_payload, template_explanation

CONTRACT_PATH = Path("docs/contract.json")


def load_contract_fixture() -> dict:
    """Load docs/contract.json fixture."""
    with open(CONTRACT_PATH, mode="r", encoding="utf-8") as f:
        return json.load(f)


def test_explanation_using_only_json_numbers_passes():
    """An explanation that references only numbers present in the JSON passes with no unsupported numbers."""
    data = load_contract_fixture()

    explanation = (
        "Property PROP_10042 has an energy score of 58.5 with an improvement potential of 34.5%. "
        "We recommend 3 retrofits: Air Source Heat Pump (saves 12000 kWh gas, but increases electricity by 2500 kWh), "
        "Loft Insulation Top-up to 300mm (saves 1800 kWh gas), and Solar PV saving 2800 kWh electricity. "
        "Overall package saves 300 kWh electricity, 13800 kWh gas, and 2680 kg CO2e per year. "
        "Estimated property value uplift is £7,500 to £14,000. All figures are estimates, not guarantees."
    )

    unsupported = check_numbers(explanation, data)
    assert unsupported == [], f"Expected no unsupported numbers, but got: {unsupported}"


def test_explanation_containing_invented_number_is_caught():
    """An explanation containing an invented number not present in the JSON is caught."""
    data = load_contract_fixture()

    explanation = (
        "Property PROP_10042 has an energy score of 58.5 and saves 999 kWh with a bonus of £45,500."
    )

    unsupported = check_numbers(explanation, data)
    assert len(unsupported) > 0
    assert 999 in unsupported
    assert 45500 in unsupported


def test_whole_numbers_from_0_to_10_are_ignored():
    """Whole numbers between 0 and 10 are ignored even if they do not appear in the JSON."""
    data = {"score": 50.0}

    explanation = "Score is 50. We propose 1 to 2 options across 5 steps over 10 days."
    unsupported = check_numbers(explanation, data)
    assert unsupported == []


def test_rounding_to_same_precision_passes():
    """Numbers rounded to the text's precision match corresponding JSON values."""
    data = {
        "score": 58.46,
        "package": {
            "elec_saving_kwh": 300.2,
            "carbon_saving_kg": 2680.0,
        },
    }

    explanation = "The score is 58.5 (or approximately 58). Net carbon saving is 2680 kg."
    unsupported = check_numbers(explanation, data)
    assert unsupported == []


def test_negative_savings_supported_in_positive_context():
    """Negative savings in JSON (e.g. -2500) match positive values when described as demand increase."""
    data = {
        "retrofits": [
            {"name": "Heat Pump", "elec_saving_kwh": -2500.0}
        ]
    }

    explanation = "Installing a Heat Pump increases electricity demand by 2500 kWh per year."
    unsupported = check_numbers(explanation, data)
    assert unsupported == []


def test_numbers_in_json_strings_are_supported():
    """Numbers appearing inside text fields in JSON (e.g. '300mm', '4 kWp') are supported."""
    data = {
        "retrofits": [
            {"reason": "Top-up to 300mm reduces heat loss"},
            {"name": "Solar PV (4 kWp)"},
        ]
    }

    explanation = "Adding 300mm insulation and 4 kWp solar PV."
    unsupported = check_numbers(explanation, data)
    assert unsupported == []


def test_template_explanation_passes_number_check():
    """template_explanation produces output using only numbers that are verified by check_numbers."""
    data = load_contract_fixture()
    template_text = template_explanation(data)

    unsupported = check_numbers(template_text, data)
    assert unsupported == [], f"template_explanation produced unsupported numbers: {unsupported}"


def test_explain_fallback_on_missing_api_key():
    """explain() falls back to template and indicates fallback when LLM_API_KEY is not set."""
    data = {"property_id": "PROP_NO_KEY_TEST", "score": 60.0, "classification": "Moderate Efficiency"}
    _EXPLANATION_CACHE.clear()

    with patch.dict(os.environ, {}, clear=True):
        result = explain(data)

        assert result.is_fallback is True
        assert result.fixed_text_used is True
        assert result == template_explanation(data)
        assert "60" in result


def test_explain_fallback_on_api_404_error_does_not_crash():
    """explain() catches 404 or other API errors, uses fallback, shows error type, and never crashes."""
    data = {"property_id": "PROP_404_TEST", "score": 72.0, "classification": "Good Efficiency"}
    _EXPLANATION_CACHE.clear()

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("404 Model models/gemini-3.8-flash is not found")

    with patch.dict(os.environ, {"LLM_API_KEY": "fake_key"}):
        with patch("llm.explain.genai.Client", return_value=mock_client):
            result = explain(data)

            assert result.is_fallback is True
            assert result.fixed_text_used is True
            assert result.error is not None
            assert "RuntimeError" in result.error or "Model not found" in result.error
            assert result == template_explanation(data)
            assert "72" in result


def test_prune_payload_removes_empty_and_null_fields():
    """prune_payload removes nulls, empty dicts, and empty lists recursively to minimize token usage."""
    raw = {
        "score": 50.0,
        "empty_list": [],
        "null_val": None,
        "nested": {
            "valid": 123,
            "empty": {},
            "none": None,
        },
    }
    cleaned = prune_payload(raw)
    assert "empty_list" not in cleaned
    assert "null_val" not in cleaned
    assert cleaned["nested"] == {"valid": 123}
