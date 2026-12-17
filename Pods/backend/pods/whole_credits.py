"""Validate whole-credit values for Pods' planning model."""
from __future__ import annotations

from typing import Any
from .toy_credits import _units


def whole_units(value: Any) -> int:
    units = _units(value)
    if units % 1000:
        raise ValueError("Tín chỉ phải là số nguyên không âm")
    return units
