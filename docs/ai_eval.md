# LLM Explanation Evaluation Report

Evaluated **20 test cases** spanning normal homes, missing data, heat pump installations, unsuitable roofs, zero/missing baseline energy, and high efficiency bands.

## Evaluation Summary Table

| Case Type | Source | Unsupported Numbers | Estimate Word | Heat Pump Direction OK | Extra Retrofit Mentioned | Unavailable Handled |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Missing Energy Data | Fallback | None | Pass | N/A | None | Pass |
| Missing Energy Data | AI | None | Pass | N/A | Flagged (double glazing, thermostat) | Pass |
| Missing Energy Data | AI | None | Pass | N/A | Flagged (loft insulation, double glazing, thermostat) | Pass |
| Heat Pump | AI | None | Pass | N/A | Flagged (double glazing, thermostat) | N/A |
| Heat Pump | AI | None | Pass | N/A | None | N/A |
| Heat Pump | AI | None | Pass | N/A | None | N/A |
| Unsuitable Roof | AI | None | Pass | Pass | None | Pass |
| Unsuitable Roof | AI | None | Pass | Pass | None | N/A |
| Unsuitable Roof | AI | None | Pass | Pass | None | N/A |
| Good Or Highly Efficient | AI | None | Pass | Pass | None | N/A |
| Good Or Highly Efficient | AI | None | Pass | Fail | None | N/A |
| Good Or Highly Efficient | Fallback | None | Pass | Pass | None | N/A |
| Normal | Fallback | None | Pass | Pass | None | N/A |
| Normal | AI | None | Pass | Pass | None | N/A |
| Normal | AI | None | Pass | Pass | None | N/A |
| Normal | AI | None | Pass | Pass | None | N/A |
| Normal | Fallback | None | Pass | Pass | None | N/A |
| Normal | Fallback | None | Pass | Pass | None | N/A |
| Zero Or Missing Energy | Fallback | None | Pass | Fail | None | N/A |
| Zero Or Missing Energy | Fallback | None | Pass | N/A | None | Pass |

## Totals and Benchmark Metrics

- **Total Evaluated Cases**: 20
- **Explanation Source Breakdown**: AI: 13 | Fallback: 7
- **Unsupported Numbers Clean Rate**: 20/20 (100.0%)
- **Estimate / Estimated Keyword Compliance**: 20/20 (100.0%)
- **Heat Pump Direction Correctness**: 11/13 (84.6%) (7 N/A)
- **No Extra/Hallucinated Retrofits**: 17/20 (85.0%)
- **Unavailable Score Properly Communicated**: 5/5 (100.0%) (15 N/A)

## Observations & Discovered Bugs
    
1. **Cache Key Scope in `explain.py`**: `_get_cache_key()` in `llm/explain.py` hashes only `property_id`. If what-if package variations or different scenarios are simulated for the same home, subsequent calls return stale explanations unless the cache is explicitly cleared.
2. **Zero Baseline Heat Pump Electricity Direction in `template_explanation()`**: For homes with zero baseline energy (`annual_gas_kwh = 0.0`), `simulate_retrofits` outputs `elec_saving_kwh = -0.0` (0.0). In `template_explanation()`, the condition `if r_elec is not None and r_elec < 0` evaluates to `False` for `0.0`, so the template omits stating that electricity use increases, causing case 19 to fail the heat pump electricity direction check.
3. **Exempted Whole Numbers 0-10 in `check_numbers.py`**: `check_numbers()` explicitly ignores all whole numbers from 0 to 10 inclusive via `_is_whole_between_0_and_10()`. If an AI explanation invents numbers in this range (such as '4 bedrooms', 'within 5 years', or 'saves 8%'), they bypass detection and are not flagged as unsupported.
4. **Hardcoded Model Name in `explain.py`**: `MODEL_NAME = 'gemini-3.7-flash'` is hardcoded. If the API model is unavailable or quota is exhausted, it throws an exception that defaults to fallback templating rather than graceful degraded querying.
5. **Fallback Template Currency Rounding**: `template_explanation()` rounds property value figures to whole numbers with `£{val:,.0f}` (e.g. `£7,500`), while `value` in JSON has floats like `7500.0`. `check_numbers` handles this through tolerance.

## Limits

20 cases is a small test and passing does not prove the AI is always right.
The 20-case test set covers essential edge cases (missing meter readings, pre-installed heat pumps, solar-unsuitable roofs, zero baseline energy, and high efficiency brackets), but automated testing at scale across hundreds of customer homes is necessary before prospective production deployment.

## Reading of the flagged cases
The AI texts were not saved during the run, so the flagged answers could not be reviewed individually. Four answers were flagged by a keyword check for mentioning loft insulation, double glazing or a thermostat. In all four the report's retrofit list was empty, and the homes' component data includes those features, so some flags may be false alarms where the text only described existing features. This is unverified. One answer for a Good home (PROP_10043) failed the heat-pump direction check; the check looks for fixed phrases such as "increases" or "goes up", so a differently worded correct sentence would fail it. This is also unverified. The checks are crude keyword tests and cannot judge meaning. From now on the evaluation saves every AI text so flagged cases can be read.