"""Property energy scoring engine.

Calculates rule-based energy efficiency score, classification, and component breakdown.
All numeric parameters are defined as constants with ASSUMPTION comments.
"""

import math
from typing import Any, Dict, List, Optional

# Random seed for reproducibility (Rule 5)
RANDOM_SEED = 42  # ASSUMPTION

# Component Weights (Sum to 1.0)
WEIGHT_ENERGY_EFFICIENCY = 0.25  # ASSUMPTION
WEIGHT_ENERGY_INTENSITY = 0.20  # ASSUMPTION
WEIGHT_INSULATION = 0.15  # ASSUMPTION
WEIGHT_HEATING = 0.15  # ASSUMPTION
WEIGHT_GLAZING = 0.10  # ASSUMPTION
WEIGHT_RENEWABLE = 0.10  # ASSUMPTION
WEIGHT_SMART_CONTROLS = 0.05  # ASSUMPTION

# Energy Efficiency EPC Sub-scores (0 to 100)
ENERGY_RATING_SCORES = {
    "A": 100.0,  # ASSUMPTION
    "B": 85.0,   # ASSUMPTION
    "C": 70.0,   # ASSUMPTION
    "D": 58.0,   # ASSUMPTION
    "E": 45.0,   # ASSUMPTION
    "F": 30.0,   # ASSUMPTION
    "G": 15.0,   # ASSUMPTION
}

# Energy Intensity Parameters (kWh/m2/year)
INTENSITY_LOW_THRESHOLD = 80.0    # ASSUMPTION (score 100 if x <= 80)
INTENSITY_HIGH_THRESHOLD = 450.0  # ASSUMPTION (score 0 if x >= 450)
INTENSITY_MAX_SCORE = 100.0       # ASSUMPTION
INTENSITY_MIN_SCORE = 0.0         # ASSUMPTION

# Insulation Sub-scores (0 to 100)
INSULATION_SCORES = {
    "none": 20.0,     # ASSUMPTION
    "partial": 55.0,  # ASSUMPTION
    "good": 95.0,     # ASSUMPTION
}

# Heating System Sub-scores (0 to 100)
HEATING_SCORES = {
    "heat_pump": 95.0,          # ASSUMPTION
    "gas_boiler_modern": 65.0,  # ASSUMPTION
    "electric": 45.0,           # ASSUMPTION
    "gas_boiler_old": 40.0,     # ASSUMPTION
    "oil": 25.0,                # ASSUMPTION
}

# Glazing Sub-scores (0 to 100)
GLAZING_SCORES = {
    "single": 30.0,  # ASSUMPTION
    "double": 70.0,  # ASSUMPTION
    "triple": 95.0,  # ASSUMPTION
}

# Renewable Energy Parameters
RENEWABLE_AREA_DIVISOR = 25.0  # ASSUMPTION (floor_area_m2 / 25)
RENEWABLE_MIN_SCORE = 30.0     # ASSUMPTION (minimum floor score if solar installed)
RENEWABLE_MAX_SCORE = 100.0    # ASSUMPTION
RENEWABLE_ZERO_SCORE = 0.0     # ASSUMPTION (score if solar_kwp is 0)

# Smart Controls Sub-scores (0 to 100)
SMART_CONTROLS_SCORES = {
    "none": 0.0,        # ASSUMPTION
    "thermostat": 60.0, # ASSUMPTION
    "full": 100.0,      # ASSUMPTION
}

# Final Score Classification Thresholds
CLASS_HIGHLY_EFFICIENT_MIN = 80  # ASSUMPTION
CLASS_GOOD_MIN = 65              # ASSUMPTION
CLASS_MODERATE_MIN = 50          # ASSUMPTION
CLASS_POOR_MIN = 30              # ASSUMPTION
CLASS_VERY_POOR_MIN = 0          # ASSUMPTION


def calculate_energy_efficiency(energy_rating: Optional[str]) -> Optional[float]:
    """Calculate sub-score for energy efficiency rating (A-G)."""
    if energy_rating is None:
        return None
    cleaned = str(energy_rating).strip().upper()
    return ENERGY_RATING_SCORES.get(cleaned)


