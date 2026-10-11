# Energy Scoring System Specification

This document details the rule-based property scoring engine, retrofit simulation logic, carbon calculations, valuation uplifts, and AI explanation integration across:
- [`engine/score.py`](../engine/score.py)
- [`engine/assumptions.py`](../engine/assumptions.py)
- [`engine/retrofits.py`](../engine/retrofits.py)
- [`engine/carbon.py`](../engine/carbon.py)
- [`engine/pipeline.py`](../engine/pipeline.py)
- [`llm/explain.py`](../llm/explain.py)
- [`llm/check_numbers.py`](../llm/check_numbers.py)

All savings and valuation metrics in this system are estimates, not guarantees (Rule 10).

---

## 1. Component Weights & Sub-scores

All component weights sum to `1.00`. Better physical states strictly yield equal or higher sub-scores (monotonicity):

| Component | Weight | Target / Metric | Status / Source |
| :--- | :--- | :--- | :--- |
| **Energy Efficiency** | `0.25` | EPC Rating (`A` to `G`) | unverified |
| **Energy Intensity** | `0.20` | Total energy per floor area (kWh/m²/yr) | unverified |
| **Insulation** | `0.15` | Average of loft and wall insulation | unverified |
| **Heating System** | `0.15` | Primary heating system type | unverified |
| **Glazing** | `0.10` | Predominant glazing type installed | unverified |
| **Renewable Energy** | `0.10` | Solar PV capacity (kWp) relative to floor area | unverified |
| **Smart Controls** | `0.05` | Level of smart heating controls | unverified |

### Sub-score Mappings (0 to 100)

#### Energy Efficiency (`energy_rating`)
- **A**: `100.0` (unverified)
- **B**: `85.0` (unverified)
- **C**: `70.0` (unverified)
- **D**: `58.0` (unverified)
- **E**: `45.0` (unverified)
- **F**: `30.0` (unverified)
- **G**: `15.0` (unverified)

#### Energy Intensity (`annual_electricity_kwh`, `annual_gas_kwh`, `floor_area_m2`)
- Metric: $x = \frac{\text{annual\_electricity\_kwh} + \text{annual\_gas\_kwh}}{\text{floor\_area\_m2}}$
- **$x \le 80.0$ kWh/m²/yr**: `100.0` (unverified)
- **$x \ge 450.0$ kWh/m²/yr**: `0.0` (unverified)
- **$80 < x < 450$**: Linear interpolation between 100.0 and 0.0:
  $$\text{subscore} = 100.0 - \left(\frac{x - 80.0}{450.0 - 80.0}\right) \times 100.0$$
- **Missing values**: If electricity, gas, or floor area is missing/null, the sub-score is `None`, the final score is `None` (`unavailable`), and an explanatory warning is added. Missing data is never treated as zero (Rule 4).

#### Insulation (`loft_insulation`, `wall_insulation`)
Points per element:
- **none**: `20.0` (unverified)
- **partial**: `55.0` (unverified)
- **good**: `95.0` (unverified)
- Sub-score = $\frac{\text{loft points} + \text{wall points}}{2}$.

#### Heating System (`heating_type`)
- **heat_pump**: `95.0` (unverified)
- **gas_boiler_modern**: `65.0` (unverified)
- **electric**: `45.0` (unverified)
- **gas_boiler_old**: `40.0` (unverified)
- **oil**: `25.0` (unverified)

#### Glazing (`glazing`)
- **single**: `30.0` (unverified)
- **double**: `70.0` (unverified)
- **triple**: `95.0` (unverified)

#### Renewable Energy (`solar_kwp`, `floor_area_m2`)
- If `solar_kwp == 0.0`: `0.0` (unverified)
- If `solar_kwp > 0.0`: $\min\left(100.0, 100.0 \times \frac{\text{solar\_kwp}}{\text{floor\_area\_m2} / 25.0}\right)$, with a minimum floor of `30.0` (unverified).

