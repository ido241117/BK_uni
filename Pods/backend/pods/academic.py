"""Chuẩn hóa bảng điểm và lịch học mà không thay đổi dữ liệu nguồn.

Đây là bước chuẩn bị dữ liệu, chưa phải quy tắc xét tốt nghiệp hoặc adapter CP-SAT.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def _code(value: Any) -> str:
    return str(value or "").strip().upper()


def _result(row: dict[str, Any]) -> str:
    """Chỉ kết luận khi nguồn có cờ đạt rõ ràng; điểm thiếu không tự coi là rớt."""
    flag = row.get("diemDat")
    if flag is True or flag == 1 or flag == "1":
        return "passed"
    # Cờ không đạt mà chưa có điểm có thể là dữ liệu chờ xử lý; không kết luận rớt.
    has_grade = row.get("diemChu") not in (None, "") or row.get("diemSo") not in (None, "")
    if (flag is False or flag == 0 or flag == "0") and has_grade:
        return "failed"
    return "unknown"


def normalize_academic_data(
    grade_rows: list[dict[str, Any]] | None,
    schedule_rows: list[dict[str, Any]] | None,
    current_semester: str,
) -> dict[str, Any]:
    """Tạo trạng thái theo môn, giữ mọi lần có điểm và gộp lịch cùng môn/kỳ.

    `current_semester` là kỳ đã được nguồn đáng tin hoặc sinh viên xác nhận;
    hàm không tự suy ra học kỳ hiện tại. Môn trong lịch là ứng viên cần xác nhận,
    không phải bằng chứng chắc chắn rằng danh sách đăng ký đã đầy đủ.
    """
    if not isinstance(current_semester, str) or not current_semester.strip():
        raise ValueError("Cần xác định học kỳ đang xét")
    current_semester = current_semester.strip()
    if grade_rows is not None and not isinstance(grade_rows, list):
        raise ValueError("Danh sách điểm không hợp lệ")
    if schedule_rows is not None and not isinstance(schedule_rows, list):
        raise ValueError("Danh sách lịch không hợp lệ")

    attempts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    scheduled: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []

    for row in grade_rows or []:
        if not isinstance(row, dict):
            warnings.append("Bỏ qua một dòng điểm không hợp lệ")
            continue
        code = _code(row.get("maMonHoc"))
        if not code:
            warnings.append("Bỏ qua một dòng điểm không có mã môn")
            continue
        attempts[code].append({
            "semester": str(row.get("maHocKy") or "").strip() or None,
            "result": _result(row),
            "letter_grade": row.get("diemChu"),
            "numeric_grade": row.get("diemSo"),
        })

    for row in schedule_rows or []:
        if not isinstance(row, dict):
            warnings.append("Bỏ qua một dòng lịch không hợp lệ")
            continue
        subject = row.get("subject") or {}
        if not isinstance(subject, dict):
            warnings.append("Bỏ qua một dòng lịch có thông tin môn không hợp lệ")
            continue
        code = _code(subject.get("code"))
        semester = str(row.get("semesterYearCode") or "").strip()
        if not code or not semester:
            warnings.append("Bỏ qua một dòng lịch thiếu mã môn hoặc học kỳ")
            continue
        if semester != current_semester:
            continue
        if code not in scheduled:
            scheduled[code] = {"semester": semester, "schedule_rows": 0}
        scheduled[code]["schedule_rows"] += 1

    courses = []
    for code in sorted(set(attempts) | set(scheduled)):
        history = attempts.get(code, [])
        passed = any(item["result"] == "passed" for item in history)
        failed = any(item["result"] == "failed" for item in history)
        active = code in scheduled
        # Đã đạt trước + xuất hiện trên lịch có thể là học cải thiện, nhưng cần xác nhận.
        if active and passed:
            active_context = "previously_passed"
        elif active and failed:
            active_context = "previously_failed"
        elif active:
            active_context = "no_known_result"
        else:
            active_context = None
        courses.append({
            "course_code": code,
            "attempts": history,
            "has_passed_attempt": passed,
            "scheduled_current_semester": active,
            "active_context": active_context,
            "schedule_rows": scheduled.get(code, {}).get("schedule_rows", 0),
        })

    return {
        "current_semester": current_semester,
        "source_availability": {"grades": grade_rows is not None, "schedule": schedule_rows is not None},
        "schedule_requires_confirmation": True,
        "courses": courses,
        "warnings": warnings,
    }


def normalize_mybk_academic_responses(
    grade_response: dict[str, Any] | None,
    schedule_response: dict[str, Any] | None,
    current_semester: str,
) -> dict[str, Any]:
    """Nhận response myBK; thiếu nguồn khác danh sách rỗng đồng bộ thành công."""
    def rows(response: dict[str, Any] | None, source: str) -> list[dict[str, Any]] | None:
        if response is None:
            return None
        if not isinstance(response, dict) or str(response.get("code")) != "200":
            raise ValueError(f"Nguồn {source} không trả response thành công")
        if not isinstance(response.get("data"), list):
            raise ValueError(f"Nguồn {source} không trả danh sách")
        return response["data"]

    return normalize_academic_data(rows(grade_response, "điểm"), rows(schedule_response, "lịch"), current_semester)
