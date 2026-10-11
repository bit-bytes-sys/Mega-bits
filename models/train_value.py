"""Current property market value prediction model training and validation.

Trains gradient boosting / random forest regression models to predict current_value_estimate
from property characteristics.
Follows docs/RULES.md (seed 42, strict split boundaries, explicit attribution, estimates not guarantees).
"""

import json
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


# Fixed random seed for reproducibility (docs/RULES.md rule 5)
RANDOM_SEED = 42

# Features allowed for prospective prediction (schema.md & contract.json)
# Exactly the same list as models/train_energy.py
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

NUMERICAL_COLUMNS = [
    "floor_area_m2",
    "bedrooms",
    "solar_kwp",
]


def load_and_preprocess_data(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
):
    """Loads properties and splits, drops missing target homes, and prepares features.

    Note: Does NOT drop homes only because annual energy columns are missing.
    """
    if not os.path.exists(properties_path):
        raise FileNotFoundError(f"Properties file not found: {properties_path}")
    if not os.path.exists(split_path):
        raise FileNotFoundError(f"Split file not found: {split_path}")

    props_df = pd.read_csv(properties_path)
    split_df = pd.read_csv(split_path)

    # Merge on property_id and customer_id
    merged_df = props_df.merge(split_df, on=["property_id", "customer_id"], how="inner")

    total_homes = len(merged_df)
    missing_target_mask = merged_df["current_value_estimate"].isna()
    dropped_count = int(missing_target_mask.sum())

    # Drop homes where current_value_estimate is missing
    # Do NOT drop homes only because annual energy columns are missing
    clean_df = merged_df[~missing_target_mask].copy()
    print(f"Loaded {total_homes} properties. Dropped {dropped_count} homes where current_value_estimate is missing.")

    # Check for missing values in features and impute per Rule 4
    # Rule 4: Missing data is never treated as zero. Use None or the word 'unavailable' and add a warning.
    feature_nans = clean_df[FEATURE_COLUMNS].isna().sum()
    cols_with_nans = feature_nans[feature_nans > 0]
    if not cols_with_nans.empty:
        print(f"Warning: Missing values detected in features: {cols_with_nans.to_dict()}. Imputing with 'unavailable' per Rule 4.")
        for col in cols_with_nans.index:
            clean_df[col] = clean_df[col].fillna("unavailable")

    return clean_df, dropped_count


def calculate_metrics(y_true, y_pred):
    """Calculates MAE, RMSE, R2, and median absolute percentage error regression metrics."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    # Median Absolute Percentage Error: median(|y_true - y_pred| / y_true)
    mdape = float(np.median(np.abs((y_true - y_pred) / y_true)))
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "r2": round(r2, 4),
        "mdape": round(mdape, 4),
        "mdape_pct": round(mdape * 100.0, 2),
    }


def update_eval_report(
    eval_report_path="docs/eval_report.md",
    baseline_metrics=None,
    model_metrics=None,
    model_type="LightGBM",
):
    """Appends or updates the Value model section in docs/eval_report.md idempotently."""
    value_model_section = f"""## Value model

### Method

We train a regression model to predict the estimated current property market value (`current_value_estimate`) in GBP from dwelling features.
All property valuation metrics are estimates, not guarantees.

- **Algorithm**: {model_type} Regressor (`LGBMRegressor`, seed {RANDOM_SEED}), with automatic fallback to scikit-learn `RandomForestRegressor` (seed {RANDOM_SEED}) if LightGBM is unavailable.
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

| Target | Metric | Baseline (Train Region × Type Median) | Model ({model_type}) |
| :--- | :--- | :--- | :--- |
| **Current Value (£)** | MAE | £{baseline_metrics['mae']:,.2f} | **£{model_metrics['mae']:,.2f}** |
| **Current Value (£)** | RMSE | £{baseline_metrics['rmse']:,.2f} | **£{model_metrics['rmse']:,.2f}** |
| **Current Value (£)** | R² | {baseline_metrics['r2']:.4f} | **{model_metrics['r2']:.4f}** |
| **Current Value (£)** | Median Absolute Percentage Error | {baseline_metrics['mdape_pct']:.2f}% ({baseline_metrics['mdape']:.4f}) | **{model_metrics['mdape_pct']:.2f}% ({model_metrics['mdape']:.4f})** |

