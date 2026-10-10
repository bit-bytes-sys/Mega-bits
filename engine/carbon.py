"""Carbon emissions calculation engine.

Reads emission factors from data/reference/emission_factors.csv.
Calculates carbon savings in kg CO2e for electricity and gas energy interventions.
"""

import csv
from pathlib import Path
from typing import Dict, Optional, Union

# Default emission factors file path
DEFAULT_FACTORS_PATH = Path("data/reference/emission_factors.csv")


def get_default_factors_path() -> Path:
    """Resolve default factors file relative to current directory or project root."""
    if DEFAULT_FACTORS_PATH.is_file():
        return DEFAULT_FACTORS_PATH
    # Fallback relative to repository root based on engine/ location
    alt_path = Path(__file__).resolve().parent.parent / DEFAULT_FACTORS_PATH
    if alt_path.is_file():
        return alt_path
    return DEFAULT_FACTORS_PATH


def load_emission_factors(
    factors_path: Optional[Union[str, Path]] = None,
) -> Dict[str, float]:
    """Load emission factors from CSV file.

    Columns expected: fuel, kg_co2e_per_kwh, source, year
    Raises FileNotFoundError if file is missing.
    Raises ValueError if required factors are missing or invalid.
    """
    path = Path(factors_path) if factors_path is not None else get_default_factors_path()
    if not path.is_file():
        raise FileNotFoundError(f"Emission factors file not found: {path}")

    factors: Dict[str, float] = {}
    with open(path, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "fuel" not in reader.fieldnames or "kg_co2e_per_kwh" not in reader.fieldnames:
            raise ValueError(f"Invalid emission factors CSV header in {path}: {reader.fieldnames}")

        for row in reader:
            fuel = row.get("fuel")
            val_str = row.get("kg_co2e_per_kwh")
            if not fuel or val_str is None or val_str.strip() == "":
                continue
            fuel_key = fuel.strip().lower()
            try:
                val = float(val_str.strip())
            except (ValueError, TypeError) as e:
                raise ValueError(
                    f"Invalid numeric emission factor for fuel '{fuel}' in {path}: {val_str}"
                ) from e
            factors[fuel_key] = val

    # Verify required fuel factors exist
    required_fuels = ["electricity", "gas"]
    missing = [f for f in required_fuels if f not in factors]
    if missing:
        raise ValueError(
            f"Missing required emission factor(s) {missing} in {path}"
        )

    return factors


def carbon_saving_kg(
    elec_saving_kwh: float,
    gas_saving_kwh: float,
    factors_path: Optional[Union[str, Path]] = None,
) -> float:
    """Calculate net carbon savings in kg CO2e from electricity and gas savings.

    A positive saving gives a positive carbon reduction.
    A negative electricity saving pulls the total down.
    Returns: elec_saving_kwh * electricity factor + gas_saving_kwh * gas factor.
    """
    factors = load_emission_factors(factors_path)
    elec_factor = factors["electricity"]
    gas_factor = factors["gas"]

    elec_saving = float(elec_saving_kwh)
    gas_saving = float(gas_saving_kwh)

    return (elec_saving * elec_factor) + (gas_saving * gas_factor)
