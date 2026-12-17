"""Chuẩn hóa dữ liệu tín chỉ của bài thử CP-SAT."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


def _units(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("Tín chỉ phải là số không âm")
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number > 1_000_000:
            raise ValueError("Tín chỉ ngoài phạm vi bài thử")
        digits = number.as_tuple().digits
        exponent = number.as_tuple().exponent
        if number:
            trailing_zeroes = 0
            for digit in reversed(digits):
                if digit != 0:
                    break
                trailing_zeroes += 1
            if exponent + trailing_zeroes < -3:
                raise ValueError("Bài thử hỗ trợ tối đa ba chữ số thập phân")
        scaled = number * 1000
        if scaled != scaled.to_integral_value():
            raise ValueError("Bài thử hỗ trợ tối đa ba chữ số thập phân")
        return int(scaled)
    except (InvalidOperation, OverflowError):
        raise ValueError("Tín chỉ không hợp lệ") from None


def normalize_toy_credits(data: Any, courses: list[str], enabled_terms: list[str]) -> tuple[dict[str, int], dict[str, int]] | None:
    """Trả số nguyên phần nghìn tín chỉ; dữ liệu thiếu không mặc định bằng 0."""
    if data is None:
        return None
    if not isinstance(data, dict) or set(data) != {"course_credits", "max_per_term"}:
        raise ValueError("Cần tín chỉ môn và giới hạn của từng kỳ bật")
    if not isinstance(data["course_credits"], dict) or not isinstance(data["max_per_term"], dict):
        raise ValueError("Dữ liệu tín chỉ phải là bảng mã–số")
    course_credits: dict[str, int] = {}
    for key, value in data["course_credits"].items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Mã môn tín chỉ không hợp lệ")
        code = key.strip().upper()
        if code in course_credits:
            raise ValueError("Mã môn tín chỉ bị trùng")
        course_credits[code] = _units(value)
    maxima: dict[str, int] = {}
    for key, value in data["max_per_term"].items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Mã kỳ tín chỉ không hợp lệ")
        code = key.strip()
        if code in maxima:
            raise ValueError("Mã kỳ tín chỉ bị trùng")
        maxima[code] = _units(value)
    if set(course_credits) != set(courses) or set(maxima) != set(enabled_terms):
        raise ValueError("Cần đủ tín chỉ mọi môn và giới hạn mọi kỳ bật")
    return course_credits, maxima
