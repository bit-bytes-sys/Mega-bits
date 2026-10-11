"""Energy consumption prediction model training and validation.

Trains gradient boosting / random forest regression models to predict annual electricity
and gas consumption from property characteristics.
Follows docs/RULES.md (seed 42, strict split boundaries, explicit attribution).
"""

import json
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Fixed random seed for reproducibility (docs/RULES.md rule 5)
RANDOM_SEED = 42

# Features allowed for prospective prediction (schema.md & contract.json)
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
    """Loads properties and splits, drops missing target homes, and prepares features."""
    if not os.path.exists(properties_path):
        raise FileNotFoundError(f"Properties file not found: {properties_path}")
    if not os.path.exists(split_path):
        raise FileNotFoundError(f"Split file not found: {split_path}")

    props_df = pd.read_csv(properties_path)
    split_df = pd.read_csv(split_path)

    # Merge on property_id and customer_id
    merged_df = props_df.merge(split_df, on=["property_id", "customer_id"], how="inner")

    total_homes = len(merged_df)
    missing_target_mask = (
        merged_df["annual_electricity_kwh"].isna()
        | merged_df["annual_gas_kwh"].isna()
    )
    dropped_count = int(missing_target_mask.sum())

    # Drop homes where annual_electricity_kwh or annual_gas_kwh is missing
    clean_df = merged_df[~missing_target_mask].copy()
    print(f"Loaded {total_homes} properties. Dropped {dropped_count} homes with missing annual energy consumption.")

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
    """Calculates MAE, RMSE, and R2 regression metrics."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "r2": round(r2, 4),
    }


def train_and_evaluate(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
    save_dir="models/saved",
):
    """Trains electricity and gas models on train split only and evaluates on validation split only."""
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
    y_train_elec = train_df["annual_electricity_kwh"]
    y_train_gas = train_df["annual_gas_kwh"]

    X_val = val_df[FEATURE_COLUMNS]
    y_val_elec = val_df["annual_electricity_kwh"]
    y_val_gas = val_df["annual_gas_kwh"]

    # Baseline: predict median of the TRAIN set for each property_type
    baseline_elec_medians = (
        train_df.groupby("property_type", observed=False)["annual_electricity_kwh"]
        .median()
        .to_dict()
    )
    baseline_gas_medians = (
        train_df.groupby("property_type", observed=False)["annual_gas_kwh"]
        .median()
        .to_dict()
    )

    baseline_pred_val_elec = val_df["property_type"].map(baseline_elec_medians).values
    baseline_pred_val_gas = val_df["property_type"].map(baseline_gas_medians).values

    baseline_metrics_elec = calculate_metrics(y_val_elec, baseline_pred_val_elec)
    baseline_metrics_gas = calculate_metrics(y_val_gas, baseline_pred_val_gas)

    # Load tuned hyperparameters if available
    best_params_path = os.path.join(save_dir, "best_params.json")
    elec_params = {}
    gas_params = {}
    if os.path.exists(best_params_path):
        try:
            with open(best_params_path, "r", encoding="utf-8") as f:
                saved_params = json.load(f)
                elec_params = saved_params.get("electricity", {})
                gas_params = saved_params.get("gas", {})
                print(f"Loaded tuned hyperparameters from '{best_params_path}':")
                print(f" - Electricity: {elec_params}")
                print(f" - Gas:         {gas_params}")
        except Exception as e:
            print(f"Warning: Could not load best_params.json ({e}); using defaults.")

    # Initialize model: LightGBM if available, else sklearn RandomForestRegressor
    model_type = "LightGBM"
    try:
        import lightgbm as lgb
        # ASSUMPTION: Tuned tree parameters from best_params.json (seed 42)
        model_elec = lgb.LGBMRegressor(random_state=RANDOM_SEED, verbosity=-1, **elec_params)
        model_gas = lgb.LGBMRegressor(random_state=RANDOM_SEED, verbosity=-1, **gas_params)
        fit_params = {}
    except ImportError:
        from sklearn.ensemble import RandomForestRegressor
        model_type = "RandomForest"
        print("LightGBM not installed; falling back to sklearn.ensemble.RandomForestRegressor.")
        # For RandomForest, convert categorical dtypes to category codes
        for col in CATEGORICAL_COLUMNS:
            X_train[col] = X_train[col].cat.codes
            X_val[col] = X_val[col].cat.codes
        model_elec = RandomForestRegressor(random_state=RANDOM_SEED, **elec_params)
        model_gas = RandomForestRegressor(random_state=RANDOM_SEED, **gas_params)
        fit_params = {}

    # Train electricity model on train split only
    model_elec.fit(X_train, y_train_elec, **fit_params)
    pred_val_elec = model_elec.predict(X_val)
    model_metrics_elec = calculate_metrics(y_val_elec, pred_val_elec)

    # Train gas model on train split only
    model_gas.fit(X_train, y_train_gas, **fit_params)
    pred_val_gas = model_gas.predict(X_val)
    model_metrics_gas = calculate_metrics(y_val_gas, pred_val_gas)

    # Save models in models/saved/
    os.makedirs(save_dir, exist_ok=True)
    import joblib

    elec_model_path = os.path.join(save_dir, "electricity_model.joblib")
    gas_model_path = os.path.join(save_dir, "gas_model.joblib")
    metadata_path = os.path.join(save_dir, "model_metadata.json")

    joblib.dump(model_elec, elec_model_path)
    joblib.dump(model_gas, gas_model_path)

    metadata = {
        "random_seed": RANDOM_SEED,
        "model_type": model_type,
        "features": FEATURE_COLUMNS,
        "categorical_columns": CATEGORICAL_COLUMNS,
        "dropped_missing_count": dropped_count,
        "train_property_ids": train_property_ids,
        "validation_property_ids": val_property_ids,
        "train_sample_count": len(train_df),
        "val_sample_count": len(val_df),
        "baseline_medians": {
            "annual_electricity_kwh": baseline_elec_medians,
            "annual_gas_kwh": baseline_gas_medians,
        },
        "metrics_validation": {
            "electricity": {
                "baseline": baseline_metrics_elec,
                "model": model_metrics_elec,
            },
            "gas": {
                "baseline": baseline_metrics_gas,
                "model": model_metrics_gas,
            },
        },
    }

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"\nModels successfully saved to '{save_dir}':")
    print(f" - {elec_model_path}")
    print(f" - {gas_model_path}")
    print(f" - {metadata_path}")

    # Build and print results table
    table_rows = [
        {
            "Target": "Electricity (kWh/yr)",
            "Metric": "MAE",
            "Baseline": f"{baseline_metrics_elec['mae']:.2f}",
            f"Model ({model_type})": f"{model_metrics_elec['mae']:.2f}",
        },
        {
            "Target": "Electricity (kWh/yr)",
            "Metric": "RMSE",
            "Baseline": f"{baseline_metrics_elec['rmse']:.2f}",
            f"Model ({model_type})": f"{model_metrics_elec['rmse']:.2f}",
        },
        {
            "Target": "Electricity (kWh/yr)",
            "Metric": "R2",
            "Baseline": f"{baseline_metrics_elec['r2']:.4f}",
            f"Model ({model_type})": f"{model_metrics_elec['r2']:.4f}",
        },
        {
            "Target": "Gas (kWh/yr)",
            "Metric": "MAE",
            "Baseline": f"{baseline_metrics_gas['mae']:.2f}",
            f"Model ({model_type})": f"{model_metrics_gas['mae']:.2f}",
        },
        {
            "Target": "Gas (kWh/yr)",
            "Metric": "RMSE",
            "Baseline": f"{baseline_metrics_gas['rmse']:.2f}",
            f"Model ({model_type})": f"{model_metrics_gas['rmse']:.2f}",
        },
        {
            "Target": "Gas (kWh/yr)",
            "Metric": "R2",
            "Baseline": f"{baseline_metrics_gas['r2']:.4f}",
            f"Model ({model_type})": f"{model_metrics_gas['r2']:.4f}",
        },
    ]

    results_table_df = pd.DataFrame(table_rows)
    print("\n" + "=" * 65)
    print("VALIDATION SPLIT RESULTS TABLE (Baseline vs Model)")
    print("=" * 65)
    print(results_table_df.to_string(index=False))
    print("=" * 65 + "\n")

    return {
        "metadata": metadata,
        "results_table": results_table_df,
        "model_elec": model_elec,
        "model_gas": model_gas,
    }


def main():
    train_and_evaluate()


if __name__ == "__main__":
    main()
