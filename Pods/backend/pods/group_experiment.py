"""Prepare an explicitly chosen listed elective group for a scoped experiment."""
from __future__ import annotations

from typing import Any
from decimal import Decimal

from .requirement_preview import preview_requirements


def prepare_credit_group(draft: dict[str, Any], source_group_id: str) -> dict[str, Any]:
    """Build candidate inputs when the caller explicitly chooses list selection.

    This does not determine whether this group actually permits arbitrary
    choices, and does not expand prerequisite dependencies. It cannot claim a
    complete graduation solution.
    """
    if not isinstance(source_group_id, str) or not source_group_id.strip():
        raise ValueError("Cần mã khối")
    preview = preview_requirements(draft)
    matches = [g for g in preview["groups"] if g["source_group_id"] == source_group_id.strip()]
    if len(matches) != 1:
        raise ValueError("Không xác định được một khối")
    group = matches[0]
    if group["display_kind"] != "listed_group" or group["conflicting_fields"]:
        raise ValueError("Khối này không thể dùng làm danh sách môn thử")
    remaining_courses = group["reported"]["remaining_courses"]
    if remaining_courses is None:
        raise ValueError("Thiếu số môn còn lại theo nguồn")
    remaining_count = Decimal(remaining_courses)
    if remaining_count < 0 or remaining_count != remaining_count.to_integral_value():
        raise ValueError("Số môn còn lại không hợp lệ")
    conditional = group["conditional"]
    if conditional is None or conditional.get("projected_remaining_if_counted") is None:
        raise ValueError("Chưa có tín chỉ còn thiếu có điều kiện")
    checks = {check["course_code"]: check for check in (draft["student"]["conditional_progress_preview"]["course_checks"])}
    assumed_count = sum(1 for check in group["course_checks"] if check.get("status") == "conditional_credit_candidate")
    projected_count = max(0, int(remaining_count) - assumed_count)
    selection = []
    for course in group["courses"]:
        code, status = course["course_code"], course["status"]
        if course["source_flags_conflict"]:
            raise ValueError("Cờ đạt của môn trong khối mâu thuẫn")
        if course["scheduled_current_semester"] and not course["has_recorded_pass"] and not course["has_progress_pass"]:
            check = checks.get(code, {}).get("status")
            if check not in {"conditional_credit_candidate", "assumed_fail_no_added_credits", "allocated_to_free_electives"}:
                raise ValueError("Chưa thể phân bổ môn đang học vào khối")
        if status in {"recorded_pass", "source_reports_pass", "assumed_current_pass"}:
            continue
        if status not in {"source_does_not_report_pass", "assumed_current_fail"}:
            raise ValueError("Trạng thái môn trong khối chưa rõ")
        selection.append({"code": code, "mandatory": False})
    return {"scope": "explicit_listed_group_experiment_not_graduation_plan", "selection": selection,
            "groups": [{"id": group["source_group_id"], "courses": [x["code"] for x in selection],
                        "remaining_credits": conditional["projected_remaining_if_counted"],
                        "remaining_courses": projected_count}],
            "limitations": ["caller_selected_listed_group_rule", "prerequisites_not_expanded",
                            "conditional_credit_not_official", "conditional_course_count_not_official",
                            "not_all_curriculum_requirements"]}


def prepare_required_group(draft: dict[str, Any], rule_candidate: dict[str, Any]) -> dict[str, Any]:
    """Experimentally require all remaining courses in one evidence-matched B group.

    A candidate rule is not a verified policy. Non-course graduation conditions
    and certificates must be handled separately.
    """
    if not isinstance(rule_candidate, dict) or rule_candidate.get("status") != "candidate" or rule_candidate.get("candidate_rule") != "all_listed_courses":
        raise ValueError("Chưa có bằng chứng khối bắt buộc để thử")
    if rule_candidate.get("source_type") in {"CC_GDTC", "CC_GDQP", "DIEUKIEN_TOTNGHIEP"}:
        raise ValueError("Chứng chỉ hoặc điều kiện tốt nghiệp cần xử lý riêng")
    result = prepare_credit_group(draft, rule_candidate.get("source_group_id"))
    result["scope"] = "candidate_required_group_experiment_not_graduation_plan"
    result["selection"] = [{"code": item["code"], "mandatory": True} for item in result["selection"]]
    result["limitations"].append("mandatory_rule_is_candidate_not_verified")
    return result
