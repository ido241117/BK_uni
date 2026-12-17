"""Normalize and explain soft credit preferences for the experimental model."""
from __future__ import annotations

from typing import Any
from .whole_credits import whole_units as _units


def normalize_preferences(raw: Any, enabled: list[str]) -> dict[str, dict[str, int | None]]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("Mong muốn tín chỉ không hợp lệ")
    result = {}
    for term, pref in raw.items():
        if not isinstance(term, str) or term not in enabled or not isinstance(pref, dict) or set(pref) - {"minimum", "desired", "maximum"}:
            raise ValueError("Mong muốn tín chỉ không khớp kỳ được bật")
        values = {k: None if pref.get(k) is None else _units(pref[k]) for k in ("minimum", "desired", "maximum")}
        if any(value is not None for value in values.values()):
            result[term] = values
    return result


def describe_preferences(preferences: dict[str, dict[str, int | None]], totals: dict[str, int], maxima: dict[str, int]) -> list[dict[str, Any]]:
    result = []
    for term, pref in preferences.items():
        total = totals[term]
        minimum, desired, maximum = pref["minimum"], pref["desired"], pref["maximum"]
        reasons = []
        if minimum is not None and minimum > maxima[term]:
            reasons.append("hard_credit_limit_below_preferred_minimum")
        if desired is not None and desired > maxima[term]:
            reasons.append("hard_credit_limit_below_desired")
        result.append({"term": term, "actual_thousandths": total,
                       "minimum_thousandths": minimum, "desired_thousandths": desired, "maximum_thousandths": maximum,
                       "below_minimum_thousandths": max(0, minimum - total) if minimum is not None else 0,
                       "desired_difference_thousandths": total - desired if desired is not None else None,
                       "above_maximum_thousandths": max(0, total - maximum) if maximum is not None else 0,
                       "direct_reasons": reasons, "explanation_complete": False})
    return result
