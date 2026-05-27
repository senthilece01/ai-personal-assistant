"""
Math Service — arithmetic, percentage, and unit-conversion tools.

All functions are pure (no I/O) and return plain dicts so the LLM can
parse the results without any special handling.
"""

from __future__ import annotations

import math
import operator
from typing import Final


# ---------------------------------------------------------------------------
# Unit conversion tables
# ---------------------------------------------------------------------------

# Each entry: (canonical_name, conversion_factor_to_base_unit, base_unit)
# Base units: metre (length), kilogram (weight/mass), celsius (temperature).
_LENGTH_TO_METRES: Final[dict[str, float]] = {
    "mm": 0.001,    "millimetre": 0.001,  "millimeter": 0.001,
    "cm": 0.01,     "centimetre": 0.01,   "centimeter": 0.01,
    "m":  1.0,      "metre": 1.0,         "meter": 1.0,
    "km": 1000.0,   "kilometre": 1000.0,  "kilometer": 1000.0,
    "in": 0.0254,   "inch": 0.0254,       "inches": 0.0254,
    "ft": 0.3048,   "foot": 0.3048,       "feet": 0.3048,
    "yd": 0.9144,   "yard": 0.9144,       "yards": 0.9144,
    "mi": 1609.344, "mile": 1609.344,     "miles": 1609.344,
}

_WEIGHT_TO_KG: Final[dict[str, float]] = {
    "mg": 0.000001,  "milligram": 0.000001,  "milligramme": 0.000001,
    "g":  0.001,     "gram": 0.001,           "gramme": 0.001,
    "kg": 1.0,       "kilogram": 1.0,         "kilogramme": 1.0,
    "t":  1000.0,    "tonne": 1000.0,         "metric ton": 1000.0,
    "oz": 0.028350,  "ounce": 0.028350,       "ounces": 0.028350,
    "lb": 0.453592,  "pound": 0.453592,       "pounds": 0.453592,
    "st": 6.350293,  "stone": 6.350293,
}

_TEMP_UNITS: Final[set[str]] = {"c", "celsius", "f", "fahrenheit", "k", "kelvin"}


def _is_temperature(unit: str) -> bool:
    return unit.strip().lower() in _TEMP_UNITS


def _convert_temperature(value: float, from_unit: str, to_unit: str) -> float:
    """Convert between Celsius, Fahrenheit, and Kelvin."""
    fu = from_unit.strip().lower()
    tu = to_unit.strip().lower()

    # Normalise to Celsius first.
    if fu in ("f", "fahrenheit"):
        celsius = (value - 32) * 5 / 9
    elif fu in ("k", "kelvin"):
        celsius = value - 273.15
    else:
        celsius = value

    # Convert from Celsius to target.
    if tu in ("f", "fahrenheit"):
        return celsius * 9 / 5 + 32
    elif tu in ("k", "kelvin"):
        return celsius + 273.15
    return celsius


# ---------------------------------------------------------------------------
# Public tool functions
# ---------------------------------------------------------------------------

def calculate(expression: str) -> dict:
    """
    Evaluate a safe arithmetic expression.

    Supported operators: ``+``, ``-``, ``*``, ``/``, ``**`` (power),
    ``%`` (modulo), and parentheses.  Trigonometric / logarithmic functions
    from the :mod:`math` module are also available (e.g. ``sqrt(16)``).

    Args:
        expression: A plain-text arithmetic expression, e.g. ``"(3 + 4) * 2"``.

    Returns:
        Dict with ``expression`` and ``result``, or ``error`` on failure.
    """
    safe_globals = {
        "__builtins__": {},
        "abs": abs, "round": round,
        **{name: getattr(math, name) for name in dir(math) if not name.startswith("_")},
    }
    try:
        # Guard: reject anything that isn't a numeric expression.
        allowed = set("0123456789+-*/.(), \t\n^%eE")
        for char in expression:
            if char not in allowed and not char.isalpha():
                raise ValueError(f"Disallowed character: '{char}'")

        # Replace ^ with ** for convenience.
        sanitised = expression.replace("^", "**")
        result = eval(sanitised, safe_globals, {})  # noqa: S307

        if not isinstance(result, (int, float)):
            raise TypeError("Expression did not produce a number.")

        return {
            "expression": expression,
            "result":     round(result, 10) if isinstance(result, float) else result,
        }
    except ZeroDivisionError:
        return {"error": "Division by zero"}
    except Exception as exc:
        return {"error": f"Could not evaluate expression: {exc}"}


def percentage_of(value: float, percent: float) -> dict:
    """
    Calculate *percent*% of *value*.

    Args:
        value:   The base number.
        percent: The percentage to apply (e.g. ``15`` for 15 %).

    Returns:
        Dict with ``value``, ``percent``, and ``result``.
    """
    try:
        result = round(value * percent / 100, 6)
        return {
            "value":   value,
            "percent": percent,
            "result":  result,
            "summary": f"{percent}% of {value} = {result}",
        }
    except Exception as exc:
        return {"error": str(exc)}


def convert_unit(value: float, from_unit: str, to_unit: str) -> dict:
    """
    Convert *value* from *from_unit* to *to_unit*.

    Supported categories:

    * **Length** — mm, cm, m, km, inch, foot, yard, mile
    * **Weight/Mass** — mg, g, kg, tonne, ounce, pound, stone
    * **Temperature** — Celsius, Fahrenheit, Kelvin

    Args:
        value:     The numeric value to convert.
        from_unit: Source unit name (case-insensitive).
        to_unit:   Target unit name (case-insensitive).

    Returns:
        Dict with ``original``, ``converted``, ``from_unit``, ``to_unit``,
        and ``category``, or ``error`` on failure.
    """
    fu = from_unit.strip().lower()
    tu = to_unit.strip().lower()

    try:
        if _is_temperature(fu) or _is_temperature(tu):
            converted = _convert_temperature(value, fu, tu)
            category  = "temperature"
        elif fu in _LENGTH_TO_METRES and tu in _LENGTH_TO_METRES:
            converted = value * _LENGTH_TO_METRES[fu] / _LENGTH_TO_METRES[tu]
            category  = "length"
        elif fu in _WEIGHT_TO_KG and tu in _WEIGHT_TO_KG:
            converted = value * _WEIGHT_TO_KG[fu] / _WEIGHT_TO_KG[tu]
            category  = "weight"
        else:
            return {
                "error": (
                    f"Cannot convert '{from_unit}' to '{to_unit}'. "
                    "Supported categories: length, weight, temperature."
                )
            }

        return {
            "original":  value,
            "from_unit": from_unit,
            "converted": round(converted, 6),
            "to_unit":   to_unit,
            "category":  category,
            "summary":   f"{value} {from_unit} = {round(converted, 6)} {to_unit}",
        }
    except Exception as exc:
        return {"error": str(exc)}
