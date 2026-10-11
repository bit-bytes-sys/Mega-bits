# Home Energy Retrofit & Valuation Explorer

Setup and execution instructions for data regeneration, model training, pipeline evaluation, and dashboard launch.

## Requirements

- Python 3.10+ (tested on Python 3.14)

## Setup and Run Instructions

### 1. Create and Activate Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### 2. Install Packages

```bash
pip install -r requirements.txt
```

*(Alternatively, install dependencies directly: `pip install lightgbm scikit-learn pandas streamlit google-genai pytest joblib`)*

### 3. Regenerate Data and Models

Regenerate processed datasets, splits, and trained models in order:

```bash
python data/generate_data.py
python data/make_monthly.py
python models/split.py
python models/tune.py
python models/train_energy.py
python models/train_value.py
python models/value_range.py
```

### 4. Run Tests

```bash
python -m pytest
```

### 5. Run Batch Analysis

```bash
python -m engine.run_all
```

### 6. Run Sanity Check

```bash
python -m engine.sanity_check
```

### 7. Start Dashboard

```bash
streamlit run app/streamlit_app.py
```

### 8. LLM Configuration (Optional)

An API key is optional. The application works without an API key using fixed template text.

To enable live Gemini explanations:

```bash
export LLM_API_KEY="your_api_key_here"
export LLM_MODEL="gemini-3.8-flash"  # Optional; defaults to gemini-3.8-flash
```

Alternatively, copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

## Externally Hosted Data and Weights

All synthetic datasets and model weights are reproduced locally using the commands listed in Step 3. No external downloads are required.