"""Thống kê đối chiếu cờ tiến độ với lịch sử điểm; không quyết định luật."""
from __future__ import annotations

from collections import Counter
from typing import Any


def audit_progress_pass_flags(progress: dict[str, Any], academic: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(progress, dict) or not isinstance(progress.get("groups"), list) or not isinstance(progress.get("rows_without_group_id"), list):
        raise ValueError("Tiến độ chưa chuẩn hóa")
    if not isinstance(academic, dict) or not isinstance(academic.get("courses"), list):
        raise ValueError("Dữ liệu học tập chưa chuẩn hóa")
    if not isinstance(academic.get("source_availability"), dict) or academic["source_availability"].get("grades") is not True:
        raise ValueError("Không có nguồn bảng điểm để đối chiếu")
    by_code = {}
    for course in academic["courses"]:
        code = course.get("course_code")
        attempts = course.get("attempts")
        if not isinstance(code, str) or not code.strip() or not isinstance(attempts, list):
            raise ValueError("Dữ liệu lần học không hợp lệ")
        key = code.strip().upper()
        if key in by_code:
            raise ValueError("Mã môn học tập trùng")
        by_code[key] = attempts
    counts: Counter[tuple[str, str]] = Counter()
    rows = [row for group in progress["groups"] for row in group["rows"]] + progress["rows_without_group_id"]
    missing_code = 0
    for row in rows:
        code = row["course"].get("mamonhoc")
        if not isinstance(code, str) or not code.strip():
            missing_code += 1
            continue
        flag = row["course"].get("diemdat")
        if isinstance(flag, bool):
            flag_class = "other_or_missing"
        elif flag in (1, "1"):
            flag_class = "1"
        elif flag in (0, "0"):
            flag_class = "0"
        else:
            flag_class = "other_or_missing"
        attempts = by_code.get(code.strip().upper(), [])
        if not attempts:
            history = "no_recorded_attempt"
        elif any(a.get("result") == "passed" for a in attempts):
            history = "has_reported_pass"
        elif any(a.get("result") == "unknown" for a in attempts):
            history = "has_unknown_no_reported_pass"
        else:
            history = "only_reported_failures"
        counts[(flag_class, history)] += 1
    return {
        "counts": [{"progress_flag": flag, "grade_history": history, "rows": n}
                   for (flag, history), n in sorted(counts.items())],
        "rows_without_course_code": missing_code,
        "scope": "aggregate_row_comparison_not_flag_definition",
    }
