"""Combine reported group progress and conditional planning candidates.

The result is a student-specific preview, not a graduation decision or a
solver-ready requirement set. Keep in memory and protect as personal data.
"""
from __future__ import annotations

from typing import Any

from .candidate_preview import describe_planning_candidates


def preview_requirements(draft: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(draft, dict) or not isinstance(draft.get("student"), dict):
        raise ValueError("Thiếu đầu vào lộ trình")
    student = draft["student"]
    if student.get("progress_available") is not True:
        raise ValueError("Chưa có tiến độ học tập")
    summary = student.get("group_progress_summary")
    if not isinstance(summary, dict) or not isinstance(summary.get("groups"), list):
        raise ValueError("Thiếu thống kê khối")
    candidates = describe_planning_candidates(draft)
    groups_by_id = {g["source_group_id"]: g for g in student["groups"]}
    projected = student.get("conditional_progress_preview")
    conditional_groups = {g["source_group_id"]: g for g in projected["groups"]} if projected else {}
    course_checks = projected.get("course_checks", []) if projected else []
    result = []
    for item in summary["groups"]:
        gid = item["source_group_id"]
        rows = groups_by_id.get(gid, {}).get("rows", [])
        def unique_field(field: str) -> tuple[Any, bool]:
            values = []
            for row in rows:
                value = row.get("group", {}).get(field)
                if value is not None and not any(type(value) is type(old) and value == old for old in values):
                    values.append(value)
            return (values[0] if len(values) == 1 else None, len(values) > 1)
        name, name_conflict = unique_field("tenkhoikienthuc")
        mandatory, mandatory_conflict = unique_field("khoikienthucbatbuoc")
        is_free = gid in candidates["free_elective_group_ids"]
        is_outside = item["source_group_type"] == "NGOAICTDT"
        conditional = conditional_groups.get(gid)
        related = [c for c in candidates["courses"] if gid in c["source_group_ids"]]
        result.append({"source_group_id": gid, "name": name,
                       "source_group_type": item["source_group_type"],
                       "source_mandatory_flag": mandatory,
                       "conflicting_fields": [field for field, conflict in
                                              (("tenkhoikienthuc", name_conflict), ("khoikienthucbatbuoc", mandatory_conflict)) if conflict],
                       "display_kind": "free_credits" if is_free else "outside_curriculum" if is_outside else "listed_group",
                       "reported": {"required_credits": item["reported_required_credits"],
                                    "earned_credits": item["reported_earned_credits"],
                                    "remaining_credits": item["reported_remaining_credits"],
                                    "required_courses": item["reported_required_courses"],
                                    "earned_courses": item["reported_earned_courses"],
                                    "remaining_courses": item["reported_remaining_courses"]},
                       "conditional": conditional,
                       "courses": [] if is_free else related,
                       "course_checks": [c for c in course_checks if c.get("source_group_id") == gid]})
    return {"scope": "requirements_preview_not_graduation_decision", "groups": result,
            "unassigned_courses": [c for c in candidates["courses"] if None in c["source_group_ids"]],
            "unassigned_current_checks": [c for c in course_checks if c.get("source_group_id") is None],
            "source_issues": summary.get("issues", []),
            "conditional_preview_available": projected is not None,
            "limitations": ["group_rules_not_derived", "conditional_credit_not_official",
                            "course_count_not_projected", "not_graduation_eligibility"]}
