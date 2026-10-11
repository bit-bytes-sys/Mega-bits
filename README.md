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

# 4. Hyperparameter tuning on validation split (compares 3 settings per target)
python models/tune.py

# 5. Train LightGBM energy models with tuned parameters
python models/train_energy.py

# 6. Train LightGBM property value model with tuned parameters
python models/train_value.py

# 7. Update empirical uncertainty range bounds
python models/value_range.py

# 8. Run the test suite
python -m unittest discover tests
```

---

## Model Training & Evaluation

To tune hyperparameters, train the LightGBM models for annualized energy consumption and current property valuation, and evaluate against the baseline median predictors:

```bash
# Hyperparameter tuning (validation split only)
python models/tune.py

# Energy consumption models (electricity and natural gas)
python models/train_energy.py

# Property value model
python models/train_value.py

# Update empirical value range bounds (p10, p90)
python models/value_range.py
```

Trained models and tuning artifacts are saved to `models/saved/`:
- `models/saved/best_params.json`
- `models/saved/electricity_model.joblib`
- `models/saved/gas_model.joblib`
- `models/saved/value_model.joblib`
- `models/saved/value_range.json`
- `models/saved/model_metadata.json`
- `models/saved/value_model_metadata.json`

Detailed validation performance metrics and limitations are documented in [`docs/eval_report.md`](docs/eval_report.md).

---

## Testing

Run unit tests across the data, models, and recommendation engine:

```bash
python -m unittest discover tests
```

---

## Engine and App

### Setup & Execution Commands

Follow these exact commands to set up the environment, run tests, execute the batch recommendation engine, and launch the interactive dashboard:

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# 2. Install required dependencies
pip install pytest pandas streamlit google-genai

# 3. Run all unit and integration tests
python -m pytest

# 4. Run full batch property analysis and ranking
python -m engine.run_all

# 5. Start the interactive Streamlit dashboard
streamlit run app/streamlit_app.py
```

### AI Explanation

- **Model & Configuration**: Uses Google Gemini (configured via the `LLM_MODEL` environment variable, defaulting to `gemini-3.8-flash` in a single constant in [`llm/explain.py`](llm/explain.py)).
- **API Key Security**: Reads the API key strictly from the `LLM_API_KEY` environment variable; a `.env.example` template is provided and `.env` is ignored by `.gitignore`.
- **On-Demand & Scenario-Aware Caching**: The explanation is generated on demand in the Streamlit UI. The cache key includes `property_id`, selected retrofits, and model name so modifying what-if selections never serves stale explanations.
- **Strict Grounding**: The AI only explains numbers pre-computed by our code; it never calculates, adds, converts, or estimates figures itself.
- **15-Second Timeout & Fixed Text Fallback**: The API call is wrapped in a 15-second timeout and try/except block. On any error, timeout, or empty response, `template_explanation(result_json)` is used and flagged as "Fixed text used".
- **Verification via `check_numbers`**: If unsupported numbers appear in the AI text, fixed template text is shown with a warning (*"AI text contained numbers that are not in the report, so a fixed text is shown"*).
- **Retrofit-Name Guard**: Sentences suggesting or recommending retrofits (e.g. consider, install, add, recommend, upgrade, could, should) cannot introduce unlisted retrofits. If violated, fixed text is shown with a warning (*"AI text suggested an upgrade that is not in the report, so a fixed text is shown"*).
- **Template Explanation**: Strictly reports electricity increases only when savings are below zero (`< 0`) and never describes measures with zero gas and zero electricity saving as benefits.

### What-If Scenario Analysis

- **Module**: [`engine/whatif.py`](engine/whatif.py) provides `compare_packages(row, selected_retrofits)`.
- **Interactive Multiselect**: The dashboard features an interactive multiselect (`Choose retrofits to try`) listing only feasible retrofits for the selected home, with all feasible ones selected by default.
- **Package Savings**: Displays package electricity, gas, and carbon savings. If electricity saving is negative, it is highlighted as `"uses N kWh more electricity"` in a distinctive colour.
- **Single vs Package Table**: Presents a small summary table comparing standalone single retrofit savings against `Sum of singles`, `Package`, and `Difference (overlap)`.
- **Physics Rationale**: Notes under the comparison table that savings overlap, so the package is smaller than the sum of the single savings.
- **Thermodynamic Sequence**: Applies measures in fixed physical order (`loft_insulation`, `double_glazing`, `smart_thermostat`, `heat_pump`, `solar`) regardless of input selection order.
- **Guards**: Empty selections return the baseline property with a `"No retrofit selected"` warning, and infeasible measures are skipped with explanatory notices.

### Known Limits

- **Rules of Thumb**: All energy savings and carbon reductions are estimates derived from physical rules of thumb, not bespoke thermodynamic building simulations or guarantees.
- **Heating System Suitability**: Heat pump retrofits are currently only offered for gas-heated properties (`gas_boiler_old`, `gas_boiler_modern`).
- **Missing Data Handling**: Properties with missing annual consumption or floor area receive an `unavailable` score (`None`) and no retrofit recommendations.
- **Valuation Uplift Source**: Property value uplift percentages come from a single October 2022 research report (Knight Frank) with uniform average figures.
- **Gemini Rate Limits**: The free Gemini API tier is subject to strict quota and rate limits; if a request fails or is throttled, the application shows the fallback template explanation.
- **Unfinished Features**: The full automated AI evaluation test set is not built yet.