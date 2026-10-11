"""Computes empirical residual uncertainty bounds for property value estimates.

Uses the saved value model and the VALIDATION split only to compute
relative residuals: (actual - predicted) / predicted.
Follows docs/RULES.md (Rule 5 seed 42, Rule 6 explicit attribution, Rule 10 estimates not guarantees).
"""

import json
import os
import sys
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


def compute_value_range(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
    model_path="models/saved/value_model.joblib",
    output_path="models/saved/value_range.json",
):
    """Computes p10 and p90 relative residuals on the validation split and saves them."""
    if not os.path.exists(properties_path):
        raise FileNotFoundError(f"Properties file missing: {properties_path}")
    if not os.path.exists(split_path):
        raise FileNotFoundError(f"Split file missing: {split_path}")
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model file missing: {model_path}")

    props_df = pd.read_csv(properties_path)
    split_df = pd.read_csv(split_path)
    merged_df = props_df.merge(split_df, on=["property_id", "customer_id"], how="inner")

    # VALIDATION split only
    val_df = merged_df[merged_df["split"] == "validation"].copy()
    val_df = val_df[~val_df["current_value_estimate"].isna()].copy()
    validation_homes_used = int(len(val_df))

    # Impute missing categorical survey fields per Rule 4
    for col in CATEGORICAL_COLUMNS:
        val_df[col] = val_df[col].fillna("unavailable").astype("category")

    X_val = val_df[FEATURE_COLUMNS]
    y_actual = val_df["current_value_estimate"].values

    model = joblib.load(model_path)
    y_predicted = model.predict(X_val)

    # Relative residuals: (actual - predicted) / predicted
    relative_residuals = (y_actual - y_predicted) / y_predicted

    # ASSUMPTION: a 10 to 90 percent band is our choice, not a guarantee.
    p10 = float(np.percentile(relative_residuals, 10))
    p90 = float(np.percentile(relative_residuals, 90))

    range_data = {
        "p10": p10,
        "p90": p90,
        "validation_homes_used": validation_homes_used,
    }

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(range_data, f, indent=2)

    print(f"Validation homes used: {validation_homes_used}")
    print(f"p10: {p10:.6f} ({p10 * 100:.2f}%)")
    print(f"p90: {p90:.6f} ({p90 * 100:.2f}%)")
    print(f"Saved value range bounds to '{output_path}'.")

    return range_data


def main():
    compute_value_range()


if __name__ == "__main__":
    main()
