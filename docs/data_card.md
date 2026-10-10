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
| `rating_bands_improved` | Integer | Improvement delta in EPC rating bands (`0`, `1`, `2`) |
| `uplift_low_pct` | Float | Lower bound estimated value uplift percentage |
| `uplift_high_pct` | Float | Upper bound estimated value uplift percentage |
| `source_url` | String | Citation URL for published benchmark |

> [!NOTE]
> The source gives a single average, the uplift is over and above local house price growth, and it is UK data from 30,000 homes.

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

## 4. Known Limits

- Validation R2 is 0.9763 for gas and 0.9816 for electricity. This is high because all labels are generated from our own rules with limited noise, and energy_rating is itself derived from the same hidden efficiency index. The result shows the model recovered our generator's logic. It is not evidence of real-world accuracy. Planned improvement: add more noise and check against real data.
- **Rule-Derived Labels**: All labels, classifications, and energy ratings originate from programmatic rule heuristics rather than empirical physical meter telemetry or certified on-site RdSAP surveys.
- **Estimated Figures**: All energy savings, consumption figures, and valuations are estimates, not guarantees.
- **Uniform Regional Pricing**: Regional price per m² does not account for micro-location differences (e.g., individual postcodes or transport links).
- **Stylized Solar Profile**: Rooftop solar generation is calculated using a stylized annual factor (850 kWh/kWp/yr with 40% domestic self-consumption) rather than hourly solar irradiance simulations.
- **Stylized Heating Fuel Splits**: Gas heating is zeroed out for all heat pumps, and electric heating relies on resistance benchmarks.

---

## 5. How to Regenerate

To regenerate all datasets deterministically using random seed `42`:

```bash
python data/generate_data.py
```

To run the verification test suite:

```bash
python -m unittest discover tests
```

---

## Sources

`data/reference/uplift_by_band.csv`: https://www.knightfrank.co.uk/research/article/2022/10/improving-your-epc-rating-could-increase-your-homes-value-by-up-to-20 - values are estimates from a published source, not guarantees.
