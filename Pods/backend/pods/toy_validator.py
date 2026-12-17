"""Kiểm tra độc lập lịch xếp môn thử nghiệm, không gọi CP-SAT.

Đây chưa phải validator tốt nghiệp: không kiểm tra khối hoặc luật trường.
"""
from __future__ import annotations

from typing import Any

from .toy_credits import normalize_toy_credits
from .toy_groups import normalize_toy_groups
from .toy_moves import normalize_fixed_courses


def validate_toy_schedule(
    courses: list[str], terms: list[dict[str, Any]], relations: list[dict[str, str]],
    completed: list[str] | None, result: dict[str, Any],
    credit_constraints: dict[str, Any] | None = None,
    group_constraints: dict[str, Any] | None = None,
    fixed_courses: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Soát đầu ra có nghiệm, trả vi phạm cụ thể mà không sửa lịch."""
    def course_code(value: Any) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Mã môn không hợp lệ")
        return value.strip().upper()

    if not isinstance(courses, list) or not courses or not isinstance(terms, list) or not isinstance(relations, list):
        raise ValueError("Dữ liệu bài thử không hợp lệ")
    required = [course_code(x) for x in courses]
    if len(set(required)) != len(required):
        raise ValueError("Mã môn cần xếp bị trùng")
    if completed is not None and not isinstance(completed, list):
        raise ValueError("Danh sách môn đã hoàn thành không hợp lệ")
    done_list = [course_code(x) for x in (completed or [])]
    done = set(done_list)
    if len(done) != len(done_list) or done.intersection(required):
        raise ValueError("Môn đã hoàn thành trùng hoặc nằm trong danh sách cần xếp")

    all_terms: dict[str, bool] = {}
    order: dict[str, int] = {}
    for term in terms:
        if not isinstance(term, dict) or not isinstance(term.get("code"), str) or not term["code"].strip() or not isinstance(term.get("enabled"), bool):
            raise ValueError("Thông tin kỳ không hợp lệ")
        term_code = term["code"].strip()
        if term_code in all_terms:
            raise ValueError("Mã kỳ bị trùng")
        all_terms[term_code] = term["enabled"]
        if term["enabled"]:
            order[term_code] = len(order)
    if not order:
        raise ValueError("Không có kỳ được bật")
    credits = normalize_toy_credits(credit_constraints, required, list(order))
    groups = normalize_toy_groups(group_constraints, required, credits is not None)
    optional = set(groups["optional_courses"]) if groups is not None else set()
    fixed = normalize_fixed_courses(fixed_courses, required, list(order))

    edges = []
    for relation in relations:
        if not isinstance(relation, dict) or set(relation) != {"course", "related_course", "type"}:
            raise ValueError("Quan hệ không hợp lệ")
        course, related = course_code(relation["course"]), course_code(relation["related_course"])
        kind = relation["type"]
        if not isinstance(kind, str) or kind not in {"prerequisite", "corequisite"}:
            raise ValueError("Chưa hỗ trợ loại quan hệ này")
        if course not in required or related not in set(required) | done or course == related:
            raise ValueError("Quan hệ thiếu môn hoặc trỏ về chính môn đó")
        edges.append((course, related, kind))

    if not isinstance(result, dict) or result.get("scope") != "synthetic_prototype_not_graduation_plan":
        raise ValueError("Kết quả không thuộc mô hình thử nghiệm")
    status = result.get("status")
    if not isinstance(status, str):
        raise ValueError("Trạng thái kết quả không hợp lệ")
    if status not in {"optimal", "feasible"}:
        # The validator does not prove infeasibility or explain why a solver stopped.
        if status not in {"infeasible", "model_invalid", "unknown"} or result.get("terms") is not None:
            raise ValueError("Trạng thái kết quả không hợp lệ")
        return {"valid": None, "scope": "synthetic_constraints_only", "issues": [], "reason": "no_schedule_to_validate"}
    if not isinstance(result.get("terms"), list):
        raise ValueError("Kết quả có nghiệm nhưng thiếu lịch")

    issues: list[dict[str, Any]] = []
    placements: dict[str, list[str]] = {}
    free_by_term: dict[str, int] = {}
    seen_terms: set[str] = set()
    for term in result["terms"]:
        if not isinstance(term, dict) or not isinstance(term.get("code"), str) or not term["code"].strip() or not isinstance(term.get("courses"), list):
            raise ValueError("Kỳ trong kết quả không hợp lệ")
        term_code = term["code"].strip()
        if term_code in seen_terms:
            issues.append({"code": "duplicate_term", "term": term_code})
        seen_terms.add(term_code)
        if term_code not in all_terms:
            issues.append({"code": "unknown_term", "term": term_code})
        elif not all_terms[term_code]:
            issues.append({"code": "disabled_term", "term": term_code})
        if groups is not None:
            free = term.get("free_elective_credits_thousandths")
            if not isinstance(free, int) or isinstance(free, bool) or free < 0:
                raise ValueError("Số tín chỉ tự chọn tự do trong kết quả không hợp lệ")
            free_by_term[term_code] = free_by_term.get(term_code, 0) + free
        elif "free_elective_credits_thousandths" in term:
            issues.append({"code": "unexpected_free_elective_credits", "term": term_code})
        for raw in term["courses"]:
            course = course_code(raw)
            placements.setdefault(course, []).append(term_code)
            if course not in required:
                issues.append({"code": "unexpected_course", "course": course, "term": term_code})

    for course in required:
        actual = placements.get(course, [])
        if not actual and course not in optional:
            issues.append({"code": "missing_course", "course": course})
        elif len(actual) > 1:
            issues.append({"code": "course_scheduled_multiple_times", "course": course})

    for course, term in fixed.items():
        if placements.get(course, []) != [term]:
            issues.append({"code": "fixed_course_not_respected", "course": course, "term": term})

    if credits is not None:
        course_credits, maxima = credits
        for term_code in order:
            # Check the listed schedule independently; duplicates are counted as
            # listed and already reported separately, never silently removed.
            total = sum(course_credits[course] * scheduled.count(term_code)
                        for course, scheduled in placements.items() if course in course_credits) + free_by_term.get(term_code, 0)
            if total > maxima[term_code]:
                issues.append({"code": "credit_maximum_exceeded", "term": term_code,
                               "credits_thousandths": total, "maximum_thousandths": maxima[term_code]})

    if groups is not None:
        course_credits, _ = credits
        for group in groups["listed_groups"]:
            total = sum(course_credits[c] for c in group["course_codes"]
                        if len(placements.get(c, [])) == 1 and placements[c][0] in order)
            if total < group["minimum_units"]:
                issues.append({"code": "listed_group_credits_insufficient", "group_id": group["id"],
                               "credits_thousandths": total, "required_thousandths": group["minimum_units"]})
        free_total = sum(free_by_term.get(term, 0) for term in order)
        if free_total != groups["free_elective_units"]:
            issues.append({"code": "free_elective_credits_mismatch", "credits_thousandths": free_total,
                           "required_thousandths": groups["free_elective_units"]})

    for course, related, kind in edges:
        if related in done:
            continue
        target = placements.get(course, [])
        prior = placements.get(related, [])
        if course in optional and not target:
            continue
        if len(target) == 1 and target[0] in order and not prior and related in optional:
            issues.append({"code": "related_optional_course_missing", "course": course,
                           "related_course": related, "relation_type": kind})
            continue
        # Avoid drawing a conclusion when either placement is absent, duplicated,
        # or in an unknown/disabled term; those violations are already reported.
        if len(target) != 1 or len(prior) != 1 or target[0] not in order or prior[0] not in order:
            continue
        a, b = order[prior[0]], order[target[0]]
        if (kind == "prerequisite" and a >= b) or (kind == "corequisite" and a > b):
            issues.append({"code": "relation_order_violation", "course": course,
                           "related_course": related, "relation_type": kind})
    return {"valid": not issues, "scope": "synthetic_constraints_only", "issues": issues}
