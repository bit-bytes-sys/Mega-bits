"""Generate evaluation plots on the validation split.

Evaluates saved models strictly on the VALIDATION split only.
Creates four publication-grade report figures in docs/figures/:
1. Predicted vs actual for current_value_estimate (with diagonal y = x).
2. Predicted vs actual for annual_gas_kwh (with diagonal y = x).
3. MAE by property_type for gas (kWh) and value (GBP) in side-by-side panels.
4. Top 10 feature importances for the property value model.

Follows docs/RULES.md (seed 42, strict split boundaries, explicit attribution, estimates not guarantees).
"""

import os
import sys

# Use Agg backend for non-interactive headless image generation (no display window)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
import joblib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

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


def make_plots(
    properties_path="data/processed/properties.csv",
    split_path="data/processed/split.csv",
    saved_dir="models/saved",
    output_dir="docs/figures",
):
    """Generates evaluation plots on the validation split."""
    os.makedirs(output_dir, exist_ok=True)

    # 1. Load data
    props_df = pd.read_csv(properties_path)
    split_df = pd.read_csv(split_path)
    merged_df = props_df.merge(split_df, on=["property_id", "customer_id"], how="inner")

    # STRICT SPLIT BOUNDARY: Select the VALIDATION split only
    val_merged_df = merged_df[merged_df["split"] == "validation"].copy()

    # 2. Load saved models
    gas_model_path = os.path.join(saved_dir, "gas_model.joblib")
    val_model_path = os.path.join(saved_dir, "value_model.joblib")

    model_gas = joblib.load(gas_model_path)
    model_value = joblib.load(val_model_path)

    # 3. Preprocess validation datasets identically to training pipelines
    # Energy: drop missing annual consumption
    missing_energy = (
        val_merged_df["annual_electricity_kwh"].isna()
        | val_merged_df["annual_gas_kwh"].isna()
    )
    val_energy = val_merged_df[~missing_energy].copy()

    # Value: drop missing current_value_estimate
    missing_value = val_merged_df["current_value_estimate"].isna()
    val_value = val_merged_df[~missing_value].copy()

    for col in CATEGORICAL_COLUMNS:
        val_energy[col] = val_energy[col].fillna("unavailable").astype("category")
        val_value[col] = val_value[col].fillna("unavailable").astype("category")

    # Generate predictions
    val_energy["pred_gas"] = model_gas.predict(val_energy[FEATURE_COLUMNS])
    val_energy["err_gas"] = (val_energy["annual_gas_kwh"] - val_energy["pred_gas"]).abs()

    val_value["pred_value"] = model_value.predict(val_value[FEATURE_COLUMNS])
    val_value["err_value"] = (val_value["current_value_estimate"] - val_value["pred_value"]).abs()

    print(f"Validation homes for Energy (Gas): {len(val_energy)}")
    print(f"Validation homes for Value:        {len(val_value)}")

    created_files = []

    # -------------------------------------------------------------
    # Plot 1: Predicted vs actual for current_value_estimate
    # -------------------------------------------------------------
    y_actual_val = val_value["current_value_estimate"].values
    y_pred_val = val_value["pred_value"].values

    min_val = 0
    max_val = max(y_actual_val.max(), y_pred_val.max()) * 1.05

    fig, ax = plt.subplots(figsize=(8, 7), dpi=150)
    ax.scatter(y_actual_val, y_pred_val, alpha=0.6, edgecolors="none", s=25, color="#1f77b4", label="Validation homes (N = 230)")
    ax.plot([min_val, max_val], [min_val, max_val], "--", color="black", linewidth=1.5, label="y = x (ideal)")
    ax.set_xlim(min_val, max_val)
    ax.set_ylim(min_val, max_val)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Predicted vs Actual Property Value on Validation Set (Synthetic Data)", fontsize=11, pad=10, color="black")
    ax.set_xlabel("Actual value (GBP)", fontsize=10, color="black")
    ax.set_ylabel("Predicted value (GBP)", fontsize=10, color="black")
    currency_formatter = ticker.FuncFormatter(lambda x, pos: f"£{int(x):,}")
    ax.xaxis.set_major_formatter(currency_formatter)
    ax.yaxis.set_major_formatter(currency_formatter)
    ax.tick_params(colors="black")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper left", frameon=True, fontsize=9)
    plt.tight_layout()

    out_plot1 = os.path.join(output_dir, "value_pred_vs_actual.png")
    fig.savefig(out_plot1)
    plt.close(fig)
    created_files.append(out_plot1)

    # -------------------------------------------------------------
    # Plot 2: Predicted vs actual for annual_gas_kwh
    # -------------------------------------------------------------
    y_actual_gas = val_energy["annual_gas_kwh"].values
    y_pred_gas = val_energy["pred_gas"].values

    min_gas = 0
    max_gas = max(y_actual_gas.max(), y_pred_gas.max()) * 1.05

    fig, ax = plt.subplots(figsize=(8, 7), dpi=150)
    ax.scatter(y_actual_gas, y_pred_gas, alpha=0.6, edgecolors="none", s=25, color="#1f77b4", label="Validation homes (N = 228)")
    ax.plot([min_gas, max_gas], [min_gas, max_gas], "--", color="black", linewidth=1.5, label="y = x (ideal)")
    ax.set_xlim(min_gas, max_gas)
    ax.set_ylim(min_gas, max_gas)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Predicted vs Actual Annual Gas Consumption on Validation Set (Synthetic Data)", fontsize=11, pad=10, color="black")
    ax.set_xlabel("Actual gas use (kWh per year)", fontsize=10, color="black")
    ax.set_ylabel("Predicted gas use (kWh per year)", fontsize=10, color="black")
    ax.tick_params(colors="black")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper left", frameon=True, fontsize=9)
    plt.tight_layout()

    out_plot2 = os.path.join(output_dir, "gas_pred_vs_actual.png")
    fig.savefig(out_plot2)
    plt.close(fig)
    created_files.append(out_plot2)

    # -------------------------------------------------------------
    # Plot 3: MAE by property_type for gas and value (side-by-side)
    # -------------------------------------------------------------
    property_types = ["flat", "terraced", "semi", "detached"]
    gas_maes = [float(val_energy[val_energy["property_type"] == pt]["err_gas"].mean()) for pt in property_types]
    val_maes = [float(val_value[val_value["property_type"] == pt]["err_value"].mean()) for pt in property_types]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.5, 4.5), dpi=150)

    # Panel 1: Gas MAE
    bars1 = ax1.bar(property_types, gas_maes, color="#1f77b4", width=0.55)
    ax1.set_title("Gas Consumption MAE by Property Type\n(Synthetic Data)", fontsize=10, color="black")
    ax1.set_xlabel("Property type", fontsize=9, color="black")
    ax1.set_ylabel("MAE (kWh per year)", fontsize=9, color="black")
    ax1.tick_params(colors="black")
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    for bar in bars1:
        yval = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2.0, yval + 15, f"{yval:.1f}", ha="center", va="bottom", fontsize=8, color="black")
    ax1.set_ylim(0, max(gas_maes) * 1.15)

    # Panel 2: Value MAE (blue shade, no orange)
    bars2 = ax2.bar(property_types, val_maes, color="#4a90e2", width=0.55)
    ax2.set_title("Property Value MAE by Property Type\n(Synthetic Data)", fontsize=10, color="black")
    ax2.set_xlabel("Property type", fontsize=9, color="black")
    ax2.set_ylabel("MAE (GBP)", fontsize=9, color="black")
    ax2.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f"£{int(x):,}"))
    ax2.tick_params(colors="black")
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    for bar in bars2:
        yval = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2.0, yval + 300, f"£{yval:,.0f}", ha="center", va="bottom", fontsize=8, color="black")
    ax2.set_ylim(0, max(val_maes) * 1.15)

    fig.suptitle("Model MAE by Property Type on Validation Set (Synthetic Data)", fontsize=11, color="black")
    plt.tight_layout()

    out_plot3 = os.path.join(output_dir, "mae_by_property_type.png")
    fig.savefig(out_plot3)
    plt.close(fig)
    created_files.append(out_plot3)

    # -------------------------------------------------------------
    # Plot 4: Top 10 feature importances for value model
    # -------------------------------------------------------------
    importances = pd.Series(model_value.feature_importances_, index=FEATURE_COLUMNS).sort_values(ascending=False).head(10)
    # Reverse order for horizontal bar chart so highest importance appears at the top
    rev_importances = importances.iloc[::-1]

    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    bars = ax.barh(rev_importances.index, rev_importances.values, color="#1f77b4", height=0.6)
    ax.set_title("Top 10 Feature Importances for Value Model (Synthetic Data)", fontsize=11, pad=10, color="black")
    ax.set_xlabel("Importance (split count)", fontsize=10, color="black")
    ax.set_ylabel("Feature", fontsize=10, color="black")
    ax.tick_params(colors="black")
    ax.grid(axis="x", linestyle=":", alpha=0.5)
    for bar in bars:
        width = bar.get_width()
        ax.text(width + 40, bar.get_y() + bar.get_height() / 2.0, f"{int(width):,}", ha="left", va="center", fontsize=8, color="black")
    ax.set_xlim(0, max(rev_importances.values) * 1.12)
    plt.tight_layout()

    out_plot4 = os.path.join(output_dir, "value_feature_importances.png")
    fig.savefig(out_plot4)
    plt.close(fig)
    created_files.append(out_plot4)

    # -------------------------------------------------------------
    # Print summary of created files and sizes
    # -------------------------------------------------------------
    print("\nCreated Plot Files:")
    print("-" * 65)
    for fpath in created_files:
        size_bytes = os.path.getsize(fpath)
        size_kb = size_bytes / 1024.0
        print(f"File: {fpath:<40} Size: {size_bytes:>7} bytes ({size_kb:>6.1f} KB)")
    print("-" * 65)

    return created_files


def main():
    make_plots()


if __name__ == "__main__":
    main()
