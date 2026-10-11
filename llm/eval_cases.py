"""Evaluation case generator for LLM explanation benchmarking.

Picks 20 representative homes across specific operational regimes:
- 6 normal homes
- 3 homes with missing energy data (months_available below 9)
- 3 heat pump homes
- 3 homes with an unsuitable roof
- 2 homes with zero or missing baseline energy (copied row with modified values)
- 3 homes in the Good or Highly efficient class

Outputs conforming JSON objects to llm/eval_cases.json with case_type labels.
Conforms to docs/contract.json, docs/schema.md, and docs/RULES.md (seed 42).
"""

import json
import random
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd

from engine.pipeline import analyse_property

# Rule 5: Seed random number generator for reproducibility
SEED = 42
random.seed(SEED)

DATA_PATH = Path("data/processed/properties.csv")
OUTPUT_PATH = Path("llm/eval_cases.json")


def generate_eval_cases() -> List[Dict[str, Any]]:
    """Generate 20 evaluation cases from properties.csv across 6 specified categories."""
    if not DATA_PATH.is_file():
        alt_path = Path(__file__).resolve().parent.parent / DATA_PATH
        if alt_path.is_file():
            df = pd.read_csv(alt_path)
        else:
            raise FileNotFoundError(f"Could not find properties dataset at {DATA_PATH}")
    else:
        df = pd.read_csv(DATA_PATH)

    rng = random.Random(SEED)
    selected_ids = set()
    cases: List[Dict[str, Any]] = []

    # 1. 3 homes with missing energy data (months_available below 9)
    pool_missing = df[df["months_available"] < 9].to_dict(orient="records")
    picked_missing = rng.sample(pool_missing, 3)
    for row in picked_missing:
        selected_ids.add(row["property_id"])
        analysis = analyse_property(row)
        analysis["case_type"] = "missing_energy_data"
        cases.append(analysis)

    # 2. 3 heat pump homes (already using heat pump heating)
    pool_hp = df[
        (df["heating_type"] == "heat_pump")
        & (df["months_available"] >= 9)
        & (~df["property_id"].isin(selected_ids))
    ].to_dict(orient="records")
    picked_hp = rng.sample(pool_hp, 3)
    for row in picked_hp:
        selected_ids.add(row["property_id"])
        analysis = analyse_property(row)
        analysis["case_type"] = "heat_pump"
        cases.append(analysis)

    # 3. 3 homes with an unsuitable roof
    pool_roof = df[
        (df["roof_suitable_for_solar"] == "no")
        & (df["months_available"] >= 9)
        & (df["heating_type"] != "heat_pump")
        & (~df["property_id"].isin(selected_ids))
    ].to_dict(orient="records")
    picked_roof = rng.sample(pool_roof, 3)
    for row in picked_roof:
        selected_ids.add(row["property_id"])
        analysis = analyse_property(row)
        analysis["case_type"] = "unsuitable_roof"
        cases.append(analysis)

    # 4. 3 homes in the Good or Highly efficient class
    pool_good_candidates = df[
        (df["months_available"] >= 9)
        & (~df["property_id"].isin(selected_ids))
    ].to_dict(orient="records")
    
    good_homes = []
    for row in pool_good_candidates:
        test_analysis = analyse_property(row)
        cls_name = test_analysis.get("classification")
        if cls_name in ("Good", "Highly efficient"):
            good_homes.append((row, test_analysis))
            if len(good_homes) >= 20:
                break
    
    picked_good = rng.sample(good_homes, 3)
    for row, analysis in picked_good:
        selected_ids.add(row["property_id"])
        analysis["case_type"] = "good_or_highly_efficient"
        cases.append(analysis)

    # 5. 6 normal homes (gas heated, complete data, not highly efficient)
    pool_normal = df[
        (df["months_available"] >= 9)
        & (df["heating_type"].isin(["gas_boiler_old", "gas_boiler_modern"]))
        & (df["roof_suitable_for_solar"] == "yes")
        & (~df["property_id"].isin(selected_ids))
    ].to_dict(orient="records")
    
    normal_candidates = []
    for row in pool_normal:
        test_res = analyse_property(row)
        if test_res.get("classification") not in ("Good", "Highly efficient") and test_res.get("score") is not None:
            normal_candidates.append(row)
            if len(normal_candidates) >= 30:
                break
                
    picked_normal = rng.sample(normal_candidates, 6)
    for row in picked_normal:
        selected_ids.add(row["property_id"])
        analysis = analyse_property(row)
        analysis["case_type"] = "normal"
        cases.append(analysis)

    # 6. 2 homes with zero or missing baseline energy (copy a row and set the values)
    # Pick candidate base rows to copy
    copy_pool = [r for r in normal_candidates if r["property_id"] not in selected_ids]
    base_rows = rng.sample(copy_pool, 2)

    # 6a. Zero baseline energy
    zero_row = dict(base_rows[0])
    zero_row["property_id"] = f"{zero_row['property_id']}_ZERO_ENERGY"
    zero_row["annual_electricity_kwh"] = 0.0
    zero_row["annual_gas_kwh"] = 0.0
    zero_analysis = analyse_property(zero_row)
    zero_analysis["case_type"] = "zero_or_missing_energy"
    cases.append(zero_analysis)

    # 6b. Missing baseline energy
    missing_row = dict(base_rows[1])
    missing_row["property_id"] = f"{missing_row['property_id']}_MISSING_ENERGY"
    missing_row["annual_electricity_kwh"] = None
    missing_row["annual_gas_kwh"] = None
    missing_analysis = analyse_property(missing_row)
    missing_analysis["case_type"] = "zero_or_missing_energy"
    cases.append(missing_analysis)

    return cases


def main() -> None:
    cases = generate_eval_cases()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(cases, f, indent=2)
    print(f"Saved {len(cases)} evaluation cases to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
