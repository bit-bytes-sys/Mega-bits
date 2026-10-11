"""Energy efficiency retrofit simulation engine.

Simulates sequential application of energy retrofits, accounting for thermodynamic
interactions between fabric improvements, heating systems, and on-site generation.
Adheres to Rule 2 (energy savings signs), Rule 4 (missing data), and Rule 10 (estimates).
"""

import math
from typing import Any, Dict, List, Optional, Tuple

from engine.assumptions import (
    BOILER_EFFICIENCY,
    DOUBLE_GLAZING_HEATING_CUT,
    HEAT_PUMP_COP,
    LOFT_INSULATION_HEATING_CUT,
    SMART_THERMOSTAT_HEATING_CUT,
    SOLAR_SELF_USE_SHARE,
    SOLAR_YIELD_KWH_PER_KWP,
    SPACE_HEATING_SHARE_OF_GAS,
    SUITABILITY_HIGH_THRESHOLD_PCT,
    SUITABILITY_MEDIUM_THRESHOLD_PCT,
    calculate_default_solar_size_kwp,
)


def _get_val(row: Any, field: str) -> Any:
    """Helper to safely extract field values from dict, Series, or object."""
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
    """Safely convert value to float, returning None for missing/nan."""
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


def _classify_suitability(pct_saved: float, is_heat_pump: bool, wall_insulation: Optional[str]) -> Tuple[str, str]:
    """Determine retrofit suitability rating (High, Medium, Low) and note any wall insulation penalty."""
    note = ""
    if pct_saved >= SUITABILITY_HIGH_THRESHOLD_PCT:
        level = "High"
    elif pct_saved >= SUITABILITY_MEDIUM_THRESHOLD_PCT:
        level = "Medium"
    else:
        level = "Low"

    # Heat pump suitability penalty if walls are uninsulated
    if is_heat_pump and wall_insulation == "none":
        if level == "High":
            level = "Medium"
        elif level == "Medium":
            level = "Low"
        note = "; suitability lowered to " + level + " because wall insulation is none"

    return level, note


