"""facts.is_offered / facts.offered_types (H8): each precedence step against a hand answer."""

import copy

import pytest

from evaluation.goals import study_goals
from planner.model.facts import is_offered, offered_types
from planner.solvers.asp.asp_set.adapter import solve_asp
from planner.solvers.asp.asp.adapter import solve as solve_asp_opt
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat


def fixture(**extra):
    return {"offerings": {"unknown_policy": "assume-open", "records": []}, **extra}


def test_types_come_only_from_offering_history():
    # The second field is deliberately stale: offered_terms, via offering_history, is the only source.
    fx = fixture(offering_history={"A": ["1", "3"]}, summer_history=[])
    assert offered_types(fx, "A") == {"1", "3"}
    assert offered_types(fx, "B") == {"1", "2", "3"}  # omitted = every term type
    assert offered_types(fx, "FREE_1_1") == {"1", "2", "3"}  # a free slot is any course


def test_offering_soft_ignores_history():
    fx = fixture(offering_history={"A": ["1"]}, rules={"offering_soft": True})
    assert offered_types(fx, "A") == {"1", "2", "3"}


def test_precedence():
    fx = fixture(offering_history={"A": ["1"]}, summer_excluded=["P"],
                 offerings={"unknown_policy": "assume-open", "records": [
                     {"course_code": "A", "semester_code": "262", "status": "confirmed"},
                     {"course_code": "A", "semester_code": "271", "status": "not-offered"}]})
    none = {}
    assert is_offered(fx, none, "A", "261") is True     # type 1
    assert is_offered(fx, none, "A", "272") is False    # type 2, no record
    assert is_offered(fx, none, "A", "262") is True     # confirmed record beats the type
    assert is_offered(fx, none, "A", "271") is False    # not-offered record beats the type
    reported = {"offered": [{"course_code": "A", "semester_code": "271"}],
                "not_offered": [{"course_code": "A", "semester_code": "262"}]}
    assert is_offered(fx, reported, "A", "271") is True   # the student's report beats the record
    assert is_offered(fx, reported, "A", "262") is False
    p_reported = {"offered": [{"course_code": "P", "semester_code": "263"}]}
    assert is_offered(fx, p_reported, "P", "263") is False  # the rule (no projects in summer) beats a report
    assert is_offered(fx, none, "P", "262") is True


SOLVERS = {"cpsat": solve_cpsat, "asp": solve_asp, "asp_opt": solve_asp_opt}


def solver_fixture(required, offered, **extra):
    """One required course per term at most; pins below make each expected answer unambiguous."""
    fx = {
        "curriculum": {"code": "OFFER", "name": "Offering regression", "cohort": 2025,
                       "duration_years": 4, "min_semester_credits": 0, "max_semester_credits": 3},
        "rules": {},
        "semesters": ["251", "252", "253", "261", "262", "263", "271"],
        "courses": [{"code": c, "name": c, "credits": 3} for c in required],
        "curriculum_courses": [{"course_code": c} for c in required],
        "course_relations": [],
        "course_groups": [{"name": "Required", "kind": "required",
                           "required_credits": None, "members": required}],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "offering_history": {c: [str(t) for t in terms] for c, terms in offered.items()},
        "student": {"current_semester": "252",
                    "student_courses": [{"course_code": c, "status": "not-started"} for c in required]},
    }
    fx.update(extra)
    return fx


def solve_with_pin(solver, fx, course, semester, summer_opt_in=()):
    scenario = {"id": "offering", "in_progress_results": {},
                "locked": [{"course_code": course, "semester_code": semester}],
                "summer_opt_in": list(summer_opt_in)}
    with study_goals():
        return SOLVERS[solver](copy.deepcopy(fx), scenario, None, 5.0)


@pytest.mark.parametrize("solver", SOLVERS)
@pytest.mark.parametrize("course,semester,status", [
    ("A", "261", "OPTIMAL"),
    ("A", "262", "UNSAT"),
    ("B", "262", "OPTIMAL"),
    ("B", "261", "UNSAT"),
])
def test_all_solvers_enforce_regular_offered_terms(solver, course, semester, status):
    fx = solver_fixture(["A", "B"], {"A": [1], "B": [2]})
    result = solve_with_pin(solver, fx, course, semester)
    assert result["status"] == status


@pytest.mark.parametrize("solver", SOLVERS)
@pytest.mark.parametrize("reported,status", [
    (False, "UNSAT"),     # the not-offered record holds
    (True, "OPTIMAL"),    # the student's report beats the record (is_offered step 2)
])
def test_report_overrides_not_offered_record(solver, reported, status):
    fx = solver_fixture(["A"], {"A": [1, 2]}, offerings={"unknown_policy": "assume-open", "records": [
        {"course_code": "A", "semester_code": "261", "status": "not-offered"}]})
    scenario = {"id": "offering", "in_progress_results": {},
                "locked": [{"course_code": "A", "semester_code": "261"}]}
    if reported:
        scenario["offered"] = [{"course_code": "A", "semester_code": "261"}]
    with study_goals():
        result = SOLVERS[solver](copy.deepcopy(fx), scenario, None, 5.0)
    assert result["status"] == status


@pytest.mark.parametrize("solver", SOLVERS)
def test_offered_terms_replace_stale_summer_history(solver):
    fx = solver_fixture(["B"], {"B": [1, 2, 3]}, summer_history=[])
    result = solve_with_pin(solver, fx, "B", "253", ["253"])
    assert result["status"] == "OPTIMAL"
    assert result["semesters"][0]["courses"] == ["B"]


@pytest.mark.parametrize("solver", SOLVERS)
@pytest.mark.parametrize("offered,opened,status", [
    ([1, 2, 3], [], "UNSAT"),       # offered, but the student did not open the summer
    ([1, 2], ["253"], "UNSAT"),    # opened, but the internship is not offered in summer
    ([1, 2, 3], ["253"], "OPTIMAL"),
])
def test_internship_has_no_placement_bypass(solver, offered, opened, status):
    fx = solver_fixture(["I"], {"I": offered}, graduation_courses={"internship": "I"})
    result = solve_with_pin(solver, fx, "I", "253", opened)
    assert result["status"] == status
