"""Tóm tắt tiến độ nguồn và giả định, chưa xét hoàn thành chương trình."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, localcontext
from typing import Any


def _read_nonnegative(value: Any, *, whole: bool = False) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("Số lượng nguồn không hợp lệ")
    try:
        number = Decimal(str(value))
        if (not number.is_finite() or number < 0 or len(number.as_tuple().digits) > 50
                or abs(number.as_tuple().exponent) > 50 or (whole and number != number.to_integral_value())):
            raise ValueError("Số lượng nguồn không hợp lệ")
        return number
    except InvalidOperation:
        raise ValueError("Số lượng nguồn không hợp lệ") from None


def summarize_group_progress(progress: dict[str, Any]) -> dict[str, Any]:
    """Chênh lệch theo số myBK báo; không suy ra kết luận tốt nghiệp.

    Khi cùng ID khối có nhiều giá trị, thiếu dữ liệu hoặc giá trị không hợp lệ,
    không tự chọn một giá trị. Giữ từng mã môn và cờ đạt gốc theo mỗi dòng.
    """
    if not isinstance(progress, dict) or not isinstance(progress.get("groups"), list) or not isinstance(progress.get("rows_without_group_id"), list):
        raise ValueError("Tiến độ chưa chuẩn hóa")
    summaries, issues = [], []
    for group in progress["groups"]:
        group_id, rows = group["source_group_id"], group["rows"]
        fields: dict[str, Decimal | None] = {}
        for field, whole in (("tcyeucau", False), ("tcdat", False), ("mhyeucau", True), ("mhdat", True)):
            values = []
            valid = bool(rows)
            missing = not rows
            for row in rows:
                try:
                    value = _read_nonnegative(row["group"].get(field), whole=whole)
                except ValueError:
                    value = None
                    issues.append({"code": "invalid_group_number", "group_id": group_id, "field": field})
                if value is None:
                    valid = False
                    missing = True
                else:
                    values.append(value)
            unique = set(values)
            if len(unique) > 1:
                issues.append({"code": "conflicting_group_values", "group_id": group_id, "field": field})
            if missing:
                issues.append({"code": "group_number_missing_or_unknown", "group_id": group_id, "field": field})
            fields[field] = next(iter(unique)) if valid and len(unique) == 1 else None

        def difference(required: str, earned: str) -> str | None:
            a, b = fields[required], fields[earned]
            if a is None or b is None:
                return None
            with localcontext() as context:
                context.prec = 120
                return format(max(Decimal(0), a - b), "f")

        groups = [r["group"] for r in rows]
        kinds = {x.get("loainhomkhoikienthuc") for x in groups if isinstance(x.get("loainhomkhoikienthuc"), str)}
        if len(kinds) > 1:
            issues.append({"code": "conflicting_group_types", "group_id": group_id})
        summaries.append({
            "source_group_id": group_id,
            "source_group_type": next(iter(kinds)) if len(kinds) == 1 else None,
            "reported_required_credits": None if fields["tcyeucau"] is None else format(fields["tcyeucau"], "f"),
            "reported_earned_credits": None if fields["tcdat"] is None else format(fields["tcdat"], "f"),
            "reported_remaining_credits": difference("tcyeucau", "tcdat"),
            "reported_required_courses": None if fields["mhyeucau"] is None else int(fields["mhyeucau"]),
            "reported_earned_courses": None if fields["mhdat"] is None else int(fields["mhdat"]),
            "reported_remaining_courses": difference("mhyeucau", "mhdat"),
            "course_rows": [{"course_code": r["course"].get("mamonhoc"),
                             "source_pass_flag": r["course"].get("diemdat"), "kind": r["kind"]} for r in rows],
        })
    if progress["rows_without_group_id"]:
        issues.append({"code": "progress_rows_missing_group_id", "count": len(progress["rows_without_group_id"])})
    return {"groups": summaries, "issues": issues, "scope": "mybk_reported_difference_only"}


def describe_current_course_assumptions(
    academic: dict[str, Any] | None, assumptions: dict[str, str]
) -> dict[str, Any]:
    """Giữ giả định riêng với lịch sử; chưa áp vào tiến độ hoặc solver."""
    if not isinstance(assumptions, dict):
        raise ValueError("Giả định không hợp lệ")
    for key, value in assumptions.items():
        if not isinstance(key, str) or not key.strip() or value not in ("pass", "fail"):
            raise ValueError("Giả định không hợp lệ")
    normalized = {key.strip().upper(): value for key, value in assumptions.items()}
    if len(normalized) != len(assumptions):
        raise ValueError("Mã môn giả định trùng")
    if academic is None:
        return {"courses": [], "unmatched_assumptions": normalized, "source_available": False,
                "scope": "assumptions_not_applied"}
    if not isinstance(academic, dict) or not isinstance(academic.get("courses"), list) or not isinstance(academic.get("source_availability"), dict):
        raise ValueError("Dữ liệu học tập chưa chuẩn hóa")
    if not isinstance(academic["source_availability"].get("schedule"), bool):
        raise ValueError("Trạng thái nguồn lịch không hợp lệ")
    if not academic["source_availability"]["schedule"] and any(c.get("scheduled_current_semester") for c in academic["courses"]):
        raise ValueError("Không thể xác nhận môn trên lịch khi thiếu nguồn lịch")
    courses, scheduled_codes = [], set()
    for course in academic["courses"]:
        if not course.get("scheduled_current_semester"):
            continue
        code = course["course_code"]
        scheduled_codes.add(code)
        courses.append({
            "course_code": code,
            "recorded_attempts": [{"semester": a["semester"], "result": a["result"]} for a in course["attempts"]],
            "assumption": normalized.get(code, "pass"),
            "assumption_source": "student" if code in normalized else "default",
            "requires_enrollment_confirmation": True,
        })
    return {"courses": courses,
            "unmatched_assumptions": {code: result for code, result in normalized.items() if code not in scheduled_codes},
            "source_available": bool(academic["source_availability"].get("schedule")),
            "scope": "assumptions_not_applied"}
