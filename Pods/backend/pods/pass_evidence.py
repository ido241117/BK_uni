"""Keep grade-history and myBK progress pass evidence separate by course."""
from __future__ import annotations

from typing import Any


def collect_pass_evidence(student: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Describe evidence, without guessing a numeric pass threshold.

    The progress flag is per source row/group. A consistent positive flag is
    exposed as source-reported evidence, not a claim about equivalence or all
    graduation requirements. Conflicting or unknown row flags are not treated
    as a positive result. Actual attempts are retained separately.
    """
    if not isinstance(student, dict):
        raise ValueError("Thiếu dữ liệu sinh viên")
    records: dict[str, dict[str, Any]] = {}
    def item(raw: Any) -> dict[str, Any] | None:
        if not isinstance(raw, str) or not raw.strip():
            return None
        code = raw.strip().upper()
        return records.setdefault(code, {"course_code": code, "grade_pass": False,
                                         "grade_attempt_results": [], "progress_flags": []})
    for course in student.get("academic_courses") or []:
        entry = item(course.get("course_code"))
        if entry is None:
            continue
        for attempt in course.get("attempts", []):
            result = attempt.get("result")
            entry["grade_attempt_results"].append(result)
            if result == "passed":
                entry["grade_pass"] = True
    groups = student.get("groups") or []
    rows = [row for group in groups for row in group.get("rows", [])]
    rows.extend(student.get("rows_without_group_id") or [])
    for row in rows:
        if row.get("kind") == "free_elective_requirement":
            continue
        entry = item(row.get("course_code"))
        if entry is None:
            continue
        flag = row.get("source_pass_flag")
        if isinstance(flag, bool):
            value = "unknown"
        elif flag in (1, "1"):
            value = "passed"
        elif flag in (0, "0"):
            value = "not_reported_passed"
        else:
            value = "unknown"
        if value not in entry["progress_flags"]:
            entry["progress_flags"].append(value)
    for entry in records.values():
        flags = set(entry["progress_flags"])
        entry["progress_pass"] = flags == {"passed"}
        entry["progress_conflict"] = "passed" in flags and len(flags) > 1
        entry["grade_progress_disagreement"] = (
            entry["grade_pass"] and "not_reported_passed" in flags
        )
        entry["progress_pass_without_grade_pass"] = entry["progress_pass"] and not entry["grade_pass"]
    return records
