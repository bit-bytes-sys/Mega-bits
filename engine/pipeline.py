"""Full property energy analysis pipeline.

Combines scoring, flags, retrofit simulation, carbon savings, and property value uplift.
Output matches the schema and keys defined in docs/contract.json.
All constants include ASSUMPTION comments per Rule 6.
"""

import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from engine.carbon import carbon_saving_kg
from engine.retrofits import simulate_retrofits
from engine.score import score_property

try:
    from models.value_api import estimate_value_range
except ImportError:
    try:
        import sys
        _repo_root = str(Path(__file__).resolve().parent.parent)
        if _repo_root not in sys.path:
            sys.path.insert(0, _repo_root)
        from models.value_api import estimate_value_range
    except ImportError:
        estimate_value_range = None

# Default file paths
DEFAULT_UPLIFT_PATH = Path("data/reference/uplift_by_band.csv")

# Rating band ranking from best (A) to worst (G)
RATING_RANKS: Dict[str, int] = {
    "A": 0,
    "B": 1,
    "C": 2,
    "D": 3,
    "E": 4,
    "F": 5,
    "G": 6,
}

# Value uplift band estimation thresholds based on improvement potential %
# 40% or more = 3 bands, 25% to 40% = 2 bands, 10% to 25% = 1 band, below 10% = 0 bands
# ASSUMPTION: EPC band jump estimation rule (capped at band A)
BAND_IMPROVEMENT_HIGH_MIN_PCT = 40.0    # ASSUMPTION: 40% or more improvement potential achieves 3 band jumps
BAND_IMPROVEMENT_MEDIUM_MIN_PCT = 25.0  # ASSUMPTION: 25% to 40% achieves 2 band jumps
BAND_IMPROVEMENT_LOW_MIN_PCT = 10.0     # ASSUMPTION: 10% to 25% achieves 1 band jump

# Flag thresholds for Poor or Very poor homes
FLAG_INTENSITY_THRESHOLD = 40.0  # Intensity subscore below 40
FLAG_INSULATION_THRESHOLD = 40.0  # Insulation subscore below 40
FLAG_HEATING_THRESHOLD = 50.0     # Heating subscore below 50


def _get_val(row: Any, field: str) -> Any:
    """Safely extract field values, converting NaN and empty strings to None."""
    if isinstance(row, dict):
        val = row.get(field)
    elif hasattr(row, "__getitem__"):
        try:
            val = row[field]
        except Exception:
            val = getattr(row, field, None)
    else:
        val = getattr(row, field, None)

    if val is None:
        return None
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return val
    if isinstance(val, str):
        s = val.strip()
        if s.lower() in ("", "nan", "unavailable", "null"):
            return None
        return s
    return val


def _to_float(val: Any) -> Optional[float]:
    """Convert value to float safely, returning None for missing/nan."""
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


def get_default_uplift_path() -> Path:
    """Resolve default uplift file path relative to current dir or repository root."""
    if DEFAULT_UPLIFT_PATH.is_file():
        return DEFAULT_UPLIFT_PATH
    alt_path = Path(__file__).resolve().parent.parent / DEFAULT_UPLIFT_PATH
    if alt_path.is_file():
        return alt_path
    return DEFAULT_UPLIFT_PATH


