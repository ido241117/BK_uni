"""Surplus electives of the ASP planner (QD 285 art. 20.1): an elective group has a minimum and no maximum.

A course beyond the minimum counts in another group that accepts it, or it is unused: no accumulated
credits, no GPA. The random comparison at the end checks the solver against brute force over the
validator, on small instances with several groups, transfers, records, pins and milestones.
"""
from __future__ import annotations

import itertools
import json
import random

import pytest

from Planner.asp.adapter import prepare, solve
from Planner.asp.driver import Planner
from Planner.asp.model.facts import FixtureError
from Planner.asp.model.normalize import normalize
from Planner.asp.model.report import warning_items
from Planner.asp.model.student_report import build_student_report
from Planner.asp.run import GRADING_FILE
from Planner.asp.validate import validate_plan

TERMS = ["251", "252", "261", "262"]   # 252 is the current one


def case(groups=None, courses=None, free=3, passed=(), locked=None, free_choices=(), overrides=None,
         outside=(), milestone=None, min_load=0, cap=None) -> tuple[dict, dict]:
    """Course A is required. ``groups``: [{"name", "credits", "members", ...}], by default D (3 of D1-D3)."""
    courses = {"A": 3, **(courses or {"D1": 3, "D2": 3, "D3": 3})}
    groups = groups or [{"name": "D", "credits": 3, "members": ["D1", "D2", "D3"]}]
    rows = [{"name": "Required", "kind": "required", "required_credits": None, "members": ["A"]}]
    rows += [{"name": g["name"], "kind": "elective", "required_credits": g["credits"], "members": list(g["members"]),
              **{k: g[k] for k in ("surplus_transferable", "surplus_to") if k in g}} for g in groups]
    if free is not None:
        rows.append({"name": "Free", "kind": "elective", "pool_scope": "any", "required_credits": free, "members": []})
    fixture = {
        "curriculum": {"code": "CASE", "name": "Case", "cohort": 2025, "duration_years": 4,
                       "min_semester_credits": min_load, "max_semester_credits": 25},
        "rules": {"graduation_thresholds": {"thesis": milestone}} if milestone else {},
        "semesters": TERMS,
        "courses": [{"code": c, "name": c, "credits": n} for c, n in courses.items()],
        "curriculum_courses": [{"course_code": c} for c in courses if c not in outside],
        "course_relations": [], "course_groups": rows,
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {"current_semester": "252", "target_specialization": None,
                    "student_courses": [{"course_code": c, "status": "completed"} for c in passed],
                    "free_choices": list(free_choices), "block_overrides": overrides or {}},
        **({"graduation_courses": {"thesis": "A"}} if milestone else {}),
    }
    scenario = {"id": "t", "in_progress_results": {}, "preferences": {"order": ["S1", "S2"]},
                "locked": [{"course_code": c, "semester_code": s} for c, s in (locked or {}).items()],
                **({"max_credits": cap} if cap else {})}
    return fixture, scenario


def planned(result: dict) -> set[str]:
    return {c for s in result["semesters"] for c in s["courses"]}


def free_block(fx: dict, sc: dict) -> dict:
    return next(g for g in normalize(fx, sc)["course_groups"] if g.get("_free_slots"))


NOT_TRANSFERABLE = [{"name": "D", "credits": 3, "members": ["D1", "D2", "D3"], "surplus_transferable": False}]


# --- which courses count ----------------------------------------------------------------------

def test_the_solver_never_adds_a_surplus_course_to_fill_a_term():
    fx, sc = case(min_load=11)     # A + one of D + 3 free credits: 9, below the school minimum
    result = solve(fx, sc)
    assert result["status"] == "OPTIMAL"
    assert len(planned(result) & {"D1", "D2", "D3"}) == 1


def test_an_unrequested_surplus_course_is_rejected_and_a_requested_one_is_not():
    fx, sc = case(NOT_TRANSFERABLE, free=None)
    rows = [{"semester_code": "261", "courses": ["A", "D1", "D2"]}]
    draft = 'draft("A",4). draft("D1",4). draft("D2",4).'      # 261 is term 4: the calendar counts summer 253
    assert any(e.endswith("counts toward no group and was not requested") for e in validate_plan(fx, sc, rows))
    broken = Planner(*prepare(fx, sc)).check(draft)
    assert len(broken) == 1 and broken[0].startswith("viol(surplus,")
    asked_fx, asked_sc = case(NOT_TRANSFERABLE, free=None, locked={"D1": "261", "D2": "261"})
    assert validate_plan(asked_fx, asked_sc, rows) == []
    assert Planner(*prepare(asked_fx, asked_sc)).check(draft) == []


