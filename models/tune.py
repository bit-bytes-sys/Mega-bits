"""Hyperparameter tuning for energy and property valuation regression models.

Compares exactly 3 hyperparameter settings per target (gas, electricity, value).
Trains strictly on the TRAIN split only and evaluates on the VALIDATION split only by MAE.
Saves best settings to models/saved/best_params.json.
Follows docs/RULES.md (Rule 5 seed 42, Rule 6 explicit attribution, Rule 7 split discipline).
"""

import json
import os
import sys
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

# Exactly 3 hyperparameter configurations to compare per target
# ASSUMPTION: 3 tree complexity configurations (num_leaves and n_estimators for LightGBM;
# max_depth and n_estimators for RandomForest fallback).
LIGHTGBM_CONFIGS = [
    {"num_leaves": 15, "n_estimators": 50},
    {"num_leaves": 31, "n_estimators": 100},
    {"num_leaves": 63, "n_estimators": 200},
]

RANDOMFOREST_CONFIGS = [
    {"max_depth": 5, "n_estimators": 50},
    {"max_depth": 10, "n_estimators": 100},
    {"max_depth": 20, "n_estimators": 200},
]


def load_datasets(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
):
    """Loads properties and split partitions, preparing clean feature sets."""
    props_df = pd.read_csv(properties_path)
    split_df = pd.read_csv(split_path)
    merged_df = props_df.merge(split_df, on=["property_id", "customer_id"], how="inner")

    # Energy dataset: drop homes where annual energy target is missing
    missing_energy = (
        merged_df["annual_electricity_kwh"].isna()
        | merged_df["annual_gas_kwh"].isna()
    )
    energy_df = merged_df[~missing_energy].copy()

    # Value dataset: drop homes where current_value_estimate is missing
    missing_value = merged_df["current_value_estimate"].isna()
    value_df = merged_df[~missing_value].copy()

    # Impute missing categorical survey fields per Rule 4
    for col in CATEGORICAL_COLUMNS:
        energy_df[col] = energy_df[col].fillna("unavailable").astype("category")
        value_df[col] = value_df[col].fillna("unavailable").astype("category")

    return energy_df, value_df


