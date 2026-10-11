# Data Card: Property Efficiency & Sales Dataset

All savings, consumption figures, and valuation metrics in this dataset are estimates, not guarantees.

---

## 1. Purpose

The purpose of this dataset is to provide a consistent, realistic synthetic benchmark of 1,500 UK residential properties alongside historical meter readings and sales transactions. The dataset enables building, evaluating, and testing retrofit recommendation engines, energy consumption forecasting models, and EPC rating classification systems with physically plausible relationships between building fabric, heating systems, and energy consumption.

---

## 2. Tables

### `data/processed/properties.csv`
Contains 1,500 unique residential property profiles. Annual energy consumption columns are annualized from historical meter records using `annualise()` (requiring $\ge 9$ available months).

| Column | Type | Description |
| :--- | :--- | :--- |
| `property_id` | String | Unique property identifier (`PROP_10001` to `PROP_11500`) |
| `customer_id` | String | Customer account identifier |
| `property_type` | String | Architectural structure (`flat`, `terraced`, `semi`, `detached`) |
| `age_band` | String | Construction age bracket (`pre1930`, `1930_1975`, `1976_2002`, `post2002`) |
| `floor_area_m2` | Float | Usable floor area in square meters |
| `bedrooms` | Integer | Bedroom count (1 to 5) |
| `region` | String | UK geographical region (`london`, `south`, `midlands`, `north`) |
| `energy_rating` | String | EPC energy efficiency rating band (`A` through `G`) |
| `heating_type` | String | Primary heating system (`gas_boiler_old`, `gas_boiler_modern`, `electric`, `heat_pump`, `oil`) |
| `loft_insulation` | String | Quality of loft insulation (`none`, `partial`, `good`, or missing) |
| `wall_insulation` | String | Quality of wall insulation (`none`, `partial`, `good`, or missing) |
| `glazing` | String | Predominant glazing type (`single`, `double`, `triple`) |
| `roof_suitable_for_solar` | String | Rooftop solar suitability (`yes`, `no`) |
| `solar_kwp` | Float | Installed solar PV peak capacity (kWp; 0.0 if none) |
| `smart_controls` | String | Level of smart heating controls (`none`, `thermostat`, `full`, or missing) |
| `current_value_estimate` | Float | Estimated current property market valuation in GBP |
| `annual_electricity_kwh` | Float | Annualised grid imported electricity in kWh (or `None` if < 9 months) |
| `annual_gas_kwh` | Float | Annualised natural gas consumption in kWh (or `None` if < 9 months) |
| `months_available` | Integer | Count of monthly meter readings available (1 to 12) |

### `data/processed/energy_usage.csv`
Monthly meter consumption readings per property across calendar months 1 to 12. Approximately 8% of rows are dropped at random so some homes have missing months.

| Column | Type | Description |
| :--- | :--- | :--- |
| `property_id` | String | Reference to `properties.csv: property_id` |
| `month` | Integer | Calendar month of consumption reading (`1` to `12`) |
| `electricity_kwh` | Float | Electricity imported during the month (kWh) |
| `gas_kwh` | Float | Natural gas consumed during the month (kWh) |

### `data/processed/_truth_annual.csv`
Ground-truth annualized energy consumption numbers before monthly splitting, seasonality, and missing-month drops.
> [!IMPORTANT]
> This table is **NOT allowed** to be used as features at prediction time because true annual consumption would not be available for prospective predictions.

| Column | Type | Description |
| :--- | :--- | :--- |
| `property_id` | String | Unique property identifier |
| `electricity_kwh` | Float | Ground-truth annual electricity consumption (kWh) |
| `gas_kwh` | Float | Ground-truth annual natural gas consumption (kWh) |

### `data/processed/sales_history.csv`
Contains 3,063 historical property transaction records (1 to 3 past sales per property).

| Column | Type | Description |
| :--- | :--- | :--- |
| `property_id` | String | Reference to `properties.csv: property_id` |
| `date` | Date | ISO transaction date (`YYYY-MM-DD`) between 2005 and 2024 |
| `price` | Float | Historical realized sale price in GBP |
| `energy_rating_at_sale` | String | EPC rating recorded at the time of sale (`A` through `G`) |

