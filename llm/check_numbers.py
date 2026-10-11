"""Number verification utility for energy explanation texts.

Checks that all numbers appearing in an AI-generated or template explanation
are grounded in the calculation results JSON.
"""

import json
import math
import re
from typing import Any, List, Set, Union

NUMBER_PATTERN = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def _is_whole_between_0_and_10(val: float) -> bool:
    """Return True if the number is a whole integer between 0 and 10 inclusive."""
    return val.is_integer() and 0.0 <= val <= 10.0


def _extract_numbers_from_json(data: Any) -> Set[float]:
    """Recursively extract all numeric values and numbers inside string fields from JSON."""
    numbers: Set[float] = set()

    def _traverse(obj: Any) -> None:
        if isinstance(obj, bool):
            # Booleans are subclasses of int in Python; ignore them
            return
        if isinstance(obj, (int, float)):
            numbers.add(float(obj))
        elif isinstance(obj, str):
            for match in NUMBER_PATTERN.finditer(obj):
                clean_str = match.group(0).replace(",", "")
                try:
                    numbers.add(float(clean_str))
                except ValueError:
                    pass
        elif isinstance(obj, dict):
            for val in obj.values():
                _traverse(val)
        elif isinstance(obj, (list, tuple, set)):
            for item in obj:
                _traverse(item)

    _traverse(data)
    return numbers


def check_numbers(
    explanation_text: str, result_json: Union[dict, str]
) -> List[Union[int, float]]:
    """Find every number in explanation_text and check that it appears in result_json.

    Allows rounding to the same precision as written in the text.
    Ignores whole numbers from 0 to 10 inclusive.
    Returns the list of numbers that are NOT supported by result_json.
    """
    if not explanation_text:
        return []

    if isinstance(result_json, str):
        try:
            result_json = json.loads(result_json)
        except Exception:
            result_json = {}

    json_numbers = _extract_numbers_from_json(result_json)

    unsupported: List[Union[int, float]] = []

    for match in NUMBER_PATTERN.finditer(explanation_text):
        raw_match = match.group(0)
        clean_match = raw_match.replace(",", "")
        try:
            val = float(clean_match)
        except ValueError:
            continue

        # Ignore whole numbers from 0 to 10
        if _is_whole_between_0_and_10(val):
            continue

        # Determine precision from the textual representation
        if "." in clean_match:
            precision = len(clean_match.split(".")[1])
        else:
            precision = 0

        # Check if val matches any candidate from JSON
        matched = False
        tolerance = 0.5 * (10 ** -precision) + 1e-9

        for j_num in json_numbers:
            # Check candidate values: original, absolute, and negated
            candidates = (j_num, abs(j_num), -abs(j_num))
            for cand in candidates:
                if math.isclose(val, cand, rel_tol=1e-7, abs_tol=1e-7):
                    matched = True
                    break
                if abs(val - cand) <= tolerance:
                    matched = True
                    break
            if matched:
                break

        if not matched:
            result_val: Union[int, float] = int(val) if val.is_integer() else val
            if result_val not in unsupported:
                unsupported.append(result_val)

    return unsupported
