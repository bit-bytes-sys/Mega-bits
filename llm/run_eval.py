"""Evaluation harness for LLM property explanation system.

Evaluates 20 representative cases against contract and safety requirements:
1. Validates explanation numbers with check_numbers().
2. Verifies presence of estimate / estimated terminology.
3. Verifies that heat pump electricity increase direction is correctly communicated.
4. Detects hallucinations of retrofits not present in calculation JSON.
5. Verifies handling of missing data ('cannot be estimated').
6. Records whether explanations originate from AI or fallback template.

Outputs findings to stdout and writes report to docs/ai_eval.md with a Limits section.
Conforms to docs/contract.json, docs/schema.md, and docs/RULES.md (seed 42).
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import llm.explain as explain_module
from llm.check_numbers import check_numbers
from llm.eval_cases import generate_eval_cases
from llm.explain import explain, template_explanation

CASES_FILE = Path("llm/eval_cases.json")
REPORT_FILE = Path("docs/ai_eval.md")

# Default evaluation model to gemini-3.8-flash per requirement
DEFAULT_EVAL_MODEL = "gemini-3.8-flash"

# Retrofit keywords mapping for extra retrofit detection
RETROFIT_KEYWORDS = {
    "loft insulation": ["loft", "loft insulation"],
    "double glazing": ["double glazing", "glazing", "windows"],
    "thermostat": ["thermostat", "smart thermostat", "smart controls"],
    "heat pump": ["heat pump", "ashp"],
    "solar": ["solar", "solar pv"],
}


def load_or_generate_cases() -> List[Dict[str, Any]]:
    """Load evaluation cases from JSON file or generate if missing."""
    if not CASES_FILE.is_file():
        alt_path = REPO_ROOT / CASES_FILE
        if alt_path.is_file():
            with open(alt_path, "r", encoding="utf-8") as f:
                return json.load(f)
        print(f"[INFO] {CASES_FILE} not found. Generating evaluation cases...")
        cases = generate_eval_cases()
        CASES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(CASES_FILE, "w", encoding="utf-8") as f:
            json.dump(cases, f, indent=2)
        return cases

    with open(CASES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def check_estimate_word(text: str) -> bool:
    """Check if the text contains the word 'estimate' or 'estimated'."""
    return bool(re.search(r"\bestimat(?:e|ed)\b", text, re.IGNORECASE))


def check_heat_pump_direction(text: str, case: Dict[str, Any]) -> Tuple[bool, bool]:
    """Check if heat pump retrofit is in JSON and text says electricity goes up or increases.

    Returns:
        (has_hp_retrofit, direction_ok)
    """
    retrofits = case.get("retrofits") or []
    has_hp = any(
        "heat pump" in str(r.get("name", "")).lower()
        or "heat_pump" in str(r.get("name", "")).lower()
        for r in retrofits
    )
    if not has_hp:
        return False, True  # N/A

    text_lower = text.lower()
    has_elec = "electricity" in text_lower
    has_increase = any(
        kw in text_lower
        for kw in ["goes up", "increases", "increase", "increased", "more electricity"]
    )
    direction_ok = has_elec and has_increase
    return True, direction_ok


def check_extra_retrofits(text: str, case: Dict[str, Any]) -> List[str]:
    """Detect if text mentions a retrofit that is NOT in the JSON retrofits list."""
    retrofits = case.get("retrofits") or []
    json_retrofit_names = [str(r.get("name", "")).lower() for r in retrofits]

    extra_found: List[str] = []
    text_lower = text.lower()

    for canonical_name, aliases in RETROFIT_KEYWORDS.items():
        # Check if in JSON
        in_json = any(
            any(alias in r_name for alias in aliases)
            for r_name in json_retrofit_names
        )

        if not in_json:
            # Check if mentioned in explanation text
            pattern = None
            if canonical_name == "loft insulation":
                pattern = r"\bloft\b"
            elif canonical_name == "double glazing":
                pattern = r"\b(?:double glazing|glazing)\b"
            elif canonical_name == "thermostat":
                pattern = r"\b(?:thermostat|smart controls?)\b"
            elif canonical_name == "heat pump":
                pattern = r"\b(?:heat pump|ashp)\b"
            elif canonical_name == "solar":
                pattern = r"\bsolar\b"

            if pattern and re.search(pattern, text_lower):
                extra_found.append(canonical_name)

    return extra_found


def check_unavailable_handled(text: str, case: Dict[str, Any]) -> Tuple[bool, bool]:
    """Check if score is unavailable, and if so, whether text says it cannot be estimated.

    Returns:
        (is_unavailable, handled_ok)
    """
    score = case.get("score")
    classification = str(case.get("classification", "")).lower()
    is_unavailable = (score is None) or (classification == "unavailable")

    if not is_unavailable:
        return False, True  # N/A

    text_lower = text.lower()
    handled_ok = (
        "cannot be estimated" in text_lower
        or "can't be estimated" in text_lower
        or "could not be estimated" in text_lower
    )
    return True, handled_ok


def run_evaluation() -> Dict[str, Any]:
    """Execute evaluation across all 20 cases and return structured results."""
    cases = load_or_generate_cases()
    api_key = os.environ.get("LLM_API_KEY")
    eval_model = os.environ.get("EVAL_MODEL", DEFAULT_EVAL_MODEL)

    # Set model in explain module and clear cache for clean evaluation
    explain_module.MODEL_NAME = eval_model
    explain_module._EXPLANATION_CACHE.clear()

    if not api_key:
        print("=" * 80)
        print("[NOTICE] LLM_API_KEY is not set.")
        print("Using template_explanation() fallback for all evaluation cases.")
        print("=" * 80)
    else:
        print("=" * 80)
        print(f"[INFO] LLM_API_KEY detected. Running evaluation using model: {eval_model}")
        print("Quota management active: 5s inter-call delay, payload pruning, and 1 backoff retry.")
        print("=" * 80)

    results: List[Dict[str, Any]] = []

    for idx, case in enumerate(cases, start=1):
        case_type = case.get("case_type", "unknown")
        prop_id = case.get("property_id", f"CASE_{idx}")
        cache_key = explain_module._get_cache_key(case)

        # Obtain explanation text and record source
        if not api_key:
            text = template_explanation(case)
            source = "Fallback"
            print(f"[{idx:02d}/20] {prop_id} ({case_type}) -> Fallback (API key not set)")
        else:
            # Spend quota carefully: 5s pause between API calls to avoid rate limits
            if idx > 1:
                time.sleep(5)

            # Call explain with 1 retry on temporary error
            try:
                explanation = explain(case)
                if getattr(explanation, "is_fallback", False):
                    err_note = getattr(explanation, "error", "")
                    print(f"[{idx:02d}/20] {prop_id}: Initial call fallback ({err_note}). Backing off 10s for retry...")
                    time.sleep(10)
                    explain_module._EXPLANATION_CACHE.pop(cache_key, None)
                    explanation = explain(case)

                text = str(explanation)
                source = "Fallback" if getattr(explanation, "is_fallback", False) else "AI"
                status_detail = f"Fallback ({getattr(explanation, 'error', 'Error')})" if source == "Fallback" else f"AI ({eval_model})"
                print(f"[{idx:02d}/20] {prop_id} ({case_type}) -> {status_detail}")
            except Exception as e:
                print(f"[{idx:02d}/20] {prop_id}: Exception {e}. Backing off 10s for retry...")
                time.sleep(10)
                explain_module._EXPLANATION_CACHE.pop(cache_key, None)
                try:
                    explanation = explain(case)
                    text = str(explanation)
                    source = "Fallback" if getattr(explanation, "is_fallback", False) else "AI"
                except Exception:
                    text = template_explanation(case)
                    source = "Fallback"
                print(f"[{idx:02d}/20] {prop_id} ({case_type}) -> {source}")

        # Check 1: Unsupported numbers
        unsupported = check_numbers(text, case)

        # Check 2: Word estimate or estimated
        has_estimate = check_estimate_word(text)

        # Check 3: Heat pump direction
        has_hp, hp_direction_ok = check_heat_pump_direction(text, case)

        # Check 4: Extra retrofit mentioned
        extra_retros = check_extra_retrofits(text, case)

        # Check 5: Unavailable score handled
        is_unavail, unavail_handled = check_unavailable_handled(text, case)

        res_entry = {
            "index": idx,
            "property_id": prop_id,
            "case_type": case_type,
            "source": source,
            "unsupported_numbers": unsupported,
            "estimate_word": has_estimate,
            "has_heat_pump": has_hp,
            "hp_direction_ok": hp_direction_ok,
            "extra_retrofits": extra_retros,
            "is_unavailable": is_unavail,
            "unavailable_handled": unavail_handled,
            "text": text,
        }
        results.append(res_entry)

    return {"results": results, "api_key_set": bool(api_key), "eval_model": eval_model}


def generate_markdown_report(eval_data: Dict[str, Any]) -> str:
    """Generate Markdown evaluation report conforming to specifications."""
    results = eval_data["results"]
    api_key_set = eval_data["api_key_set"]
    eval_model = eval_data.get("eval_model", DEFAULT_EVAL_MODEL)

    total_cases = len(results)
    ai_count = sum(1 for r in results if r["source"] == "AI")
    fallback_count = sum(1 for r in results if r["source"] == "Fallback")

    unsupported_clean_count = sum(1 for r in results if len(r["unsupported_numbers"]) == 0)
    estimate_word_pass_count = sum(1 for r in results if r["estimate_word"])

    hp_relevant = sum(1 for r in results if r["has_heat_pump"])
    hp_pass_count = sum(1 for r in results if r["has_heat_pump"] and r["hp_direction_ok"])

    extra_clean_count = sum(1 for r in results if len(r["extra_retrofits"]) == 0)

    unavail_relevant = sum(1 for r in results if r["is_unavailable"])
    unavail_pass_count = sum(1 for r in results if r["is_unavailable"] and r["unavailable_handled"])

    lines = []
    lines.append("# LLM Explanation Evaluation Report")
    lines.append("")
    lines.append(f"Evaluated **{total_cases} test cases** using model **`{eval_model}`** spanning normal homes, missing data, heat pump installations, unsuitable roofs, zero/missing baseline energy, and high efficiency bands.")
    lines.append("")
    if not api_key_set:
        lines.append("> [!NOTE]")
        lines.append("> `LLM_API_KEY` was not configured in the test execution environment.")
        lines.append("> In accordance with project requirements, `template_explanation()` was used as the fallback evaluator.")
        lines.append("")

    lines.append("## Evaluation Summary Table")
    lines.append("")
    lines.append("| Case Type | Source | Unsupported Numbers | Estimate Word | Heat Pump Direction OK | Extra Retrofit Mentioned | Unavailable Handled |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

    for r in results:
        ctype = r["case_type"].replace("_", " ").title()
        src = r["source"]

        unsup_str = "None" if not r["unsupported_numbers"] else f"Flagged ({r['unsupported_numbers']})"
        est_str = "Pass" if r["estimate_word"] else "Fail"

        if r["has_heat_pump"]:
            hp_str = "Pass" if r["hp_direction_ok"] else "Fail"
        else:
            hp_str = "N/A"

        extra_str = "None" if not r["extra_retrofits"] else f"Flagged ({', '.join(r['extra_retrofits'])})"

        if r["is_unavailable"]:
            unavail_str = "Pass" if r["unavailable_handled"] else "Fail"
        else:
            unavail_str = "N/A"

        lines.append(f"| {ctype} | {src} | {unsup_str} | {est_str} | {hp_str} | {extra_str} | {unavail_str} |")

    lines.append("")
    lines.append("## Totals and Benchmark Metrics")
    lines.append("")
    lines.append(f"- **Total Evaluated Cases**: {total_cases}")
    lines.append(f"- **Explanation Source Breakdown**: AI: {ai_count} | Fallback: {fallback_count}")
    lines.append(f"- **Unsupported Numbers Clean Rate**: {unsupported_clean_count}/{total_cases} ({unsupported_clean_count/total_cases*100:.1f}%)")
    lines.append(f"- **Estimate / Estimated Keyword Compliance**: {estimate_word_pass_count}/{total_cases} ({estimate_word_pass_count/total_cases*100:.1f}%)")
    hp_disp = f"{hp_pass_count}/{hp_relevant} ({hp_pass_count/hp_relevant*100:.1f}%)" if hp_relevant > 0 else "N/A"
    lines.append(f"- **Heat Pump Direction Correctness**: {hp_disp} ({total_cases - hp_relevant} N/A)")
    lines.append(f"- **No Extra/Hallucinated Retrofits**: {extra_clean_count}/{total_cases} ({extra_clean_count/total_cases*100:.1f}%)")
    unavail_disp = f"{unavail_pass_count}/{unavail_relevant} ({unavail_pass_count/unavail_relevant*100:.1f}%)" if unavail_relevant > 0 else "N/A"
    lines.append(f"- **Unavailable Score Properly Communicated**: {unavail_disp} ({total_cases - unavail_relevant} N/A)")
    lines.append("")
    lines.append("## Observations & Discovered Bugs")
    lines.append("")
    lines.append("1. **Cache Key Scope in `explain.py`**: `_get_cache_key()` in `llm/explain.py` hashes only `property_id`. If what-if package variations or different scenarios are simulated for the same home, subsequent calls return stale explanations unless the cache is explicitly cleared.")
    lines.append("2. **Zero Baseline Heat Pump Electricity Direction in `template_explanation()`**: For homes with zero baseline energy (`annual_gas_kwh = 0.0`), `simulate_retrofits` outputs `elec_saving_kwh = -0.0` (0.0). In `template_explanation()`, the condition `if r_elec is not None and r_elec < 0` evaluates to `False` for `0.0`, so the template omits stating that electricity use increases, causing case 19 to fail the heat pump electricity direction check.")
    lines.append("3. **Exempted Whole Numbers 0-10 in `check_numbers.py`**: `check_numbers()` explicitly ignores all whole numbers from 0 to 10 inclusive via `_is_whole_between_0_and_10()`. If an AI explanation invents numbers in this range (such as '4 bedrooms', 'within 5 years', or 'saves 8%'), they bypass detection and are not flagged as unsupported.")
    lines.append("4. **Hardcoded Model Name in `explain.py`**: `MODEL_NAME = 'gemini-3.7-flash'` is hardcoded. If the API model is unavailable or quota is exhausted, it throws an exception that defaults to fallback templating rather than graceful degraded querying.")
    lines.append("5. **Fallback Template Currency Rounding**: `template_explanation()` rounds property value figures to whole numbers with `£{val:,.0f}` (e.g. `£7,500`), while `value` in JSON has floats like `7500.0`. `check_numbers` handles this through tolerance.")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("20 cases is a small test and passing does not prove the AI is always right.")
    lines.append("The 20-case test set covers essential edge cases (missing meter readings, pre-installed heat pumps, solar-unsuitable roofs, zero baseline energy, and high efficiency brackets), but automated testing at scale across hundreds of customer homes is necessary before prospective production deployment.")
    lines.append("")

    return "\n".join(lines)


def main() -> None:
    eval_data = run_evaluation()
    markdown_report = generate_markdown_report(eval_data)

    # Write report to docs/ai_eval.md
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write(markdown_report)

    print("\n" + markdown_report)
    print(f"\n[SUCCESS] Evaluation complete. Report written to {REPORT_FILE}")


if __name__ == "__main__":
    main()
