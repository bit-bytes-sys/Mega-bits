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
| **Electricity (kWh/yr)** | MAE | 653.27 | **97.32** |
| **Electricity (kWh/yr)** | RMSE | 1,085.01 | **142.91** |
| **Electricity (kWh/yr)** | R² | 0.1132 | **0.9846** |
| **Gas (kWh/yr)** | MAE | 3,722.73 | **659.89** |
| **Gas (kWh/yr)** | RMSE | 5,033.16 | **883.53** |
| **Gas (kWh/yr)** | R² | 0.2151 | **0.9758** |

*Note: Baseline and Model evaluated exclusively on the validation split (N = 228).*

---

## Limits

- Validation R2 is 0.9763 for gas and 0.9816 for electricity. This is high because all labels are generated from our own rules with limited noise, and energy_rating is itself derived from the same hidden efficiency index. The result shows the model recovered our generator's logic. It is not evidence of real-world accuracy. Planned improvement: add more noise and check against real data.
- The labels come from our own generator rules, so a good score shows the model learned our rules, not real-world accuracy.
- All energy savings, consumption figures, and valuations are estimates, not guarantees.
- Regional floor area pricing and heating efficiency factors are based on stylized benchmarks rather than empirical metered micro-climate distributions.
- In-the-wild physical dwellings exhibit human occupant behavior variances and unobserved thermal bridging that synthetic rule formulations do not capture.

---

## Value model

### Method

We train a regression model to predict the estimated current property market value (`current_value_estimate`) in GBP from dwelling features.
All property valuation metrics are estimates, not guarantees.

- **Algorithm**: LightGBM Regressor (`LGBMRegressor`, seed 42), with automatic fallback to scikit-learn `RandomForestRegressor` (seed 42) if LightGBM is unavailable.
- **Split Discipline**:
  - Training is performed strictly on the **train split** only.
  - Baseline medians are computed exclusively on the **train split**.
  - Evaluation is reported strictly on the held-out **validation split** only.
  - The **test split** is held out and completely untouched.
  - Properties with missing `current_value_estimate` are dropped; properties are never dropped merely because annual energy columns are missing.
- **Baseline Benchmark**:
  - Predicts the **median `current_value_estimate` of the TRAIN split for each `(region, property_type)` pair**.
  - If any pair is missing from the train split, it falls back to the median for the `property_type` and logs a note.

### Features

The model uses the exact same feature list as `models/train_energy.py` (13 features):
- **Architectural & Spatial**: `property_type`, `age_band`, `floor_area_m2`, `bedrooms`, `region`
- **Building Fabric & Efficiency**: `energy_rating`, `heating_type`, `loft_insulation`, `wall_insulation`, `glazing`
- **Generation & Controls**: `solar_kwp`, `smart_controls`, `roof_suitable_for_solar`

**Banned & Excluded Columns**:
- Identifiers: `property_id`, `customer_id`
- Sales transaction history: `sales_history.csv` (`price`, `date`, `energy_rating_at_sale`)
- Ground truth & meter consumption: `data/processed/_truth_annual.csv`, `annual_electricity_kwh`, `annual_gas_kwh`, `energy_usage.csv`, `months_available`
- Missing survey responses are imputed with `"unavailable"` rather than 0 per Rule 4.

### Results table

Validation split evaluation (N = 230, baseline vs model):

| Target | Metric | Baseline (Train Region × Type Median) | Model (LightGBM) |
| :--- | :--- | :--- | :--- |
| **Current Value (£)** | MAE | £54,390.90 | **£12,885.77** |
| **Current Value (£)** | RMSE | £85,291.42 | **£18,924.92** |
| **Current Value (£)** | R² | 0.8575 | **0.9930** |
| **Current Value (£)** | Median Absolute Percentage Error | 14.16% (0.1416) | **3.26% (0.0326)** |

*Note: All metrics computed exclusively on the validation split.*

