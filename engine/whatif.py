"""What-if energy retrofit scenario analysis and package comparison.

Evaluates individual retrofits against sequential retrofit packages to compute
thermodynamic interaction gaps, preventing double-counting of energy savings.
Conforms to docs/RULES.md, docs/schema.md, and docs/contract.json.
"""

import random
from typing import Any, Dict, List, Optional, Union

from engine.pipeline import analyse_property
from engine.retrofits import simulate_retrofits

# Seed random number generator for reproducibility (Rule 5)
random.seed(42)

# Fixed thermodynamic application sequence: fabric insulation first, then controls, heat generation, and microgeneration
# ASSUMPTION: Standard sequential retrofit hierarchy to prevent equipment oversizing
APPLY_ORDER: List[str] = [
    "loft_insulation",
    "double_glazing",
    "smart_thermostat",
    "heat_pump",
    "solar",
]

# Aliases mapping user / display names to canonical retrofit IDs
RETROFIT_ALIASES: Dict[str, str] = {
    "loft": "loft_insulation",
    "loft_insulation": "loft_insulation",
    "loft_insulation_top_up": "loft_insulation",
    "loft insulation": "loft_insulation",
    "loft insulation top up": "loft_insulation",
    "loft insulation top-up": "loft_insulation",
    "glazing": "double_glazing",
    "double_glazing": "double_glazing",
    "double glazing": "double_glazing",
    "windows": "double_glazing",
    "thermostat": "smart_thermostat",
    "smart_thermostat": "smart_thermostat",
    "smart thermostat": "smart_thermostat",
    "smart_controls": "smart_thermostat",
    "smart controls": "smart_thermostat",
    "heat_pump": "heat_pump",
    "heat pump": "heat_pump",
    "air_source_heat_pump": "heat_pump",
    "air source heat pump": "heat_pump",
    "ashp": "heat_pump",
    "solar": "solar",
    "solar_pv": "solar",
    "solar pv": "solar",
    "solar_panels": "solar",
    "solar panels": "solar",
}


class FuelDict(dict):
    """Dictionary supporting both full metric names and short fuel keys."""

    def __getitem__(self, key: Any) -> Any:
        if key == "gas" and "gas" not in self and "gas_saving_kwh" in self:
            return self["gas_saving_kwh"]
        if key == "elec" and "elec" not in self and "elec_saving_kwh" in self:
            return self["elec_saving_kwh"]
        if key == "carbon" and "carbon" not in self and "carbon_saving_kg" in self:
            return self["carbon_saving_kg"]
        return super().__getitem__(key)

    def get(self, key: Any, default: Any = None) -> Any:
        if key == "gas" and "gas" not in self and "gas_saving_kwh" in self:
            return self["gas_saving_kwh"]
        if key == "elec" and "elec" not in self and "elec_saving_kwh" in self:
            return self["elec_saving_kwh"]
        if key == "carbon" and "carbon" not in self and "carbon_saving_kg" in self:
            return self["carbon_saving_kg"]
        return super().get(key, default)


class AnalysisResultDict(dict):
    """Result of analyse_property, allowing direct access to package savings if queried."""

    def __getitem__(self, key: Any) -> Any:
        if key in ("gas_saving_kwh", "elec_saving_kwh", "carbon_saving_kg", "gas", "elec", "carbon") and key not in self:
            pkg = self.get("package")
            if isinstance(pkg, dict):
                if key in pkg:
                    return pkg[key]
                if key == "gas" and "gas_saving_kwh" in pkg:
                    return pkg["gas_saving_kwh"]
                if key == "elec" and "elec_saving_kwh" in pkg:
                    return pkg["elec_saving_kwh"]
                if key == "carbon" and "carbon_saving_kg" in pkg:
                    return pkg["carbon_saving_kg"]
        return super().__getitem__(key)

    def get(self, key: Any, default: Any = None) -> Any:
        if key in ("gas_saving_kwh", "elec_saving_kwh", "carbon_saving_kg", "gas", "elec", "carbon") and key not in self:
            pkg = self.get("package")
            if isinstance(pkg, dict):
                if key in pkg:
                    return pkg[key]
                if key == "gas" and "gas_saving_kwh" in pkg:
                    return pkg["gas_saving_kwh"]
                if key == "elec" and "elec_saving_kwh" in pkg:
                    return pkg["elec_saving_kwh"]
                if key == "carbon" and "carbon_saving_kg" in pkg:
                    return pkg["carbon_saving_kg"]
        return super().get(key, default)


class SingleRetrofitsDict(dict):
    """Dictionary mapping retrofit identifiers to their individual savings."""

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        clean = str(key).strip().lower().replace("-", "_")
        clean_no_und = clean.replace("_", " ")
        if clean in self:
            return super().__getitem__(clean)
        # Try finding by alias or display name
        for k, v in self.items():
            if k == clean or k == clean_no_und:
                return v
            if isinstance(v, dict) and (v.get("name") == key or str(v.get("name")).lower() == str(key).lower()):
                return v
        return super().__getitem__(key)


def normalize_retrofit_id(r: str) -> Optional[str]:
    """Normalize any retrofit string identifier or display name to canonical ID."""
    clean = str(r).strip().lower().replace("-", "_")
    clean_no_und = clean.replace("_", " ")
    if clean in RETROFIT_ALIASES:
        return RETROFIT_ALIASES[clean]
    if clean_no_und in RETROFIT_ALIASES:
        return RETROFIT_ALIASES[clean_no_und]
    if clean.startswith("solar") or "solar" in clean:
        return "solar"
    if clean.startswith("loft") or "loft" in clean:
        return "loft_insulation"
    if clean.startswith("glaz") or "glazing" in clean or "window" in clean:
        return "double_glazing"
    if clean.startswith("thermostat") or "thermostat" in clean or "smart" in clean:
        return "smart_thermostat"
    if clean.startswith("heat_pump") or "heat pump" in clean_no_und or "ashp" in clean:
        return "heat_pump"
    if clean in APPLY_ORDER:
        return clean
    return None


