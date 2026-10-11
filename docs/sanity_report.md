# Sanity Check Verification Report

**Dataset Evaluated**: `outputs/analysis.jsonl` (1,500 properties)
**Random Seed**: `42`

---

## 1. Summary of Contract & Invariant Checks

| Check / Invariant | Status | Failures | Examples (up to 5) |
| :--- | :---: | :---: | :--- |
| 1. Score invalid or missing warning | **PASSED** | 0 | None |
| 2. Classification mismatch | **PASSED** | 0 | None |
| 3. Component weights do not add to 1 | **PASSED** | 0 | None |
| 4. Component contributions do not add to score (+/-1 pt) | **PASSED** | 0 | None |
| 5. Heat pump savings signs invalid (elec >= 0 or gas < 0) | **PASSED** | 0 | None |
| 6. Retrofit list savings do not sum to package (+/-0.5 kWh) | **PASSED** | 0 | None |
| 7. Carbon saving sign or magnitude mismatch (+/-1 kg) | **PASSED** | 0 | None |
| 8. NaN or infinity present in record | **PASSED** | 0 | None |
| 9. Non-empty flags on Good or Highly efficient home | **PASSED** | 0 | None |
| 10. Value low is above high | **PASSED** | 0 | None |
| 11. Improvement potential % invalid or missing warning | **PASSED** | 0 | None |

### Distinct Non-Failure Counts

- **Single-figure valuation figures (`low == high`)**: 1485 homes (expected because Knight Frank reference source provides single average uplift percentage per band).
- **Heat pumps with zero gas saving**: 0 homes.

---

## 2. What-if Overlap Check

Evaluated a random sample of 50 homes (out of 645 eligible homes with both `loft_insulation` and `heat_pump` feasible, seed=42):

- **Invariants Tested**:
  1. `interaction_gap.gas_saving_kwh > 0` (thermodynamic overlap reduces package gas savings compared to standalone sum)
  2. `package.elec_saving_kwh < 0` (heat pump increases electricity consumption inside the package)
- **Passed**: 50 / 50 (100%)
- **Failed**: 0 homes

---

## 3. Top 10 Homes with Highest Improvement Potential

| Rank | Property ID | Improvement Potential (%) | Score | Classification | Retrofits Recommended |
| :---: | :--- | :---: | :---: | :--- | :--- |
| 1 | PROP_11282 | 58.5% | 39 | Poor | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (3.3 kWp) |
| 2 | PROP_11343 | 58.5% | 26 | Very poor | Loft Insulation Top-up, Double Glazing, Smart Thermostat, Air Source Heat Pump, Solar PV (2.8 kWp) |
| 3 | PROP_10439 | 58.3% | 31 | Poor | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (3.3 kWp) |
| 4 | PROP_10054 | 58.2% | None | unavailable | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (3.3 kWp) |
| 5 | PROP_10982 | 58.0% | 44 | Poor | Loft Insulation Top-up, Double Glazing, Smart Thermostat, Air Source Heat Pump, Solar PV (4.0 kWp) |
| 6 | PROP_10040 | 57.7% | None | unavailable | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (4.0 kWp) |
| 7 | PROP_11247 | 57.7% | 33 | Poor | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (3.8 kWp) |
| 8 | PROP_10269 | 57.6% | 40 | Poor | Loft Insulation Top-up, Double Glazing, Smart Thermostat, Air Source Heat Pump, Solar PV (4.0 kWp) |
| 9 | PROP_10305 | 57.5% | 40 | Poor | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (3.5 kWp) |
| 10 | PROP_10679 | 57.5% | 40 | Poor | Loft Insulation Top-up, Double Glazing, Air Source Heat Pump, Solar PV (3.6 kWp) |

---

## 4. Assessment & Findings

- All 1,500 property records strictly adhere to the contract schema and numeric scoring formulas.
- Component weights consistently total 1.00 and contributions sum to the rounded score within 1 point.
- Retrofit list items accurately record the sequential step-down savings, summing cleanly to the total package savings per fuel (+/- 0.5 kWh tolerance).
- Carbon savings match recomputed DESNZ conversion factors from the package electricity and gas figures.
- Zero NaNs or infinite values exist across all output JSON objects.
- Flags are correctly restricted to Poor and Very poor properties, remaining empty for Good and Highly efficient homes.
- In the what-if simulation engine, 100% of the 50 sampled homes exhibited positive interaction gaps for gas savings and negative electricity savings for heat pumps.
