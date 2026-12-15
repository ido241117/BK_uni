"""Sprint 11 (22/11): yeu cau cua sinh vien duoc tuan theo, khong dap ung thi phai noi ro.

Chay tren dau vao hai mon (two_course_input).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from planner.model.result import plan_map  # noqa: E402
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat  # noqa: E402
from planner.solvers.asp.asp.adapter import prepare, solve as solve_optimized  # noqa: E402
from evaluation.constraint_cases.case_input import to_input  # noqa: E402
from evaluation.validate import validate_plan  # noqa: E402


def lock(code, sem):
    return {"course_code": code, "semester_code": sem}


def two_course_input():
    return to_input({"terms": ["251", "252", "253", "261", "262"], "current": "252",
                     "courses": {"A": 3, "B": 3}, "required": ["A", "B"],
                     "min_load": 0, "max_load": 30})


def test_frozen_summer_pin_still_requires_opt_in_on_implementing_engines():
    fx, closed = two_course_input()
    closed.update({"frozen_semesters": ["253"], "locked": [lock("A", "253")]})
    opened = {**closed, "summer_opt_in": ["253"]}
    row = [{"semester_code": "253", "courses": ["A"]}, {"semester_code": "262", "courses": ["B"]}]
    assert any("sinh vien chua bat" in error for error in validate_plan(fx, closed, row))
    assert validate_plan(fx, opened, row) == []
    for solver in (solve_cpsat, solve_optimized):
        assert solver(fx, closed)["status"] == "UNSAT", solver.__name__
        allowed = solver(fx, opened)
        assert allowed["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"), solver.__name__
        assert plan_map(allowed)["A"] == "253"
        assert validate_plan(fx, opened, allowed["semesters"]) == []


def test_assumed_failure_needs_a_legal_term_on_implementing_engines():
    fx, base = two_course_input()
    valid = {**base, "assumed_fail": [lock("A", "261")]}
    valid_rows = [{"semester_code": "262", "courses": ["A", "B"]}]
    assert validate_plan(fx, valid, valid_rows) == []
    closed = [
        {**valid, "skip_semesters": ["261"]},
        {**base, "assumed_fail": [lock("A", "253")]},
        {**valid, "frozen_semesters": ["261"]},
    ]
    # the failed attempt is an attempt of the plan: the term rules name it as such
    assert any(e.startswith("A (assumed failure)") and "is skipped" in e
               for e in validate_plan(fx, closed[0], valid_rows))
    assert any(e.startswith("A (assumed failure)") and "sinh vien chua bat" in e
               for e in validate_plan(fx, closed[1], valid_rows))
    assert any(e.startswith("A (assumed failure)") and "is frozen" in e
               for e in validate_plan(fx, closed[2], valid_rows))
    for solver in (solve_cpsat, solve_optimized):
        for scenario in closed:
            assert solver(fx, scenario)["status"] == "UNSAT", solver.__name__
        allowed = solver(fx, valid)
        assert allowed["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"), solver.__name__
        assert validate_plan(fx, valid, allowed["semesters"]) == []


def test_study_optimized_encoding_uses_the_same_closed_term_rules():
    from evaluation.constraint_cases.solvers import AspVersion
    fx, closed = two_course_input()
    closed.update({"frozen_semesters": ["253"], "locked": [lock("A", "253")]})
    opened = {**closed, "summer_opt_in": ["253"]}
    failed, failed_valid = two_course_input()
    assert AspVersion("opt").solve({}, fx, closed)["status"] == "UNSAT"
    allowed = AspVersion("opt").solve({}, fx, opened)
    assert allowed["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert {c for row in allowed["semesters"] for c in row["courses"] if row["semester_code"] == "253"} == {"A"}
    for scenario in (
        {**failed_valid, "assumed_fail": [lock("A", "261")], "skip_semesters": ["261"]},
        {**failed_valid, "assumed_fail": [lock("A", "253")]},
        {**failed_valid, "assumed_fail": [lock("A", "261")], "frozen_semesters": ["261"]},
    ):
        assert AspVersion("opt").solve({}, failed, scenario)["status"] == "UNSAT"


def test_check_reports_a_failed_attempt_in_a_closed_term():
    from planner.solvers.asp.asp.driver import Planner
    fx, sc = two_course_input()
    sc["assumed_fail"] = [lock("A", "261")]
    sc["skip_semesters"] = ["261"]
    planner = Planner(*prepare(fx, sc))
    violations = planner.check('draft("A",5). draft("B",5).')
    assert violations and all("skip" in violation for violation in violations)