#### Smart Controls (`smart_controls`)
- **none**: `0.0` (unverified)
- **thermostat**: `60.0` (unverified)
- **full**: `100.0` (unverified)

### Final Score & Classification

$$\text{Final Score} = \text{round}\left( \sum_{i=1}^{7} \text{weight}_i \times \text{subscore}_i \right)$$

Classification thresholds:
- **80 to 100**: `Highly efficient`
- **65 to 79**: `Good`
- **50 to 64**: `Moderate`
- **30 to 49**: `Poor`
- **0 to 29**: `Very poor`

---

## 2. Complete List of ASSUMPTION Constants

Every assumption parameter across the engine modules is catalogued below with its value and attribution status:

| Module | Constant Name | Value | Description | Source / Status |
| :--- | :--- | :--- | :--- | :--- |
| `engine/score.py` | `RANDOM_SEED` | `42` | Reproducibility random seed | unverified |
| `engine/score.py` | `WEIGHT_ENERGY_EFFICIENCY` | `0.25` | Weight for EPC rating | unverified |
| `engine/score.py` | `WEIGHT_ENERGY_INTENSITY` | `0.20` | Weight for energy consumption per m² | unverified |
| `engine/score.py` | `WEIGHT_INSULATION` | `0.15` | Weight for loft & wall insulation | unverified |
| `engine/score.py` | `WEIGHT_HEATING` | `0.15` | Weight for heating system type | unverified |
| `engine/score.py` | `WEIGHT_GLAZING` | `0.10` | Weight for glazing quality | unverified |
| `engine/score.py` | `WEIGHT_RENEWABLE` | `0.10` | Weight for solar PV generation | unverified |
| `engine/score.py` | `WEIGHT_SMART_CONTROLS` | `0.05` | Weight for heating controls | unverified |
| `engine/score.py` | `INTENSITY_LOW_THRESHOLD` | `80.0` kWh/m²/yr | Intensity lower bound (max score 100) | unverified |
| `engine/score.py` | `INTENSITY_HIGH_THRESHOLD` | `450.0` kWh/m²/yr | Intensity upper bound (min score 0) | unverified |
| `engine/score.py` | `RENEWABLE_AREA_DIVISOR` | `25.0` m² | Area divisor benchmark for solar sizing | unverified |
| `engine/score.py` | `RENEWABLE_MIN_SCORE` | `30.0` | Minimum score floor if solar installed | unverified |
| `engine/assumptions.py` | `SPACE_HEATING_SHARE_OF_GAS` | `0.75` (75%) | Space heating portion of domestic gas demand | unverified |
| `engine/assumptions.py` | `LOFT_INSULATION_HEATING_CUT["none"]` | `0.15` (15%) | Space heating demand reduction from adding loft insulation | unverified |
| `engine/assumptions.py` | `LOFT_INSULATION_HEATING_CUT["partial"]` | `0.08` (8%) | Space heating demand reduction from topping up partial loft insulation | unverified |
| `engine/assumptions.py` | `DOUBLE_GLAZING_HEATING_CUT` | `0.10` (10%) | Space heating reduction from upgrading single to double glazing | unverified |
| `engine/assumptions.py` | `SMART_THERMOSTAT_HEATING_CUT` | `0.075` (7.5%) | Space heating reduction from smart thermostat | unverified |
| `engine/assumptions.py` | `BOILER_EFFICIENCY["gas_boiler_old"]` | `0.75` (75%) | Seasonal efficiency for older non-condensing gas boiler | unverified |
| `engine/assumptions.py` | `BOILER_EFFICIENCY["gas_boiler_modern"]` | `0.90` (90%) | Seasonal efficiency for modern condensing gas boiler | unverified |
| `engine/assumptions.py` | `HEAT_PUMP_COP` | `2.8` | Seasonal coefficient of performance (heat output / electricity input) | **SOURCE NEEDED** |
| `engine/assumptions.py` | `SOLAR_YIELD_KWH_PER_KWP` | `850.0` kWh/kWp/yr | UK average annual solar generation per installed kWp | unverified |
| `engine/assumptions.py` | `SOLAR_SELF_USE_SHARE` | `0.40` (40%) | Share of generated solar consumed directly on-site | unverified |
| `engine/assumptions.py` | `DEFAULT_SOLAR_MAX_KWP` | `4.0` kWp | Default maximum residential solar PV capacity | unverified |
| `engine/assumptions.py` | `DEFAULT_SOLAR_AREA_DIVISOR` | `25.0` m² | Floor area divisor for solar sizing | unverified |
| `engine/assumptions.py` | `SUITABILITY_HIGH_THRESHOLD_PCT` | `10.0`% | High suitability threshold (% baseline energy saved) | unverified |
| `engine/assumptions.py` | `SUITABILITY_MEDIUM_THRESHOLD_PCT` | `4.0`% | Medium suitability threshold (% baseline energy saved) | unverified |
| `engine/pipeline.py` | `BAND_IMPROVEMENT_HIGH_MIN_PCT` | `40.0`% | Improvement potential needed for 3 band jumps | unverified |
| `engine/pipeline.py` | `BAND_IMPROVEMENT_MEDIUM_MIN_PCT` | `25.0`% | Improvement potential needed for 2 band jumps | unverified |
| `engine/pipeline.py` | `BAND_IMPROVEMENT_LOW_MIN_PCT` | `10.0`% | Improvement potential needed for 1 band jump | unverified |
| `engine/pipeline.py` | `FLAG_INTENSITY_THRESHOLD` | `40.0` | Flag threshold for high energy intensity subscore | unverified |
| `engine/pipeline.py` | `FLAG_INSULATION_THRESHOLD` | `40.0` | Flag threshold for poor insulation subscore | unverified |
| `engine/pipeline.py` | `FLAG_HEATING_THRESHOLD` | `50.0` | Flag threshold for inefficient heating subscore | unverified |

