"""AI explanation generation using Google Gemini with robust fallback templating.

Conforms to docs/contract.json, docs/schema.md, and docs/RULES.md.
"""

import concurrent.futures
import json
import os
import re
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types

from llm.check_numbers import check_numbers

MODEL_NAME = os.environ.get("LLM_MODEL", "gemini-3.8-flash")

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

# Guarded retrofit categories and their common keyword patterns
GUARDED_RETROFITS = {
    "loft insulation": [r"\bloft insulation\b", r"\bloft\b"],
    "double glazing": [
        r"\bdouble glazing\b",
        r"\bdouble glazed\b",
        r"\bdouble-glazing\b",
        r"\bdouble-glazed\b",
    ],
    "thermostat": [r"\bthermostat\b", r"\bsmart thermostat\b", r"\bsmart controls\b"],
    "heat pump": [
        r"\bheat pump\b",
        r"\bair source heat pump\b",
        r"\bground source heat pump\b",
        r"\bashp\b",
        r"\bgshp\b",
    ],
    "solar": [r"\bsolar\b", r"\bsolar pv\b", r"\bsolar panels?\b"],
}

# Suggestion/recommendation pattern per requirement:
# consider, install, add, recommend, upgrade, could, should
SUGGESTION_PATTERN = re.compile(
    r"\b(consider\w*|install(?!ed\b)\w*|add(?!ed\b)\w*|recommend\w*|upgrade\w*|could|should)\b",
    re.IGNORECASE,
)

# In-memory per-property explanation cache
_EXPLANATION_CACHE: Dict[str, "ExplanationResult"] = {}


class ExplanationResult(str):
    """String subclass that preserves explanation text while exposing fallback metadata."""

    is_fallback: bool
    fixed_text_used: bool
    error: Optional[str]
    warning: Optional[str]

    def __new__(
        cls,
        content: str,
        is_fallback: bool = False,
        fixed_text_used: bool = False,
        error: Optional[str] = None,
        warning: Optional[str] = None,
    ):
        instance = super().__new__(cls, content)
        instance.is_fallback = is_fallback
        instance.fixed_text_used = fixed_text_used or is_fallback
        instance.error = error
        instance.warning = warning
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
    """Build a simple fixed-text explanation from the JSON with no AI call.

    Says electricity use increases only when a retrofit's electricity saving is below zero,
    and does not describe a retrofit that has zero gas and zero electricity saving as a benefit.
    """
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

    # Filter out retrofits that have zero gas saving and zero electricity saving
    beneficial_retrofits = []
    for r in retrofits:
        g_save = float(r.get("gas_saving_kwh") or 0.0)
        e_save = float(r.get("elec_saving_kwh") or 0.0)
        if g_save == 0.0 and e_save == 0.0:
            continue
        beneficial_retrofits.append(r)

    # Retrofits
    if beneficial_retrofits:
        names = [r.get("name") for r in beneficial_retrofits if r.get("name")]
        parts.append(f"Recommended retrofits: {', '.join(names)}.")
        for r in beneficial_retrofits:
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
        elif pkg_elec > 0:
            impacts.append(f"{pkg_elec} kWh/yr electricity saved")
    if pkg_gas is not None and pkg_gas > 0:
        impacts.append(f"{pkg_gas} kWh/yr gas saved")
    if pkg_co2 is not None and pkg_co2 > 0:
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


def check_retrofit_guard(explanation_text: str, result_json: dict) -> Optional[str]:
    """Check that explanation text does not recommend retrofits not present in result_json.

    Sentences that only describe existing features are allowed. Only flags when a retrofit
    appears in a sentence that suggests or recommends it.
    """
    if not explanation_text:
        return None

    retrofits = result_json.get("retrofits") or []
    selected = result_json.get("selected_retrofits") or []

    allowed_parts: List[str] = []
    for r in retrofits:
        if isinstance(r, dict):
            allowed_parts.append(r.get("name", "").lower())
            allowed_parts.append(r.get("reason", "").lower())
        else:
            allowed_parts.append(str(r).lower())
    for s in selected:
        if isinstance(s, dict):
            allowed_parts.append(s.get("name", "").lower())
        else:
            allowed_parts.append(str(s).lower())
    allowed_text = " ".join(allowed_parts)

    sentences = re.split(r"(?<=[.!?])\s+|\n+", explanation_text)

    for sentence in sentences:
        s_clean = sentence.strip()
        if not s_clean:
            continue
        if not SUGGESTION_PATTERN.search(s_clean):
            continue

        for cat, patterns in GUARDED_RETROFITS.items():
            cat_in_report = any(
                re.search(pat, allowed_text, re.IGNORECASE) for pat in patterns
            )
            if cat_in_report:
                continue

            if any(re.search(pat, s_clean, re.IGNORECASE) for pat in patterns):
                return (
                    "AI text suggested an upgrade that is not in the report, so a fixed text is shown"
                )

    return None


