"""Describe candidate courses without deciding graduation eligibility."""
from __future__ import annotations

from typing import Any
from .pass_evidence import collect_pass_evidence


def describe_planning_candidates(draft: dict[str, Any]) -> dict[str, Any]:
    """Keep group membership, learning history and current assumptions distinct.

    No candidate is declared mandatory or sent to a solver by this function.
    """
    if not isinstance(draft, dict) or not isinstance(draft.get("student"), dict):
        raise ValueError("Thiếu đầu vào lộ trình")
    student = draft["student"]
    groups = student.get("groups")
    if not isinstance(groups, list):
        raise ValueError("Thiếu danh sách khối sinh viên")
    academic_rows = student.get("academic_courses")
    academic = {c["course_code"]: c for c in academic_rows or []}
    pass_evidence = collect_pass_evidence(student)
    assumptions = draft.get("scenario", {}).get("current_course_assumptions", {})
    candidates: dict[str, dict[str, Any]] = {}
    free_groups = []
    rows_without_group = student.get("rows_without_group_id") or []
    groups_to_read = [*groups, {"source_group_id": None, "rows": rows_without_group}]
    for group in groups_to_read:
        group_id = group["source_group_id"]
        for row in group["rows"]:
            if row["kind"] == "free_elective_requirement":
                free_groups.append(group_id)
                continue
            raw = row.get("course_code")
            if not isinstance(raw, str) or not raw.strip():
                continue
            code = raw.strip().upper()
            item = candidates.setdefault(code, {"course_code": code, "source_group_ids": [],
                                                 "source_pass_flags": [], "source_credits": []})
            if group_id not in item["source_group_ids"]:
                item["source_group_ids"].append(group_id)
            flag = row.get("source_pass_flag")
            if not any(type(x) is type(flag) and x == flag for x in item["source_pass_flags"]):
                item["source_pass_flags"].append(flag)
            credits = row.get("source_credits")
            if not any(type(x) is type(credits) and x == credits for x in item["source_credits"]):
                item["source_credits"].append(credits)
    for code, item in candidates.items():
        record = academic.get(code, {})
        attempts = record.get("attempts", [])
        passed = any(attempt.get("result") == "passed" for attempt in attempts)
        progress_passed = pass_evidence.get(code, {}).get("progress_pass", False)
        active = record.get("scheduled_current_semester") is True
        assumption = assumptions.get(code, "pass") if active else None
        flags = item["source_pass_flags"]
        known_flags = {str(flag) for flag in flags if not isinstance(flag, bool) and flag in (0, 1, "0", "1")}
        conflict = len(known_flags) > 1
        if passed:
            status = "recorded_pass"
        elif progress_passed:
            status = "source_reports_pass"
        elif active:
            status = "assumed_current_pass" if assumption == "pass" else "assumed_current_fail"
        elif conflict:
            status = "conflicting_source_flags"
        elif known_flags == {"0"}:
            status = "source_does_not_report_pass"
        else:
            status = "unknown"
        item.update({"status": status, "scheduled_current_semester": active,
                     "current_assumption": assumption, "has_recorded_pass": passed,
                     "has_progress_pass": progress_passed,
                     "has_recorded_failure": any(a.get("result") == "failed" for a in attempts),
                     "source_flags_conflict": conflict})
    availability = student.get("academic_source_availability") or {}
    return {"scope": "candidate_preview_not_graduation_decision", "courses": list(candidates.values()),
            "free_elective_group_ids": list(dict.fromkeys(free_groups)),
            "grade_history_available": availability.get("grades", False),
            "schedule_available": availability.get("schedule", False)}