*Note: All metrics computed exclusively on the validation split.*

### Limits

current_value_estimate comes from our own generator rules, so a good score shows the model learned our rules, not real market accuracy.
- All valuations, property price estimates, and savings figures are estimates, not guarantees.
- In actual residential markets, valuations are influenced by specific location micro-factors, school catchment areas, internal condition, and macro-economic factors that are unobserved in synthetic rule sets.
"""

    if not os.path.exists(eval_report_path):
        content = "# Evaluation Report\n\n" + value_model_section
        with open(eval_report_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Created {eval_report_path} with Value model section.")
        return

    with open(eval_report_path, "r", encoding="utf-8") as f:
        existing = f.read()

    # If section already exists, replace only this section cleanly; otherwise append
    marker = "## Value model"
    if marker in existing:
        idx = existing.find(marker)
        next_sec = existing.find("\n## ", idx + len(marker))
        if next_sec != -1:
            updated = existing[:idx].rstrip() + "\n\n" + value_model_section.rstrip() + "\n\n---\n\n" + existing[next_sec:].lstrip()
        else:
            updated = existing[:idx].rstrip() + "\n\n" + value_model_section
    else:
        updated = existing.rstrip() + "\n\n---\n\n" + value_model_section

    with open(eval_report_path, "w", encoding="utf-8") as f:
        f.write(updated)
    print(f"Updated '{eval_report_path}' with Value model section.")


def train_and_evaluate(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
    save_dir="models/saved",
    eval_report_path="docs/eval_report.md",
):
    """Trains property value model on train split only and evaluates on validation split only."""
    df, dropped_count = load_and_preprocess_data(properties_path, split_path)

    # Filter train and validation splits strictly
    # NOTE: The test split is deliberately NOT touched in this script
    train_df = df[df["split"] == "train"].copy()
    val_df = df[df["split"] == "validation"].copy()

    train_property_ids = sorted(train_df["property_id"].tolist())
    val_property_ids = sorted(val_df["property_id"].tolist())

    print(f"Training split samples:   {len(train_df)}")
    print(f"Validation split samples: {len(val_df)}")

    # Format categorical features
    for col in CATEGORICAL_COLUMNS:
        train_df[col] = train_df[col].astype("category")
        val_df[col] = val_df[col].astype("category")

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["current_value_estimate"]

    X_val = val_df[FEATURE_COLUMNS]
    y_val = val_df["current_value_estimate"]

    # Baseline: median current_value_estimate of the TRAIN split for each region and property_type pair.
    # If a pair is missing from train, fall back to the median for the property_type and print a note.
    pair_medians = (
        train_df.groupby(["region", "property_type"], observed=False)["current_value_estimate"]
        .median()
        .to_dict()
    )
    property_type_medians = (
        train_df.groupby("property_type", observed=False)["current_value_estimate"]
        .median()
        .to_dict()
    )
    overall_train_median = float(train_df["current_value_estimate"].median())

    baseline_pred_val = []
    for _, row in val_df.iterrows():
        pair_key = (row["region"], row["property_type"])
        if pair_key in pair_medians and not pd.isna(pair_medians[pair_key]):
            baseline_pred_val.append(pair_medians[pair_key])
        else:
            print(f"Note: Pair {pair_key} is missing from train split baseline; falling back to property_type median ({row['property_type']}).")
            fallback = property_type_medians.get(row["property_type"], overall_train_median)
            baseline_pred_val.append(fallback)
    baseline_pred_val = np.array(baseline_pred_val)

    baseline_metrics = calculate_metrics(y_val, baseline_pred_val)

    # Load tuned hyperparameters if available
    best_params_path = os.path.join(save_dir, "best_params.json")
    val_params = {}
    if os.path.exists(best_params_path):
        try:
            with open(best_params_path, "r", encoding="utf-8") as f:
                saved_params = json.load(f)
                val_params = saved_params.get("value", {})
                print(f"Loaded tuned hyperparameters from '{best_params_path}': {val_params}")
        except Exception as e:
            print(f"Warning: Could not load best_params.json ({e}); using defaults.")

    # Initialize model: LightGBM if available, else sklearn RandomForestRegressor
    model_type = "LightGBM"
    try:
        import lightgbm as lgb
        # ASSUMPTION: Tuned tree parameters from best_params.json (seed 42)
        model = lgb.LGBMRegressor(random_state=RANDOM_SEED, verbosity=-1, **val_params)
        fit_params = {}
    except ImportError:
        from sklearn.ensemble import RandomForestRegressor
        model_type = "RandomForest"
        print("LightGBM not installed; falling back to sklearn.ensemble.RandomForestRegressor.")
        # For RandomForest, convert categorical dtypes to category codes
        for col in CATEGORICAL_COLUMNS:
            X_train[col] = X_train[col].cat.codes
            X_val[col] = X_val[col].cat.codes
        model = RandomForestRegressor(random_state=RANDOM_SEED, **val_params)
        fit_params = {}

    # Train model on train split only
    model.fit(X_train, y_train, **fit_params)
    pred_val = model.predict(X_val)
    model_metrics = calculate_metrics(y_val, pred_val)

    # Save models in models/saved/
    os.makedirs(save_dir, exist_ok=True)
    import joblib

    model_path = os.path.join(save_dir, "value_model.joblib")
    metadata_path = os.path.join(save_dir, "value_model_metadata.json")

    joblib.dump(model, model_path)

    metadata = {
        "random_seed": RANDOM_SEED,
        "model_type": model_type,
        "target": "current_value_estimate",
        "features": FEATURE_COLUMNS,
        "categorical_columns": CATEGORICAL_COLUMNS,
        "dropped_missing_count": dropped_count,
        "train_property_ids": train_property_ids,
        "validation_property_ids": val_property_ids,
        "train_sample_count": len(train_df),
        "val_sample_count": len(val_df),
        "baseline_medians": {
            "pair_medians": {f"{r}_{pt}": float(v) for (r, pt), v in pair_medians.items()},
            "property_type_medians": {str(k): float(v) for k, v in property_type_medians.items()},
        },
        "metrics_validation": {
            "baseline": baseline_metrics,
            "model": model_metrics,
        },
    }

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"\nModel successfully saved to '{save_dir}':")
    print(f" - {model_path}")
    print(f" - {metadata_path}")

    # Build and print results table
    table_rows = [
        {
            "Target": "Current Value (£)",
            "Metric": "MAE",
            "Baseline": f"£{baseline_metrics['mae']:,.2f}",
            f"Model ({model_type})": f"£{model_metrics['mae']:,.2f}",
        },
        {
            "Target": "Current Value (£)",
            "Metric": "RMSE",
            "Baseline": f"£{baseline_metrics['rmse']:,.2f}",
            f"Model ({model_type})": f"£{model_metrics['rmse']:,.2f}",
        },
        {
            "Target": "Current Value (£)",
            "Metric": "R2",
            "Baseline": f"{baseline_metrics['r2']:.4f}",
            f"Model ({model_type})": f"{model_metrics['r2']:.4f}",
        },
        {
            "Target": "Current Value (£)",
            "Metric": "Median Absolute Percentage Error",
            "Baseline": f"{baseline_metrics['mdape_pct']:.2f}% ({baseline_metrics['mdape']:.4f})",
            f"Model ({model_type})": f"{model_metrics['mdape_pct']:.2f}% ({model_metrics['mdape']:.4f})",
        },
    ]

    results_table_df = pd.DataFrame(table_rows)
    print("\n" + "=" * 80)
    print("VALIDATION SPLIT RESULTS TABLE (Baseline vs Model)")
    print("=" * 80)
    print(results_table_df.to_string(index=False))
    print("=" * 80 + "\n")

    # Update docs/eval_report.md
    update_eval_report(
        eval_report_path=eval_report_path,
        baseline_metrics=baseline_metrics,
        model_metrics=model_metrics,
        model_type=model_type,
    )

    return {
        "metadata": metadata,
        "results_table": results_table_df,
        "model": model,
    }


def main():
    train_and_evaluate()


if __name__ == "__main__":
    main()
