"""R5: whole-course allocation between origin electives and free electives.

Expected plans are constructed here rather than copied from solver output. The
adapter matrix also covers both frozen study encodings, without running a cohort
or a benchmark.
"""
from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.constraint_cases.solvers import Asp, AspVersion, CpSat
from evaluation.validate import validate_plan
from planner.model.normalize import normalize
from planner.model.student_requests import pin_rule_breaks
from planner.solvers.asp_opt.adapter import solve as solve_optimized


ENGINES = {
    "cp-sat": CpSat(),
    "asp": Asp(),
    "legacy": AspVersion("old"),
    "study-new": AspVersion("new"),
    "study-opt": AspVersion("opt"),
}
OK = {"OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"}


def make_case(kind: str) -> tuple[dict, dict, dict[str, list[str]], int]:
    """Return fixture, scenario, a known-answer plan, and its minimum future credits."""
    inst = {
        "terms": ["251", "252", "261", "262", "271", "272"],
        "current": "252", "required": ["A", "B"], "courses": {"A": 3, "B": 3},
        "min_load": 0, "max_load": 30,
    }
    if kind == "surplus":
        pool = [f"C{i}" for i in range(1, 10)]  # 27 credits in the origin pool
        inst["courses"].update({c: 3 for c in pool})
        inst["electives"] = [{"name": "C", "credits": 15, "members": pool}]
        inst["free"] = {"credits": 6, "per": 3}
        plan = {"261": ["A", "B", *pool[:7]]}  # five at C, two whole surplus courses at Free
        minimum = 27
    elif kind == "capped":
        inst["courses"].update({"D1": 3, "D2": 3, "D3": 3})
        inst["electives"] = [{"name": "D", "credits": 3, "max_credits": 3,
                              "members": ["D1", "D2", "D3"]}]
        inst["free"] = {"credits": 9, "per": 3}
        plan = {"261": ["A", "B", "D1", "FREE_3_1", "FREE_3_2", "FREE_3_3"]}  # no D surplus at Free
        minimum = 18
    elif kind == "outside":
        inst["courses"]["X"] = 3
        inst["outside"] = ["X"]
        inst["free"] = {"credits": 3, "per": 3}
        plan = {"261": ["A", "B", "X"]}
        minimum = 9
    elif kind == "fractional":
        inst["courses"].update({f"C{i}": 4 for i in range(1, 5)})
        inst["electives"] = [{"name": "C", "credits": 15,
                              "members": [f"C{i}" for i in range(1, 5)]}]
        inst["free"] = {"credits": 1, "per": 1}
        plan = {"261": ["A", "B", "C1", "C2", "C3", "C4"]}  # invalid: 16 - 15 is not a course
        minimum = 23  # the valid completion adds FREE_3_1, for 16 + 6 + 1 actual credits
    elif kind == "no-free-block":
        inst["courses"].update({"E1": 3, "E2": 3})
        inst["prereq"] = [["B", "A"]]
        inst["min_load"] = 6  # S11, not an artificial hard cap, puts one group-less E in 261
        plan = {"261": ["A", "E1"], "262": ["B"]}
        minimum = 9
    else:
        raise ValueError(kind)
    fx, sc = to_input(inst)
    rows = [{"semester_code": sem, "courses": courses} for sem, courses in plan.items()]
    return fx, sc, rows, minimum


def cells(rows: list[dict]) -> set[tuple[str, str]]:
    return {(course, row["semester_code"]) for row in rows for course in row["courses"]}


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
@pytest.mark.parametrize("kind", ["surplus", "capped", "outside", "no-free-block"])
def test_valid_free_allocations_pass_exact_plan_checks(engine: str, kind: str) -> None:
    fx, sc, rows, _ = make_case(kind)
    assert validate_plan(fx, sc, rows) == []
    checked = ENGINES[engine].check({}, fx, sc, cells(rows))
    assert checked["accepted"], checked["status"]
    assert checked["plan"] == cells(rows)


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
def test_capped_group_beyond_its_cap_breaks_the_regulation(engine: str) -> None:
    fx, sc, _, _ = make_case("capped")
    rows = [{"semester_code": "261", "courses": ["A", "B", "D1", "D2", "FREE_3_1", "FREE_3_2", "FREE_3_3"]}]
    errors = validate_plan(fx, sc, rows)
    assert errors == ["group 'D': 6 credits taken beyond its maximum of 3"], errors
    checked = ENGINES[engine].check({}, fx, sc, cells(rows))
    assert not checked["accepted"], checked["status"]
    # D2 and D3 are not surplus: they are no free-elective candidates.
    free = next(group for group in normalize(fx)["course_groups"] if group.get("_free_slots"))
    assert not {"D1", "D2", "D3"} & set(free["_free_candidates"])


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
def test_record_over_a_cap_leaves_no_valid_plan(engine: str) -> None:
    fx, sc, _, _ = make_case("capped")
    fx["student"]["student_courses"] = [
        {"course_code": course, "status": "completed"} for course in ("D1", "D2")
    ]
    rows = [{"semester_code": "261", "courses": ["A", "B", "FREE_3_1", "FREE_3_2", "FREE_3_3"]}]
    assert validate_plan(fx, sc, rows) == ["group 'D': 6 credits taken beyond its maximum of 3"]
    assert not ENGINES[engine].check({}, fx, sc, cells(rows))["accepted"]
    assert ENGINES[engine].solve({}, fx, sc)["status"] not in OK