def load_uplift_by_band(uplift_path: Optional[Union[str, Path]] = None) -> Dict[int, Tuple[float, float]]:
    """Load uplift percentage ranges per band jump from CSV."""
    path = Path(uplift_path) if uplift_path is not None else get_default_uplift_path()
    if not path.is_file():
        raise FileNotFoundError(f"Uplift by band file not found: {path}")

    uplift_data: Dict[int, Tuple[float, float]] = {}
    with open(path, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            band_str = row.get("rating_bands_improved")
            low_str = row.get("uplift_low_pct")
            high_str = row.get("uplift_high_pct")
            if band_str is None or low_str is None or high_str is None:
                continue
            try:
                band = int(float(band_str.strip()))
                low = float(low_str.strip())
                high = float(high_str.strip())
                uplift_data[band] = (low, high)
            except (ValueError, TypeError):
                continue
    return uplift_data


def estimate_band_improvement(
    improvement_pct: Optional[float], current_rating: Optional[str]
) -> Optional[int]:
    """Estimate achievable EPC rating band improvement count.

    Rules:
    - 40 or more = 3 bands (ASSUMPTION)
    - 25 to 40 = 2 bands (ASSUMPTION)
    - 10 to 25 = 1 band (ASSUMPTION)
    - below 10 = 0 bands (ASSUMPTION)
    - never improve above band A (ASSUMPTION)
    """
    if improvement_pct is None:
        return None

    if improvement_pct >= BAND_IMPROVEMENT_HIGH_MIN_PCT:
        bands = 3
    elif improvement_pct >= BAND_IMPROVEMENT_MEDIUM_MIN_PCT:
        bands = 2
    elif improvement_pct >= BAND_IMPROVEMENT_LOW_MIN_PCT:
        bands = 1
    else:
        bands = 0

    if current_rating:
        cleaned_rating = str(current_rating).strip().upper()
        if cleaned_rating in RATING_RANKS:
            max_headroom = RATING_RANKS[cleaned_rating]  # A=0, B=1, C=2, etc.
            bands = min(bands, max_headroom)

    return bands


def analyse_property(
    row: Any, selected_retrofits: Optional[List[str]] = None, uplift_path: Optional[Union[str, Path]] = None
) -> Dict[str, Any]:
    """Perform end-to-end property energy and retrofit analysis.

    Returns a dictionary conforming exactly to docs/contract.json:
    - property_id
    - score
    - classification
    - components
    - flags
    - improvement_potential_pct
    - retrofits
    - package
    - value
    - warnings
    """
    warnings: List[str] = [
        "All savings and value figures are estimates, not guarantees."
    ]

    # 1. Score, classification, and components from engine/score.py
    score_res = score_property(row)
    property_id = score_res.get("property_id")
    score = score_res.get("score")
    classification = score_res.get("classification")
    components = score_res.get("components", [])

    for w in score_res.get("warnings", []):
        if w not in warnings:
            warnings.append(w)

    # 2. Flags: only if the classification is Poor or Very poor
    flags: List[str] = []
    if classification in ("Poor", "Very poor"):
        # Map subscores from components
        comp_scores = {c.get("name"): c.get("subscore") for c in components}

        # High energy use per m2 (intensity sub-score below 40)
        intensity_subscore = comp_scores.get("Energy Intensity")
        if intensity_subscore is not None and intensity_subscore < FLAG_INTENSITY_THRESHOLD:
            flags.append("high energy use per m2")

        # Poor insulation (insulation sub-score below 40)
        insulation_subscore = comp_scores.get("Insulation")
        if insulation_subscore is not None and insulation_subscore < FLAG_INSULATION_THRESHOLD:
            flags.append("poor insulation")

        # Old heating (heating sub-score below 50)
        heating_subscore = comp_scores.get("Heating")
        if heating_subscore is not None and heating_subscore < FLAG_HEATING_THRESHOLD:
            flags.append("old heating")

        # Single glazing
        glazing_val = _get_val(row, "glazing")
        if glazing_val and str(glazing_val).strip().lower() == "single":
            flags.append("single glazing")

        # No renewable generation
        renewable_subscore = comp_scores.get("Renewable")
        if renewable_subscore is not None and renewable_subscore == 0.0:
            flags.append("no renewable generation")

    # 3. Retrofits, package savings and improvement_potential_pct from engine/retrofits.py
    retrofits_res = simulate_retrofits(row, selected_retrofits=selected_retrofits)
    retrofits = retrofits_res.get("retrofits", [])
    package = retrofits_res.get("package", {
        "elec_saving_kwh": 0.0,
        "gas_saving_kwh": 0.0,
        "carbon_saving_kg": 0.0,
    })
    improvement_potential_pct = retrofits_res.get("improvement_potential_pct")

    for w in retrofits_res.get("warnings", []):
        if w not in warnings:
            warnings.append(w)

    # 4. carbon_saving_kg from engine/carbon.py using package savings per fuel
    elec_sav = package.get("elec_saving_kwh", 0.0) or 0.0
    gas_sav = package.get("gas_saving_kwh", 0.0) or 0.0
    try:
        c_saved = carbon_saving_kg(elec_sav, gas_sav)
        package["carbon_saving_kg"] = round(c_saved, 1)
    except Exception as e:
        package["carbon_saving_kg"] = None
        w_msg = f"Carbon saving calculation unavailable: {e}"
        if w_msg not in warnings:
            warnings.append(w_msg)

    # 5. Value range
    value_obj: Optional[Dict[str, Any]] = None
    curr_val = _to_float(_get_val(row, "current_value_estimate"))
    current_rating = _get_val(row, "energy_rating")

    if improvement_potential_pct is None:
        warnings.append("Improvement potential is unavailable; value uplift cannot be estimated.")
    else:
        bands_jump = estimate_band_improvement(improvement_potential_pct, current_rating)

        # Try to use estimate_value_range from models/value_api.py
        model_val = None
        func = estimate_value_range
        if func is None:
            try:
                from models.value_api import estimate_value_range as _func
                func = _func
            except (ImportError, Exception):
                func = None

        if func is not None:
            try:
                res = func(row, bands_improved=bands_jump)
                if isinstance(res, tuple) and len(res) == 2:
                    val_res, model_warnings = res
                else:
                    val_res, model_warnings = res, []

                if model_warnings:
                    for w in model_warnings:
                        if w not in warnings:
                            warnings.append(w)

                if val_res is not None and isinstance(val_res, dict) and "low" in val_res and "high" in val_res:
                    model_val = {
                        "low": val_res["low"],
                        "high": val_res["high"],
                        "label": "Indicative estimate, not a guarantee",
                    }
            except Exception:
                model_val = None

        if model_val is not None:
            value_obj = model_val
        else:
            warnings.append("Value model unavailable, using uplift only")
            if curr_val is None or curr_val <= 0:
                warnings.append("current_value_estimate is missing or invalid; value uplift cannot be estimated.")
            else:
                try:
                    uplift_dict = load_uplift_by_band(uplift_path)
                    if bands_jump in uplift_dict:
                        low_pct, high_pct = uplift_dict[bands_jump]
                        low_val = curr_val * (1.0 + low_pct / 100.0)
                        high_val = curr_val * (1.0 + high_pct / 100.0)
                        value_obj = {
                            "low": round(low_val, 2),
                            "high": round(high_val, 2),
                            "label": "Indicative estimate, not a guarantee",
                        }
                        if value_obj["low"] == value_obj["high"]:
                            warnings.append(
                                "Value uplift is a single average figure from the source, so low and high are the same; treat it as an indicative estimate"
                            )
                    else:
                        value_obj = None
                        warnings.append(
                            f"Value range unavailable: no uplift figure for {bands_jump} bands in the reference file"
                        )
                except Exception as e:
                    value_obj = None
                    warnings.append(f"Uplift reference file unavailable: {e}")

    # Build response conforming exactly to docs/contract.json keys
    return {
        "property_id": property_id,
        "score": score,
        "classification": classification,
        "components": components,
        "flags": flags,
        "improvement_potential_pct": improvement_potential_pct,
        "retrofits": retrofits,
        "package": package,
        "value": value_obj,
        "warnings": warnings,
    }
