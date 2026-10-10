"""Run batch property analysis on all properties.

Reads data/processed/properties.csv.
Saves comprehensive analysis to outputs/analysis.jsonl.
Saves sorted ranking by improvement_potential_pct to outputs/ranking.csv.
"""

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from engine.pipeline import analyse_property

PROPERTIES_CSV_PATH = Path("data/processed/properties.csv")
OUTPUT_DIR = Path("outputs")
ANALYSIS_JSONL_PATH = OUTPUT_DIR / "analysis.jsonl"
RANKING_CSV_PATH = OUTPUT_DIR / "ranking.csv"


def run_all(
    input_csv: Path = PROPERTIES_CSV_PATH,
    output_dir: Path = OUTPUT_DIR,
) -> List[Dict[str, Any]]:
    """Process all properties from CSV, export analysis.jsonl and ranking.csv."""
    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = output_dir / "analysis.jsonl"
    ranking_path = output_dir / "ranking.csv"

    results: List[Dict[str, Any]] = []

    # Read properties and run pipeline
    with open(input_csv, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            analysis = analyse_property(row)
            results.append(analysis)

    # 1. Save results to analysis.jsonl
    with open(jsonl_path, mode="w", encoding="utf-8") as f_jsonl:
        for res in results:
            f_jsonl.write(json.dumps(res) + "\n")

    # 2. Sort ranking by improvement_potential_pct (highest first, unavailable None at the end)
    def ranking_sort_key(item: Dict[str, Any]) -> tuple:
        val = item.get("improvement_potential_pct")
        # Items with None sort after valid numbers
        if val is None:
            return (1, 0.0)
        return (0, -float(val))

    ranked_items = sorted(results, key=ranking_sort_key)

    # 3. Save ranking to ranking.csv
    ranking_fields = [
        "rank",
        "property_id",
        "improvement_potential_pct",
        "score",
        "classification",
        "elec_saving_kwh",
        "gas_saving_kwh",
        "carbon_saving_kg",
        "value_low",
        "value_high",
    ]

    with open(ranking_path, mode="w", newline="", encoding="utf-8") as f_rank:
        writer = csv.DictWriter(f_rank, fieldnames=ranking_fields)
        writer.writeheader()
        for idx, item in enumerate(ranked_items, start=1):
            pkg = item.get("package") or {}
            val = item.get("value") or {}
            writer.writerow({
                "rank": idx,
                "property_id": item.get("property_id"),
                "improvement_potential_pct": item.get("improvement_potential_pct"),
                "score": item.get("score"),
                "classification": item.get("classification"),
                "elec_saving_kwh": pkg.get("elec_saving_kwh"),
                "gas_saving_kwh": pkg.get("gas_saving_kwh"),
                "carbon_saving_kg": pkg.get("carbon_saving_kg"),
                "value_low": val.get("low"),
                "value_high": val.get("high"),
            })

    return results


if __name__ == "__main__":
    print("Running batch analysis...")
    analysed = run_all()
    print(f"Completed analysis of {len(analysed)} properties.")
    print(f"Results saved to {ANALYSIS_JSONL_PATH} and {RANKING_CSV_PATH}.")