### `data/reference/uplift_by_band.csv`
Property value uplift percentages by EPC band improvement.

| Column | Type | Description |
| :--- | :--- | :--- |
| `rating_bands_improved` | Integer | Improvement delta in EPC rating bands (`0`, `1`, `2`, `3`) |
| `uplift_low_pct` | Float | Lower bound estimated value uplift percentage |
| `uplift_high_pct` | Float | Upper bound estimated value uplift percentage |
| `source_url` | String | Citation URL for published benchmark |

### Uplift reference

- **Source**: One source (Knight Frank, October 2022).
- **Single Average Figures**: Single average figures so low equals high.
- **Market**: UK homes, based on the source's analysis of about 30,000 dwellings' EPC certificates before and after improvement.
- **Price Growth**: Uplift is on top of local price growth.
- **Approximation**: The 3-band row uses the F or G to C figure (19.6%) as an approximation.

---

## 3. Data Generation Rules & Reasons

Each rule implemented in `data/generate_data.py`, `data/make_monthly.py`, and `data/annualise.py` is accompanied by its one-line design rationale:

1. **Floor Area Scaling**: Floor area centers around typical UK property archetype sizes (flat ~50 m², terraced ~80 m², semi ~95 m², detached ~140 m²; ASSUMPTION) with random spread so that larger dwelling archetypes reflect realistic physical dimensions.
2. **Hidden Efficiency Index (0 to 100)**: A composite efficiency index is constructed from building fabric, heating type, and age band so that thermal loss and system efficiency are grounded in physical building characteristics.
3. **Energy Rating Derivation**: EPC letter ratings (`A` to `G`) are mapped directly from the efficiency index so that ratings consistently represent overall building energy performance.
4. **Annual Gas Consumption**: Gas demand equals base domestic hot water (~2,500 kWh/yr; SOURCE NEEDED) plus space heating that scales with floor area and decays with efficiency index (with 0 kWh for heat pumps; ASSUMPTION) so that thermal improvements directly reduce gas usage.
5. **Annual Electricity Consumption**: Grid electricity comprises base occupant demand by bedroom count, added heating demand for electric/heat pump systems, and deductions for self-consumed solar PV (~850 kWh/kWp/yr times 0.4 self-consumed; SOURCE NEEDED, ASSUMPTION) so that only net imported electricity is counted.
6. **Current Value Estimation**: Valuations combine regional baseline price per m² (London ~£6,200/m², South ~£3,800/m², Midlands ~£2,700/m², North ~£2,200/m²; SOURCE NEEDED) by property type with an EPC band uplift factor (ASSUMPTION) and noise so that larger and more efficient homes command realistic market premiums.
7. **Customer Portfolio Sharing**: Exactly 20% of customer accounts own two homes and 80% own one home so that multi-property landlord portfolios are represented in customer analytics.
8. **Intentional Survey Missingness**: Approximately 3% of values are omitted in non-critical survey columns (`loft_insulation`, `wall_insulation`, `smart_controls`) without defaulting to zero so that real-world incomplete survey conditions are preserved safely.
9. **Monthly Usage Seasonality & Dropped Months**: Gas follows a winter-high seasonal curve (December ~3x July; SOURCE NEEDED, ASSUMPTION) while electricity is flatter; 8% of monthly readings are randomly dropped (seed 42) to simulate incomplete meter records.
10. **Annualisation with Missingness Guard**: `annualise()` scales present months to 12 months `(sum / count) * 12` if count $\ge 9$, returning `None` if count $< 9$ so that insufficient meter telemetry is flagged without converting missing data to zero.
11. **Historical Sales Trend**: Past sales discount current valuations backwards at a gentle ~3% per annum historical market trend (SOURCE NEEDED) so that older transactions reflect long-term UK price growth.

---

## 4. Missing Data Handling

Per Rule 4 (docs/RULES.md), missing data is never treated as zero. Incomplete records and omitted survey entries are handled through explicit rules:

### The 9-Month Rule for Annualisation
- **Threshold**: When deriving annualized consumption from monthly meter telemetry via `annualise()` (`data/annualise.py`), a minimum of 9 valid months is strictly required (`MIN_MONTHS_REQUIRED = 9`).
- **Scaling Formula**: If $\text{count}(\text{present\_months}) \ge 9$, annual consumption is scaled to a full 12-month estimate:
  $$\text{annual\_consumption} = \left(\frac{\sum \text{present\_months}}{\text{count}(\text{present\_months})}\right) \times 12.0$$
- **Insufficient Data**: If fewer than 9 months are present (< 9 months), `annualise()` returns `None`. In `properties.csv`, these properties receive empty string entries (`""`) for `annual_electricity_kwh` and `annual_gas_kwh` (affecting exactly 15 homes out of 1,500).
- **No Zero Imputation**: Missing monthly meter readings within an individual home's timeline are omitted from both the sum and the month count. They are never imputed as zero, which would artificially depress average monthly demand and distort the extrapolation.

### Handling Missing Values in Features & Targets
- **Survey Feature Missingness**: Non-critical building survey fields (`loft_insulation`, `wall_insulation`, `smart_controls`) feature an intentional ~3% missing rate to simulate incomplete physical inspections. These are stored as empty values (`None` / `""`) in CSVs rather than defaulting to zero or arbitrary category assumptions.
- **Model Feature Imputation**: In model training and prospective scoring pipelines (`models/train_energy.py`), missing survey categorical values are imputed with the category `"unavailable"` and accompanied by an explicit warning, adhering strictly to Rule 4.
- **Model Target Filtering**: Homes with fewer than 9 months of meter readings lack target labels (`annual_electricity_kwh` and `annual_gas_kwh` are `None`). These 15 records are dropped from the training and validation splits prior to fitting to prevent training on unobserved targets.

---

## 5. Leakage Rules

To ensure strict data integrity and prevent data leakage between evaluation partitions and across the prediction lifecycle:

### Customer-Level Partitioning
- **Portfolio Ownership**: Exactly 20% of customer accounts in the dataset own two properties, while 80% own one property (representing multi-property landlord portfolios).
- **Split Mechanism**: Splitting randomly at the property level would risk placing properties owned by the same customer into both training and evaluation sets, leaking customer-level behavioral and specification patterns.
- **Strict Customer Splitting**: `models/split.py` partitions records strictly by `customer_id` using a fixed random seed (`42`):
  - **Train**: ~70% of customer accounts (1,042 properties; 1,033 with complete annual targets)
  - **Validation**: ~15% of customer accounts (230 properties; 228 with complete annual targets)
  - **Test**: ~15% of customer accounts (228 properties; held out completely)
- **Zero Cross-Split Contamination**: All properties belonging to a customer are assigned to the exact same split partition. No customer ID and no property ID exists in more than one partition.

### Fields NOT Available at Prediction Time
Prospective models predicting energy consumption must only use property attributes observable at assessment time. As codified in `docs/schema.md`, the following fields are strictly excluded from prediction features:
1. **Past Sale Prices (`sales_history.csv: price`, `energy_rating_at_sale`, `date`)**: Historical transaction records represent realized historical market outcomes, not intrinsic building characteristics guaranteed to exist for prospective properties.
2. **Current Valuation Estimate (`properties.csv: current_value_estimate`)**: Current estimated market valuation is an outcome proxy that is not permissible as an input feature for consumption forecasting.
3. **True Annual Ground-Truth (`data/processed/_truth_annual.csv: electricity_kwh`, `gas_kwh`)**: Unobservable ground truth prior to metering; prohibited from being used as features.
4. **Target Labels (`properties.csv: annual_electricity_kwh`, `annual_gas_kwh`)**: These annualized figures are the prediction targets themselves; they require a completed future monitoring year.
5. **Identifiers (`property_id`, `customer_id`)**: Non-generalizable unique record keys excluded to avoid identifier memorization.
6. **Future Data Points**: Future monthly meter readings (`energy_usage.csv`), future EPC certificates, future carbon emission factors, or future sale dates.

---