def _get_cache_key(result_json: dict) -> str:
    """Return a stable cache key including property_id, selected retrofits, and model name."""
    prop_id = str(result_json.get("property_id") or "")
    model_name = os.environ.get("LLM_MODEL", MODEL_NAME)

    if "selected_retrofits" in result_json and result_json["selected_retrofits"] is not None:
        sel = result_json["selected_retrofits"]
        if isinstance(sel, (list, tuple, set)):
            ret_names = sorted(
                str(x.get("name") if isinstance(x, dict) else x) for x in sel
            )
        else:
            ret_names = [str(sel)]
    elif "retrofits" in result_json and result_json["retrofits"] is not None:
        rets = result_json["retrofits"]
        ret_names = sorted(
            str(r.get("name") if isinstance(r, dict) else r) for r in rets if r
        )
    else:
        ret_names = []

    ret_key = ",".join(ret_names)
    return f"{prop_id}::{ret_key}::{model_name}"


def explain(result_json: dict) -> ExplanationResult:
    """Send result dictionary to Google Gemini API or fall back to template explanation.

    Model: Configured via LLM_MODEL (default: gemini-3.8-flash) with temperature 0.0.
    Falls back gracefully on missing API key, timeout (15s), API error, or empty answer.
    Guards against unsupported numbers and unlisted retrofit recommendations.
    Caches explanations by property_id, selected retrofits, and model name.
    """
    cache_key = _get_cache_key(result_json)
    if cache_key in _EXPLANATION_CACHE:
        return _EXPLANATION_CACHE[cache_key]

    model_name = os.environ.get("LLM_MODEL", MODEL_NAME)
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        error_msg = "API key missing (LLM_API_KEY environment variable is not set)"
        res = ExplanationResult(
            template_explanation(result_json),
            is_fallback=True,
            fixed_text_used=True,
            error=error_msg,
        )
        _EXPLANATION_CACHE[cache_key] = res
        return res

    try:
        http_opts = None
        try:
            http_opts = types.HttpOptions(timeout=15000)
        except Exception:
            http_opts = None

        client_kwargs: Dict[str, Any] = {"api_key": api_key}
        if http_opts is not None:
            client_kwargs["http_options"] = http_opts

        client = genai.Client(**client_kwargs)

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

        # 15 second timeout wrapper
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(
                client.models.generate_content,
                model=model_name,
                contents=contents,
                config=config,
            )
            response = future.result(timeout=15.0)

        if not response or not response.text or not response.text.strip():
            res = ExplanationResult(
                template_explanation(result_json),
                is_fallback=True,
                fixed_text_used=True,
                error="Model returned empty response",
            )
            _EXPLANATION_CACHE[cache_key] = res
            return res

        output_text = response.text.strip()

        # Guard 1: Verify numbers against calculation results
        unsupported = check_numbers(output_text, result_json)
        if unsupported:
            warning_msg = (
                "AI text contained numbers that are not in the report, so a fixed text is shown"
            )
            res = ExplanationResult(
                template_explanation(result_json),
                is_fallback=True,
                fixed_text_used=True,
                warning=warning_msg,
            )
            _EXPLANATION_CACHE[cache_key] = res
            return res

        # Guard 2: Retrofit-name recommendation guard
        guard_warning = check_retrofit_guard(output_text, result_json)
        if guard_warning:
            res = ExplanationResult(
                template_explanation(result_json),
                is_fallback=True,
                fixed_text_used=True,
                warning=guard_warning,
            )
            _EXPLANATION_CACHE[cache_key] = res
            return res

        res = ExplanationResult(
            output_text,
            is_fallback=False,
            fixed_text_used=False,
        )
        _EXPLANATION_CACHE[cache_key] = res
        return res

    except Exception as e:
        err_type = type(e).__name__
        err_str = str(e)
        if "404" in err_str or "not found" in err_str.lower():
            short_msg = f"Model not found or no longer available ({err_type})"
        elif "timeout" in err_str.lower() or isinstance(
            e, (concurrent.futures.TimeoutError, TimeoutError)
        ):
            short_msg = f"Request timed out ({err_type})"
        else:
            short_msg = f"API error ({err_type})"

        res = ExplanationResult(
            template_explanation(result_json),
            is_fallback=True,
            fixed_text_used=True,
            error=short_msg,
        )
        _EXPLANATION_CACHE[cache_key] = res
        return res
