"""Surplus electives (QD 285 art. 20.1): where they may count, which ones count, the student's choices.

The random comparison at the end checks the allocation rules of both solvers against brute force
over the validator, on small instances with several groups, transfers, records and milestones.
"""
from __future__ import annotations

import random

import pytest

from evaluation.constraint_cases.bruteforce import optimum
from evaluation.constraint_cases.case_input import to_input
from evaluation.constraint_cases.solvers import Asp, AspVersion, CpSat
from evaluation.goals import study_goals
from planner.model.facts import FixtureError
from planner.model.input import curriculum_fixture, hcmut_to_term  # noqa: F401
from planner.model.normalize import normalize
from planner.model.report import warning_items
from planner.model.student_report import build_student_report
from planner.tests.test_asp_reports import hcmut_policy

GROUP = {"name": "D", "credits": 3, "members": ["D1", "D2", "D3"]}


def case(**kw) -> tuple[dict, dict]:
    group = {**GROUP, **kw.pop("group", {})}
    base = {"terms": ["251", "252", "261", "262"], "current": "252", "required": ["A"], "electives": [group],
            "courses": {"A": 3, "D1": 3, "D2": 3, "D3": 3}, "free": {"credits": 3, "per": 3},
            "max_load": 24, "min_load": 0}
    return to_input({**base, **kw})


def graded(fx: dict, grades: dict[str, str]) -> dict:
    fx["policy"] = hcmut_policy("grading")
    fx["student"]["student_courses"] = [{"course_code": c, "status": "completed"} for c in grades]
    fx["student"]["attempts"] = [{"course_code": c, "semester_code": "251", "grade": g, "result": "passed"}
                                 for c, g in grades.items()]
    return fx


def gpa(fx: dict, sc: dict, plan: dict[str, list[str]]) -> float:
    rows = [{"semester_code": s, "courses": cs, "credits": 0} for s, cs in plan.items()]
    return build_student_report(normalize(fx, sc), sc, {"status": "OPTIMAL", "semesters": rows})[0]["gpa"]["gpa_4"]


def items(fx: dict, sc: dict, plan: dict[str, str], kind: str = "surplus") -> list[dict]:
    return [i for i in warning_items(fx, sc, plan) if i["kind"] == kind]


# --- destinations ---------------------------------------------------------------------------

def test_khmt_groups_have_no_maximum_and_only_c_transfers() -> None:
    fx = curriculum_fixture()
    assert not any("max_credits" in g or "max_courses" in g for g in fx["course_groups"])
    norm = normalize(fx)
    free = next(g for g in norm["course_groups"] if g.get("_free_slots"))
    sources = [g for g in norm["course_groups"] if g["kind"] == "elective" and not g.get("_free_slots")]
    transferred = [bool(g["members"]) and set(g["members"]) <= set(free["_candidates"]) for g in sources]
    assert transferred == [False, False, True, False]  # A, B, C, D


def test_transferable_surplus_defaults_to_the_free_block() -> None:
    for group, expected in (({}, True), ({"transferable": True}, True), ({"transferable": False}, False)):
        fx, _ = case(group=group)
        free = next(g for g in normalize(fx)["course_groups"] if g.get("_free_slots"))
        assert ("D1" in free["_candidates"]) is expected


def test_unknown_destination_is_an_input_error() -> None:
    with pytest.raises(FixtureError, match="surplus_to"):
        normalize(case(group={"surplus_to": ["nowhere"]})[0])


# --- GPA --------------------------------------------------------------------------------------

def test_gpa_counts_the_best_courses_and_leaves_the_surplus_out() -> None:
    fx, sc = case(group={"transferable": False})
    graded(fx, {"A": "B", "D1": "C", "D2": "A"})  # A = 3.0, C = 2.0, A = 4.0 on three credits each
    assert gpa(fx, sc, {"261": ["FREE_3_1"]}) == 3.5  # (3 + 4) / 2; with D1 it would be 3.0


def test_gpa_counts_a_transferred_surplus_course() -> None:
    fx, sc = case()
    graded(fx, {"A": "B", "D1": "C", "D2": "A", "D3": "B"})
    assert gpa(fx, sc, {}) == 3.33  # A, D2 and D3: (3 + 4 + 3) / 3; D1, the lowest, is unused


# --- the student's choice -----------------------------------------------------------------------