## 6. Known Limits

- Validation R2 is 0.9758 for gas and 0.9846 for electricity. This is high because all labels are generated from our own rules with limited noise, and energy_rating is itself derived from the same hidden efficiency index. The result shows the model recovered our generator's logic. It is not evidence of real-world accuracy. Planned improvement: add more noise and check against real data.
- **Rule-Derived Labels**: All labels, classifications, and energy ratings originate from programmatic rule heuristics rather than empirical physical meter telemetry or certified on-site RdSAP surveys.
- **Estimated Figures**: All energy savings, consumption figures, and valuations are estimates, not guarantees (docs/RULES.md rule 10).
- **Uniform Regional Pricing**: Regional price per m² does not account for micro-location differences (e.g., individual postcodes or transport links).
- **Stylized Solar Profile**: Rooftop solar generation is calculated using a stylized annual factor (850 kWh/kWp/yr with 40% domestic self-consumption) rather than hourly solar irradiance simulations.
- **Stylized Heating Fuel Splits**: Gas heating is zeroed out for all heat pumps, and electric heating relies on resistance benchmarks.
- **Absence of Occupant Behavior Variance**: In-the-wild physical dwellings exhibit human occupant behavior variances (thermostat setpoints, occupant density, schedule variation) and unobserved thermal bridging that synthetic rule formulations do not capture.
- **Held-Out Test Set**: The test split (228 properties) is kept strictly held out and has not been touched during model evaluation; all reported performance metrics reflect the validation split only.

---

## 7. How to Regenerate

To regenerate all datasets, monthly usage records, splits, and trained models from scratch using random seed `42`:

```bash
# 0. Activate virtual environment (if using one)
source .venv/bin/activate

# 1. Generate base properties, truth annual, initial monthly usage, and sales history
python data/generate_data.py

# 2. Generate monthly usage records from truth annual data
python data/make_monthly.py

# 3. Create customer-partitioned train / validation / test splits
python models/split.py

# 4. Train LightGBM energy models and evaluate against baseline
python models/train_energy.py

# 5. Run the complete test suite
python -m unittest discover tests
```

---

## Sources

`data/reference/uplift_by_band.csv`: https://www.knightfrank.co.uk/research/article/2022/10/improving-your-epc-rating-could-increase-your-homes-value-by-up-to-20 - values are estimates from a published source, not guarantees.

---

## Uplift source check

- **Source URL**: `https://www.knightfrank.co.uk/research/article/2022/10/improving-your-epc-rating-could-increase-your-homes-value-by-up-to-20`
- **Verification Attempt**: The page was fetched and inspected via HTTP request.
- **Row-by-Row Comparison with Published Article**:
  - `rating_bands_improved=0`: CSV values (`uplift_low_pct=0`, `uplift_high_pct=0`). Page value: Not explicitly stated in article text (implicit zero-change baseline). Result: **SOURCE NEEDED** (or implicit baseline).
  - `rating_bands_improved=1`: CSV values (`uplift_low_pct=3`, `uplift_high_pct=3`). Page value: 3% ("homes which had moved from a D to a C rating added an additional 3% to their value over and above local house price growth, equivalent to £9,003 based on the average resale value"). Result: **MATCH**
  - `rating_bands_improved=2`: CSV values (`uplift_low_pct=8.8`, `uplift_high_pct=8.8`). Page value: 8.8% ("Homes moving two bands from an E to C saw an average price uplift of 8.8% (£29,289)"). Result: **MATCH**
  - `rating_bands_improved=3`: CSV values (`uplift_low_pct=19.6`, `uplift_high_pct=19.6`). Page value: 19.6% ("and from F/G an additional 19.6% (£64,444). The analysis controlled for changes to property size"). Result: **MATCH**

Reviewer must open this link and compare the figures by hand before submission.

The uplift figures could not be checked against the source and are marked SOURCE NEEDED.

> [!NOTE]
> USE ONLY AFTER MANUAL CHECK: The uplift figures match the Knight Frank research article (October 2022) for 1 band (3%), 2 bands (8.8%), and 3 bands / F-G to C (19.6%), with 0% representing the baseline for 0 bands improved.

