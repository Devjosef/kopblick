from collections.abc import Mapping
from math import isfinite
from typing import Any


BOUNDARIES: dict[str, tuple[float, float]] = {
    "price": (500_000.0, 50_000_000.0),
    "monthly_fee": (500.0, 50_000.0),
    "monthly_gross_income": (10_000.0, 500_000.0),
    "current_interest": (0.0, 0.25),
    "apartment_sqm": (15.0, 400.0),
    # Påminnelse: maxgränsen 2030 behöver ses över! framöver för nyproduktion längre fram.
    "building_year": (1800, 2030),
}


def validate_data(input_data: Mapping[str, Any]) -> bool:
    for field, (minimum, maximum) in BOUNDARIES.items():
        if field not in input_data:
            continue

        value = input_data[field]
        if field == "building_year" and value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        if not isfinite(value) or not minimum <= value <= maximum:
            return False
        if field == "building_year" and not isinstance(value, int):
            return False

    return True