def test_passed_surplus_is_valid_and_fills_the_free_block_only_when_transferable():
    for groups, units in ((None, 0), (NOT_TRANSFERABLE, 3)):
        fx, sc = case(groups, passed=["D1", "D2"])
        result = solve(fx, sc)
        assert result["status"] == "OPTIMAL"
        assert sum(c.startswith("FREE_") for c in planned(result)) == units


def test_unused_credits_do_not_count_toward_a_milestone():
    """9 of the 12 program credits are needed for A, which itself does not count. D1 + D2 + D3 passed give
    9 credits, but only 6 count (3 for D, 3 free); the free block is then full and no plan can add any."""
    fx, sc = case(free=3, passed=["D1", "D2", "D3"], milestone=0.75)
    assert solve(fx, sc)["status"] == "UNSAT"
    assert validate_plan(fx, sc, [{"semester_code": "261", "courses": ["A"]}]) != []
    fx, sc = case(free=3, passed=["D1", "D2", "D3"], milestone=0.6)      # 6 credits are enough
    assert solve(fx, sc)["status"] == "OPTIMAL"


def test_surplus_to_names_another_group():
    courses = {"C1": 3, "C2": 3, "D1": 3}
    groups = [{"name": "C", "credits": 3, "members": ["C1", "C2"], "surplus_to": ["D"]},
              {"name": "D", "credits": 3, "members": ["D1"]}]
    fx, sc = case(groups, courses, free=None, passed=["C1", "C2"])
    assert planned(solve(fx, sc)) == {"A"}
    groups[0]["surplus_to"] = ["nowhere"]
    with pytest.raises(FixtureError, match="surplus_to"):
        normalize(case(groups, courses)[0])


def test_free_choices_beyond_the_free_block_stay_planned():
    fx, sc = case(courses={"D1": 3, "D2": 3, "D3": 3, "X": 4, "Y": 3}, outside=["X", "Y"], free=3,
                  free_choices=["X", "Y"], locked={"X": "261", "Y": "261"})
    result = solve(fx, sc)
    assert result["status"] == "OPTIMAL" and {"X", "Y"} <= planned(result)
    assert validate_plan(fx, sc, result["semesters"]) == []


# --- GPA and warnings -------------------------------------------------------------------------

def graded(fx: dict, grades: dict[str, str]) -> None:
    fx["policy"] = {"grading": json.loads(GRADING_FILE.read_text(encoding="utf-8"))}
    fx["student"]["student_courses"] = [{"course_code": c, "status": "completed"} for c in grades]
    fx["student"]["scores"] = [{"code": c, "score": None, "letter": g} for c, g in grades.items()]


def gpa(fx: dict, sc: dict, courses: list[str]) -> float:
    rows = [{"semester_code": "261", "courses": courses, "credits": 0}]
    return build_student_report(normalize(fx, sc), sc, {"status": "OPTIMAL", "semesters": rows})[0]["gpa"]["gpa_4"]


def test_gpa_counts_the_best_courses_and_leaves_the_surplus_out():
    fx, sc = case(NOT_TRANSFERABLE)
    graded(fx, {"A": "B", "D1": "C", "D2": "A"})         # 3.0, 2.0, 4.0
    assert gpa(fx, sc, ["FREE_3_01", "FREE_3_02", "FREE_3_03"]) == 3.5
    fx, sc = case()                                      # D passes its surplus on: D3 counts too, D1 does not
    graded(fx, {"A": "B", "D1": "C", "D2": "A", "D3": "B"})
    assert gpa(fx, sc, []) == 3.33


def test_surplus_and_ineligible_choices_are_reported():
    units = {f"FREE_3_{j:02d}": "261" for j in (1, 2, 3)}
    fx, sc = case(NOT_TRANSFERABLE, passed=["A", "D1", "D2"])
    (item,) = [i for i in warning_items(fx, sc, units) if i["kind"] == "surplus"]
    assert item["counts_in"] is None
    fx, sc = case(passed=["A", "D1", "D2"])
    (item,) = [i for i in warning_items(fx, sc, {}) if i["kind"] == "surplus"]
    assert item["counts_in"] == "Free"
    fx, sc = case(NOT_TRANSFERABLE, passed=["A", "D1", "D2"], overrides={"D1": "Free"})
    assert [i["kind"] for i in warning_items(fx, sc, {}) if i["kind"].startswith("surplus")] == ["surplus_ineligible"]
    assert solve(fx, sc)["semesters"] == []              # the choice is applied all the same