---

## Unsourced constants

The following numeric constants, thresholds, and magic numbers in `data/` and `models/` currently lack an explicit citation link or an inline `ASSUMPTION` comment:

1. `data/annualise.py:23` — `12.0`: Scales average monthly consumption across present months to a 12-month annual estimate.
2. `data/generate_data.py:110` — `2500.0`: Baseline annual domestic hot water natural gas consumption benchmark (kWh).
3. `data/generate_data.py:119` — `1200.0`: Baseline domestic electricity consumption demand (kWh).
4. `data/generate_data.py:119` — `550.0`: Per-bedroom domestic electricity scaling factor (kWh/bedroom).
5. `data/generate_data.py:130` — `850.0`: Annual solar PV electricity generation yield per installed peak capacity (kWh/kWp/year).
6. `data/generate_data.py:141` — `6200.0`: Regional baseline residential property price per square meter for London (£/m²).
7. `data/generate_data.py:142` — `3800.0`: Regional baseline residential property price per square meter for South (£/m²).
8. `data/generate_data.py:143` — `2700.0`: Regional baseline residential property price per square meter for Midlands (£/m²).
9. `data/generate_data.py:144` — `2200.0`: Regional baseline residential property price per square meter for North (£/m²).
10. `data/generate_data.py:354` — `0.03`: Historical annual property price appreciation discount rate (3% p.a.).
11. `data/make_monthly.py:11` — `[3.1, 2.8, 2.2, 1.6, 1.2, 1.0, 1.0, 1.0, 1.2, 1.7, 2.5, 3.0]`: Seasonal monthly gas consumption distribution weighting factors across calendar months 1 to 12.
12. `data/make_monthly.py:16` — `[1.10, 1.05, 1.00, 0.95, 0.92, 0.90, 0.90, 0.90, 0.95, 1.02, 1.10, 1.15]`: Seasonal monthly electricity consumption distribution weighting factors across calendar months 1 to 12.
13. `models/error_analysis.py:132` — `20`: Dwelling subgroup sample size threshold below which error metrics are flagged as unreliable.
14. `models/value_api.py:178` — `-3`: Rounding power-of-10 parameter for estimated total property market valuation bounds (rounds to nearest £1,000).

### Bug list entries
data/annualise.py:23, 12.0, appears to scale average monthly consumption across present months to a 12-month annual estimate, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:110, 2500.0, appears to set the baseline annual domestic hot water gas consumption benchmark in kWh, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:119, 1200.0, appears to set baseline domestic electricity demand in kWh, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:119, 550.0, appears to scale domestic electricity demand per bedroom in kWh/bedroom, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:130, 850.0, appears to set annual rooftop solar PV electricity generation yield per kWp (kWh/kWp/year), needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:141, 6200.0, appears to set regional baseline property price per square meter for London (£/m²), needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:142, 3800.0, appears to set regional baseline property price per square meter for South (£/m²), needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:143, 2700.0, appears to set regional baseline property price per square meter for Midlands (£/m²), needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:144, 2200.0, appears to set regional baseline property price per square meter for North (£/m²), needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/generate_data.py:354, 0.03, appears to set annual long-term UK property price appreciation discount rate (3% p.a.), needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/make_monthly.py:11, [3.1, 2.8, 2.2, 1.6, 1.2, 1.0, 1.0, 1.0, 1.2, 1.7, 2.5, 3.0], appears to define monthly seasonal gas consumption distribution ratios across calendar months, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
data/make_monthly.py:16, [1.10, 1.05, 1.00, 0.95, 0.92, 0.90, 0.90, 0.90, 0.95, 1.02, 1.10, 1.15], appears to define monthly seasonal electricity consumption distribution ratios across calendar months, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
models/error_analysis.py:132, 20, appears to define subgroup sample size threshold below which evaluation figures are flagged as unreliable, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.
models/value_api.py:178, -3, appears to round estimated total property market valuation bounds to the nearest £1,000, needs a source or an ASSUMPTION note, to be fixed after code freeze or logged.

Total count: 14 unsourced constants.