def compare_packages(
    row: Any, selected_retrofits: Optional[Union[List[str], set, tuple]] = None
) -> Dict[str, Any]:
    """Compare individual retrofit savings against combined sequential package savings.

    Args:
        row: Property record (dict, Series, or object) matching schema.
        selected_retrofits: List of retrofit identifiers to evaluate.

    Returns:
        Dictionary containing:
        - single: for each selected retrofit alone, elec_saving_kwh, gas_saving_kwh and carbon_saving_kg
        - package: result of analyse_property(row, selected_retrofits)
        - sum_of_singles: plain sum of single savings, per fuel
        - interaction_gap: sum_of_singles minus package savings, per fuel
        - warnings: collection of model notices and warnings
    """
    # 3) If selected_retrofits is empty, return baseline with warning "No retrofit selected"
    if not selected_retrofits:
        pkg_res = AnalysisResultDict(analyse_property(row, selected_retrofits=[]))
        warnings_list = list(pkg_res.get("warnings", []))
        if "No retrofit selected" not in warnings_list:
            warnings_list.append("No retrofit selected")
        pkg_res["warnings"] = warnings_list

        zero_fuels = FuelDict({
            "elec_saving_kwh": 0.0,
            "gas_saving_kwh": 0.0,
            "carbon_saving_kg": 0.0,
        })
        return {
            "single": SingleRetrofitsDict(),
            "package": pkg_res,
            "sum_of_singles": FuelDict(zero_fuels),
            "interaction_gap": FuelDict(zero_fuels),
            "warnings": warnings_list,
        }

    # Normalize selected retrofits and deduplicate
    normalized_selected = set()
    for item in selected_retrofits:
        norm = normalize_retrofit_id(str(item))
        if norm:
            normalized_selected.add(norm)
        else:
            # Preserve raw identifier so simulate_retrofits can issue unrecognized warning
            cleaned_raw = str(item).strip().lower().replace(" ", "_").replace("-", "_")
            normalized_selected.add(cleaned_raw)

    # 2) Keep the apply order fixed no matter in which order the user selects them
    ordered_selected: List[str] = [r for r in APPLY_ORDER if r in normalized_selected]
    # Retain any non-canonical items to let simulation engine handle warnings
    for r in normalized_selected:
        if r not in ordered_selected:
            ordered_selected.append(r)

    # 1) Calculate 'single' for each selected retrofit alone
    single = SingleRetrofitsDict()
    for r in ordered_selected:
        if r not in APPLY_ORDER:
            continue
        sim_single = simulate_retrofits(row, selected_retrofits=[r])
        # If feasible, retrofits list has 1 item; if infeasible, it is empty and skipped
        if sim_single.get("retrofits"):
            applied = sim_single["retrofits"][0]
            pkg_single = sim_single.get("package", {})
            elec_sav = round(float(applied.get("elec_saving_kwh", 0.0) or 0.0), 1)
            gas_sav = round(float(applied.get("gas_saving_kwh", 0.0) or 0.0), 1)
            carbon_sav = round(float(pkg_single.get("carbon_saving_kg", 0.0) or 0.0), 1)

            single[r] = FuelDict({
                "name": applied.get("name"),
                "elec_saving_kwh": elec_sav,
                "gas_saving_kwh": gas_sav,
                "carbon_saving_kg": carbon_sav,
            })

    # Full package result from analyse_property using ordered selected retrofits
    pkg_res = AnalysisResultDict(analyse_property(row, selected_retrofits=ordered_selected))

    # Package savings per fuel
    pkg_pkg = pkg_res.get("package", {}) or {}
    pkg_elec = round(float(pkg_pkg.get("elec_saving_kwh", 0.0) or 0.0), 1)
    pkg_gas = round(float(pkg_pkg.get("gas_saving_kwh", 0.0) or 0.0), 1)
    pkg_carbon = round(float(pkg_pkg.get("carbon_saving_kg", 0.0) or 0.0), 1)

    # Plain sum of singles per fuel
    sum_elec = round(sum(item["elec_saving_kwh"] for item in single.values()), 1)
    sum_gas = round(sum(item["gas_saving_kwh"] for item in single.values()), 1)
    sum_carbon = round(sum(item["carbon_saving_kg"] for item in single.values()), 1)

    sum_of_singles = FuelDict({
        "elec_saving_kwh": sum_elec,
        "gas_saving_kwh": sum_gas,
        "carbon_saving_kg": sum_carbon,
    })

    # Interaction gap: sum_of_singles minus package savings, per fuel
    gap_elec = round(sum_elec - pkg_elec, 1)
    gap_gas = round(sum_gas - pkg_gas, 1)
    gap_carbon = round(sum_carbon - pkg_carbon, 1)

    interaction_gap = FuelDict({
        "elec_saving_kwh": gap_elec,
        "gas_saving_kwh": gap_gas,
        "carbon_saving_kg": gap_carbon,
    })

    return {
        "single": single,
        "package": pkg_res,
        "sum_of_singles": sum_of_singles,
        "interaction_gap": interaction_gap,
        "warnings": list(pkg_res.get("warnings", [])),
    }
