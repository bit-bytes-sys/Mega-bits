"""Final evaluation on the held-out test split for energy and value models.

Evaluates the saved electricity, gas, and property value models exactly once on the TEST split only.
Does NOT train or tune anything. Does NOT alter model files.
Implements a safety guard file (models/saved/final_test_done.txt) to prevent repeat runs without --force.
Follows docs/RULES.md (Rule 5 seed 42, Rule 7 strict split boundaries, Rule 8 testing honesty, Rule 10 estimates not guarantees).
"""

import argparse
import datetime
import json
import os
import sys
import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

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


def run_final_test(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
    saved_dir="models/saved",
    eval_report_path="docs/eval_report.md",
    force=False,
):
    """Runs final evaluation on the test split with strict guard checks."""
    guard_path = os.path.join(saved_dir, "final_test_done.txt")

    # Guard check: prevent running more than once unless --force is specified
    if os.path.exists(guard_path) and not force:
        print(f"Refusing to run: Guard file '{guard_path}' already exists.")
        print("The test split has already been evaluated. Pass --force to override.")
        sys.exit(1)

    # 1. Verify required files exist
    elec_model_path = os.path.join(saved_dir, "electricity_model.joblib")
    gas_model_path = os.path.join(saved_dir, "gas_model.joblib")
    val_model_path = os.path.join(saved_dir, "value_model.joblib")
    energy_meta_path = os.path.join(saved_dir, "model_metadata.json")
    val_meta_path = os.path.join(saved_dir, "value_model_metadata.json")

    for p in [properties_path, split_path, elec_model_path, gas_model_path, val_model_path]:
        if not os.path.exists(p):
            raise FileNotFoundError(f"Required artifact missing: {p}")

    # 2. Load properties and splits
    props_df = pd.read_csv(properties_path)
    split_df = pd.read_csv(split_path)
    merged_df = props_df.merge(split_df, on=["property_id", "customer_id"], how="inner")

    # Load metadata for baseline training medians and validation metrics
    with open(energy_meta_path, "r", encoding="utf-8") as f:
        energy_metadata = json.load(f)
    with open(val_meta_path, "r", encoding="utf-8") as f:
        val_metadata = json.load(f)

    # 3. Load trained models (strictly inference only; no training or fitting)
    model_elec = joblib.load(elec_model_path)
    model_gas = joblib.load(gas_model_path)
    model_value = joblib.load(val_model_path)

    # 4. Prepare TEST split data for Energy (drop missing annual energy, never fill with 0)
    missing_energy_mask = (
        merged_df["annual_electricity_kwh"].isna()
        | merged_df["annual_gas_kwh"].isna()
    )
    clean_energy_df = merged_df[~missing_energy_mask].copy()

    for col in CATEGORICAL_COLUMNS:
        clean_energy_df[col] = clean_energy_df[col].fillna("unavailable").astype("category")

    test_energy_df = clean_energy_df[clean_energy_df["split"] == "test"].copy()
    test_energy_size = len(test_energy_df)

    X_test_energy = test_energy_df[FEATURE_COLUMNS]
    y_test_elec = test_energy_df["annual_electricity_kwh"].values
    y_test_gas = test_energy_df["annual_gas_kwh"].values

    # Train medians for energy baselines (same as validation baseline, not recomputed on test)
    elec_train_medians = energy_metadata["baseline_medians"]["annual_electricity_kwh"]
    gas_train_medians = energy_metadata["baseline_medians"]["annual_gas_kwh"]

    baseline_pred_test_elec = test_energy_df["property_type"].map(elec_train_medians).values
    baseline_pred_test_gas = test_energy_df["property_type"].map(gas_train_medians).values

    # Evaluate Electricity
    base_metrics_test_elec = calculate_metrics(y_test_elec, baseline_pred_test_elec)
    model_pred_test_elec = model_elec.predict(X_test_energy)
    model_metrics_test_elec = calculate_metrics(y_test_elec, model_pred_test_elec)

    # Evaluate Gas
    base_metrics_test_gas = calculate_metrics(y_test_gas, baseline_pred_test_gas)
    model_pred_test_gas = model_gas.predict(X_test_energy)
    model_metrics_test_gas = calculate_metrics(y_test_gas, model_pred_test_gas)

    # 5. Prepare TEST split data for Value (drop missing current_value_estimate if any)
    missing_value_mask = merged_df["current_value_estimate"].isna()
    clean_val_df = merged_df[~missing_value_mask].copy()

    for col in CATEGORICAL_COLUMNS:
        clean_val_df[col] = clean_val_df[col].fillna("unavailable").astype("category")

    test_val_df = clean_val_df[clean_val_df["split"] == "test"].copy()
    test_val_size = len(test_val_df)

    X_test_val = test_val_df[FEATURE_COLUMNS]
    y_test_val = test_val_df["current_value_estimate"].values

    # Train pair medians for value baseline (same as validation baseline)
    pair_medians = val_metadata["baseline_medians"]["pair_medians"]
    prop_type_medians = val_metadata["baseline_medians"]["property_type_medians"]

    baseline_pred_test_val = []
    for _, row in test_val_df.iterrows():
        pair_key = f"{row['region']}_{row['property_type']}"
        if pair_key in pair_medians:
            baseline_pred_test_val.append(pair_medians[pair_key])
        else:
            baseline_pred_test_val.append(prop_type_medians[row["property_type"]])
    baseline_pred_test_val = np.array(baseline_pred_test_val)

    # Evaluate Value
    base_metrics_test_val = calculate_metrics(y_test_val, baseline_pred_test_val)
    model_pred_test_val = model_value.predict(X_test_val)
    model_metrics_test_val = calculate_metrics(y_test_val, model_pred_test_val)

    # 6. Guard File Creation:
    # Write the guard file ONLY AFTER all three evaluations have finished without error,
    # and BEFORE appending to docs/eval_report.md
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with open(guard_path, "w", encoding="utf-8") as f:
        f.write(f"Final test run completed at: {timestamp}\n")
    print(f"Safety guard written to '{guard_path}' at {timestamp}.")

    # 7. Collect Validation Metrics from metadata for comparison
    val_elec_base = energy_metadata["metrics_validation"]["electricity"]["baseline"]
    val_elec_model = energy_metadata["metrics_validation"]["electricity"]["model"]
    val_gas_base = energy_metadata["metrics_validation"]["gas"]["baseline"]
    val_gas_model = energy_metadata["metrics_validation"]["gas"]["model"]
    val_val_base = val_metadata["metrics_validation"]["baseline"]
    val_val_model = val_metadata["metrics_validation"]["model"]

    # 8. Build Results Table (side-by-side with validation numbers)
    table_rows = [
        # Electricity
        {
            "Target": "Electricity (kWh/yr)",
            "Metric": "MAE",
            "Test Baseline": f"{base_metrics_test_elec['mae']:.2f}",
            "Test Model": f"{model_metrics_test_elec['mae']:.2f}",
            "Val Baseline": f"{val_elec_base['mae']:.2f}",
            "Val Model": f"{val_elec_model['mae']:.2f}",
            "Test N": test_energy_size,
        },
        {
            "Target": "Electricity (kWh/yr)",
            "Metric": "RMSE",
            "Test Baseline": f"{base_metrics_test_elec['rmse']:.2f}",
            "Test Model": f"{model_metrics_test_elec['rmse']:.2f}",
            "Val Baseline": f"{val_elec_base['rmse']:.2f}",
            "Val Model": f"{val_elec_model['rmse']:.2f}",
            "Test N": test_energy_size,
        },
        {
            "Target": "Electricity (kWh/yr)",
            "Metric": "R2",
            "Test Baseline": f"{base_metrics_test_elec['r2']:.4f}",
            "Test Model": f"{model_metrics_test_elec['r2']:.4f}",
            "Val Baseline": f"{val_elec_base['r2']:.4f}",
            "Val Model": f"{val_elec_model['r2']:.4f}",
            "Test N": test_energy_size,
        },
        # Gas
        {
            "Target": "Gas (kWh/yr)",
            "Metric": "MAE",
            "Test Baseline": f"{base_metrics_test_gas['mae']:.2f}",
            "Test Model": f"{model_metrics_test_gas['mae']:.2f}",
            "Val Baseline": f"{val_gas_base['mae']:.2f}",
            "Val Model": f"{val_gas_model['mae']:.2f}",
            "Test N": test_energy_size,
        },
        {
            "Target": "Gas (kWh/yr)",
            "Metric": "RMSE",
            "Test Baseline": f"{base_metrics_test_gas['rmse']:.2f}",
            "Test Model": f"{model_metrics_test_gas['rmse']:.2f}",
            "Val Baseline": f"{val_gas_base['rmse']:.2f}",
            "Val Model": f"{val_gas_model['rmse']:.2f}",
            "Test N": test_energy_size,
        },
        {
            "Target": "Gas (kWh/yr)",
            "Metric": "R2",
            "Test Baseline": f"{base_metrics_test_gas['r2']:.4f}",
            "Test Model": f"{model_metrics_test_gas['r2']:.4f}",
            "Val Baseline": f"{val_gas_base['r2']:.4f}",
            "Val Model": f"{val_gas_model['r2']:.4f}",
            "Test N": test_energy_size,
        },
        # Value
        {
            "Target": "Current Value (£)",
            "Metric": "MAE",
            "Test Baseline": f"£{base_metrics_test_val['mae']:,.2f}",
            "Test Model": f"£{model_metrics_test_val['mae']:,.2f}",
            "Val Baseline": f"£{val_val_base['mae']:,.2f}",
            "Val Model": f"£{val_val_model['mae']:,.2f}",
            "Test N": test_val_size,
        },
        {
            "Target": "Current Value (£)",
            "Metric": "RMSE",
            "Test Baseline": f"£{base_metrics_test_val['rmse']:,.2f}",
            "Test Model": f"£{model_metrics_test_val['rmse']:,.2f}",
            "Val Baseline": f"£{val_val_base['rmse']:,.2f}",
            "Val Model": f"£{val_val_model['rmse']:,.2f}",
            "Test N": test_val_size,
        },
        {
            "Target": "Current Value (£)",
            "Metric": "R2",
            "Test Baseline": f"{base_metrics_test_val['r2']:.4f}",
            "Test Model": f"{model_metrics_test_val['r2']:.4f}",
            "Val Baseline": f"{val_val_base['r2']:.4f}",
            "Val Model": f"{val_val_model['r2']:.4f}",
            "Test N": test_val_size,
        },
    ]

    results_df = pd.DataFrame(table_rows)

    print("\n" + "=" * 95)
    print("FINAL TEST SPLIT EVALUATION RESULTS (Test vs Validation)")
    print("=" * 95)
    print(results_df.to_string(index=False))
    print("=" * 95 + "\n")

    # 9. Append to docs/eval_report.md under "Final test results"
    append_final_test_report(eval_report_path, results_df, test_energy_size, test_val_size)

    return {
        "results_table": results_df,
        "electricity": {
            "test_model": model_metrics_test_elec,
            "test_baseline": base_metrics_test_elec,
            "val_model": val_elec_model,
        },
        "gas": {
            "test_model": model_metrics_test_gas,
            "test_baseline": base_metrics_test_gas,
            "val_model": val_gas_model,
        },
        "value": {
            "test_model": model_metrics_test_val,
            "test_baseline": base_metrics_test_val,
            "val_model": val_val_model,
        },
    }


