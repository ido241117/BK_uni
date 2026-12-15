"""The free-elective slot of a web request, on both solvers.

KHMT 2023 asks for 9 free-elective credits and the sample student has none. The plan shows them as one
slot; every course the student chooses for it is planned as itself and its credits leave the slot.
"""
from __future__ import annotations

import copy

import pytest

from planner.cli import run
from planner.facts import load_fixture
from planner.run_scenarios import DEFAULT_FIXTURE

KHMT = DEFAULT_FIXTURE.with_name("khmt2023.json")
pytestmark = pytest.mark.parametrize("solver", ["cpsat", "clingo"])
FREE = "Tự chọn tự do"


def solve(solver, free=(), previous=None, **scenario):
    """``free``: [(code, credits or None for a curriculum course, term)], as the backend sends them."""
    fx = copy.deepcopy(load_fixture(KHMT))
    sc = {**fx.pop("scenarios")[0], **scenario}
    fx["rules"] = {**fx["rules"], "pins_absolute": True, "preferred_load": [15, 18], "offering_soft": True}
    known = {c["code"] for c in fx["courses"]}
    fx["courses"] += [{"code": c, "name": c, "credits": n} for c, n, _ in free if c not in known]
    fx["student"]["free_choices"] = [c for c, _, _ in free]
    sc["locked"] = [*sc.get("locked", []), *({"course_code": c, "semester_code": s} for c, _, s in free)]
    out = run({**fx, "scenario": sc, **({"previous_plan": previous} if previous else {})}, solver, 30.0)
    assert out["status"] == "OPTIMAL" and out["violations"] == []
    for s in out["semesters"]:
        assert s["credits"] == sum(c["credits"] for c in s["courses"])
    return out, {c["code"]: {**c, "semester": s["semester_code"]} for s in out["semesters"] for c in s["courses"]}


def slot(rows):
    return [(r["credits"], r["block"]) for r in rows.values() if r["reason"] == "free_elective"]


def test_one_slot_holds_every_free_credit(solver):
    _, rows = solve(solver)
    assert slot(rows) == [(9, FREE)]
    assert [c for c, r in rows.items() if r["block"] == FREE] == ["FREE_6"]   # no elective the solver picked itself


def test_chosen_courses_subtract_their_own_credits(solver):
    _, rows = solve(solver, [("XX4444", 4, "262")])
    assert slot(rows) == [(5, FREE)]
    _, rows = solve(solver, [("XX4444", 4, "262"), ("XX2222", 2, "261")])
    assert slot(rows) == [(3, FREE)]
    assert {c: (rows[c]["semester"], rows[c]["block"], rows[c]["slot"], rows[c]["reason"]) for c in ("XX4444", "XX2222")} == {
        "XX4444": ("262", FREE, False, "elective"), "XX2222": ("261", FREE, False, "elective")}


def test_the_slot_disappears_when_filled(solver):
    _, rows = solve(solver, [("XX4444", 4, "262"), ("XX5555", 5, "261")])
    assert slot(rows) == []
    _, rows = solve(solver, [("XX4444", 4, "262"), ("XX6666", 6, "261")])     # 10 credits for a slot of 9
    assert slot(rows) == []


def test_a_curriculum_elective_can_fill_the_slot(solver):
    """CO3049 (3 credits, group C) counts as a free elective; group C still gets its own 15 credits."""
    base, base_rows = solve(solver)
    out, rows = solve(solver, [("CO3049", None, "262")])
    assert rows["CO3049"]["block"] == FREE and slot(rows) == [(6, FREE)]

    def group_c(r):
        return sum(x["credits"] for x in r.values() if (x["block"] or "").startswith("Tự chọn nhóm C"))
    assert group_c(rows) == group_c(base_rows) > 0
    assert sum(s["credits"] for s in out["semesters"]) == sum(s["credits"] for s in base["semesters"])


def test_a_required_course_cannot_fill_the_slot(solver):
    _, base = solve(solver)
    required = next(c for c, r in base.items() if r["reason"] == "required")
    _, rows = solve(solver, [(required, None, base[required]["semester"])])
    assert slot(rows) == [(9, FREE)] and rows[required]["reason"] == "required"


