"""Hand cases: school loads are soft; explicit student limits are hard; ST/R1 agree."""
from __future__ import annotations

import pytest

from evaluation.mode_cases.reference import Instance, check, repairs
from evaluation.validate import validate_plan
from planner.model.facts import goal_order, preference_order
from planner.model.report import metrics, warning_items
from planner.solvers.asp.asp_set.adapter import solve_asp
from planner.solvers.asp.asp.adapter import prepare
from planner.solvers.asp.asp.adapter import solve as solve_asp_opt
from planner.solvers.asp.asp.driver import Planner
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat

SOLVERS = {"cpsat": solve_cpsat, "asp": solve_asp, "asp_opt": solve_asp_opt}
FAILURE_SOLVERS = {"cpsat": solve_cpsat, "asp_opt": solve_asp_opt}


def fixture(credits: tuple[int, int]) -> dict:
    return {
        "curriculum": {"code": "R1", "name": "R1", "cohort": 2025, "duration_years": 4,
                       "min_semester_credits": 11, "max_semester_credits": 25},
        "semesters": ["251", "252", "253", "261", "262"],
        "courses": [{"code": c, "name": c, "credits": cr} for c, cr in zip(("A", "B"), credits)],
        "curriculum_courses": [{"course_code": "A"}, {"course_code": "B"}],
        "course_relations": [],
        "course_groups": [{"name": "Required", "kind": "required",
                           "required_credits": None, "members": ["A", "B"]}],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {"current_semester": "252", "student_courses": []},
    }


def scenario(term: str, **extra) -> dict:
    out = {"id": "r1", "in_progress_results": {},
           "locked": [{"course_code": c, "semester_code": term} for c in ("A", "B")]}
    if term.endswith("3"):
        out["summer_opt_in"] = [term]
    out.update(extra)
    return out


def rows(result: dict) -> list[dict]:
    return [{"semester_code": s["semester_code"], "courses": s["courses"]} for s in result["semesters"]]


@pytest.mark.parametrize("solver", SOLVERS)
@pytest.mark.parametrize("term, credits, school_max", [("261", (13, 13), 25), ("253", (7, 6), 12)])
def test_school_overload_is_returned_valid_and_warned(solver, term, credits, school_max):
    fx = fixture(credits)
    sc = scenario(term, semester_targets={term: sum(credits)})
    result = SOLVERS[solver](fx, sc, None, 10.0)

    assert result["status"] == "OPTIMAL", result["status"]
    assert [(s["semester_code"], s["credits"]) for s in result["semesters"]] == [(term, sum(credits))]
    assert validate_plan(fx, sc, rows(result)) == []
    high = [i for i in warning_items(fx, sc, {"A": term, "B": term}) if i["kind"] == "high_credits"]
    assert len(high) == 1
    assert high[0]["semester"] == term and str(sum(credits)) in high[0]["text"] and str(school_max) in high[0]["text"]
    assert any(i["kind"] == "target_over_law" for i in warning_items(fx, sc, {"A": term, "B": term}))
    assert metrics(fx, sc, {"A": term, "B": term})["S11"] == 1
    assert any("vượt mức tham khảo" in warning for warning in result["warnings"])


@pytest.mark.parametrize("solver", SOLVERS)
@pytest.mark.parametrize("limit_kind", ["global", "term"])
@pytest.mark.parametrize("term, credits, student_max", [("261", (13, 13), 25), ("253", (7, 6), 12)])
def test_explicit_student_caps_still_reject_overload(solver, limit_kind, term, credits, student_max):
    fx = fixture(credits)
    extra = {"max_credits": student_max} if limit_kind == "global" else {
        "semester_limits": {term: {"max": student_max}}}
    sc = scenario(term, **extra)
    result = SOLVERS[solver](fx, sc, None, 10.0)

    assert result["status"] == "UNSAT", result["status"]
    errors = validate_plan(fx, sc, [{"semester_code": term, "courses": ["A", "B"]}])
    assert errors == [f"ky {term}: {sum(credits)} TC vuot toi da {student_max}"]


def test_optimized_check_and_reference_still_report_student_cap():
    fx = fixture((13, 13))
    sc = scenario("261", max_credits=25)
    plan = {"A": "261", "B": "261"}

    assert check(Instance(fx, sc), plan) == frozenset({("cap", "261")})
    planner = Planner(*prepare(fx, sc))
    draft = 'draft("A",4). draft("B",4).'
    assert planner.check(draft) == ["viol(cap,4,0)"]