# --- against brute force ------------------------------------------------------------------------

def random_case(seed: int) -> tuple[dict, dict]:
    rng = random.Random(seed)
    sizes = rng.choice([[3], [2, 3, 4]])
    names = ["C1", "C2", "D1", "D2", *rng.choice([[], ["C3"], ["D3"]])]
    courses = {c: rng.choice(sizes) for c in names}
    groups = []
    for g, other in (("C", "D"), ("D", "C")):
        group = {"name": g, "credits": rng.choice([2, 3, 3, 5]), "members": [c for c in names if c[0] == g]}
        if rng.random() < 0.4:
            group["surplus_transferable"] = False
        elif rng.random() < 0.3:
            group["surplus_to"] = [other]
        groups.append(group)
    free = rng.choice([2, 3, 5]) if rng.random() < 0.7 else None
    outside, free_choices = [], []
    if rng.random() < 0.4:
        courses["X"] = rng.choice(sizes)
        outside = ["X"]
        if rng.random() < 0.5:
            free_choices = ["X"]
    if free and rng.random() < 0.2:
        free_choices.append("D1")     # a curriculum elective chosen as a free elective
    passed = [c for c in courses if rng.random() < 0.4]
    open_ = [c for c in ("A", *courses) if c not in passed]
    locked = {c: rng.choice(TERMS[2:]) for c in open_ if rng.random() < 0.25 or c in free_choices}
    overrides = {rng.choice(passed): rng.choice(["Free", "C"])} if passed and free and rng.random() < 0.3 else None
    return case(groups, courses, free, passed, locked, free_choices, overrides, outside,
                rng.choice([None, 0.4, 0.6, 0.8]), rng.choice([0, 6]), rng.choice([6, 9, None]))


def cost(fx: dict, plan: dict[str, int]) -> tuple[int, int, int]:
    """(credits below the school minimum before the last term, last term, planned credits)."""
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    load = [sum(credits[c] for c, t in plan.items() if t == k) for k in (0, 1)]
    last = max(plan.values(), default=-1)
    floor = fx["curriculum"]["min_semester_credits"]
    return (max(0, floor - load[0]) if last == 1 else 0, last, sum(load))


def brute_force(fx: dict, sc: dict) -> tuple[int, int, int] | None:
    """The best cost over every plan the validator accepts. The free units go to one term; they are split
    only when no plan exists otherwise, as the solver does."""
    units = next((g["members"] for g in fx["course_groups"] if g.get("_free_slots")), [])
    passed = {c["course_code"] for c in fx["student"]["student_courses"]}
    open_ = [c["code"] for c in fx["courses"] if c["code"] not in passed and c["code"] not in units]
    pins = {i["course_code"]: TERMS.index(i["semester_code"]) - 2 for i in sc["locked"]}
    choices = [[pins[c]] if c in pins else [None, 0, 1] for c in open_]
    counts = [(a, b) for a in range(len(units) + 1) for b in range(len(units) + 1 - a)]
    for group in ([x for x in counts if 0 in x], [x for x in counts if 0 not in x]):
        best = None
        for terms in itertools.product(*choices):
            for a, b in group:
                plan = {c: t for c, t in zip(open_, terms) if t is not None}
                plan |= {u: 0 for u in units[:a]} | {u: 1 for u in units[a:a + b]}
                value = cost(fx, plan)
                if best is not None and value >= best:
                    continue
                rows = [{"semester_code": TERMS[k + 2], "courses": [c for c, t in plan.items() if t == k]}
                        for k in (0, 1)]
                if not validate_plan(fx, sc, rows):
                    best = value
        if best is not None:
            return best
    return None


@pytest.mark.parametrize("seed", range(30))
def test_the_solver_matches_brute_force(seed):
    fx, sc = random_case(seed)
    norm = normalize(fx, sc)
    result = solve(fx, sc)
    if not result["semesters"] and result["status"] == "UNSAT":
        assert brute_force(norm, sc) is None
        return
    assert result["status"] == "OPTIMAL"
    assert validate_plan(fx, sc, result["semesters"]) == []
    plan = {c: TERMS.index(s["semester_code"]) - 2 for s in result["semesters"] for c in s["courses"]}
    assert cost(norm, plan) == brute_force(norm, sc)
