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

- Validation R2 is 0.9758 for gas and 0.9846 for electricity. This is high because all labels are generated from our own rules with limited noise, and energy_rating is itself derived from the same hidden efficiency index. The result shows the model recovered our generator's logic. It is not evidence of real-world accuracy. Planned improvement: add more noise and check against real data.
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

---

## Error analysis

All error analysis is evaluated strictly on the **validation split only** (N = 228 for energy, N = 230 for valuation). The test split was completely untouched.

### 1. Subgroup Performance by Dwelling Dimensions

#### By Property Type
| Group | Energy N | Elec MAE (kWh) | Gas MAE (kWh) | Value N | Value MAE (£) | Note |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| flat | 67 | 78.48 | 366.13 | 68 | £6,178.01 | Normal |
| terraced | 59 | 91.90 | 649.53 | 59 | £11,383.52 | Normal |
| semi | 48 | 99.27 | 568.24 | 48 | £15,079.03 | Normal |
| detached | 54 | 124.89 | 1117.17 | 55 | £20,876.39 | Normal |

#### By Geographic Region
| Group | Energy N | Elec MAE (kWh) | Gas MAE (kWh) | Value N | Value MAE (£) | Note |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| london | 44 | 90.82 | 665.24 | 46 | £20,575.54 | Normal |
| south | 54 | 108.58 | 679.08 | 54 | £16,273.38 | Normal |
| midlands | 63 | 109.32 | 700.77 | 63 | £10,159.99 | Normal |
| north | 67 | 81.23 | 602.48 | 67 | £7,438.95 | Normal |

#### By Primary Heating System
| Group | Energy N | Elec MAE (kWh) | Gas MAE (kWh) | Value N | Value MAE (£) | Note |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| gas_boiler_modern | 120 | 76.73 | 616.78 | 121 | £12,885.65 | Normal |
| gas_boiler_old | 55 | 71.77 | 774.42 | 56 | £14,667.01 | Normal |
| electric | 19 | 303.49 | 618.51 | 19 | £10,244.55 | Unreliable (N < 20) |
| heat_pump | 17 | 113.69 | 541.63 | 17 | £10,684.30 | Unreliable (N < 20) |
| oil | 17 | 78.50 | 758.24 | 17 | £12,172.37 | Unreliable (N < 20) |

### 2. Technology Slices: Solar PV and Heat Pumps
| Comparison | Energy N | Elec MAE (kWh) | Gas MAE (kWh) | Value N | Value MAE (£) | Note |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| With Solar (solar_kwp > 0) | 41 | 137.60 | 655.21 | 42 | £14,635.99 | Normal |
| Without Solar (solar_kwp == 0) | 187 | 88.49 | 660.92 | 188 | £12,494.76 | Normal |
| Heat Pump (heat_pump) | 17 | 113.69 | 541.63 | 17 | £10,684.30 | Unreliable (N < 20) |
| Gas Boilers (modern + old) | 175 | 75.17 | 666.32 | 177 | £13,449.25 | Normal |

### 3. Top 10 Feature Importances per Model
| Electricity Top 10 | Gas Top 10 | Value Top 10 |
| :--- | :--- | :--- |
| floor_area_m2 (5322) | floor_area_m2 (5624) | floor_area_m2 (5694) |
| solar_kwp (676) | glazing (478) | solar_kwp (439) |
| glazing (517) | solar_kwp (463) | glazing (420) |
| roof_suitable_for_solar (438) | roof_suitable_for_solar (395) | roof_suitable_for_solar (376) |
| heating_type (282) | energy_rating (252) | region (277) |
| energy_rating (135) | heating_type (160) | energy_rating (242) |
| age_band (108) | age_band (94) | property_type (164) |
| loft_insulation (96) | region (87) | age_band (54) |
| wall_insulation (76) | wall_insulation (84) | heating_type (51) |
| region (67) | loft_insulation (76) | smart_controls (51) |

### 4. Ten Worst Validation Residuals per Target

#### Worst 10 Electricity Residuals
| Rank | Property ID | Actual | Predicted | Abs Error | Type | Area (m²) | Region | Rating | Heating | Solar (kWp) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | PROP_11074 | 4958.4 | 4088.0 | 870.4 | detached | 130.8 | south | B | electric | 3.9 |
| 2 | PROP_10632 | 4933.1 | 4246.1 | 687.0 | semi | 76.0 | midlands | E | electric | 3.1 |
| 3 | PROP_11099 | 6961.9 | 6408.3 | 553.6 | detached | 133.2 | midlands | D | electric | 0.0 |
| 4 | PROP_11473 | 6995.7 | 6592.9 | 402.8 | semi | 94.4 | london | F | electric | 0.0 |
| 5 | PROP_10046 | 5014.1 | 5388.1 | 374.0 | terraced | 106.3 | south | A | electric | 0.0 |
| 6 | PROP_11278 | 5421.1 | 5054.5 | 366.6 | terraced | 77.8 | north | C | electric | 0.0 |
| 7 | PROP_10605 | 6126.8 | 5765.0 | 361.8 | semi | 97.0 | midlands | D | electric | 0.0 |
| 8 | PROP_11216 | 1557.4 | 1913.9 | 356.5 | semi | 121.5 | london | F | gas_boiler_old | 3.7 |
| 9 | PROP_11045 | 1406.4 | 1742.8 | 336.4 | flat | 60.8 | north | B | gas_boiler_modern | 2.5 |
| 10 | PROP_10952 | 5725.7 | 5401.5 | 324.2 | flat | 51.5 | london | F | electric | 0.0 |

