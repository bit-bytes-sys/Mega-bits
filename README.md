# Mega-bits

Home energy retrofit recommendation, valuation uplift, and consumption forecasting system.

> [!NOTE]
> All savings, consumption figures, and valuation metrics in this project are estimates, not guarantees.

---

## Model Training & Evaluation

To train the LightGBM models for annualized electricity and natural gas consumption and evaluate against the baseline median predictor:

```bash
python models/train_energy.py
```

Trained models are saved to `models/saved/`:
- `models/saved/electricity_model.joblib`
- `models/saved/gas_model.joblib`
- `models/saved/model_metadata.json`

Detailed validation performance metrics and limitations are documented in [`docs/eval_report.md`](docs/eval_report.md).

---

## Testing

Run unit tests across the data, models, and recommendation engine:

```bash
python -m unittest discover tests
```