# Energy Scoring System Specification

This document details the rule-based property scoring engine defined in [engine/score.py](../engine/score.py).

All numbers below are ASSUMPTIONS chosen by the team. They are kept as constants at the top of `engine/score.py` so they can be changed later. Better state never gives a lower sub-score.

---

## 1. Component Weights

All component weights sum to `1.00`:

| Component | Weight | Target / Metric |
| :--- | :--- | :--- |
| **Energy Efficiency** | `0.25` | EPC Rating (`A` to `G`) |
| **Energy Intensity** | `0.20` | Total energy consumption per floor area (kWh/m²/yr) |
| **Insulation** | `0.15` | Average of loft and wall insulation |
| **Heating System** | `0.15` | Primary heating system type |
| **Glazing** | `0.10` | Predominant glazing type installed |
| **Renewable Energy** | `0.10` | Solar PV capacity (kWp) relative to floor area |
| **Smart Controls** | `0.05` | Level of smart heating controls |

---

## 2. Sub-score Mappings (0 to 100)

### Energy Efficiency (`energy_rating`)
- **A**: `100` *(ASSUMPTION)*
- **B**: `85` *(ASSUMPTION)*
- **C**: `70` *(ASSUMPTION)*
- **D**: `58` *(ASSUMPTION)*
- **E**: `45` *(ASSUMPTION)*
- **F**: `30` *(ASSUMPTION)*
- **G**: `15` *(ASSUMPTION)*

### Energy Intensity (kWh/m²/yr)
- Metric: x = (annual_electricity_kwh + annual_gas_kwh) / floor_area_m2
- **x ≤ 80**: `100` *(ASSUMPTION)*
- **x ≥ 450**: `0` *(ASSUMPTION)*
- **80 < x < 450**: straight line between 100 and 0.
- Missing values: if either annual consumption value or the floor area is missing, the sub-score is `None`, the final score is marked `unavailable` and a warning is added. Missing is never treated as 0.

### Insulation (`loft_insulation`, `wall_insulation`)
- Points per element, then the sub-score is the average of loft points and wall points:
  - **none**: `20` *(ASSUMPTION)*
  - **partial**: `55` *(ASSUMPTION)*
  - **good**: `95` *(ASSUMPTION)*

### Heating System (`heating_type`)
- **heat_pump**: `95` *(ASSUMPTION)*
- **gas_boiler_modern**: `65` *(ASSUMPTION)*
- **electric**: `45` *(ASSUMPTION)*
- **gas_boiler_old**: `40` *(ASSUMPTION)*
- **oil**: `25` *(ASSUMPTION)*

### Glazing (`glazing`)
- **single**: `30` *(ASSUMPTION)*
- **double**: `70` *(ASSUMPTION)*
- **triple**: `95` *(ASSUMPTION)*

### Renewable Energy (`solar_kwp`, `floor_area_m2`)
- If `solar_kwp = 0`: `0`
- If `solar_kwp > 0`: min(100, 100 × solar_kwp / (floor_area_m2 / 25)), but at least `30` *(ASSUMPTION)*

### Smart Controls (`smart_controls`)
- **none**: `0` *(ASSUMPTION)*
- **thermostat**: `60` *(ASSUMPTION)*
- **full**: `100` *(ASSUMPTION)*

---

## 3. Final Score & Classification

The final score is the weighted sum of all components, rounded to a whole number:

Final Score = round( sum of weight × sub-score for all 7 components )

Each component's contribution (weight × sub-score) is returned so the dashboard can show why a home got its score.

Efficiency classes:
- **80 to 100**: `Highly efficient`
- **65 to 79**: `Good`
- **50 to 64**: `Moderate`
- **30 to 49**: `Poor`
- **0 to 29**: `Very poor`

---

## 4. Double counting

Insulation affects both the energy rating and the insulation sub-score, so it is partly counted twice. We accept this because the rating is a broad official summary, while the insulation sub-score shows the specific part a homeowner can improve, and the weights keep the overlap small.