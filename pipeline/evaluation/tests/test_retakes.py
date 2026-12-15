"""Requested retakes (scenario.retakes) on both production solvers, on the retake cases of the ASP study.

Expected answers are the hand answers in evaluation/constraint_cases/cases/retake/*.toml (each also
checked there against the brute force). Goals are ordered S11, S1, S2 for every solver.
"""
from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import CASES, load, to_input
from evaluation.goals import STUDY_GOALS, study_goals
from evaluation.validate import validate_plan
from planner.model.facts import FixtureError, validate_input
from planner.model.normalize import normalize
from planner.model.report import objective, warning_items
from planner.solvers.asp.asp_set.adapter import solve_asp
from planner.solvers.asp.asp.adapter import solve as solve_asp_opt
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat

SOLVERS = {"asp": lambda fx, sc: solve_asp(fx, sc, None, 30.0, threads=1),
           "cpsat": lambda fx, sc: solve_cpsat(fx, sc, None, 30.0)}
SOLVE_CASES = sorted(p.stem for p in (CASES / "retake").glob("*.toml") if "solve" in load(p))


@pytest.mark.parametrize("solver", SOLVERS)
@pytest.mark.parametrize("name", SOLVE_CASES)
def test_retake_case(solver: str, name: str) -> None:
    case = load(CASES / "retake" / f"{name}.toml")
    fx, sc = to_input(case["instance"])
    expect = case["solve"]["expect"]
    with study_goals():
        r = SOLVERS[solver](fx, sc)
        if expect["graduation"] == "none":  # the request cannot be met: no valid plan
            assert r["status"] == "UNSAT", r["status"]
            assert r["semesters"] == []
            return
        assert r["status"] == "OPTIMAL", r["status"]
        rows = [{"semester_code": s["semester_code"], "courses": s["courses"]} for s in r["semesters"]]
        assert validate_plan(fx, sc, rows) == []
        plan = {c: row["semester_code"] for row in rows for c in row["courses"]}
        goals = dict(zip(STUDY_GOALS, objective(normalize(fx), sc, plan)))
    assert r["graduation_semester"] == expect["graduation"]
    assert goals["S2"] == expect["S2"]
    for course in sc["retakes"]:
        assert course in plan  # the request is obeyed


@pytest.mark.parametrize("solver", SOLVERS)
def test_all_passed_no_request_gives_empty_plan(solver: str) -> None:
    """cases/degree/11: every requirement met, nothing requested -> empty plan, graduation = current term."""
    fx, sc = to_input(load(CASES / "degree" / "11-all-passed-empty-plan.toml")["instance"])
    with study_goals():
        r = SOLVERS[solver](fx, sc)
    assert r["status"] == "OPTIMAL", r["status"]
    assert r["semesters"] == []
    assert r["graduation_semester"] == "252"


def _base() -> tuple[dict, dict]:
    return to_input(load(CASES / "retake" / "03-requested-retake-takes-load.toml")["instance"])


@pytest.mark.parametrize("retakes, message", [
    (["B"], "no recorded attempt"),          # B was never taken
    (["A", "A"], "listed twice"),
    (["Z"], "khong ton tai"),                 # unknown course code
])
def test_retake_request_is_checked(retakes: list[str], message: str) -> None:
    fx, sc = _base()
    sc["retakes"] = retakes
    with pytest.raises(FixtureError, match=message):
        validate_input(normalize(fx), sc)


def test_retake_and_assumed_fail_are_exclusive() -> None:
    fx, sc = _base()
    fx["student"]["student_courses"] = [{"course_code": "A", "status": "failed"}]
    sc["retakes"] = ["A"]
    sc["assumed_fail"] = [{"course_code": "A", "semester_code": "261"}]
    with pytest.raises(FixtureError, match="also in assumed_fail"):
        validate_input(normalize(fx), sc)


def test_post_degree_improvement_retake_warns_but_is_respected():
    case = load(CASES / "pins" / "02-pin-of-passed-course-is-retake.toml")
    fx, sc = to_input(case["instance"])
    items = [i for i in warning_items(fx, sc, {"A": "262", "B": "261"})
             if i["kind"] == "improvement_retake"]

    assert len(items) == 1
    assert items[0]["course"] == "A" and items[0]["semester"] == "262"
    assert "vẫn xếp theo yêu cầu" in items[0]["text"]
    assert "không cộng thêm TC tích lũy" in items[0]["text"]


@pytest.mark.parametrize("solver", ["cpsat", "asp", "asp_opt"])
def test_all_solvers_respect_post_degree_retake_and_return_warning(solver):
    case = load(CASES / "pins" / "02-pin-of-passed-course-is-retake.toml")
    fx, sc = to_input(case["instance"])
    run = {"cpsat": solve_cpsat, "asp": solve_asp, "asp_opt": solve_asp_opt}[solver]
    with study_goals():
        result = run(fx, sc, None, 30.0)

    assert result["status"] == "OPTIMAL"
    assert result["semesters"] == [
        {"semester_code": "261", "courses": ["B"], "credits": 3},
        {"semester_code": "262", "courses": ["A"], "credits": 3},
    ]
    assert any("A học cải thiện ở kỳ 262" in w and "vẫn xếp theo yêu cầu" in w
               for w in result["warnings"])


def test_improvement_retake_before_degree_coursework_does_not_warn():
    case = load(CASES / "pins" / "02-pin-of-passed-course-is-retake.toml")
    fx, sc = to_input(case["instance"])
    sc = {**sc, "locked": [], "retakes": ["A"]}

    items = [i for i in warning_items(fx, sc, {"A": "261", "B": "262"})
             if i["kind"] == "improvement_retake"]

    assert items == []


def test_failed_course_retake_does_not_get_improvement_warning():
    fx, sc = _base()
    fx["student"]["student_courses"] = [{"course_code": "A", "status": "failed"}]

    items = [i for i in warning_items(fx, sc, {"A": "262", "B": "261"})
             if i["kind"] == "improvement_retake"]

    assert items == []