def calculate_energy_intensity(
    annual_electricity_kwh: Optional[float],
    annual_gas_kwh: Optional[float],
    floor_area_m2: Optional[float],
) -> Optional[float]:
    """Calculate sub-score for energy intensity per m2.

    Returns None if either annual value or floor area is missing.
    """
    if annual_electricity_kwh is None or annual_gas_kwh is None or floor_area_m2 is None:
        return None
    try:
        elec = float(annual_electricity_kwh)
        gas = float(annual_gas_kwh)
        area = float(floor_area_m2)
    except (ValueError, TypeError):
        return None

    if math.isnan(elec) or math.isnan(gas) or math.isnan(area):
        return None
    if area <= 0:
        return None

    intensity = (elec + gas) / area
    if intensity <= INTENSITY_LOW_THRESHOLD:
        return INTENSITY_MAX_SCORE
    if intensity >= INTENSITY_HIGH_THRESHOLD:
        return INTENSITY_MIN_SCORE

    slope = (INTENSITY_MIN_SCORE - INTENSITY_MAX_SCORE) / (
        INTENSITY_HIGH_THRESHOLD - INTENSITY_LOW_THRESHOLD
    )
    return INTENSITY_MAX_SCORE + slope * (intensity - INTENSITY_LOW_THRESHOLD)


def calculate_insulation(
    loft_insulation: Optional[str], wall_insulation: Optional[str]
) -> Optional[float]:
    """Calculate sub-score for insulation (average of loft and wall)."""
    if loft_insulation is None or wall_insulation is None:
        return None
    loft_key = str(loft_insulation).strip().lower()
    wall_key = str(wall_insulation).strip().lower()

    if loft_key not in INSULATION_SCORES or wall_key not in INSULATION_SCORES:
        return None

    return (INSULATION_SCORES[loft_key] + INSULATION_SCORES[wall_key]) / 2.0


def calculate_heating(heating_type: Optional[str]) -> Optional[float]:
    """Calculate sub-score for primary heating system type."""
    if heating_type is None:
        return None
    key = str(heating_type).strip().lower()
    return HEATING_SCORES.get(key)


def calculate_glazing(glazing: Optional[str]) -> Optional[float]:
    """Calculate sub-score for glazing type."""
    if glazing is None:
        return None
    key = str(glazing).strip().lower()
    return GLAZING_SCORES.get(key)


def calculate_renewable(
    solar_kwp: Optional[float], floor_area_m2: Optional[float]
) -> Optional[float]:
    """Calculate sub-score for renewable solar PV capacity."""
    if solar_kwp is None or floor_area_m2 is None:
        return None
    try:
        kwp = float(solar_kwp)
        area = float(floor_area_m2)
    except (ValueError, TypeError):
        return None

    if math.isnan(kwp) or math.isnan(area):
        return None
    if area <= 0:
        return None
    if kwp <= 0:
        return RENEWABLE_ZERO_SCORE

    benchmark_area = area / RENEWABLE_AREA_DIVISOR
    score = (kwp / benchmark_area) * 100.0
    return max(RENEWABLE_MIN_SCORE, min(RENEWABLE_MAX_SCORE, score))


def calculate_smart_controls(smart_controls: Optional[str]) -> Optional[float]:
    """Calculate sub-score for smart heating controls."""
    if smart_controls is None:
        return None
    key = str(smart_controls).strip().lower()
    return SMART_CONTROLS_SCORES.get(key)


def classify_score(score: Optional[int]) -> Optional[str]:
    """Classify a rounded whole-number score into efficiency bands."""
    if score is None:
        return "unavailable"
    if score >= CLASS_HIGHLY_EFFICIENT_MIN:
        return "Highly efficient"
    if score >= CLASS_GOOD_MIN:
        return "Good"
    if score >= CLASS_MODERATE_MIN:
        return "Moderate"
    if score >= CLASS_POOR_MIN:
        return "Poor"
    if score >= CLASS_VERY_POOR_MIN:
        return "Very poor"
    return "unavailable"


class ScoreResult(dict):
    """Dictionary output matching docs/contract.json that also supports tuple unpacking."""

    def __iter__(self):
        yield self.get("score")
        yield self.get("classification")
        yield self.get("components")