@pytest.mark.parametrize("solver", SOLVERS)
def test_semester_target_cannot_override_student_cap(solver):
    fx = fixture((13, 13))
    sc = scenario("261", max_credits=25, semester_targets={"261": 26})

    assert SOLVERS[solver](fx, sc, None, 10.0)["status"] == "UNSAT"


@pytest.mark.parametrize("solver", SOLVERS)
def test_semester_target_deviation_is_optimized_by_every_solver(solver):
    fx = fixture((13, 13))
    sc = {"id": "st", "in_progress_results": {}, "semester_targets": {"261": 13}}
    result = SOLVERS[solver](fx, sc, None, 10.0)

    assert result["status"] == "OPTIMAL", result["status"]
    # ST = 0 for 13 + 13. Putting both courses in 261 would have ST = 13.
    assert [(s["semester_code"], s["credits"]) for s in result["semesters"]] == [("261", 13), ("262", 13)]
    assert validate_plan(fx, sc, rows(result)) == []


@pytest.mark.parametrize("solver", SOLVERS)
def test_previous_plan_activates_r1_only_for_revision(solver):
    fx = fixture((13, 13))
    fx["courses"].append({"code": "C", "name": "C", "credits": 13})
    fx["curriculum_courses"].append({"course_code": "C"})
    fx["course_groups"] = [
        {"name": "Required", "kind": "required", "required_credits": None, "members": ["A"]},
        {"name": "Elective", "kind": "elective", "required_credits": 13, "members": ["B", "C"]},
    ]
    sc = {"id": "revision", "in_progress_results": {}}
    previous = {"A": "261", "C": "262"}

    assert "R1" not in preference_order(fx, sc)
    order = goal_order(fx, sc, previous)
    assert "R1" in order and order.index("R1") == order.index("S11") + 1
    assert not {"S3", "S9"} & set(order)
    result = SOLVERS[solver](fx, sc, previous, 10.0, strict=True) if solver == "cpsat" else \
        SOLVERS[solver](fx, sc, previous, 10.0)

    assert result["status"] == "OPTIMAL", result["status"]
    plan = {c: s["semester_code"] for s in result["semesters"] for c in s["courses"]}
    assert plan == previous
    assert metrics(fx, sc, plan, previous)["R1"] == 0
    # Terms before the current term are not revision cells, in either solver or scorer.
    ignored = {**previous, "B": "251"}
    ignored_result = SOLVERS[solver](fx, sc, ignored, 10.0, strict=True) if solver == "cpsat" else \
        SOLVERS[solver](fx, sc, ignored, 10.0)
    ignored_plan = {c: s["semester_code"] for s in ignored_result["semesters"] for c in s["courses"]}
    assert ignored_plan == previous
    assert metrics(fx, sc, plan, ignored)["R1"] == 0


@pytest.mark.parametrize("term, credits", [("261", (13, 13)), ("253", (7, 6))])
def test_optimized_check_repair_and_reference_allow_school_overload(term, credits):
    fx = fixture(credits)
    sc = scenario(term)
    plan = {"A": term, "B": term}
    inst = Instance(fx, sc)

    assert check(inst, plan) == frozenset()
    assert repairs(inst) == [frozenset()]
    planner = Planner(*prepare(fx, sc))
    draft = " ".join(f'draft("{c}",{4 if term == "261" else 3}).' for c in ("A", "B"))
    assert planner.check(draft) == []
    relaxed, repaired = planner.repairs(1)[0]
    assert relaxed == [] and repaired


@pytest.mark.parametrize("solver", FAILURE_SOLVERS)
def test_fixed_failed_attempt_counts_toward_overload(solver):
    fx = fixture((20, 6))
    sc = scenario("261")
    sc["locked"] = [{"course_code": "A", "semester_code": "261"},
                    {"course_code": "B", "semester_code": "262"}]
    sc["assumed_fail"] = [{"course_code": "B", "semester_code": "261"}]
    result = FAILURE_SOLVERS[solver](fx, sc, None, 10.0)

    assert result["status"] == "OPTIMAL", result["status"]
    term = next(s for s in result["semesters"] if s["semester_code"] == "261")
    assert term["credits"] == 26 and term["failed_attempts"] == ["B"]
    assert validate_plan(fx, sc, rows(result)) == []
    assert any("Kỳ 261 có 26 TC, vượt mức tham khảo 25 TC" in warning for warning in result["warnings"])
    assert metrics(fx, sc, {"A": "261", "B": "262"})["S11"] == 1