#### Worst 10 Gas Residuals
| Rank | Property ID | Actual | Predicted | Abs Error | Type | Area (m²) | Region | Rating | Heating | Solar (kWp) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | PROP_10930 | 31419.8 | 27502.8 | 3917.0 | detached | 176.4 | midlands | F | gas_boiler_old | 0.0 |
| 2 | PROP_10496 | 24812.7 | 27494.2 | 2681.5 | detached | 172.9 | north | E | oil | 0.0 |
| 3 | PROP_11143 | 17924.6 | 15262.1 | 2662.5 | semi | 97.5 | london | E | gas_boiler_modern | 3.6 |
| 4 | PROP_11074 | 11371.3 | 8899.3 | 2472.0 | detached | 130.8 | south | B | electric | 3.9 |
| 5 | PROP_10370 | 18146.4 | 20501.8 | 2355.4 | detached | 165.1 | midlands | D | gas_boiler_old | 0.0 |
| 6 | PROP_10672 | 11845.7 | 14052.3 | 2206.6 | terraced | 104.8 | london | D | oil | 0.0 |
| 7 | PROP_11141 | 16025.6 | 13860.9 | 2164.7 | detached | 142.8 | london | C | gas_boiler_modern | 0.0 |
| 8 | PROP_11108 | 24846.7 | 22737.3 | 2109.4 | detached | 140.6 | north | F | gas_boiler_old | 0.0 |
| 9 | PROP_10158 | 16514.3 | 18608.8 | 2094.5 | detached | 173.5 | north | C | electric | 0.0 |
| 10 | PROP_11134 | 16711.8 | 14690.1 | 2021.7 | detached | 144.5 | south | C | gas_boiler_modern | 0.0 |

#### Worst 10 Valuation Residuals
| Rank | Property ID | Actual | Predicted | Abs Error | Type | Area (m²) | Region | Rating | Heating | Solar (kWp) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | PROP_10801 | £953,641 | £875,528 | £78,113 | detached | 205.3 | south | C | gas_boiler_old | 0.0 |
| 2 | PROP_11165 | £551,316 | £623,402 | £72,086 | detached | 116.5 | south | B | gas_boiler_modern | 0.0 |
| 3 | PROP_11470 | £1,486,262 | £1,414,850 | £71,411 | detached | 174.2 | london | A | gas_boiler_modern | 2.8 |
| 4 | PROP_11141 | £1,067,102 | £1,003,907 | £63,195 | detached | 142.8 | london | C | gas_boiler_modern | 0.0 |
| 5 | PROP_10513 | £714,283 | £657,823 | £56,459 | semi | 104.3 | london | C | gas_boiler_modern | 2.5 |
| 6 | PROP_11074 | £592,155 | £643,438 | £51,284 | detached | 130.8 | south | B | electric | 3.9 |
| 7 | PROP_11324 | £621,977 | £670,423 | £48,446 | terraced | 100.3 | london | B | gas_boiler_modern | 0.0 |
| 8 | PROP_11189 | £567,649 | £614,280 | £46,631 | terraced | 102.0 | london | D | gas_boiler_modern | 0.0 |
| 9 | PROP_10895 | £654,128 | £608,075 | £46,053 | detached | 135.0 | south | C | gas_boiler_old | 0.0 |
| 10 | PROP_11272 | £568,933 | £614,095 | £45,162 | semi | 100.8 | london | E | gas_boiler_old | 0.0 |

### 5. Weakest Segment Observations
- 1. For electricity forecasting, electric heating is the weakest segment with an MAE of 303.49 kWh/yr (overall 97.32 kWh/yr), though with N=19 this figure is unreliable, with higher error likely driven by heavy space heating demand on the electric meter (possible reason, not tested).
- 2. For gas forecasting, detached properties are the weakest segment with an MAE of 1,117.17 kWh/yr across N=54 homes compared to the overall MAE of 659.89 kWh/yr, likely reflecting higher overall space heating volumes in larger floor areas (possible reason, not tested).
- 3. For property value estimation, detached properties and London properties are the weakest segments with MAEs of £20,876.39 (N=55) and £20,575.54 (N=46) respectively compared to the overall MAE of £12,885.77, which reflects larger absolute price scales amplifying pound error magnitudes (possible reason, not tested).

### Limits
- **Solar Homes Higher Error**: Homes with installed solar PV exhibit an electricity MAE of 137.60 kWh/yr across N=41 validation homes, which is 41.4% higher than the overall electricity MAE of 97.32 kWh/yr (and 55.5% higher than non-solar homes at 88.49 kWh/yr), confirming the model has weaker prediction accuracy when on-site generation offsets grid imports.
- **Heat Pump Homes Higher Error**: Heat pump dwellings exhibit an electricity MAE of 113.69 kWh/yr (N=17), which is 16.8% higher than the overall electricity MAE (97.32 kWh/yr) and 51.2% higher than gas boiler homes (75.17 kWh/yr, N=175); however, with only N=17 validation properties, this sample size is under 20 and therefore statistically unreliable.
- **Detached and High-Value Dwelling Scale**: Detached homes exhibit the highest errors across all three models (Gas MAE = 1,117.17 kWh/yr vs 659.89 kWh/yr overall; Value MAE = £20,876.39 vs £12,885.77 overall), reflecting larger space heating demands and greater market price ranges.
- **Small Subgroup Sample Sizes**: Heating subgroups for `electric` (N=19), `heat_pump` (N=17), and `oil` (N=17) have fewer than 20 validation homes, making their subgroup error estimates statistically unreliable.
- **Model Stability**: In accordance with project discipline, the held-out test set has already been spent, and no retraining, tuning, or feature modifications have been made based on these subgroup errors.