### Limits

current_value_estimate comes from our own generator rules, so a good score shows the model learned our rules, not real market accuracy.
- All valuations, property price estimates, and savings figures are estimates, not guarantees.
- In actual residential markets, valuations are influenced by specific location micro-factors, school catchment areas, internal condition, and macro-economic factors that are unobserved in synthetic rule sets.

---

## Light tuning

We compared exactly 3 hyperparameter settings per target (LightGBM) to balance model capacity and generalization.
The settings were chosen on validation only (trained strictly on the train split, scored on the held-out validation split by MAE; the test split remained completely untouched).

| Target | Setting | Hyperparameters | Validation MAE | Validation RMSE | Validation R² | Selection |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Electricity (kWh/yr)** | Setting 1 | `num_leaves=15, n_estimators=50` | 107.69 | 171.71 | 0.9778 |  |
| **Electricity (kWh/yr)** | Setting 2 | `num_leaves=31, n_estimators=100` | 102.56 | 156.43 | 0.9816 |  |
| **Electricity (kWh/yr)** | Setting 3 | `num_leaves=63, n_estimators=200` | 97.32 | 142.91 | 0.9846 | **Best** |
| **Gas (kWh/yr)** | Setting 1 | `num_leaves=15, n_estimators=50` | 702.61 | 938.04 | 0.9727 |  |
| **Gas (kWh/yr)** | Setting 2 | `num_leaves=31, n_estimators=100` | 659.98 | 874.18 | 0.9763 |  |
| **Gas (kWh/yr)** | Setting 3 | `num_leaves=63, n_estimators=200` | 659.89 | 883.53 | 0.9758 | **Best** |
| **Current Value (£)** | Setting 1 | `num_leaves=15, n_estimators=50` | £15,271.96 | £22,386.50 | 0.9902 |  |
| **Current Value (£)** | Setting 2 | `num_leaves=31, n_estimators=100` | £13,724.18 | £19,340.44 | 0.9927 |  |
| **Current Value (£)** | Setting 3 | `num_leaves=63, n_estimators=200` | £12,885.77 | £18,924.92 | 0.9930 | **Best** |

The best setting per target was saved to `models/saved/best_params.json` and used to retrain the final production models.

---

## Final test results

The saved models were evaluated exactly once on the completely held-out TEST split (energy N = 224, value N = 228).
The baseline uses the training-set medians computed during training (not recomputed on test).
Validation metrics are shown alongside to assess generalization consistency.

| Target | Metric | Test Baseline | Test Model | Val Baseline | Val Model | Test Size (N) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Electricity (kWh/yr)** | MAE | 754.01 | **113.28** | 653.27 | 97.32 | 224 |
| **Electricity (kWh/yr)** | RMSE | 1288.35 | **166.61** | 1085.01 | 142.91 | 224 |
| **Electricity (kWh/yr)** | R2 | 0.1160 | **0.9852** | 0.1132 | 0.9846 | 224 |
| **Gas (kWh/yr)** | MAE | 4015.78 | **687.98** | 3722.73 | 659.89 | 224 |
| **Gas (kWh/yr)** | RMSE | 5353.20 | **933.61** | 5033.16 | 883.53 | 224 |
| **Gas (kWh/yr)** | R2 | 0.2122 | **0.9760** | 0.2151 | 0.9758 | 224 |
| **Current Value (£)** | MAE | £70,270.54 | **£16,619.77** | £54,390.90 | £12,885.77 | 228 |
| **Current Value (£)** | RMSE | £103,219.57 | **£24,425.23** | £85,291.42 | £18,924.92 | 228 |
| **Current Value (£)** | R2 | 0.8734 | **0.9929** | 0.8575 | 0.9930 | 228 |

*Note: Models were strictly evaluated in inference mode without retraining or parameter adjustment. All valuation and savings figures remain indicative estimates, not guarantees.*