def append_final_test_report(eval_report_path, results_df, test_energy_size, test_val_size):
    """Appends the Final test results section to docs/eval_report.md."""
    md_lines = [
        "| Target | Metric | Test Baseline | Test Model | Val Baseline | Val Model | Test Size (N) |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for _, r in results_df.iterrows():
        md_lines.append(
            f"| **{r['Target']}** | {r['Metric']} | {r['Test Baseline']} | **{r['Test Model']}** | {r['Val Baseline']} | {r['Val Model']} | {r['Test N']} |"
        )
    md_table = "\n".join(md_lines)

    section_content = f"""## Final test results

The saved models were evaluated exactly once on the completely held-out TEST split (energy N = {test_energy_size}, value N = {test_val_size}).
The baseline uses the training-set medians computed during training (not recomputed on test).
Validation metrics are shown alongside to assess generalization consistency.

{md_table}

*Note: Models were strictly evaluated in inference mode without retraining or parameter adjustment. All valuation and savings figures remain indicative estimates, not guarantees.*
"""

    if not os.path.exists(eval_report_path):
        with open(eval_report_path, "w", encoding="utf-8") as f:
            f.write("# Model Evaluation Report\n\n" + section_content)
        return

    with open(eval_report_path, "r", encoding="utf-8") as f:
        existing = f.read()

    marker = "## Final test results"
    if marker in existing:
        idx = existing.find(marker)
        updated = existing[:idx].rstrip() + "\n\n" + section_content
    else:
        updated = existing.rstrip() + "\n\n---\n\n" + section_content

    with open(eval_report_path, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"Appended Final test results to '{eval_report_path}'.")


def main():
    parser = argparse.ArgumentParser(description="Evaluate models on test split once.")
    parser.add_argument("--force", action="store_true", help="Force rerun even if guard file exists.")
    args = parser.parse_args()

    run_final_test(force=args.force)


if __name__ == "__main__":
    main()
