"""Đối chiếu định danh trong response mẫu; không thay thế xác thực myBK."""
from __future__ import annotations

from typing import Any


def _id(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    result = str(value).strip()
    return result or None


def _data(response: dict[str, Any] | None, expected: type, source: str) -> Any:
    if response is None:
        return None
    if not isinstance(response, dict) or str(response.get("code")) != "200" or not isinstance(response.get("data"), expected):
        raise ValueError(f"Response {source} không hợp lệ")
    return response["data"]


def _compare_rows(rows: list[Any] | None, key: str, expected: str | None) -> dict[str, Any]:
    if rows is None:
        return {"status": "not_provided", "row_count": None, "rows_missing_identifier": None}
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("Nguồn dữ liệu chứa dòng không hợp lệ")
    identifiers = [_id(row.get(key)) for row in rows]
    missing = sum(value is None for value in identifiers)
    present = [value for value in identifiers if value is not None]
    if expected is None or not present:
        status = "unknown"
    elif any(value != expected for value in present):
        status = "mismatch"
    elif missing:
        status = "partial_match"
    else:
        status = "matching_fields"
    return {"status": status, "row_count": len(rows), "rows_missing_identifier": missing}


def check_mybk_source_identity(
    student_response: dict[str, Any], grade_response: dict[str, Any] | None,
    schedule_response: dict[str, Any] | None, progress_response: dict[str, Any] | None,
) -> dict[str, Any]:
    """So khớp trường ID, không xuất ID, tên, token hay thông tin cá nhân.

    Kết quả chỉ nói trường trong response có nhất quán. Không chứng minh
    response thuộc người đang dùng Pods hay được lấy từ phiên myBK hợp lệ.
    """
    student = _data(student_response, dict, "thông tin sinh viên")
    if student is None:
        raise ValueError("Thiếu thông tin sinh viên")
    grades = _data(grade_response, list, "điểm")
    schedule = _data(schedule_response, list, "lịch")
    progress = _data(progress_response, list, "tiến độ")
    if progress is not None and any(not isinstance(row, dict) for row in progress):
        raise ValueError("Nguồn tiến độ chứa dòng không hợp lệ")
    grade_check = _compare_rows(grades, "sinhVienId", _id(student.get("id")))
    schedule_check = _compare_rows(schedule, "mssv", _id(student.get("code")))
    if progress is None:
        progress_status = "not_provided"
    elif any(any(_id(row.get(key)) is not None for key in ("masv", "mssv", "sinhVienId", "masinhvien")) for row in progress):
        progress_status = "unverified_uninterpreted_identifiers"
    else:
        progress_status = "unverified_no_embedded_identifier"
    curriculum = student.get("curriculum")
    curriculum_code = _id(curriculum.get("code")) if isinstance(curriculum, dict) else None
    return {
        "curriculum_code": curriculum_code,
        "grades": grade_check,
        "schedule": schedule_check,
        "progress": {"status": progress_status, "row_count": None if progress is None else len(progress)},
        "authentication_verified": False,
        "scope": "response_field_consistency_only",
    }