---

## 3. Retrofit Simulation & Thermodynamic Interactions

In [`engine/retrofits.py`](../engine/retrofits.py), retrofits are simulated sequentially:
1. **Loft insulation** (if `none` or `partial`)
2. **Double glazing** (if `single`)
3. **Smart thermostat** (if `smart_controls == "none"`)
4. **Air Source Heat Pump** (if gas-heated: `gas_boiler_old` or `gas_boiler_modern`)
5. **Solar PV** (if `roof_suitable_for_solar == "yes"` and `solar_kwp == 0.0`)

### Interaction Effects
- Fabric improvements (loft insulation, glazing, smart controls) reduce the home's space heating demand *before* the heat pump is sized.
- Consequently, installing loft insulation first reduces the remaining gas heating load, which decreases the gas savings attributable to a heat pump, but also lowers the required electricity needed to run the heat pump.
- A 10% penalty on heat pump seasonal COP is applied if the home has uninsulated walls (`wall_insulation == "none"`), reflecting lower operating efficiency in leaky envelopes.
- In accordance with Rule 2, a positive saving indicates the home uses less energy. When a heat pump replaces a gas boiler, gas saving is positive, but electricity saving is negative (electricity consumption increases).

---

## 4. Carbon Emission Factors

Defined in `data/reference/emission_factors.csv` and loaded by [`engine/carbon.py`](../engine/carbon.py):

$$\text{Carbon Saving (kg CO}_2\text{e)} = (\text{elec\_saving\_kwh} \times 0.13096) + (\text{gas\_saving\_kwh} \times 0.18231)$$

- **Electricity factor**: `0.13096 kg CO2e/kWh`
  - **Source**: UK Government GHG Conversion Factors 2026, DESNZ (UK electricity tab, electricity generated).
  - **Note**: Only the direct electricity generation factor is used; transmission and distribution (T&D) losses are excluded.
- **Gas factor**: `0.18231 kg CO2e/kWh`
  - **Source**: UK Government GHG Conversion Factors 2026, DESNZ (Fuels tab, natural gas kWh Gross CV).

---

## 5. Property Value Uplift & Valuation Limits

