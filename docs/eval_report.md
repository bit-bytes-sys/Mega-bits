# Energy Consumption Model Evaluation Report

> [!NOTE]
> All savings, consumption figures, and valuation metrics reported herein are estimates, not guarantees.

---

## Method

We train separate regression models to forecast annualized electricity consumption (`annual_electricity_kwh`) and annualized natural gas consumption (`annual_gas_kwh`).

- **Algorithm**: LightGBM Regressor (`LGBMRegressor`, seed 42), with automatic fallback to scikit-learn `RandomForestRegressor` (seed 42) if LightGBM is unavailable.
- **Allowed Features (13 total)**:
  - Architectural & Spatial: `property_type`, `age_band`, `floor_area_m2`, `bedrooms`, `region`
  - Building Fabric & Efficiency: `energy_rating`, `heating_type`, `loft_insulation`, `wall_insulation`, `glazing`
  - Generation & Controls: `solar_kwp`, `smart_controls`, `roof_suitable_for_solar`
- **Excluded Features (Information Leakage Prevention)**:
  - Property identifiers: `property_id`, `customer_id`
  - Target proxies and unobserved prospective data: `current_value_estimate`, `sales_history.csv` records, and ground truth `_truth_annual.csv`
  - Missing Target Handling: 15 properties lacking completed annual consumption records (`annual_electricity_kwh` or `annual_gas_kwh`) were dropped prior to training.
  - Categorical Imputation: Survey fields with missing values (`loft_insulation`, `wall_insulation`, `smart_controls`) are imputed with the category `"unavailable"` rather than defaulting to zero (per Rule 4).

---

## Splits

To prevent data leakage across customer portfolios (where landlords own multiple properties), splits are partitioned at the customer level rather than the property level (using random seed 42):

- **Train Split**: 1,033 properties (~70% of available data). Used exclusively to fit the models and calculate baseline training medians.
- **Validation Split**: 228 properties (~15% of available data). Used strictly to calculate the validation evaluation metrics reported below.
- **Test Split**: 224 properties (~15% of available data). Held out and completely untouched during this evaluation cycle.

No test split `property_id` or `customer_id` was included in model fitting or preprocessing parameter computation.

---

## Baseline

For each target (`annual_electricity_kwh` and `annual_gas_kwh`), the baseline benchmark predicts the **median of the TRAIN set grouped by `property_type`**:

- Electricity Train Medians:
  - `flat`: 1,942.3 kWh/yr
  - `terraced`: 2,656.9 kWh/yr
  - `semi`: 2,897.9 kWh/yr
  - `detached`: 3,599.9 kWh/yr
- Gas Train Medians:
  - `flat`: 6,560.1 kWh/yr
  - `terraced`: 10,753.8 kWh/yr
  - `semi`: 12,410.5 kWh/yr
  - `detached`: 16,516.4 kWh/yr

The validation predictions are derived solely from these training medians.

---

## Results table

The table below compares the validation split performance of the baseline median predictor against the trained LightGBM models across Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), and the Coefficient of Determination (R²):

| Target | Metric | Baseline (Train Median) | Model (LightGBM) |
| :--- | :--- | :--- | :--- |
| **Electricity (kWh/yr)** | MAE | 653.27 | **102.56** |
| **Electricity (kWh/yr)** | RMSE | 1,085.01 | **156.43** |
| **Electricity (kWh/yr)** | R² | 0.1132 | **0.9816** |
| **Gas (kWh/yr)** | MAE | 3,722.73 | **659.98** |
| **Gas (kWh/yr)** | RMSE | 5,033.16 | **874.18** |
| **Gas (kWh/yr)** | R² | 0.2151 | **0.9763** |

*Note: Baseline and Model evaluated exclusively on the validation split (N = 228).*

---

## Limits

- Validation R2 is 0.9763 for gas and 0.9816 for electricity. This is high because all labels are generated from our own rules with limited noise, and energy_rating is itself derived from the same hidden efficiency index. The result shows the model recovered our generator's logic. It is not evidence of real-world accuracy. Planned improvement: add more noise and check against real data.
- The labels come from our own generator rules, so a good score shows the model learned our rules, not real-world accuracy.
- All energy savings, consumption figures, and valuations are estimates, not guarantees.
- Regional floor area pricing and heating efficiency factors are based on stylized benchmarks rather than empirical metered micro-climate distributions.
- In-the-wild physical dwellings exhibit human occupant behavior variances and unobserved thermal bridging that synthetic rule formulations do not capture.
