"""AI explanation generation using Google Gemini with robust fallback templating.

Conforms to docs/contract.json, docs/schema.md, and docs/RULES.md.
"""

import json
import os
from typing import Any, Dict, Optional

from google import genai
from google.genai import types

MODEL_NAME = os.environ.get("EVAL_MODEL", "gemini-3.7-flash")

SYSTEM_PROMPT = (
    "You explain a home energy report to a customer. "
    "You are given a JSON of results computed by our software. "
    "Use ONLY facts and numbers that appear in the JSON. "
    "Never calculate, add, convert or estimate anything yourself. "
    "If a field is null or missing, say it cannot be estimated and give the reason from the warnings. "
    "Call every saving and value figure an estimate, never a guarantee. "
    "If electricity use goes UP after a retrofit (a negative saving), say so clearly. "
    "Do not recommend anything that is not in the retrofits list. "
    "Keep it under 150 words in plain English."
)

# In-memory per-property explanation cache
_EXPLANATION_CACHE: Dict[str, "ExplanationResult"] = {}


class ExplanationResult(str):
    """String subclass that preserves explanation text while exposing fallback metadata."""

    is_fallback: bool
    error: Optional[str]

    def __new__(
        cls,
        content: str,
        is_fallback: bool = False,
        error: Optional[str] = None,
    ):
        instance = super().__new__(cls, content)
        instance.is_fallback = is_fallback
        instance.error = error
        return instance


def prune_payload(data: Any) -> Any:
    """Recursively remove empty lists, dicts, nulls, and empty strings to save tokens."""
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            if v is None or v == "" or v == [] or v == {}:
                continue
            pruned_val = prune_payload(v)
            if pruned_val is not None and pruned_val != "" and pruned_val != [] and pruned_val != {}:
                cleaned[k] = pruned_val
        return cleaned
    elif isinstance(data, list):
        cleaned_list = []
        for item in data:
            if item is None or item == "" or item == [] or item == {}:
                continue
            pruned_item = prune_payload(item)
            if pruned_item is not None and pruned_item != "" and pruned_item != [] and pruned_item != {}:
                cleaned_list.append(pruned_item)
        return cleaned_list
    return data


def template_explanation(result_json: dict) -> str:
    """Build a simple fixed-text explanation from the JSON with no AI call."""
    score = result_json.get("score")
    classification = result_json.get("classification")
    retrofits = result_json.get("retrofits") or []
    pkg = result_json.get("package") or {}
    val = result_json.get("value")
    warnings = result_json.get("warnings") or []

    parts = []

    # Score & Classification
    if score is not None:
        parts.append(
            f"Your home has an energy efficiency score of {score} with a classification of {classification}."
        )
    else:
        reason = warnings[0] if warnings else "energy data is unavailable"
        parts.append(
            f"Your energy efficiency score cannot be estimated because {reason}."
        )

    # Retrofits
    if retrofits:
        names = [r.get("name") for r in retrofits if r.get("name")]
        parts.append(f"Recommended retrofits: {', '.join(names)}.")
        for r in retrofits:
            r_elec = r.get("elec_saving_kwh")
            if r_elec is not None and r_elec < 0:
                parts.append(
                    f"{r.get('name')} increases electricity use by {abs(r_elec)} kWh/yr."
                )
    else:
        parts.append("No retrofits are recommended for this property.")

    # Package savings
    pkg_elec = pkg.get("elec_saving_kwh")
    pkg_gas = pkg.get("gas_saving_kwh")
    pkg_co2 = pkg.get("carbon_saving_kg")
    impacts = []
    if pkg_elec is not None:
        if pkg_elec < 0:
            impacts.append(f"electricity use increases by {abs(pkg_elec)} kWh/yr")
        else:
            impacts.append(f"{pkg_elec} kWh/yr electricity saved")
    if pkg_gas is not None:
        impacts.append(f"{pkg_gas} kWh/yr gas saved")
    if pkg_co2 is not None:
        impacts.append(f"{pkg_co2} kg CO2e/yr carbon reduction")

    if impacts:
        parts.append(f"Overall estimated package impact: {', '.join(impacts)}.")

    # Property value uplift
    if val:
        v_low = val.get("low")
        v_high = val.get("high")
        if v_low is not None and v_high is not None:
            if v_low == v_high:
                parts.append(
                    f"Estimated property value uplift is about £{v_low:,.0f}."
                )
            else:
                parts.append(
                    f"Estimated property value uplift is £{v_low:,.0f} to £{v_high:,.0f}."
                )
    else:
        val_warns = [w for w in warnings if "uplift" in w.lower() or "value" in w.lower()]
        val_reason = val_warns[0] if val_warns else "uplift reference is unavailable"
        parts.append(f"Property value uplift cannot be estimated because {val_reason}.")

    parts.append("All energy savings and value figures are estimates, never guarantees.")
    return " ".join(parts)


def _get_cache_key(result_json: dict) -> str:
    """Return a stable cache key for the property."""
    prop_id = result_json.get("property_id")
    if prop_id:
        return str(prop_id)
    return json.dumps(result_json, sort_keys=True)


def explain(result_json: dict) -> ExplanationResult:
    """Send result dictionary to Google Gemini API or fall back to template explanation.

    Model: gemini-3.7-flash with temperature 0 and max_output_tokens 300.
    Falls back gracefully on missing API key, timeout, 404, or any API error.
    Caches successful and fallback explanations per property.
    """
    cache_key = _get_cache_key(result_json)
    if cache_key in _EXPLANATION_CACHE:
        return _EXPLANATION_CACHE[cache_key]

    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        error_msg = "API key missing (LLM_API_KEY environment variable is not set)"
        fallback_text = (
            f"[Fallback template - {error_msg}]\n\n{template_explanation(result_json)}"
        )
        res = ExplanationResult(
            fallback_text, is_fallback=True, error="Missing LLM_API_KEY"
        )
        _EXPLANATION_CACHE[cache_key] = res
        return res

    try:
        client = genai.Client(api_key=api_key)

        thinking_config = None
        try:
            thinking_config = types.ThinkingConfig(thinking_budget=0)
        except Exception:
            thinking_config = None

        config_kwargs: Dict[str, Any] = {
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0.0,
            "max_output_tokens": 300,
        }
        if thinking_config is not None:
            config_kwargs["thinking_config"] = thinking_config

        config = types.GenerateContentConfig(**config_kwargs)

        pruned = prune_payload(result_json)
        contents = json.dumps(pruned, indent=2)

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=config,
        )

        if not response or not response.text:
            error_msg = "Model returned empty response"
            fallback_text = (
                f"[Fallback template - {error_msg}]\n\n{template_explanation(result_json)}"
            )
            res = ExplanationResult(
                fallback_text, is_fallback=True, error="EmptyResponse"
            )
            _EXPLANATION_CACHE[cache_key] = res
            return res

        output_text = response.text.strip()
        res = ExplanationResult(output_text, is_fallback=False)
        _EXPLANATION_CACHE[cache_key] = res
        return res

    except Exception as e:
        err_type = type(e).__name__
        err_str = str(e)
        if "404" in err_str or "not found" in err_str.lower():
            short_msg = f"Model not found or no longer available ({err_type})"
        elif "timeout" in err_str.lower():
            short_msg = f"Request timed out ({err_type})"
        else:
            short_msg = f"API error ({err_type})"

        fallback_text = (
            f"[Fallback template - Error: {short_msg}]\n\n{template_explanation(result_json)}"
        )
        res = ExplanationResult(fallback_text, is_fallback=True, error=short_msg)
        _EXPLANATION_CACHE[cache_key] = res
        return res