def run_tuning(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
    output_params_path="models/saved/best_params.json",
    eval_report_path="docs/eval_report.md",
):
    """Tunes hyperparameters for electricity, gas, and value targets."""
    energy_df, value_df = load_datasets(properties_path, split_path)

    # Train / Validation splits only (test split completely untouched)
    e_train = energy_df[energy_df["split"] == "train"].copy()
    e_val = energy_df[energy_df["split"] == "validation"].copy()

    v_train = value_df[value_df["split"] == "train"].copy()
    v_val = value_df[value_df["split"] == "validation"].copy()

    # Determine model framework
    is_lgb = False
    try:
        import lightgbm as lgb
        is_lgb = True
        model_type = "LightGBM"
        configs = LIGHTGBM_CONFIGS
    except ImportError:
        from sklearn.ensemble import RandomForestRegressor
        is_lgb = False
        model_type = "RandomForest"
        configs = RANDOMFOREST_CONFIGS
        for col in CATEGORICAL_COLUMNS:
            e_train[col] = e_train[col].cat.codes
            e_val[col] = e_val[col].cat.codes
            v_train[col] = v_train[col].cat.codes
            v_val[col] = v_val[col].cat.codes

    print(f"Running light tuning with {model_type} (3 settings per target)...")

    targets = [
        {
            "name": "electricity",
            "label": "Electricity (kWh/yr)",
            "train_df": e_train,
            "val_df": e_val,
            "target_col": "annual_electricity_kwh",
            "is_currency": False,
        },
        {
            "name": "gas",
            "label": "Gas (kWh/yr)",
            "train_df": e_train,
            "val_df": e_val,
            "target_col": "annual_gas_kwh",
            "is_currency": False,
        },
        {
            "name": "value",
            "label": "Current Value (£)",
            "train_df": v_train,
            "val_df": v_val,
            "target_col": "current_value_estimate",
            "is_currency": True,
        },
    ]

    all_results = []
    best_params = {}

    for tgt in targets:
        best_mae = float("inf")
        best_cfg = None

        X_tr = tgt["train_df"][FEATURE_COLUMNS]
        y_tr = tgt["train_df"][tgt["target_col"]]

        X_va = tgt["val_df"][FEATURE_COLUMNS]
        y_va = tgt["val_df"][tgt["target_col"]]

        for i, cfg in enumerate(configs, start=1):
            if is_lgb:
                model = lgb.LGBMRegressor(random_state=RANDOM_SEED, verbosity=-1, **cfg)
            else:
                model = RandomForestRegressor(random_state=RANDOM_SEED, **cfg)

            model.fit(X_tr, y_tr)
            preds = model.predict(X_va)

            mae = float(mean_absolute_error(y_va, preds))
            rmse = float(np.sqrt(mean_squared_error(y_va, preds)))
            r2 = float(r2_score(y_va, preds))

            cfg_str = ", ".join(f"{k}={v}" for k, v in cfg.items())

            if mae < best_mae:
                best_mae = mae
                best_cfg = cfg

            all_results.append({
                "target_name": tgt["name"],
                "target_label": tgt["label"],
                "setting_idx": f"Setting {i}",
                "params_dict": cfg,
                "params_str": cfg_str,
                "val_mae": mae,
                "val_rmse": rmse,
                "val_r2": r2,
                "is_currency": tgt["is_currency"],
            })

        best_params[tgt["name"]] = best_cfg

    # Mark best setting for each target
    for row in all_results:
        row["is_best"] = (row["params_dict"] == best_params[row["target_name"]])

    # Save best settings to models/saved/best_params.json
    os.makedirs(os.path.dirname(output_params_path), exist_ok=True)
    with open(output_params_path, "w", encoding="utf-8") as f:
        json.dump(best_params, f, indent=2)

    print(f"\nBest parameters saved to '{output_params_path}':")
    print(json.dumps(best_params, indent=2))

    # Print table with one row per setting
    table_rows = []
    for r in all_results:
        if r["is_currency"]:
            mae_str = f"£{r['val_mae']:,.2f}"
            rmse_str = f"£{r['val_rmse']:,.2f}"
        else:
            mae_str = f"{r['val_mae']:.2f}"
            rmse_str = f"{r['val_rmse']:.2f}"

        selection_str = "**Best**" if r["is_best"] else ""
        table_rows.append({
            "Target": r["target_label"],
            "Setting": r["setting_idx"],
            "Hyperparameters": r["params_str"],
            "Validation MAE": mae_str,
            "Validation RMSE": rmse_str,
            "Validation R2": f"{r['val_r2']:.4f}",
            "Selection": selection_str,
        })

    summary_df = pd.DataFrame(table_rows)
    print("\n" + "=" * 90)
    print("HYPERPARAMETER TUNING RESULTS (Validation Split Only)")
    print("=" * 90)
    print(summary_df.to_string(index=False))
    print("=" * 90 + "\n")

    # Update docs/eval_report.md under Light tuning section
    update_eval_report_tuning(eval_report_path, summary_df, model_type)

    return best_params, summary_df


def update_eval_report_tuning(eval_report_path, summary_df, model_type):
    """Appends or updates the Light tuning section in docs/eval_report.md."""
    md_table_lines = [
        "| Target | Setting | Hyperparameters | Validation MAE | Validation RMSE | Validation R² | Selection |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for _, r in summary_df.iterrows():
        md_table_lines.append(
            f"| **{r['Target']}** | {r['Setting']} | `{r['Hyperparameters']}` | {r['Validation MAE']} | {r['Validation RMSE']} | {r['Validation R2']} | {r['Selection']} |"
        )
    md_table = "\n".join(md_table_lines)

    tuning_section = f"""## Light tuning

We compared exactly 3 hyperparameter settings per target ({model_type}) to balance model capacity and generalization.
The settings were chosen on validation only (trained strictly on the train split, scored on the held-out validation split by MAE; the test split remained completely untouched).

{md_table}

The best setting per target was saved to `models/saved/best_params.json` and used to retrain the final production models.
"""

    if not os.path.exists(eval_report_path):
        with open(eval_report_path, "w", encoding="utf-8") as f:
            f.write("# Model Evaluation Report\n\n" + tuning_section)
        return

    with open(eval_report_path, "r", encoding="utf-8") as f:
        content = f.read()

    marker = "## Light tuning"
    if marker in content:
        idx = content.find(marker)
        # Find next section or end of string
        next_sec = content.find("\n## ", idx + len(marker))
        if next_sec != -1:
            updated = content[:idx].rstrip() + "\n\n" + tuning_section + "\n" + content[next_sec:].lstrip()
        else:
            updated = content[:idx].rstrip() + "\n\n" + tuning_section
    else:
        updated = content.rstrip() + "\n\n---\n\n" + tuning_section

    with open(eval_report_path, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"Updated '{eval_report_path}' with Light tuning section.")


def main():
    run_tuning()


if __name__ == "__main__":
    main()