Defined in `data/reference/uplift_by_band.csv` and applied in [`engine/pipeline.py`](../engine/pipeline.py):

- **Data Source**: One single source — Knight Frank Research report, October 2022 (*"Improving your EPC rating could increase your home's value by up to 20%"*).
- **Single Average Figures**: The reference table contains single average uplift figures (e.g. 1 band = 3.0%, 2 bands = 8.8%, 3 bands = 19.6%), so `value.low` equals `value.high`.
- **Market Context**: England and Wales residential housing market. Uplift is on top of broader local market price growth.
- **3-band Approximation**: The 3-band jump figure (19.6%) uses Knight Frank's published F/G to C improvement jump as an approximation.
- **Missing Baseline Current Value**: If `current_value_estimate` is missing, `value` is returned as `None` with a warning (missing data is never treated as zero).

---

## 6. Double Counting

Insulation affects both the official EPC energy rating (which reflects fabric efficiency) and the insulation sub-score. We accept this overlap because:
1. The EPC rating is a broad official statutory summary.
2. The insulation sub-score provides a specific, actionable diagnostic of what the homeowner can directly retrofit.
3. The component weighting (0.25 EPC vs 0.15 insulation) keeps the overlap contained.

---

## 7. AI Explanation Integration

AI-driven property report explanations are powered by [`llm/explain.py`](../llm/explain.py) and verified by [`llm/check_numbers.py`](../llm/check_numbers.py):
- **Model**: Google Gemini (configured via `LLM_MODEL` environment variable, defaulting to `gemini-3.8-flash` in a single constant in `llm/explain.py`).
- **API Key Security**: Loaded strictly from the `LLM_API_KEY` environment variable, never hardcoded or committed to git (a `.env.example` template is provided and `.gitignore` ignores `.env`).
- **User-Initiated & Scenario-Aware Caching**: Generated on demand in the Streamlit UI; cache keys incorporate `property_id`, selected retrofits, and model name so changed what-if selections never display stale summaries.
- **Strict Role Boundaries**: The LLM never calculates, sums, converts, or estimates numbers. It only explains numbers pre-computed by our software.
- **15-Second Timeout & Fixed Text Fallback**: The API call is wrapped in a 15-second timeout and try/except block. On any error, timeout, or empty response, `template_explanation(result_json)` is returned and flagged as "Fixed text used".
- **Number Verification Guard**: If `check_numbers` detects unsupported numbers in the AI response, the AI text is withheld and replaced by `template_explanation(result_json)` with the warning *"AI text contained numbers that are not in the report, so a fixed text is shown"*.
- **Retrofit-Name Guard**: Sentences suggesting or recommending upgrades (e.g. consider, install, add, recommend, upgrade, could, should) are validated against the report's retrofits list. Recommending unlisted retrofits triggers fixed text with the warning *"AI text suggested an upgrade that is not in the report, so a fixed text is shown"*.
- **Template Explanation Integrity**: Template text reports electricity increases only when electricity saving is below zero (`< 0`), and retrofits with zero gas and zero electricity saving are excluded from benefits.

---

## 8. Known Limits

1. **Rules of Thumb**: All energy savings and carbon reductions are derived from simplified physical rules of thumb rather than full SAP/RdSAP building physics simulations.
2. **Heating Fuel Scope**: Heat pumps are currently offered solely for gas-heated homes (`gas_boiler_old` and `gas_boiler_modern`), not for oil or direct electric homes.
3. **Missing Energy Data**: Properties lacking 12 months of annualised consumption or floor area receive an `unavailable` score (`None`) and no retrofit recommendations.
4. **Valuation Source Constraints**: Valuation uplift estimates stem from a single October 2022 dataset with uniform average figures across property types.
5. **Gemini Free Tier Rate Limits**: The free Gemini API tier has strict request quotas and can experience spikes or rate limiting, in which case the application automatically displays the fallback template explanation.
6. **Unfinished Features**: The interactive "what-if" retrofit configuration flow and the complete automated AI evaluation test set are not built yet.