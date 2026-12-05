"""Chuẩn hóa phương án chỉnh tay; không tự giải hay áp luật học vụ."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


def _credits(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError("Tín chỉ phải là số không âm")
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Tín chỉ phải là số không âm") from None
    if not result.is_finite() or result < 0 or result != result.to_integral_value():
        raise ValueError("Tín chỉ phải là số nguyên không âm")
    return format(result, "f")


def normalize_scenario(scenario: dict[str, Any]) -> dict[str, Any]:
    """Chuẩn hóa và báo xung đột sơ bộ; giữ chỉnh sửa chưa hợp lệ theo ngữ cảnh."""
    if not isinstance(scenario, dict) or not isinstance(scenario.get("terms"), list):
        raise ValueError("Thiếu danh sách kỳ của phương án")
    if set(scenario) - {"terms", "current_course_assumptions", "course_moves", "graduation_term"}:
        raise ValueError("Phương án có thuộc tính chưa hỗ trợ")
    terms, issues = [], []
    term_by_code: dict[str, dict[str, Any]] = {}
    for row in scenario["terms"]:
        if not isinstance(row, dict) or set(row) - {"code", "kind", "enabled", "credit_preference"}:
            raise ValueError("Kỳ không hợp lệ hoặc có thuộc tính chưa hỗ trợ")
        code, kind = row.get("code"), row.get("kind")
        if not isinstance(code, str) or not code.strip() or kind not in {"main", "summer"}:
            raise ValueError("Kỳ cần mã và loại main/summer")
        code = code.strip()
        if code in term_by_code:
            raise ValueError("Trùng mã kỳ")
        enabled = row.get("enabled", kind == "main")
        if not isinstance(enabled, bool):
            raise ValueError("Trạng thái kỳ phải là đúng/sai")
        preference = row.get("credit_preference")
        if preference is not None:
            if not isinstance(preference, dict) or set(preference) - {"minimum", "desired", "maximum"}:
                raise ValueError("Lựa chọn tín chỉ không hợp lệ")
            preference = {key: _credits(preference.get(key)) for key in ("minimum", "desired", "maximum")}
            low, desired, high = (Decimal(preference[k]) if preference[k] is not None else None for k in ("minimum", "desired", "maximum"))
            if low is not None and high is not None and low > high:
                issues.append({"code": "credit_minimum_above_maximum", "term_code": code})
            if desired is not None and ((low is not None and desired < low) or (high is not None and desired > high)):
                issues.append({"code": "desired_credits_outside_range", "term_code": code})
        term = {"code": code, "kind": kind, "enabled": enabled, "credit_preference": preference}
        terms.append(term)
        term_by_code[code] = term

    assumptions = scenario.get("current_course_assumptions", {})
    if not isinstance(assumptions, dict) or any(
        not isinstance(code, str) or not code.strip() or not isinstance(result, str) or result not in {"pass", "fail"}
        for code, result in assumptions.items()
    ):
        raise ValueError("Giả định môn đang học không hợp lệ")
    normalized = {code.strip().upper(): result for code, result in assumptions.items()}
    if len(normalized) != len(assumptions):
        raise ValueError("Mã môn giả định trùng nhau")

    moves = scenario.get("course_moves", [])
    if not isinstance(moves, list):
        raise ValueError("Danh sách môn dời không hợp lệ")
    normalized_moves, moved_codes = [], set()
    for move in moves:
        if not isinstance(move, dict) or set(move) != {"course_code", "term_code"}:
            raise ValueError("Môn dời cần mã môn và mã kỳ")
        course_code, term_code = move["course_code"], move["term_code"]
        if not isinstance(course_code, str) or not course_code.strip() or not isinstance(term_code, str) or not term_code.strip():
            raise ValueError("Môn dời cần mã môn và mã kỳ")
        course_code, term_code = course_code.strip().upper(), term_code.strip()
        if course_code in moved_codes:
            raise ValueError("Môn có nhiều vị trí dời trong cùng phương án")
        moved_codes.add(course_code)
        normalized_moves.append({"course_code": course_code, "term_code": term_code})
        if term_code not in term_by_code:
            issues.append({"code": "course_move_term_missing", "course_code": course_code, "term_code": term_code})
        elif not term_by_code[term_code]["enabled"]:
            issues.append({"code": "course_move_term_disabled", "course_code": course_code, "term_code": term_code})

    target = scenario.get("graduation_term")
    if target is not None:
        if not isinstance(target, str) or not target.strip():
            raise ValueError("Kỳ tốt nghiệp mục tiêu không hợp lệ")
        target = target.strip()
        if target not in term_by_code:
            issues.append({"code": "graduation_term_missing", "term_code": target})
        elif not term_by_code[target]["enabled"]:
            issues.append({"code": "graduation_term_disabled", "term_code": target})
    if not terms or not any(term["enabled"] for term in terms):
        issues.append({"code": "no_enabled_terms"})

    return {"terms": terms, "current_course_assumptions": normalized,
            "course_moves": normalized_moves, "graduation_term": target, "issues": issues}