def test_the_slot_splits_only_when_no_term_can_hold_it(solver):
    """Toy curriculum with a free pool of 6 credits: one slot normally, parts when a term holds at most 5."""
    def parts(**scenario):
        fx = copy.deepcopy(load_fixture(DEFAULT_FIXTURE))
        sc = {**fx.pop("scenarios")[0], **scenario}
        fx["semesters"] = [*fx["semesters"], "281", "282", "291", "292"]
        fx["course_groups"].append({"name": FREE, "kind": "elective", "required_count": None, "required_credits": 6,
                                    "pool_scope": "any", "pool_course_credits": 3, "members": []})
        out = run({**fx, "scenario": sc}, solver, 30.0)
        assert out["status"] == "OPTIMAL" and out["violations"] == []
        return [c["credits"] for s in out["semesters"] for c in s["courses"] if c["reason"] == "free_elective"]
    assert parts() == [6]
    split = parts(max_credits=5)
    assert len(split) > 1 and sum(split) == 6


def test_wanted_and_pinned_electives_fill_their_own_group_first(solver):
    """Group C needs 15 credits: one wanted and one pinned course of it leave the free slot whole."""
    _, rows = solve(solver, locked=[{"course_code": "CO3049", "semester_code": "262"}],
                    preferences={"wanted_courses": ["CO3069"]})
    assert slot(rows) == [(9, FREE)]
    assert all(rows[c]["block"].startswith("Tự chọn nhóm C") for c in ("CO3049", "CO3069"))


def test_pinned_surplus_reduces_the_slot(solver):
    """Group D needs 3 credits: pinning two of its 3-credit courses moves one to the free slot."""
    fx = load_fixture(KHMT)
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    group = next(g for g in fx["course_groups"] if g["name"].startswith("Tự chọn nhóm D"))
    blocked = {r["course_code"] for r in fx["course_relations"]}
    pins = [c for c in sorted(group["members"]) if credits[c] == 3 and c not in blocked][:2]
    _, rows = solve(solver, locked=[{"course_code": c, "semester_code": "262"} for c in pins])
    assert sorted(rows[c]["block"] for c in pins) == sorted([group["name"], FREE])
    assert slot(rows) == [(6, FREE)]


def test_free_credits_ignore_the_choices(solver):
    """``free_credits`` is the slot without any choice, so the page can undo a choice that overshoots."""
    out, rows = solve(solver)
    assert out["free_credits"] == 9 and slot(rows) == [(9, FREE)]
    out, rows = solve(solver, [("XX7777", 7, "262"), ("XX4444", 4, "261")])     # 11 for 9
    assert out["free_credits"] == 9 and slot(rows) == []
    out, rows = solve(solver, [("XX7777", 7, "262")])                           # what undoing XX4444 must show
    assert out["free_credits"] == 9 and slot(rows) == [(2, FREE)]
    out, _ = solve(solver, [("CO3049", None, "262")])
    assert out["free_credits"] == 9


def surplus_pair():
    fx = load_fixture(KHMT)
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    group = next(g for g in fx["course_groups"] if g["name"].startswith("Tự chọn nhóm D"))
    blocked = {r["course_code"] for r in fx["course_relations"]}
    return [c for c in sorted(group["members"]) if credits[c] == 3 and c not in blocked][:2]


def test_passed_surplus_counts_once(solver, monkeypatch):
    """Group D needs 3 credits. With 6 passed, 3 move to the free slot: 6 of its 9 credits remain."""
    real = load_fixture

    def passed(path):
        fx = real(path)
        row = {**fx["student"]["student_courses"][0], "status": "completed"}
        fx["student"]["student_courses"] += [{**row, "course_code": c} for c in surplus_pair_codes]
        return fx
    surplus_pair_codes = surplus_pair()
    monkeypatch.setitem(globals(), "load_fixture", passed)
    out, rows = solve(solver)
    assert slot(rows) == [(6, FREE)] and out["free_credits"] == 6
    out, rows = solve(solver, [("XX3333", 3, "262"), ("XX4444", 4, "262")])     # 7 for 6
    assert slot(rows) == [] and out["free_credits"] == 6


def test_free_credits_count_pinned_surplus(solver):
    out, rows = solve(solver, [("XX7777", 7, "261")],
                      locked=[{"course_code": c, "semester_code": "262"} for c in surplus_pair()])
    assert slot(rows) == [] and out["free_credits"] == 6
