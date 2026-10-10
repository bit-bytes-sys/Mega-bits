"""Energy retrofit parameters and assumptions.

Every constant contains a comment specifying ASSUMPTION or source attribution
in accordance with Rule 6 in docs/RULES.md.
"""

# Space heating share of domestic gas consumption
SPACE_HEATING_SHARE_OF_GAS = 0.75  # ASSUMPTION: 75% of gas is space heating, remainder is water & cooking

# Space heating reduction from adding / topping up loft insulation
LOFT_INSULATION_HEATING_CUT = {
    "none": 0.15,     # ASSUMPTION: 15% reduction (brief specifies 12 to 18 percent for uninsulated)
    "partial": 0.08,  # ASSUMPTION: 8% reduction for topping up partial loft insulation
}

# Space heating reduction from upgrading single to double glazing
DOUBLE_GLAZING_HEATING_CUT = 0.10  # ASSUMPTION: 10% reduction (brief specifies 8 to 12 percent, only for single glazing)

# Space heating reduction from installing smart thermostat
SMART_THERMOSTAT_HEATING_CUT = 0.075  # ASSUMPTION: 7.5% reduction (brief specifies 5 to 10 percent)

# Seasonal efficiencies of existing gas heating boilers
BOILER_EFFICIENCY = {
    "gas_boiler_old": 0.75,     # ASSUMPTION: ~75% seasonal efficiency for older non-condensing gas boilers
    "gas_boiler_modern": 0.90,  # ASSUMPTION: ~90% seasonal efficiency for modern condensing gas boilers
}

# Heat pump Seasonal Coefficient of Performance (heat output / electricity input)
HEAT_PUMP_COP = 2.8  # ASSUMPTION, source needed: Average UK domestic air-source heat pump seasonal COP

# Solar PV parameters
SOLAR_YIELD_KWH_PER_KWP = 850.0  # ASSUMPTION: UK average annual electricity generation per kWp (kWh/kWp)
SOLAR_SELF_USE_SHARE = 0.40      # ASSUMPTION: 40% of generated solar electricity is self-consumed directly on-site
DEFAULT_SOLAR_MAX_KWP = 4.0      # ASSUMPTION: Default maximum residential solar PV system size in kWp
DEFAULT_SOLAR_AREA_DIVISOR = 25.0  # ASSUMPTION: Area benchmark divisor for residential solar sizing


def calculate_default_solar_size_kwp(floor_area_m2: float) -> float:
    """Calculate default solar capacity: min(4, floor_area_m2 / 25)."""
    if floor_area_m2 is None or floor_area_m2 <= 0:
        return DEFAULT_SOLAR_MAX_KWP
    return min(DEFAULT_SOLAR_MAX_KWP, float(floor_area_m2) / DEFAULT_SOLAR_AREA_DIVISOR)


# Suitability classification thresholds based on % of total baseline energy saved
SUITABILITY_HIGH_THRESHOLD_PCT = 10.0    # ASSUMPTION: Saves 10% or more of baseline energy
SUITABILITY_MEDIUM_THRESHOLD_PCT = 4.0   # ASSUMPTION: Saves 4% to 10% of baseline energy
