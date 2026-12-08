"""The ASP planner (planner/solvers/asp_opt: planner.lp, adapter, driver), every mode. Answers by hand.

Fixture ``small()``: 7 courses of 7 credits; required RQ1001, RQ1002, RQ2003, RQ2004 (28 credits)
plus 7 elective credits among EL3001..EL3003; the school's reference maximum is 21 credits. Terms 251 252
253 261 262 263 271 272 (indices 1..8), current 252, nothing passed, summers closed. 35 credits
remain, so at least two regular terms: 261 (index 4) and 262 (index 5).
"""
from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.validate import validate_plan
from planner.model.report import metrics
from planner.solvers.asp_opt.adapter import active_goals, plan_rows, prepare, run_generate, solve
from planner.solvers.asp_opt.driver import Planner

REQUIRED = ["RQ1001", "RQ1002", "RQ2003", "RQ2004"]
ELECTIVES = ["EL3001", "EL3002", "EL3003"]


def small() -> dict:
    codes = REQUIRED + ELECTIVES
    return {
        "curriculum": {"code": "SMALL", "name": "Small", "cohort": 2025, "duration_years": 4,
                       "min_semester_credits": 14, "max_semester_credits": 21},
        "semesters": ["251", "252", "253", "261", "262", "263", "271", "272"],
        "courses": [{"code": c, "name": c, "credits": 7} for c in codes],
        "curriculum_courses": [{"course_code": c} for c in codes],
        "course_relations": [],
        "course_groups": [
            {"name": "Required", "kind": "required", "required_count": None, "required_credits": None,
             "members": list(REQUIRED)},
            {"name": "Electives", "kind": "elective", "required_count": None, "required_credits": 7,
             "members": list(ELECTIVES)},
        ],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {"current_semester": "252", "student_courses": []},
    }


def scenario(**extra) -> dict:
    return {"id": "t", "in_progress_results": {}, **extra}


def test_generate_prefers_reference_load_over_single_overloaded_term() -> None:
    fx = small()
    r = solve(fx, scenario())
    assert r["status"] == "OPTIMAL"
    # 35 in 261 is feasible but has S11 excess 14; 21 + 14 has S11 = 0 and wins before S1.
    assert r["graduation_semester"] == "262"
    assert [s["credits"] for s in r["semesters"]] == [21, 14]
    assert r["engine_report"]["objective"][0]["level"] == "S11"
    assert validate_plan(fx, scenario(), [{"semester_code": s["semester_code"], "courses": s["courses"]}
                                          for s in r["semesters"]]) == []


def test_check_allows_the_school_overloaded_term() -> None:
    p = Planner(*prepare(small(), scenario()))
    draft = " ".join(f'draft("{c}",4).' for c in REQUIRED + ["EL3001"])   # 35 credits in 261
    assert p.check(draft) == []  # no explicit student cap; school overload is only soft S11


def test_check_refuses_an_unrepresentable_draft() -> None:
    p = Planner(*prepare(small(), scenario()))
    with pytest.raises(ValueError):
        p.check('draft("NOPE",4).')


def test_repairs_of_a_lock_in_a_closed_summer() -> None:
    """RQ1001 locked in summer 253, which the student did not open: give up the lock, or open
    the summer. Each alone is a minimal correction set."""
    sc = scenario(locked=[{"course_code": "RQ1001", "semester_code": "253"}])
    p = Planner(*prepare(small(), sc))
    found = sorted(tuple(r) for r, _ in p.repairs(5))
    assert found == [('relaxed(pin,("RQ1001",3))',), ("relaxed(skip,3)",)]


def test_explanation_of_a_lock_in_a_closed_summer() -> None:
    sc = scenario(locked=[{"course_code": "RQ1001", "semester_code": "253"}])
    p = Planner(*prepare(small(), sc))
    assert p.explanations(3) == [['enf(pin,("RQ1001",3))', "enf(skip,3)"]]


def test_summer_goals_exclude_internship_in_optimized_encoding_and_shared_scorer():
    fx, sc = to_input({
        "terms": ["251", "252", "253", "261", "262"], "current": "252",
        "courses": {"CO3335": 3, "B1001": 3}, "required": ["CO3335", "B1001"],
        "internship": "CO3335", "offered_terms": {"CO3335": [3], "B1001": [1, 2, 3]},
        "min_load": 0, "max_load": 30,
    })
    sc.update({"summer_opt_in": ["253"], "locked": [{"course_code": "CO3335", "semester_code": "253"}]})
    # Default goals activate S7, S9 and S10 together with an opened summer.
    plan = {"CO3335": "253", "B1001": "261"}
    m = metrics(fx, sc, plan)
    assert (m["S7"], m["S9"], m["S10"]) == (0, 0, 0)
    assert m["S7_loads"] == {}
    m = metrics(fx, sc, {"CO3335": "261", "B1001": "253"})
    assert (m["S7"], m["S9"], m["S10"]) == (3, 0, 3)
    def summer_costs(context, run):
        priorities = {priority: goal for goal, priority in active_goals(context["fixture"], context["scenario"])}
        values = {goal: 0 for goal in priorities.values()}
        for priority, cost in zip(run["priorities"], run["cost"]):
            values[priorities[priority]] = cost
        return values["S7"], values["S9"], values["S10"]

    facts, context = prepare(fx, sc)
    run = run_generate(facts, context, 30.0)
    assert run["status"] == "OPTIMAL"
    assert summer_costs(context, run) == (3, 0, 3)
    assert validate_plan(fx, sc, plan_rows(run, context)) == []
    regular = {**sc, "locked": [*sc["locked"], {"course_code": "B1001", "semester_code": "261"}]}
    facts, context = prepare(fx, regular)
    run = run_generate(facts, context, 30.0)
    assert run["status"] == "OPTIMAL"
    assert summer_costs(context, run) == (0, 0, 0)
    assert validate_plan(fx, regular, plan_rows(run, context)) == []