def test_nonuniform_origin_pool_also_rejects_unallocated_free_credit() -> None:
    fx, sc, rows, _ = make_case("fractional")
    next(row for row in fx["courses"] if row["code"] == "C1")["credits"] = 3  # 3 + 4 + 4 + 4 = 15
    errors = validate_plan(fx, sc, rows)
    assert any(error.endswith("TC tu chon tu do") for error in errors), errors
    for name in ("cp-sat", "asp"):
        checked = ENGINES[name].check({}, fx, sc, cells(rows))
        assert not checked["accepted"], name
        generated = ENGINES[name].solve({}, fx, sc)
        assert generated["status"] in OK, generated
        assert generated["invalid"] == []
        credits = {row["code"]: row["credits"] for row in normalize(fx)["courses"]}
        assert sum(credits[course] for row in generated["semesters"]
                   for course in row["courses"]) == 22


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
def test_fractional_excess_is_rejected_by_exact_plan_checks(engine: str) -> None:
    fx, sc, rows, _ = make_case("fractional")
    errors = validate_plan(fx, sc, rows)
    assert any(error.endswith("TC tu chon tu do") for error in errors), errors
    checked = ENGINES[engine].check({}, fx, sc, cells(rows))
    assert not checked["accepted"]
    assert checked["plan"] is None


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
@pytest.mark.parametrize("kind", ["surplus", "capped", "outside", "fractional", "no-free-block"])
def test_generation_uses_no_unnecessary_credits(engine: str, kind: str) -> None:
    fx, sc, _, minimum = make_case(kind)
    run = ENGINES[engine].solve({}, fx, sc)
    assert run["status"] in OK, run
    assert run["invalid"] == []
    rows = run["semesters"]
    credits = {row["code"]: row["credits"] for row in normalize(fx)["courses"]}  # includes FREE slots
    assert sum(credits[course] for row in rows for course in row["courses"]) == minimum
    if kind == "no-free-block":
        assert run["value"] == (0, 2, 9)  # study order S11, S1, S2: E fills the light first term
        placements = {course: row["semester_code"] for row in rows for course in row["courses"]}
        assert placements["A"] == "261" and placements["B"] == "262"
        assert sum(course in {"E1", "E2"} and term == "261"
                   for course, term in placements.items()) == 1


def test_normalization_makes_an_elective_allocation_group_without_changing_totals() -> None:
    fx, _, _, _ = make_case("surplus")
    norm = normalize(fx)
    free = next(group for group in norm["course_groups"] if group.get("_free_slots"))
    assert free["kind"] == "elective"
    assert free["required_credits"] == 6
    assert free["members"] == ["FREE_3_1", "FREE_3_2"]
    assert free["pool_course_credits"] == 3
    assert set(free["_free_candidates"]) == {f"C{i}" for i in range(1, 10)}
    assert norm["_total_credits"] == 27


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
def test_completed_origin_history_is_not_deducted_and_allocated_twice(engine: str) -> None:
    fx, sc, _, _ = make_case("capped")
    next(group for group in fx["course_groups"] if group["name"] == "D").pop("max_credits")  # uncapped
    fx["student"]["student_courses"] = [
        {"course_code": course, "status": "completed"} for course in ("A", "B", "D1", "D2", "D3")
    ]
    free = next(group for group in normalize(fx)["course_groups"] if group.get("_free_slots"))
    assert free["required_credits"] == 9
    assert free["members"] == ["FREE_3_1", "FREE_3_2", "FREE_3_3"]
    # One D at origin + two D at Free = 9 completed credits. Total degree is 18, not 15.
    assert validate_plan(fx, sc, []) != []
    rows = [{"semester_code": "261", "courses": ["FREE_3_1"]}]
    assert validate_plan(fx, sc, rows) == []
    checked = ENGINES[engine].check({}, fx, sc, cells(rows))
    assert checked["accepted"], checked["status"]


