"""Dữ liệu ứng viên tự chọn tự do, chưa phân bổ tín chỉ hoặc xét tốt nghiệp."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


def _nonnegative_decimal(value: Any, name: str) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{name} không hợp lệ")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} không hợp lệ") from None
    if not result.is_finite() or result < 0:
        raise ValueError(f"{name} phải là số không âm")
    return result


def free_elective_requirement(
    source_group_id: str, required_credits: Any, reported_earned_credits: Any
) -> dict[str, Any]:
    """Tạo yêu cầu tín chỉ theo số nguồn báo, không gợi ý hoặc phân bổ môn.

    Phần còn thiếu chỉ là chênh lệch từ số của nguồn, không khẳng định điều
    kiện tốt nghiệp hay tự dự đoán các tín chỉ sinh viên sẽ hoàn thành.
    """
    if not isinstance(source_group_id, str) or not source_group_id.strip():
        raise ValueError("Cần ID khối nguồn")
    required = _nonnegative_decimal(required_credits, "Tín chỉ yêu cầu")
    earned = _nonnegative_decimal(reported_earned_credits, "Tín chỉ đã đạt theo nguồn")
    remaining = None if required is None or earned is None else max(Decimal(0), required - earned)
    return {
        "source_group_id": source_group_id.strip(),
        "required_credits": required,
        "reported_earned_credits": earned,
        "reported_remaining_credits": remaining,
        "recommendation_kind": "credit_requirement",
        "recommended_courses": [],
    }


def prepare_free_elective_candidates(
    source_group_id: str, required_credits: Any, candidates: list[dict[str, Any]]
) -> dict[str, Any]:
    """Giữ tất cả ứng viên, kể cả học nhiều hơn mức yêu cầu và các lần học lại.

    ID ứng viên là định danh của một bản ghi, không phải mã môn: cùng môn có
    thể có nhiều lần học. Hàm không quyết định môn hợp lệ hoặc được tính.
    """
    if not isinstance(source_group_id, str) or not source_group_id.strip():
        raise ValueError("Cần ID khối nguồn")
    if not isinstance(candidates, list):
        raise ValueError("Danh sách ứng viên không hợp lệ")
    required = _nonnegative_decimal(required_credits, "Tín chỉ yêu cầu")
    result = []
    seen = set()
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("Ứng viên không hợp lệ")
        record_id = candidate.get("record_id")
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("Cần ID bản ghi ứng viên")
        record_id = record_id.strip()
        if record_id in seen:
            raise ValueError("Trùng ID bản ghi ứng viên")
        seen.add(record_id)
        course_code = candidate.get("course_code")
        if not isinstance(course_code, str) or not course_code.strip():
            raise ValueError("Cần mã môn cho ứng viên")
        status = candidate.get("status")
        if status not in {"completed", "in_progress", "planned", "unknown"}:
            raise ValueError("Trạng thái ứng viên không hợp lệ")
        result.append({
            "record_id": record_id,
            "course_code": course_code.strip().upper(),
            "credits": _nonnegative_decimal(candidate.get("credits"), "Tín chỉ môn"),
            "status": status,
            "eligibility": "unverified",
            "allocation": "undecided",
        })
    return {"source_group_id": source_group_id.strip(), "required_credits": required,
            "candidates": result}
