"""Build and solve a limited experiment from one local student session.

The result is not a graduation decision. Unsupported relation types and
unresolved source requirements block the experiment rather than being ignored.
"""
from __future__ import annotations

from typing import Any

from .experimental_planning import solve_selected_subset
from .group_rules_preview import compare_source_group_rules
from .problem_builder import build_experimental_problem
from .solver_input import build_solver_input
from .whole_credits import whole_units
from .draft_allocation import move_current_courses_to_free


def solve_session_experiment(context: dict[str, Any], catalog: dict[str, Any],
                             public: dict[str, Any], terms: list[dict[str, Any]],
                             assumptions: dict[str, str], free_allocations: list[str] | None = None) -> dict[str, Any]:
    """Solve explicitly chosen future terms, without inventing prior-rule semantics."""
    progress, academic, code = context["progress"], context["academic"], context["curriculum_code"]
    if progress is None or not all(academic["source_availability"].get(k) is True for k in ("grades", "schedule")):
        return {"status": "missing_sources"}
    current = academic["current_semester"]
    if not isinstance(current, str) or len(current) != 5 or not current.isascii() or not current.isdigit() or current[-1] not in "123":
        raise ValueError("Học kỳ hiện tại không hợp lệ")
    if not isinstance(terms, list) or not 1 <= len(terms) <= 18:
        raise ValueError("Cần từ 1 đến 18 học kỳ")
    scenario_terms, maxima = [], {}
    previous = current
    for term in terms:
        if not isinstance(term, dict) or set(term) != {"code", "enabled", "max_credits"}:
            raise ValueError("Thông tin học kỳ không hợp lệ")
        name, enabled, maximum = term["code"], term["enabled"], term["max_credits"]
        if (not isinstance(name, str) or len(name) != 5 or not name.isascii() or not name.isdigit()
                or name[-1] not in "123" or name <= previous or not isinstance(enabled, bool)
                or (maximum is not None and (isinstance(maximum, bool) or not isinstance(maximum, int) or not 0 <= maximum <= 40))):
            raise ValueError("Học kỳ hoặc giới hạn tín chỉ không hợp lệ")
        previous = name
        scenario_terms.append({"code": name, "kind": "summer" if name[-1] == "3" else "main", "enabled": enabled,
                               "credit_preference": None if name[-1] == "3" else {"minimum": 15, "maximum": 18}})
        if enabled:
            maxima[name] = maximum
    if not maxima:
        raise ValueError("Cần ít nhất một học kỳ được chọn")
    scenario = {"terms": scenario_terms, "current_course_assumptions": assumptions}
    comparison = compare_source_group_rules(progress, public, code)
    draft = build_solver_input(catalog, progress, code, academic, scenario, identity_report=context["identity"])
    allocated_credits = move_current_courses_to_free(draft, comparison, free_allocations or [])
    problem = build_experimental_problem(draft, comparison)
    if problem["status"] != "ready_for_experiment":
        return {"status": "input_blocked", "blockers": problem["blockers"]}
    original_free_credits = whole_units(problem["free_credits"]) // 1000
    used_free_credits = min(original_free_credits, allocated_credits)
    problem["free_credits"] = original_free_credits - used_free_credits
    # An unspecified maximum means no user-imposed cap: the sum of all
    # available credits is a natural mathematical bound, not a school rule.
    bound_units = sum(whole_units(c["credits"]) for c in catalog["courses"] if c.get("credits") is not None)
    bound_units += whole_units(problem["free_credits"])
    maxima = {term: bound_units // 1000 if maximum is None else maximum for term, maximum in maxima.items()}
    try:
        solved = solve_selected_subset(draft, problem["selection"], problem["groups"], problem["free_credits"], maxima,
                                       assume_scheduled_enrollment=True, expand_known_dependencies=True,
                                       balance_before_finish=True)
    except ValueError:
        return {"status": "relations_or_inputs_need_review"}
    result = solved["result"]["result"]
    if not solved["result"]["schedule_accepted"]:
        return {"status": "no_validated_solution", "solver_status": result["status"]}
    courses = {course["code"].strip().upper(): course for course in catalog["courses"]}
    output_terms = []
    for term in result["terms"]:
        output_terms.append({"code": term["code"],
            "courses": [{"code": c, "name": courses[c].get("name"), "credits": courses[c].get("credits")}
                        for c in term["courses"]],
            "free_credits": term["free_credits_thousandths"] // 1000})
    return {"status": "experimental_solution", "terms": output_terms,
            "free_allocation": {"courses": free_allocations or [], "assumed_credits": allocated_credits,
                                "applied_credits": used_free_credits, "excess_credits": allocated_credits - used_free_credits},
            "unverified_relation_count": solved["unverified_relation_count"],
            "limitations": solved["limitations"], "scope": "experiment_not_graduation_plan"}
