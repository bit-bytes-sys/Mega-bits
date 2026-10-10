# Database & Dataset Schema

This document outlines the schemas, columns, and allowed values for the datasets used in the system, followed by an identification of fields unavailable at prediction time.

---

## 1. `properties.csv`

One row per home/property.

| Column | Type | Allowed Values / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `property_id` | String / Integer | Unique identifier | Unique property identifier |
| `customer_id` | String / Integer | Identifier | Associated customer/account identifier |
| `property_type` | String | `detached`, `semi`, `terraced`, `flat` | Type of property |
| `age_band` | String | `pre1930`, `1930_1975`, `1976_2002`, `post2002` | Construction age bracket of property |
| `floor_area_m2` | Float | Positive numeric (> 0) | Usable floor area in square meters |
| `bedrooms` | Integer | Non-negative integer | Total count of bedrooms |
| `region` | String | `london`, `south`, `midlands`, `north` | Geographic region in the UK |
| `energy_rating` | String | `A`, `B`, `C`, `D`, `E`, `F`, `G` | EPC energy efficiency rating |
| `heating_type` | String | `gas_boiler_old`, `gas_boiler_modern`, `electric`, `heat_pump`, `oil` | Primary heating system type |
| `loft_insulation` | String | `none`, `partial`, `good` | Level/quality of loft insulation |
| `wall_insulation` | String | `none`, `partial`, `good` | Level/quality of wall insulation |
| `glazing` | String | `single`, `double`, `triple` | Predominant glazing type installed |
| `roof_suitable_for_solar` | String | `yes`, `no` | Roof orientation/condition suitable for solar panels |
| `solar_kwp` | Float | Numeric >= 0 (0 if no solar) | Installed solar PV peak capacity (kWp) |
| `smart_controls` | String | `none`, `thermostat`, `full` | Smart heating controls installation level |
| `current_value_estimate`| Float | Positive numeric (GBP) | Estimated current property value in GBP (NOT a sale price) |
| `annual_electricity_kwh`| Float | Positive numeric (kWh) | Grid electricity imported per year |
| `annual_gas_kwh` | Float | Positive numeric (kWh) | Annual gas consumption in kWh |
| `months_available` | Integer | Integer between 1 and 12 | Number of monthly readings available in energy records |

---

## 2. `energy_usage.csv`

Monthly historical meter consumption readings per property.

| Column | Type | Allowed Values / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `property_id` | String / Integer | Reference to `properties.csv` | Unique property identifier |
| `month` | Integer | `1` to `12` | Month of consumption reading (calendar month) |
| `electricity_kwh` | Float | Non-negative numeric (kWh) | Electricity consumed during the month |
| `gas_kwh` | Float | Non-negative numeric (kWh) | Gas consumed during the month |

---

## 3. `sales_history.csv`

Historical property transaction records. Past sale prices are kept strictly separate from `current_value_estimate`.

| Column | Type | Allowed Values / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `property_id` | String / Integer | Reference to `properties.csv` | Unique property identifier |
| `date` | Date / String | ISO date (`YYYY-MM-DD`) | Date when transaction occurred |
| `price` | Float | Positive numeric (GBP) | Past realized sale transaction price |
| `energy_rating_at_sale` | String | `A`, `B`, `C`, `D`, `E`, `F`, `G` | EPC rating recorded at the time of sale |

---

## 4. `emission_factors.csv`

Carbon emission factors by fuel type.

| Column | Type | Allowed Values / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `fuel` | String | Fuel identifier (e.g., `electricity`, `gas`, `oil`) | Energy carrier or fuel type |
| `kg_co2e_per_kwh` | Float | Positive numeric | Carbon intensity factor (kg CO₂e per kWh) |
| `source` | String | Text | Citation / authority reference for factor |
| `year` | Integer | 4-digit year (e.g., `2024`) | Reporting / effective year of factor |

---

## 5. `uplift_by_band.csv`

Property value uplift percentages by EPC band improvement.

| Column | Type | Allowed Values / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `rating_bands_improved`| String / Integer | Improvement delta (e.g., `1`, `2`, `3+`, or band transition label) | EPC band step or improvement jump |
| `uplift_low_pct` | Float | Numeric percentage (e.g., 2.5 for 2.5%) | Lower bound estimated value uplift percentage |
| `uplift_high_pct` | Float | Numeric percentage (e.g., 5.0 for 5.0%) | Upper bound estimated value uplift percentage |
| `source_url` | String | Valid URL / citation | Reference URL or publication source |

---

## Fields NOT Available at Prediction Time

The following fields/data sources would **NOT** be available when making prospective predictions for a home:

1. **Past sale prices (`sales_history.csv: price`, `energy_rating_at_sale`, `date`)**: Historical transaction records are historical outcome data, not property features guaranteed to exist for every prospective prediction.
2. **True annual energy values (`properties.csv: annual_electricity_kwh`, `annual_gas_kwh`)**: True annualized ground-truth consumption figures (requires a full future year or completed post-hoc monitoring).
3. **Future data points**: Any future monthly meter readings (`energy_usage.csv` readings from future months), future EPC ratings, future emission factors, or future sale dates.
