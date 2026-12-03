"""The ASP planner (planner/solvers/asp_opt: planner.lp, adapter, driver), every mode. Answers by hand.

Fixture ``small()``: 7 courses of 7 credits; required RQ1001, RQ1002, RQ2003, RQ2004 (28 credits)
plus 7 elective credits among EL3001..EL3003; at most 21 credits per regular term. Terms 251 252
253 261 262 263 271 272 (indices 1..8), current 252, nothing passed, summers closed. 35 credits
remain, so at least two regular terms: 261 (index 4) and 262 (index 5).
"""
from __future__ import annotations

import pytest

from evaluation.validate import validate_plan
from planner.solvers.asp_opt.adapter import prepare, solve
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


def test_generate_two_regular_terms() -> None:
    fx = small()
    r = solve(fx, scenario())
    assert r["status"] == "OPTIMAL"
    assert r["graduation_semester"] == "262"                       # 21 + 14 credits
    assert sum(s["credits"] for s in r["semesters"]) == 35          # no credit beyond the minimum
    assert validate_plan(fx, scenario(), [{"semester_code": s["semester_code"], "courses": s["courses"]}
                                          for s in r["semesters"]]) == []


def test_check_reports_the_overloaded_term() -> None:
    p = Planner(*prepare(small(), scenario()))
    draft = " ".join(f'draft("{c}",4).' for c in REQUIRED + ["EL3001"])   # 35 credits in 261
    assert sorted(p.check(draft)) == ["viol(cap,4,0)", "viol(wl,4,0)"]      # school and personal cap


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
