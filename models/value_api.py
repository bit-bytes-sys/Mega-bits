"""Property valuation API for prospective range estimation and EPC uplift.

Note on Valuation Scope:
The returned 'value' dictionary represents the estimated TOTAL home market value range
(low and high bounds), not the uplift amount alone.
Evaluating a property with bands_improved=0 provides today's baseline market value range.
Evaluating with bands_improved > 0 applies empirical EPC improvement uplift percentages
to yield the total estimated future home value range after retrofits.
All returned figures are indicative estimates, not guarantees (docs/RULES.md Rule 10).
"""

import json
import os
import joblib
import numpy as np
import pandas as pd

# Fixed random seed for reproducibility (docs/RULES.md rule 5)
RANDOM_SEED = 42

FEATURE_COLUMNS = [
    "property_type",
    "age_band",
    "floor_area_m2",
    "bedrooms",
    "region",
    "energy_rating",
    "heating_type",
    "loft_insulation",
    "wall_insulation",
    "glazing",
    "solar_kwp",
    "smart_controls",
    "roof_suitable_for_solar",
]

CATEGORICAL_COLUMNS = [
    "property_type",
    "age_band",
    "region",
    "energy_rating",
    "heating_type",
    "loft_insulation",
    "wall_insulation",
    "glazing",
    "smart_controls",
    "roof_suitable_for_solar",
]

# ASSUMPTION: a home cannot improve beyond rating A.
MAX_BANDS_IMPROVED_BY_RATING = {
    "A": 0,
    "B": 1,
    "C": 2,
    "D": 3,
    "E": 4,
    "F": 5,
    "G": 6,
}

# In-memory artifact caches to prevent redundant disk I/O
_CACHED_MODEL = None
_CACHED_MODEL_PATH = None
_CACHED_RANGE = None
_CACHED_RANGE_PATH = None


def _load_model(model_path="models/saved/value_model.joblib"):
    global _CACHED_MODEL, _CACHED_MODEL_PATH
    if _CACHED_MODEL is None or _CACHED_MODEL_PATH != model_path:
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Value model file not found: {model_path}")
        _CACHED_MODEL = joblib.load(model_path)
        _CACHED_MODEL_PATH = model_path
    return _CACHED_MODEL


def _load_range(range_path="models/saved/value_range.json"):
    global _CACHED_RANGE, _CACHED_RANGE_PATH
    if _CACHED_RANGE is None or _CACHED_RANGE_PATH != range_path:
        if not os.path.exists(range_path):
            raise FileNotFoundError(f"Value range file not found: {range_path}")
        with open(range_path, "r", encoding="utf-8") as f:
            _CACHED_RANGE = json.load(f)
        _CACHED_RANGE_PATH = range_path
    return _CACHED_RANGE


def estimate_value_range(
    row,
    bands_improved=0,
    model_path="models/saved/value_model.joblib",
    range_path="models/saved/value_range.json",
    uplift_path="data/reference/uplift_by_band.csv",
):
    """Estimates the total home value range (low and high) for a single property.

    Args:
        row (dict): Dictionary of property characteristics for one home.
        bands_improved (int): EPC band jump (default: 0 for today's baseline value).
        model_path (str): Path to saved LightGBM value model.
        range_path (str): Path to saved relative residual bounds (p10, p90).
        uplift_path (str): Path to uplift percentages lookup reference CSV.

    Returns:
        tuple: (value, warnings)
            - value: dict with exactly keys {"low", "high", "label"} or None on error.
              'value' is the estimated TOTAL home value range (low and high), not the
              uplift alone. Evaluating with bands_improved=0 gives today's range.
            - warnings: list of warning strings.
    """
    # 1. Feature validation: if any model feature is missing (None or NaN), return warning
    for col in FEATURE_COLUMNS:
        if col not in row:
            return (None, ["Not enough data to estimate value"])
        val = row[col]
        if val is None or pd.isna(val):
            return (None, ["Not enough data to estimate value"])

    warnings = []

    # Check and cap bands_improved by the home's current energy_rating
    effective_bands = bands_improved
    current_rating = str(row["energy_rating"]).strip().upper()
    if current_rating in MAX_BANDS_IMPROVED_BY_RATING:
        cap = MAX_BANDS_IMPROVED_BY_RATING[current_rating]
        if effective_bands > cap:
            effective_bands = cap
            warnings.append("Uplift capped because the home cannot improve beyond rating A")

    # 2. Predict baseline value using the saved LightGBM model
    model = _load_model(model_path)
    range_data = _load_range(range_path)

    p10 = float(range_data["p10"])
    p90 = float(range_data["p90"])

    # Prepare single-row DataFrame for model prediction with categorical dtypes
    input_df = pd.DataFrame([{col: row[col] for col in FEATURE_COLUMNS}])
    for col in CATEGORICAL_COLUMNS:
        input_df[col] = input_df[col].astype("category")

    predicted_val = float(model.predict(input_df)[0])

    # Compute empirical bounds from relative residuals
    low = predicted_val * (1.0 + p10)
    high = predicted_val * (1.0 + p90)

    # 3. Apply EPC improvement uplift if effective_bands > 0
    if effective_bands > 0:
        if not os.path.exists(uplift_path):
            return (None, ["Uplift data unavailable"])

        try:
            uplift_df = pd.read_csv(uplift_path)
        except Exception:
            return (None, ["Uplift data unavailable"])

        # Look up matching row by rating_bands_improved
        matching_rows = uplift_df[uplift_df["rating_bands_improved"].astype(str) == str(effective_bands)]
        if matching_rows.empty:
            # Row is missing: do not invent numbers
            return (None, ["Uplift data unavailable"])

        match_row = matching_rows.iloc[0]
        try:
            uplift_low_pct = float(match_row["uplift_low_pct"])
            uplift_high_pct = float(match_row["uplift_high_pct"])
        except (ValueError, KeyError):
            return (None, ["Uplift data unavailable"])

        low = low * (1.0 + uplift_low_pct / 100.0)
        high = high * (1.0 + uplift_high_pct / 100.0)

    # 4. Round low and high to the nearest 1,000 GBP per specification
    # ASSUMPTION: Rounding to the nearest 1,000 GBP.
    low_rounded = float(round(low, -3))
    high_rounded = float(round(high, -3))

    value = {
        "low": low_rounded,
        "high": high_rounded,
        "label": "Indicative estimate, not a guarantee",
    }

    return (value, warnings)
