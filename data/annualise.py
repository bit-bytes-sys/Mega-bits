"""Module for annualising monthly energy consumption meter readings."""

# Minimum months required to extrapolate annual figures (docs/RULES.md rule 4)
MIN_MONTHS_REQUIRED = 9  # ASSUMPTION: extrapolation threshold from prompt


def annualise(monthly_values):
    """Annualise energy readings by scaling available months to a 12-month estimate.

    Formula: (sum(present_months) / count(present_months)) * 12
    If fewer than 9 months are present, returns None.
    Missing months are omitted, never treated as zero.
    """
    if monthly_values is None:
        return None

    # Filter out None to extract present months; never treat missing month as zero
    present = [v for v in monthly_values if v is not None]

    if len(present) < MIN_MONTHS_REQUIRED:
        return None

    return (sum(present) / len(present)) * 12.0
