"""Thử nghiệm CP-SAT trên dữ liệu giả: chưa phải bộ giải sản phẩm Pods.

Chỉ xếp một tập môn được đưa sẵn, xét quan hệ và giới hạn tín chỉ giả định;
không đọc dữ liệu sinh viên, không xác định môn bắt buộc hay xét tốt nghiệp.
"""
from __future__ import annotations

import math
from typing import Any

from .toy_credits import normalize_toy_credits
from .toy_groups import normalize_toy_groups
from .toy_moves import normalize_fixed_courses


def solve_toy(
    courses: list[str], terms: list[dict[str, Any]], relations: list[dict[str, str]],
    completed: list[str] | None = None, time_limit_seconds: float = 5.0,
    credit_constraints: dict[str, Any] | None = None,
    group_constraints: dict[str, Any] | None = None,
    fixed_courses: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    from ortools.sat.python import cp_model

    def code(value: Any) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Mã môn không hợp lệ")
        return value.strip().upper()

    if not isinstance(courses, list) or not courses:
        raise ValueError("Cần danh sách môn thử nghiệm")
    course_codes = [code(c) for c in courses]
    if len(course_codes) != len(set(course_codes)):
        raise ValueError("Mã môn trùng")
    if completed is not None and not isinstance(completed, list):
        raise ValueError("Danh sách môn đã hoàn thành không hợp lệ")
    done_list = [code(c) for c in (completed or [])]
    done = set(done_list)
    if len(done) != len(done_list) or done.intersection(course_codes):
        raise ValueError("Môn đã hoàn thành bị trùng hoặc vẫn nằm trong danh sách cần xếp")
    if not isinstance(terms, list):
        raise ValueError("Danh sách kỳ không hợp lệ")
    enabled = []
    seen_terms = set()
    for term in terms:
        if not isinstance(term, dict) or not isinstance(term.get("code"), str) or not term["code"].strip() or not isinstance(term.get("enabled"), bool):
            raise ValueError("Kỳ cần mã và trạng thái bật/tắt")
        term_code = term["code"].strip()
        if term_code in seen_terms:
            raise ValueError("Mã kỳ trùng")
        seen_terms.add(term_code)
        if term["enabled"]:
            enabled.append(term_code)
    if not enabled:
        raise ValueError("Cần ít nhất một kỳ được bật")
    if not isinstance(relations, list):
        raise ValueError("Danh sách quan hệ không hợp lệ")
    edges = []
    for relation in relations:
        if not isinstance(relation, dict) or set(relation) != {"course", "related_course", "type"}:
            raise ValueError("Quan hệ không hợp lệ")
        course, related = code(relation["course"]), code(relation["related_course"])
        kind = relation["type"]
        if not isinstance(kind, str) or kind not in {"prerequisite", "corequisite"}:
            raise ValueError("Chưa hỗ trợ loại quan hệ này")
        if course not in course_codes or related not in set(course_codes) | done or course == related:
            raise ValueError("Quan hệ thiếu môn hoặc trỏ về chính môn đó")
        edges.append((course, related, kind))
    if isinstance(time_limit_seconds, bool) or not isinstance(time_limit_seconds, (int, float)) or not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise ValueError("Thời gian giải không hợp lệ")
    credits = normalize_toy_credits(credit_constraints, course_codes, enabled)
    groups = normalize_toy_groups(group_constraints, course_codes, credits is not None)
    optional = set(groups["optional_courses"]) if groups is not None else set()
    fixed = normalize_fixed_courses(fixed_courses, course_codes, enabled)

    model = cp_model.CpModel()
    placements = {(course, i): model.new_bool_var(f"x_{course}_{i}") for course in course_codes for i in range(len(enabled))}
    positions = {}
    selected = {}
    for course in course_codes:
        selected[course] = model.new_bool_var(f"selected_{course}")
        model.add(sum(placements[course, i] for i in range(len(enabled))) == selected[course])
        if course not in optional:
            model.add(selected[course] == 1)
        position = model.new_int_var(0, len(enabled) - 1, f"position_{course}")
        model.add(position == sum(i * placements[course, i] for i in range(len(enabled))))
        positions[course] = position
    for course, term in fixed.items():
        model.add(placements[course, enabled.index(term)] == 1)
    for course, related, kind in edges:
        if related in done:
            continue
        model.add(selected[course] <= selected[related])
        if kind == "prerequisite":
            model.add(positions[related] < positions[course]).only_enforce_if(selected[course])
        else:
            model.add(positions[related] <= positions[course]).only_enforce_if(selected[course])
    free_credit = None
    if groups is not None:
        course_credits, _ = credits
        for group in groups["listed_groups"]:
            model.add(sum(course_credits[c] * selected[c] for c in group["course_codes"]) >= group["minimum_units"])
        free_credit = [model.new_int_var(0, groups["free_elective_units"], f"free_credits_{i}") for i in range(len(enabled))]
        model.add(sum(free_credit) == groups["free_elective_units"])
    if credits is not None:
        course_credits, maxima = credits
        for i, term in enumerate(enabled):
            model.add(sum(course_credits[course] * placements[course, i] for course in course_codes)
                      + (free_credit[i] if free_credit is not None else 0) <= maxima[term])
    last = model.new_int_var(0, len(enabled) - 1, "last_term")
    for position in positions.values():
        model.add(last >= position)
    if free_credit is not None:
        for i, value in enumerate(free_credit):
            active = model.new_bool_var(f"free_active_{i}")
            model.add(value > 0).only_enforce_if(active)
            model.add(value == 0).only_enforce_if(active.Not())
            model.add(last >= i).only_enforce_if(active)
    model.minimize(last)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_seconds)
    status = solver.solve(model)
    status_names = {cp_model.OPTIMAL: "optimal", cp_model.FEASIBLE: "feasible", cp_model.INFEASIBLE: "infeasible",
                    cp_model.MODEL_INVALID: "model_invalid", cp_model.UNKNOWN: "unknown"}
    answer = {"scope": "synthetic_prototype_not_graduation_plan", "status": status_names.get(status, "unknown"), "terms": None}
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        answer["terms"] = [{"code": term, "courses": [c for c in course_codes if solver.value(placements[c, i])]}
                           for i, term in enumerate(enabled)]
        if free_credit is not None:
            for i, term in enumerate(answer["terms"]):
                term["free_elective_credits_thousandths"] = solver.value(free_credit[i])
    return answer