def test_group_less_courses_get_a_zero_credit_allocation_group_without_an_explicit_free_block() -> None:
    fx, _, _, _ = make_case("no-free-block")
    norm = normalize(fx)
    free = next(group for group in norm["course_groups"] if group.get("_free_slots"))
    assert free["kind"] == "elective"
    assert free["required_credits"] == 0
    assert free["members"] == []
    assert set(free["_free_candidates"]) == {"E1", "E2"}
    assert norm["_total_credits"] == 6


def test_cli_allocation_labels_surplus_and_raw_outside_as_free() -> None:
    from planner.cli import _allocate_blocks

    for kind, free_courses in (("surplus", {"C6", "C7"}), ("outside", {"X"})):
        fx, _, rows, _ = make_case(kind)
        planned = [course for row in rows for course in row["courses"]]
        labels = _allocate_blocks(normalize(fx), planned, set())
        for course in free_courses:
            assert labels[course] == "Free"


def test_outside_candidate_must_be_in_the_course_catalogue() -> None:
    fx, _, _, _ = make_case("outside")
    fx["courses"].append({"code": "CONDITION", "name": "external requirement", "credits": 0})
    fx["conditions"] = ["CONDITION"]
    free = next(group for group in normalize(fx)["course_groups"] if group.get("_free_slots"))
    assert free["_free_candidates"] == ["X"]
    assert "NOT_IN_CATALOGUE" not in free["_free_candidates"]
    assert "CONDITION" not in free["_free_candidates"]


@pytest.mark.parametrize("engine", ENGINES, ids=ENGINES)
def test_completed_outside_credit_counts_toward_milestone_once(engine: str) -> None:
    fx, sc = to_input({
        "terms": ["251", "252", "261", "262"], "current": "252",
        "courses": {"A": 3, "D": 3, "T": 3, "X": 3}, "outside": ["X"],
        "required": ["A", "D", "T"],
        "record": {"A": "completed", "D": "completed", "X": "completed"},
        "free": {"credits": 3, "per": 3}, "min_load": 0, "max_load": 30,
    })
    fx["rules"]["graduation_thresholds"] = {"thesis": 0.75}  # 9 of 12 total credits
    fx["graduation_courses"] = {"thesis": "T"}
    rows = [{"semester_code": "261", "courses": ["T"]}]
    assert normalize(fx)["_free_outside_credits"] == 3
    assert validate_plan(fx, sc, rows) == []  # A+D+X = 9; T itself is excluded
    assert pin_rule_breaks(normalize(fx, sc), sc, {"T": "261"}, "T", "261") == []
    assert ENGINES[engine].check({}, fx, sc, cells(rows))["accepted"]


def test_origin_moved_to_required_is_not_a_raw_outside_free_alias() -> None:
    fx, sc = to_input({
        "terms": ["251", "252", "261", "262"], "current": "252",
        "courses": {"A": 3, "B": 3, **{f"C{i}": 3 for i in range(1, 8)}},
        "required": ["A", "B"],
        "record": {course: "completed" for course in ["A", "B", *[f"C{i}" for i in range(1, 8)]]},
        "electives": [{"name": "C", "credits": 15,
                       "members": [f"C{i}" for i in range(1, 8)]}],
        "free": {"credits": 6, "per": 3}, "min_load": 0, "max_load": 30,
    })
    fx["student"]["block_overrides"] = {"C1": "Required"}
    free = next(g for g in normalize(fx)["course_groups"] if g.get("_free_slots"))
    assert "C1" not in free["_free_candidates"]
    assert validate_plan(fx, sc, []) != []
    result = ENGINES["cp-sat"].solve({}, fx, sc)
    rows = result["semesters"]
    credits = {row["code"]: row["credits"] for row in normalize(fx)["courses"]}
    assert sum(credits[course] for row in rows for course in row["courses"]) == 3
    assert validate_plan(fx, sc, rows) == []


def test_completed_outside_credit_is_not_multiplied_by_free_pools() -> None:
    fx, _ = to_input({
        "terms": ["251", "252", "261"], "current": "252",
        "courses": {"A": 3, "X": 3}, "outside": ["X"], "required": ["A"],
        "record": {"A": "completed", "X": "completed"}, "min_load": 0, "max_load": 30,
    })
    for name in ("Free A", "Free B"):
        fx["course_groups"].append({"name": name, "kind": "elective", "pool_scope": "any",
                                    "required_credits": 0, "members": []})
    assert normalize(fx)["_free_outside_credits"] == 3


@pytest.mark.parametrize("kind", ["surplus", "outside", "fractional", "no-free-block"])
def test_student_report_recomputes_degree_complete(kind: str) -> None:
    fx, sc, _, _ = make_case(kind)
    result = solve_optimized(fx, sc, time_limit=10.0)
    assert result["status"] in OK
    assert result["engine_report"]["degree_complete"] is True
    assert validate_plan(fx, sc, result["semesters"]) == []
