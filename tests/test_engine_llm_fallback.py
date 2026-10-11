"""Tests for LLM fallback guards, timeout, and caching in llm/explain.py.

Conforms to docs/RULES.md (random seed 42, no live API calls).
Tests with mocked API:
1. An error gives the template text.
2. A text with an invented number gives the template text.
3. A text recommending an upgrade that is not in the list gives the template text.
4. A text that only mentions an existing feature is passed through.
5. A clean text is passed through.
6. The cache key changes when the selected retrofits change.
"""

import os
import random
from unittest.mock import MagicMock, patch

from llm.explain import (
    _EXPLANATION_CACHE,
    _get_cache_key,
    explain,
    template_explanation,
)

# Set random seed 42 per Rule 5
random.seed(42)


def _make_mock_response(text: str) -> MagicMock:
    """Helper to create a mocked Gemini response with given text."""
    resp = MagicMock()
    resp.text = text
    return resp


def test_api_error_gives_template_text():
    """An API error gives the template text and sets fixed_text_used flag."""
    _EXPLANATION_CACHE.clear()
    data = {
        "property_id": "PROP_FALLBACK_ERR",
        "score": 65.0,
        "classification": "Moderate Efficiency",
        "retrofits": [
            {
                "name": "Loft Insulation Top-up",
                "elec_saving_kwh": 0.0,
                "gas_saving_kwh": 1200.0,
            }
        ],
    }

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = TimeoutError("Deadline exceeded after 15s")

    with patch.dict(os.environ, {"LLM_API_KEY": "fake_key_for_test"}):
        with patch("llm.explain.genai.Client", return_value=mock_client):
            result = explain(data)

            assert result == template_explanation(data)
            assert result.is_fallback is True
            assert result.fixed_text_used is True
            assert "65.0" in result
            assert "Loft Insulation Top-up" in result


def test_invented_number_gives_template_text():
    """AI text containing an invented number gives the template text with a warning."""
    _EXPLANATION_CACHE.clear()
    data = {
        "property_id": "PROP_FALLBACK_NUM",
        "score": 50.0,
        "classification": "Moderate Efficiency",
        "retrofits": [
            {
                "name": "Loft Insulation Top-up",
                "elec_saving_kwh": 0.0,
                "gas_saving_kwh": 1000.0,
            }
        ],
    }

    # Invented number 98765 is not anywhere in data
    mock_resp = _make_mock_response(
        "Your home has an energy efficiency score of 50.0 and will save 98765 kWh each year."
    )
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch.dict(os.environ, {"LLM_API_KEY": "fake_key_for_test"}):
        with patch("llm.explain.genai.Client", return_value=mock_client):
            result = explain(data)

            assert result == template_explanation(data)
            assert result.is_fallback is True
            assert result.fixed_text_used is True
            assert (
                result.warning
                == "AI text contained numbers that are not in the report, so a fixed text is shown"
            )


def test_unlisted_retrofit_recommendation_gives_template_text():
    """A text recommending an upgrade that is not in the list gives the template text."""
    _EXPLANATION_CACHE.clear()
    data = {
        "property_id": "PROP_FALLBACK_RETRO",
        "score": 55.0,
        "classification": "Moderate Efficiency",
        "retrofits": [
            {
                "name": "Loft Insulation Top-up",
                "elec_saving_kwh": 0.0,
                "gas_saving_kwh": 1500.0,
            }
        ],
    }

    # Recommends a heat pump which is NOT in the retrofits list
    mock_resp = _make_mock_response(
        "Your home score is 55.0. You should consider installing a heat pump to reduce emissions."
    )
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch.dict(os.environ, {"LLM_API_KEY": "fake_key_for_test"}):
        with patch("llm.explain.genai.Client", return_value=mock_client):
            result = explain(data)

            assert result == template_explanation(data)
            assert result.is_fallback is True
            assert result.fixed_text_used is True
            assert (
                result.warning
                == "AI text suggested an upgrade that is not in the report, so a fixed text is shown"
            )


def test_existing_feature_mention_is_passed_through():
    """A text that only mentions an existing feature is passed through."""
    _EXPLANATION_CACHE.clear()
    data = {
        "property_id": "PROP_PASSTHROUGH_EXISTING",
        "score": 55.0,
        "classification": "Moderate Efficiency",
        "retrofits": [
            {
                "name": "Loft Insulation Top-up",
                "elec_saving_kwh": 0.0,
                "gas_saving_kwh": 1500.0,
            }
        ],
    }

    # Mentions double glazing as an existing feature without recommending it
    existing_text = (
        "Your home has a score of 55.0. The property already features double glazing and solid walls."
    )
    mock_resp = _make_mock_response(existing_text)
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch.dict(os.environ, {"LLM_API_KEY": "fake_key_for_test"}):
        with patch("llm.explain.genai.Client", return_value=mock_client):
            result = explain(data)

            assert result == existing_text
            assert result.is_fallback is False
            assert result.fixed_text_used is False
            assert result.warning is None


def test_clean_text_is_passed_through():
    """A clean text with supported numbers and listed retrofits is passed through."""
    _EXPLANATION_CACHE.clear()
    data = {
        "property_id": "PROP_CLEAN_TEXT",
        "score": 55.0,
        "classification": "Moderate Efficiency",
        "retrofits": [
            {
                "name": "Loft Insulation Top-up",
                "elec_saving_kwh": 0.0,
                "gas_saving_kwh": 1500.0,
            }
        ],
    }

    clean_text = (
        "Your home has an energy efficiency score of 55.0. "
        "We recommend Loft Insulation Top-up which is estimated to save 1500 kWh gas."
    )
    mock_resp = _make_mock_response(clean_text)
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch.dict(os.environ, {"LLM_API_KEY": "fake_key_for_test"}):
        with patch("llm.explain.genai.Client", return_value=mock_client):
            result = explain(data)

            assert result == clean_text
            assert result.is_fallback is False
            assert result.fixed_text_used is False
            assert result.warning is None


def test_cache_key_changes_when_selected_retrofits_change():
    """The cache key changes when the selected retrofits or model change."""
    base_data = {"property_id": "PROP_10042"}

    data_all = {
        **base_data,
        "retrofits": [
            {"name": "Loft Insulation Top-up"},
            {"name": "Air Source Heat Pump"},
        ],
    }
    data_single = {
        **base_data,
        "retrofits": [
            {"name": "Loft Insulation Top-up"},
        ],
    }
    data_whatif_a = {
        **base_data,
        "selected_retrofits": ["Loft Insulation Top-up"],
    }
    data_whatif_b = {
        **base_data,
        "selected_retrofits": ["Air Source Heat Pump"],
    }

    key_all = _get_cache_key(data_all)
    key_single = _get_cache_key(data_single)
    key_whatif_a = _get_cache_key(data_whatif_a)
    key_whatif_b = _get_cache_key(data_whatif_b)

    assert key_all != key_single, "Cache key should change when retrofits change"
    assert key_whatif_a != key_whatif_b, "Cache key should change when what-if selection changes"

    # Also verify model name impacts cache key
    with patch.dict(os.environ, {"LLM_MODEL": "custom-model-test"}):
        key_custom = _get_cache_key(data_single)
        assert "custom-model-test" in key_custom
        assert key_custom != key_single