def score_property(row: Any) -> ScoreResult:
    """Calculate overall energy score, classification, and component breakdown.

    Matches the contract structure in docs/contract.json.
    Missing data is never treated as zero (Rule 4).
    """

    def _get(field: str) -> Any:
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
        # Handle nan or missing indicators
        if isinstance(val, (float, int)):
            if math.isnan(val):
                return None
        # Note: 'none' is a valid category in schema.md (insulation, smart_controls)
        if isinstance(val, str) and val.strip().lower() in ("", "nan", "unavailable", "null"):
            return None
        return val

    def _to_float(val: Any) -> Optional[float]:
        if val is None:
            return None
        if isinstance(val, (int, float)):
            if math.isnan(val) or math.isinf(val):
                return None
            return float(val)
        if isinstance(val, str):
            s = val.strip()
            if s.lower() in ("", "nan", "unavailable", "null"):
                return None
            try:
                f = float(s)
                return None if (math.isnan(f) or math.isinf(f)) else f
            except (ValueError, TypeError):
                return None
        return None

    warnings: List[str] = []

    # 1. Energy Efficiency
    ee_subscore = calculate_energy_efficiency(_get("energy_rating"))
    if ee_subscore is None:
        warnings.append("Energy rating is missing or invalid; component unavailable.")

    # 2. Energy Intensity
    elec = _to_float(_get("annual_electricity_kwh"))
    gas = _to_float(_get("annual_gas_kwh"))
    area = _to_float(_get("floor_area_m2"))
    ei_subscore = calculate_energy_intensity(elec, gas, area)
    if ei_subscore is None:
        warnings.append("Annual energy values or floor area missing; energy intensity unavailable.")

    # 3. Insulation
    ins_subscore = calculate_insulation(_get("loft_insulation"), _get("wall_insulation"))
    if ins_subscore is None:
        warnings.append("Loft or wall insulation details missing; insulation component unavailable.")

    # 4. Heating
    heat_subscore = calculate_heating(_get("heating_type"))
    if heat_subscore is None:
        warnings.append("Heating type missing or invalid; heating component unavailable.")

    # 5. Glazing
    glaze_subscore = calculate_glazing(_get("glazing"))
    if glaze_subscore is None:
        warnings.append("Glazing type missing or invalid; glazing component unavailable.")

    # 6. Renewable
    solar = _to_float(_get("solar_kwp"))
    ren_subscore = calculate_renewable(solar, area)
    if ren_subscore is None:
        warnings.append("Solar kWp or floor area missing; renewable component unavailable.")

    # 7. Smart Controls
    sc_subscore = calculate_smart_controls(_get("smart_controls"))
    if sc_subscore is None:
        warnings.append("Smart controls missing or invalid; controls component unavailable.")

    components = [
        {
            "name": "Energy Efficiency",
            "weight": WEIGHT_ENERGY_EFFICIENCY,
            "subscore": round(ee_subscore, 2) if ee_subscore is not None else None,
            "contribution": round(WEIGHT_ENERGY_EFFICIENCY * ee_subscore, 2)
            if ee_subscore is not None
            else None,
        },
        {
            "name": "Energy Intensity",
            "weight": WEIGHT_ENERGY_INTENSITY,
            "subscore": round(ei_subscore, 2) if ei_subscore is not None else None,
            "contribution": round(WEIGHT_ENERGY_INTENSITY * ei_subscore, 2)
            if ei_subscore is not None
            else None,
        },
        {
            "name": "Insulation",
            "weight": WEIGHT_INSULATION,
            "subscore": round(ins_subscore, 2) if ins_subscore is not None else None,
            "contribution": round(WEIGHT_INSULATION * ins_subscore, 2)
            if ins_subscore is not None
            else None,
        },
        {
            "name": "Heating",
            "weight": WEIGHT_HEATING,
            "subscore": round(heat_subscore, 2) if heat_subscore is not None else None,
            "contribution": round(WEIGHT_HEATING * heat_subscore, 2)
            if heat_subscore is not None
            else None,
        },
        {
            "name": "Glazing",
            "weight": WEIGHT_GLAZING,
            "subscore": round(glaze_subscore, 2) if glaze_subscore is not None else None,
            "contribution": round(WEIGHT_GLAZING * glaze_subscore, 2)
            if glaze_subscore is not None
            else None,
        },
        {
            "name": "Renewable",
            "weight": WEIGHT_RENEWABLE,
            "subscore": round(ren_subscore, 2) if ren_subscore is not None else None,
            "contribution": round(WEIGHT_RENEWABLE * ren_subscore, 2)
            if ren_subscore is not None
            else None,
        },
        {
            "name": "Smart Controls",
            "weight": WEIGHT_SMART_CONTROLS,
            "subscore": round(sc_subscore, 2) if sc_subscore is not None else None,
            "contribution": round(WEIGHT_SMART_CONTROLS * sc_subscore, 2)
            if sc_subscore is not None
            else None,
        },
    ]

    # Calculate final score if all component sub-scores are available
    all_available = all(c["subscore"] is not None for c in components)
    if all_available:
        weighted_sum = sum(c["contribution"] for c in components)
        score = int(math.floor(weighted_sum + 0.5))
        score = max(0, min(100, score))
        classification = classify_score(score)
    else:
        score = None
        classification = "unavailable"
        warnings.append("Final score unavailable due to missing component data.")

    result_dict: Dict[str, Any] = {
        "property_id": _get("property_id"),
        "score": score,
        "classification": classification,
        "components": components,
        "warnings": warnings,
    }

    return ScoreResult(result_dict)