def test_unused_course_is_reported_with_the_choices() -> None:
    fx, sc = case(group={"transferable": False})
    graded(fx, {"A": "B", "D1": "C", "D2": "A"})
    (item,) = items(fx, sc, {"FREE_3_1": "261"})
    assert item["course"] == "D1" and item["counts_in"] is None
    assert [(o["overrides"], o.get("eligible")) for o in item["options"]] == [
        ({"D1": "unused"}, None), ({"D2": "unused"}, None), ({"D1": "Free"}, False)]


def test_transferred_course_is_reported_with_its_group() -> None:
    fx, sc = case()
    graded(fx, {"A": "B", "D1": "C", "D2": "A"})
    (item,) = items(fx, sc, {})
    assert item["counts_in"] == "Free"


def test_each_choice_is_applied_and_a_lower_gpa_is_reported() -> None:
    fx, sc = case(group={"transferable": False})
    graded(fx, {"A": "B", "D1": "C", "D2": "A"})
    fx["student"]["block_overrides"] = {"D2": "unused"}  # count D1 instead of D2
    plan = {"FREE_3_1": "261"}
    assert gpa(fx, sc, {"261": ["FREE_3_1"]}) == 2.5
    assert len(items(fx, sc, plan, "surplus_gpa")) == 1
    fx["student"]["block_overrides"] = {"D1": "unused"}
    assert gpa(fx, sc, {"261": ["FREE_3_1"]}) == 3.5
    assert items(fx, sc, plan, "surplus_gpa") == items(fx, sc, plan) == []


def test_ineligible_choice_is_applied_with_a_warning() -> None:
    fx, sc = case(group={"transferable": False})
    graded(fx, {"A": "B", "D1": "C", "D2": "A"})
    fx["student"]["block_overrides"] = {"D1": "Free"}
    (item,) = items(fx, sc, {}, "surplus_ineligible")
    assert item["course"] == "D1"
    assert gpa(fx, sc, {}) == 3.0  # A, D1 and D2 all count
    result = CpSat().solve({}, fx, sc)
    assert result["semesters"] == [] and result["invalid"] == []


# --- both solvers against brute force ---------------------------------------------------------------

def random_case(seed: int) -> tuple[dict, dict]:
    rng = random.Random(seed)
    sizes = [3, 3, 3] if rng.random() < 0.5 else [2, 3, 4]
    names = ["C1", "C2", "D1", "D2"] + rng.choice([[], ["C3"], ["D3"]])
    courses = {"A": 3, **{c: rng.choice(sizes) for c in names}}
    inst: dict = {"terms": ["251", "252", "261", "262"], "current": "252", "required": ["A"], "courses": courses,
                  "max_load": rng.choice([6, 9, 24]), "min_load": rng.choice([0, 6])}
    groups = []
    for g, other in (("C", "D"), ("D", "C")):
        group = {"name": g, "credits": rng.choice([2, 3, 3, 5]), "members": [c for c in names if c[0] == g]}
        if rng.random() < 0.4:
            group["transferable"] = False
        elif rng.random() < 0.3:
            group["surplus_to"] = [other]
        groups.append(group)
    inst["electives"] = groups
    if rng.random() < 0.7:
        inst["free"] = {"credits": rng.choice([2, 3, 5]), "per": 3}
    if rng.random() < 0.4:
        courses["X"] = rng.choice(sizes)
        inst["outside"] = ["X"]
        if rng.random() < 0.5:
            inst["free_choices"] = ["X"]
    open_, inst["record"], inst["locked"] = [], {}, {}
    for c in courses:
        if c != "A" and rng.random() < 0.45:
            inst["record"][c] = "completed"
        else:
            open_.append(c)
    for c in open_:
        if rng.random() < 0.25:
            inst["locked"][c] = rng.choice(["261", "262"])
    if rng.random() < 0.5:
        inst["milestone"] = {"A": rng.choice([0.4, 0.6, 0.8])}
    if inst["record"] and rng.random() < 0.3:
        inst["overrides"] = {rng.choice(sorted(inst["record"])): rng.choice(["unused", "Free", "C"])}
    return to_input(inst)


ENGINES = {"cp-sat": CpSat(), "asp": Asp(), "legacy": AspVersion("old"), "study-new": AspVersion("new"),
           "study-opt": AspVersion("opt")}


@pytest.mark.parametrize("seed", range(60))
def test_engines_match_brute_force(seed: int) -> None:
    fx, sc = random_case(seed)
    with study_goals():
        best, _, _ = optimum(normalize(fx, sc), sc)
    for name, engine in ENGINES.items():
        run = engine.solve({}, fx, sc)
        assert run["invalid"] == [], (name, run)
        assert run["value"] == best, (name, run, best)