def simulate_retrofits(
    row: Any, selected_retrofits: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Simulate energy retrofits sequentially for a property.

    Args:
        row: Property record (dict, Series, or object) with schema attributes.
        selected_retrofits: Optional list of retrofit identifiers to apply.
            Options: 'loft_insulation', 'double_glazing', 'smart_thermostat',
                     'heat_pump', 'solar'.

    Returns:
        Dictionary conforming to docs/contract.json containing:
        - retrofits: list of applied retrofit objects with savings and suitability
        - package: combined savings (elec_saving_kwh, gas_saving_kwh, carbon_saving_kg)
        - improvement_potential_pct: percentage of baseline total energy saved
        - warnings: list of assumptions, estimates, and data notices
    """
    warnings: List[str] = [
        "All savings and value figures are estimates, not guarantees."  # Rule 10
    ]

    raw_elec = _to_float(_get_val(row, "annual_electricity_kwh"))
    raw_gas = _to_float(_get_val(row, "annual_gas_kwh"))

    # If either annual value is missing, return no retrofits
    if raw_elec is None or raw_gas is None:
        warnings.append(
            "Not enough energy data to simulate retrofits; annual consumption figures are missing."
        )
        return {
            "retrofits": [],
            "package": {
                "elec_saving_kwh": 0.0,
                "gas_saving_kwh": 0.0,
                "carbon_saving_kg": 0.0,
            },
            "improvement_potential_pct": None,
            "warnings": warnings,
        }

    baseline_elec = float(raw_elec)
    baseline_gas = float(raw_gas)
    baseline_total = baseline_elec + baseline_gas

    floor_area_m2 = _to_float(_get_val(row, "floor_area_m2")) or 100.0

    raw_loft = _get_val(row, "loft_insulation")
    loft_insulation = str(raw_loft).strip().lower() if raw_loft else None

    raw_wall = _get_val(row, "wall_insulation")
    wall_insulation = str(raw_wall).strip().lower() if raw_wall else None

    raw_glazing = _get_val(row, "glazing")
    glazing = str(raw_glazing).strip().lower() if raw_glazing else None

    raw_controls = _get_val(row, "smart_controls")
    smart_controls = str(raw_controls).strip().lower() if raw_controls else None

    raw_heating = _get_val(row, "heating_type")
    heating_type = str(raw_heating).strip().lower() if raw_heating else None

    raw_solar_roof = _get_val(row, "roof_suitable_for_solar")
    roof_suitable = str(raw_solar_roof).strip().lower() in ("yes", "true", "1") if raw_solar_roof is not None else False

    solar_kwp = _to_float(_get_val(row, "solar_kwp")) or 0.0

    # Add warnings for missing retrofit feature inputs per Rule 4
    if loft_insulation is None:
        warnings.append("Loft insulation data missing; loft insulation retrofit not assessed.")
    if glazing is None:
        warnings.append("Glazing data missing; double glazing retrofit not assessed.")
    if smart_controls is None:
        warnings.append("Smart controls data missing; smart thermostat retrofit not assessed.")
    if heating_type is None:
        warnings.append("Heating type data missing; heat pump retrofit not assessed.")
    if raw_solar_roof is None:
        warnings.append("Roof solar suitability data missing; solar PV retrofit not assessed.")

    # Feasibility checks for each retrofit
    feasibility: Dict[str, Tuple[bool, str]] = {
        "loft_insulation": (
            loft_insulation in ("none", "partial") if loft_insulation is not None else False,
            f"Existing loft insulation is {loft_insulation}; top-up is only feasible for none or partial insulation."
            if loft_insulation is not None
            else "Loft insulation data missing; loft insulation retrofit not assessed.",
        ),
        "double_glazing": (
            glazing == "single" if glazing is not None else False,
            f"Current glazing is {glazing}; double glazing retrofit is only feasible for single glazing."
            if glazing is not None
            else "Glazing data missing; double glazing retrofit not assessed.",
        ),
        "smart_thermostat": (
            smart_controls == "none" if smart_controls is not None else False,
            f"Smart heating controls already present ({smart_controls}); thermostat upgrade is only feasible for 'none'."
            if smart_controls is not None
            else "Smart controls data missing; smart thermostat retrofit not assessed.",
        ),
        "heat_pump": (
            heating_type in ("gas_boiler_old", "gas_boiler_modern") if heating_type is not None else False,
            f"Version 1 only supports gas-heated homes (current heating: {heating_type})."
            if heating_type is not None
            else "Heating type data missing; heat pump retrofit not assessed.",
        ),
        "solar": (
            roof_suitable and solar_kwp <= 0.0 if raw_solar_roof is not None else False,
            "Roof solar suitability data missing; solar PV retrofit not assessed."
            if raw_solar_roof is None
            else (
                "Solar PV is not feasible: roof is unsuitable or solar panels are already installed."
                if not roof_suitable
                else "Solar PV is not feasible: property already has solar panels installed."
            ),
        ),
    }

    # Normalize selected retrofits if specified
    allowed_ids = ["loft_insulation", "double_glazing", "smart_thermostat", "heat_pump", "solar"]
    if selected_retrofits is not None:
        normalized_selected = set()
        for r in selected_retrofits:
            clean = str(r).strip().lower().replace(" ", "_").replace("-", "_")
            if clean in ("loft", "loft_insulation", "loft_insulation_top_up") or "loft" in clean:
                normalized_selected.add("loft_insulation")
            elif clean in ("glazing", "double_glazing", "windows") or "glazing" in clean or "window" in clean:
                normalized_selected.add("double_glazing")
            elif clean in ("thermostat", "smart_thermostat", "smart_controls") or "thermostat" in clean or "smart" in clean:
                normalized_selected.add("smart_thermostat")
            elif clean in ("heat_pump", "air_source_heat_pump", "ashp") or "heat_pump" in clean or "heat pump" in str(r).lower() or "ashp" in clean:
                normalized_selected.add("heat_pump")
            elif clean in ("solar", "solar_pv", "solar_panels") or "solar" in clean:
                normalized_selected.add("solar")
            elif clean in allowed_ids:
                normalized_selected.add(clean)
            else:
                warnings.append(f"Unrecognized selected retrofit '{r}' ignored.")

        # Check if selected retrofits are feasible; if not, add warning
        for sel in normalized_selected:
            if sel in feasibility and not feasibility[sel][0]:
                disp_name = sel.replace("_", " ")
                msg = f"Selected retrofit '{disp_name}' is not feasible for this home: {feasibility[sel][1]}"
                if msg not in warnings:
                    warnings.append(msg)
    else:
        normalized_selected = set(allowed_ids)

    # Initial energy state
    current_elec = baseline_elec
    heating_gas = baseline_gas * SPACE_HEATING_SHARE_OF_GAS
    other_gas = baseline_gas * (1.0 - SPACE_HEATING_SHARE_OF_GAS)

    applied_retrofits: List[Dict[str, Any]] = []

    # Sequential execution order: loft_insulation, double_glazing, smart_thermostat, heat_pump, solar
    # 1. Loft Insulation
    if "loft_insulation" in normalized_selected and feasibility["loft_insulation"][0]:
        cut = LOFT_INSULATION_HEATING_CUT.get(loft_insulation, 0.15)
        gas_saved = heating_gas * cut
        heating_gas -= gas_saved
        elec_saved = 0.0

        net_saved = gas_saved + elec_saved
        pct_saved = (net_saved / baseline_total * 100.0) if baseline_total > 0 else 0.0
        suitability, _ = _classify_suitability(pct_saved, False, wall_insulation)

        applied_retrofits.append({
            "name": "Loft Insulation Top-up",
            "suitability": suitability,
            "reason": f"Existing loft insulation is {loft_insulation}; topping up reduces space heat loss by {cut*100:.0f}%.",
            "elec_saving_kwh": round(elec_saved, 1),
            "gas_saving_kwh": round(gas_saved, 1),
        })

    # 2. Double Glazing
    if "double_glazing" in normalized_selected and feasibility["double_glazing"][0]:
        cut = DOUBLE_GLAZING_HEATING_CUT
        gas_saved = heating_gas * cut
        heating_gas -= gas_saved
        elec_saved = 0.0

        net_saved = gas_saved + elec_saved
        pct_saved = (net_saved / baseline_total * 100.0) if baseline_total > 0 else 0.0
        suitability, _ = _classify_suitability(pct_saved, False, wall_insulation)

        applied_retrofits.append({
            "name": "Double Glazing",
            "suitability": suitability,
            "reason": "Existing windows are single glazed; double glazing reduces window heat conduction.",
            "elec_saving_kwh": round(elec_saved, 1),
            "gas_saving_kwh": round(gas_saved, 1),
        })

    # 3. Smart Thermostat
    if "smart_thermostat" in normalized_selected and feasibility["smart_thermostat"][0]:
        cut = SMART_THERMOSTAT_HEATING_CUT
        gas_saved = heating_gas * cut
        heating_gas -= gas_saved
        elec_saved = 0.0

        net_saved = gas_saved + elec_saved
        pct_saved = (net_saved / baseline_total * 100.0) if baseline_total > 0 else 0.0
        suitability, _ = _classify_suitability(pct_saved, False, wall_insulation)

        applied_retrofits.append({
            "name": "Smart Thermostat",
            "suitability": suitability,
            "reason": "Home lacks smart controls; installing a smart thermostat optimizes heating schedules and temperature.",
            "elec_saving_kwh": round(elec_saved, 1),
            "gas_saving_kwh": round(gas_saved, 1),
        })

    # 4. Air Source Heat Pump
    if "heat_pump" in normalized_selected and feasibility["heat_pump"][0]:
        boiler_eff = BOILER_EFFICIENCY.get(heating_type, 0.75)
        added_elec = (heating_gas * boiler_eff) / HEAT_PUMP_COP
        gas_saved = heating_gas
        elec_saved = -added_elec  # Rule 2: negative saving means home uses more electricity

        # Update energy states
        heating_gas = 0.0
        current_elec += added_elec

        net_saved = gas_saved + elec_saved
        pct_saved = (net_saved / baseline_total * 100.0) if baseline_total > 0 else 0.0
        suitability, wall_note = _classify_suitability(pct_saved, True, wall_insulation)

        boiler_desc = "ageing gas boiler" if heating_type == "gas_boiler_old" else "modern gas boiler"
        reason = (
            f"Replaces {boiler_desc} with an efficient heat pump (COP {HEAT_PUMP_COP}); "
            f"eliminates space heating gas while increasing electricity demand{wall_note}."
        )

        applied_retrofits.append({
            "name": "Air Source Heat Pump",
            "suitability": suitability,
            "reason": reason,
            "elec_saving_kwh": round(elec_saved, 1),
            "gas_saving_kwh": round(gas_saved, 1),
        })

    # 5. Solar PV
    if "solar" in normalized_selected and feasibility["solar"][0]:
        solar_size = calculate_default_solar_size_kwp(floor_area_m2)
        annual_gen = solar_size * SOLAR_YIELD_KWH_PER_KWP * SOLAR_SELF_USE_SHARE
        elec_saved = min(current_elec, annual_gen)
        gas_saved = 0.0

        current_elec -= elec_saved

        net_saved = elec_saved + gas_saved
        pct_saved = (net_saved / baseline_total * 100.0) if baseline_total > 0 else 0.0
        suitability, _ = _classify_suitability(pct_saved, False, wall_insulation)

        applied_retrofits.append({
            "name": f"Solar PV ({solar_size:.1f} kWp)",
            "suitability": suitability,
            "reason": (
                f"Roof is suitable for solar with no existing panels; installing {solar_size:.1f} kWp "
                f"system generates ~{solar_size * SOLAR_YIELD_KWH_PER_KWP:.0f} kWh/year with {SOLAR_SELF_USE_SHARE*100:.0f}% self-consumed."
            ),
            "elec_saving_kwh": round(elec_saved, 1),
            "gas_saving_kwh": round(gas_saved, 1),
        })

    # Package totals = baseline minus final state
    package_elec = round(baseline_elec - current_elec, 1)
    package_gas = round(baseline_gas - (heating_gas + other_gas), 1)

    # Calculate carbon saving if carbon module is available
    carbon_saved = 0.0
    try:
        from engine.carbon import carbon_saving_kg
        carbon_saved = round(carbon_saving_kg(package_elec, package_gas), 1)
    except Exception:
        carbon_saved = 0.0

    package = {
        "elec_saving_kwh": package_elec,
        "gas_saving_kwh": package_gas,
        "carbon_saving_kg": carbon_saved,
    }

    # Improvement potential %
    final_total = current_elec + heating_gas + other_gas
    if baseline_total > 0:
        improvement_potential_pct = round(100.0 * (baseline_total - final_total) / baseline_total, 1)
    else:
        improvement_potential_pct = None
        warnings.append("Baseline energy consumption is zero; improvement potential unavailable.")

    return {
        "retrofits": applied_retrofits,
        "package": package,
        "improvement_potential_pct": improvement_potential_pct,
        "warnings": warnings,
    }
