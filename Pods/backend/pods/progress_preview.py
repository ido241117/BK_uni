"""Bản xem trước có điều kiện; không thay đổi tiến độ hay tính tốt nghiệp."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, localcontext
from typing import Any

from .remaining import _read_nonnegative, describe_current_course_assumptions, summarize_group_progress


def preview_progress_if_passed(
    progress: dict[str, Any], academic: dict[str, Any], assumptions: dict[str, str]
) -> dict[str, Any]:
    """Ước lượng riêng từng khối *nếu* môn đang học thực sự được tính vào khối đó.

    Chỉ xem xét dòng myBK có đúng một ID khối, cờ đạt nguồn 0, có tín chỉ,
    và không có lần đạt trong bảng điểm. Không gán môn ngoài CTĐT vào khối
    tự do. Kết quả không tự xác nhận ghi danh, điều kiện hay phân bổ chính thức.
    """
    if not isinstance(academic, dict):
        raise ValueError("Dữ liệu học tập chưa chuẩn hóa")
    summary = summarize_group_progress(progress)
    current = describe_current_course_assumptions(academic, assumptions)
    if not isinstance(academic.get("source_availability", {}).get("grades"), bool):
        raise ValueError("Thiếu trạng thái nguồn điểm")
    grades_available = academic["source_availability"]["grades"]

    rows_by_course: dict[str, list[tuple[str | None, dict[str, Any]]]] = defaultdict(list)
    for group in progress["groups"]:
        for row in group["rows"]:
            code = row["course"].get("mamonhoc")
            if isinstance(code, str) and code.strip():
                rows_by_course[code.strip().upper()].append((group["source_group_id"], row))
    for row in progress["rows_without_group_id"]:
        code = row["course"].get("mamonhoc")
        if isinstance(code, str) and code.strip():
            rows_by_course[code.strip().upper()].append((None, row))

    group_by_id = {group["source_group_id"]: group for group in summary["groups"]}
    contributions: dict[str, list[Decimal]] = defaultdict(list)
    checks = []
    for course in current["courses"]:
        code, assumption = course["course_code"], course["assumption"]
        entry: dict[str, Any] = {"course_code": code, "assumption": assumption,
                                 "assumption_source": course["assumption_source"],
                                 "enrollment_requires_confirmation": True}
        rows = rows_by_course.get(code, [])
        if not grades_available:
            entry["status"] = "grade_history_unavailable"
        elif any(a["result"] == "passed" for a in course["recorded_attempts"]):
            entry["status"] = "previous_or_recorded_pass_requires_review"
        elif any(a["result"] == "unknown" and a["semester"] != academic.get("current_semester")
                 for a in course["recorded_attempts"]):
            entry["status"] = "earlier_grade_unknown_requires_review"
        elif not rows:
            entry["status"] = "course_not_found_in_progress"
        elif len(rows) != 1:
            entry["status"] = "group_assignment_ambiguous"
        else:
            group_id, row = rows[0]
            entry["source_group_id"] = group_id
            flag = row["course"].get("diemdat")
            if group_id is None:
                entry["status"] = "group_id_missing"
            elif row["group"].get("loainhomkhoikienthuc") == "NGOAICTDT":
                entry["status"] = "outside_curriculum_allocation_unknown"
            elif isinstance(flag, bool) or flag not in (0, "0"):
                entry["status"] = "progress_flag_not_eligible_for_preview"
            elif assumption == "fail":
                entry["status"] = "assumed_fail_no_added_credits"
            else:
                try:
                    credits = _read_nonnegative(row["course"].get("sotc"))
                except ValueError:
                    credits = None
                group_summary = group_by_id[group_id]
                if credits is None or credits == 0:
                    entry["status"] = "course_credits_missing_or_zero"
                elif group_summary["reported_remaining_credits"] is None:
                    entry["status"] = "reported_group_shortfall_unknown"
                else:
                    contributions[group_id].append(credits)
                    entry["status"] = "conditional_credit_candidate"
                    entry["hypothetical_credits"] = format(credits, "f")
        checks.append(entry)

    result_groups = []
    for group in summary["groups"]:
        group_id = group["source_group_id"]
        remaining = group["reported_remaining_credits"]
        credits = contributions.get(group_id, [])
        with localcontext() as context:
            context.prec = 120
            hypothetical = sum(credits, Decimal(0))
            after = None if remaining is None else max(Decimal(0), Decimal(remaining) - hypothetical)
        result_groups.append({
            "source_group_id": group_id,
            "reported_remaining_credits": remaining,
            "hypothetical_credits_if_counted": format(hypothetical, "f"),
            "projected_remaining_if_counted": None if after is None else format(after, "f"),
        })
    return {"groups": result_groups, "course_checks": checks,
            "unmatched_assumptions": current["unmatched_assumptions"],
            "source_issues": summary["issues"],
            "scope": "conditional_preview_not_official_not_applied",
            "limitations": ["student_identity_not_verified", "enrollment_unconfirmed", "allocation_unverified",
                            "source_flag_semantics_unverified", "not_a_graduation_decision"]}
