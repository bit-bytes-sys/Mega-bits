# Energy Scoring System Specification

This document details the rule-based property scoring engine defined in [`engine/score.py`](file:///home/legion7i/Mega-bits/engine/score.py).

---

## 1. Component Weights

All component weights sum to `1.00`:

| Component | Weight | Target / Metric |
| :--- | :--- | :--- |
| **Energy Efficiency** | `0.25` | EPC Rating (`A` to `G`) |
| **Energy Intensity** | `0.20` | Total energy consumption per usable area (kWh/m²/yr) |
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

### Energy Intensity (`kWh/m²/yr`)
- Metric: $x = \frac{\text{annual\_electricity\_kwh} + \text{annual\_gas\_kwh}}{\text{floor\_area\_m2}}$
- **$x \le 80$**: `100` *(ASSUMPTION)*
- **$x \ge 450$**: `0` *(ASSUMPTION)*
- **$80 < x < 450$**: Linear interpolation between 100 and 0.
- Missing values: If either annual consumption value or floor area is missing, sub-score is `None` and final score is marked `unavailable` with a warning (never treated as 0).

### Insulation
- Average of loft and wall insulation points:
  - **`none`**: `20` *(ASSUMPTION)*
  - **`partial`**: `55` *(ASSUMPTION)*
  - **`good`**: `95` *(ASSUMPTION)*

### Heating System
- **`heat_pump`**: `95` *(ASSUMPTION)*
- **`gas_boiler_modern`**: `65` *(ASSUMPTION)*
- **`electric`**: `45` *(ASSUMPTION)*
- **`gas_boiler_old`**: `40` *(ASSUMPTION)*
- **`oil`**: `25` *(ASSUMPTION)*

### Glazing
- **`single`**: `30` *(ASSUMPTION)*
- **`double`**: `70` *(ASSUMPTION)*
- **`triple`**: `95` *(ASSUMPTION)*

### Renewable Energy
- If `solar_kwp == 0`: `0`
- Otherwise: $\min\left(100, \frac{100 \times \text{solar\_kwp}}{\text{floor\_area\_m2} / 25}\right)$, with a minimum floor of `30` *(ASSUMPTION)*.

### Smart Controls
- **`none`**: `0` *(ASSUMPTION)*
- **`thermostat`**: `60` *(ASSUMPTION)*
- **`full`**: `100` *(ASSUMPTION)*

---

## 3. Final Score & Classification

The final score is the weighted sum of all components, rounded to a whole number:

$$\text{Final Score} = \operatorname{round}\left(\sum \text{weight}_i \times \text{subscore}_i\right)$$

Efficiency Classes:
- **80 to 100**: `Highly efficient`
- **65 to 79**: `Good`
- **50 to 64**: `Moderate`
- **30 to 49**: `Poor`
- **0 to 29**: `Very poor`
