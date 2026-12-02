"""Requested retakes (scenario.retakes) on both production solvers, on the retake cases of the ASP study.

Expected answers are the hand answers in evaluation/asp_ablation/cases/retake/*.toml (each also
checked there against the brute force). Goals are the study goals S1, S2, S11 for every solver.
"""
from __future__ import annotations

import pytest

from evaluation.asp_ablation.engines import study_goals
from evaluation.asp_ablation.run_cases import CASES, load, to_input
from evaluation.validate import validate_plan
from planner.model.facts import FixtureError, validate_input
from planner.model.normalize import normalize
from planner.model.report import objective
from planner.solvers.asp.adapter import solve_asp
from planner.solvers.cpsat import solve_cpsat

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
        s1, s2, _ = objective(normalize(fx), sc, plan)
    assert r["graduation_semester"] == expect["graduation"]
    assert s2 == expect["S2"]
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
