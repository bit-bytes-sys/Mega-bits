# Mega-bits

Home energy retrofit recommendation, valuation uplift, and consumption forecasting system.

> [!NOTE]
> All savings, consumption figures, and valuation metrics in this project are estimates, not guarantees.

---

## Data and Models

To regenerate all data artifacts, monthly meter readings, customer-partitioned splits, trained forecasting models, and verify the test suite from scratch, execute the following commands in order:

```bash
# 0. Activate virtual environment (if using one)
source .venv/bin/activate

# 1. Generate properties, ground-truth annual figures, monthly usage, and sales history
python data/generate_data.py

# 2. Make monthly energy usage from ground truth
python data/make_monthly.py

# 3. Create customer-partitioned train / validation / test splits
python models/split.py

# 4. Train LightGBM energy models and evaluate against the baseline
python models/train_energy.py

# 5. Train LightGBM property value model and evaluate against the baseline
python models/train_value.py

# 6. Run the test suite
python -m unittest discover tests
```

---

## Model Training & Evaluation

To train the LightGBM models for annualized energy consumption and current property valuation and evaluate against the baseline median predictors:

```bash
# Energy consumption models (electricity and natural gas)
python models/train_energy.py

# Property value model
python models/train_value.py
```

Trained models are saved to `models/saved/`:
- `models/saved/electricity_model.joblib`
- `models/saved/gas_model.joblib`
- `models/saved/value_model.joblib`
- `models/saved/model_metadata.json`
- `models/saved/value_model_metadata.json`

Detailed validation performance metrics and limitations are documented in [`docs/eval_report.md`](docs/eval_report.md).

---

## Testing

Run unit tests across the data, models, and recommendation engine:

```bash
python -m unittest discover tests
```