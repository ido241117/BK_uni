"""Independent checks of an experimental allocation, without invoking CP-SAT."""
from __future__ import annotations

from typing import Any
from .whole_credits import whole_units as _units
from .credit_preferences import normalize_preferences, describe_preferences
from .course_offerings import normalize_offerings, describe_offerings


def validate_allocation_experiment(data: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    if result.get("scope") != "allocation_experiment_not_graduation_plan":
        raise ValueError("Kết quả không thuộc mô hình phân bổ thử")
    if result.get("status") not in {"optimal", "feasible"}:
        if result.get("status") not in {"infeasible", "unknown", "model_invalid"} or result.get("terms") is not None or result.get("allocations") is not None:
            raise ValueError("Trạng thái kết quả không hợp lệ")
        return {"valid": None, "issues": [], "reason": "no_schedule_to_validate"}
    if not isinstance(result.get("terms"), list) or not isinstance(result.get("allocations"), dict):
        raise ValueError("Thiếu lịch hoặc phân bổ khối")
    courses = {c["code"].strip().upper(): c for c in data["courses"]}
    enabled = [t["code"].strip() for t in data["terms"] if t["enabled"]]
    maxima = {t["code"].strip(): _units(t["max_credits"]) for t in data["terms"] if t["enabled"]}
    preferences = normalize_preferences(data.get("credit_preferences"), enabled)
    offerings = normalize_offerings(data.get("offerings"), list(courses), [t["code"].strip() for t in data["terms"]])
    order = {term: i for i, term in enumerate(enabled)}
    groups = {g["id"].strip(): g for g in data["groups"]}
    completed = {c.strip().upper() for c in data["completed"]}
    prior_completed = {c.strip().upper() for c in data.get("prior_completed", [])}
    issues: list[dict[str, Any]] = []
    seen_terms = set()
    placements: dict[str, list[str]] = {}
    credit_totals = {term: 0 for term in enabled}
    free_total = 0
    free_step = 1000
    for term in result["terms"]:
        if not isinstance(term, dict) or not isinstance(term.get("courses"), list):
            raise ValueError("Kỳ kết quả không hợp lệ")
        name, free = term.get("code"), term.get("free_credits_thousandths")
        if not isinstance(name, str) or not isinstance(free, int) or isinstance(free, bool) or free < 0:
            raise ValueError("Kỳ hoặc tín chỉ tự do trong kết quả không hợp lệ")
        if free % free_step:
            issues.append({"code": "free_credit_step_mismatch", "term": name})
        if name in seen_terms or name not in order:
            issues.append({"code": "duplicate_or_disabled_term", "term": name})
        seen_terms.add(name)
        total = free
        free_total += free
        for raw in term["courses"]:
            if not isinstance(raw, str) or not raw.strip():
                raise ValueError("Mã môn trong kết quả không hợp lệ")
            course = raw.strip().upper()
            placements.setdefault(course, []).append(name)
            if course not in courses:
                issues.append({"code": "unexpected_course", "course": course})
            else:
                total += _units(courses[course]["credits"])
            if offerings.get((course, name)) == "confirmed_closed":
                issues.append({"code": "course_confirmed_closed", "course": course, "term": name})
        if name in maxima and total > maxima[name]:
            issues.append({"code": "credit_limit_exceeded", "term": name})
        if name in credit_totals:
            credit_totals[name] += total
    if seen_terms != set(enabled):
        issues.append({"code": "enabled_term_set_mismatch"})
    if free_total != _units(data["free_credits"]):
        issues.append({"code": "free_credits_mismatch"})
    if result.get("preference_results") != describe_preferences(preferences, credit_totals, maxima):
        issues.append({"code": "credit_preference_report_mismatch"})
    normalized_terms = [{"code": term["code"], "courses": [c.strip().upper() for c in term["courses"]]} for term in result["terms"]]
    if result.get("offering_assessments") != describe_offerings(offerings, normalized_terms):
        issues.append({"code": "offering_assessment_mismatch"})
    for course, item in courses.items():
        count = len(placements.get(course, []))
        if count > 1 or (item["mandatory"] and count != 1):
            issues.append({"code": "course_placement_invalid", "course": course})
    for move in data["moves"] or []:
        c, term = move["course_code"].strip().upper(), move["term_code"].strip()
        if placements.get(c) != [term]:
            issues.append({"code": "fixed_course_not_respected", "course": c})
    for relation in data["relations"]:
        target, dependency, kind = relation["course"].strip().upper(), relation["related_course"].strip().upper(), relation["type"]
        if target not in placements or dependency in completed or (kind == "prior" and dependency in prior_completed):
            continue
        target_slots, dependency_slots = placements[target], placements.get(dependency, [])
        if len(target_slots) != 1 or len(dependency_slots) != 1 or target_slots[0] not in order or dependency_slots[0] not in order:
            issues.append({"code": "dependency_missing_or_invalid", "course": target, "related_course": dependency})
            continue
        if (kind in {"prerequisite", "prior"} and order[dependency_slots[0]] >= order[target_slots[0]]) or (kind == "corequisite" and order[dependency_slots[0]] > order[target_slots[0]]):
            issues.append({"code": "relation_order_violation", "course": target, "related_course": dependency})
    if set(result["allocations"]) != set(groups):
        issues.append({"code": "group_set_mismatch"})
    allocated: set[str] = set()
    for gid, group in groups.items():
        allocation = result["allocations"].get(gid, [])
        if not isinstance(allocation, list):
            raise ValueError("Phân bổ khối không hợp lệ")
        allowed = {c.strip().upper() for c in group["courses"]}
        total = 0
        valid_courses = set()
        for raw in allocation:
            if not isinstance(raw, str) or not raw.strip():
                raise ValueError("Mã môn phân bổ không hợp lệ")
            c = raw.strip().upper()
            if c in allocated:
                issues.append({"code": "course_allocated_multiple_times", "course": c})
            allocated.add(c)
            if c not in allowed or c not in courses or len(placements.get(c, [])) != 1:
                issues.append({"code": "invalid_group_allocation", "group": gid, "course": c})
            else:
                total += _units(courses[c]["credits"])
                valid_courses.add(c)
        if total < _units(group["remaining_credits"]):
            issues.append({"code": "group_credit_shortfall", "group": gid})
        if len(valid_courses) < group.get("remaining_courses", 0):
            issues.append({"code": "group_course_count_shortfall", "group": gid})
    return {"valid": not issues, "issues": issues}
