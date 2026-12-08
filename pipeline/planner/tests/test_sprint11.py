"""Sprint 11 (22/11): yeu cau cua sinh vien duoc tuan theo, khong dap ung thi phai noi ro.

Chay tren ``instances/toy`` (TOY-2025) (cac ky con lai 262, 271, 272; CS401 can CS301 va CS302 truoc).
Chi CP-SAT: engine ASP tam tat tren giao dien (Q13).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from planner.cli import run  # noqa: E402
from planner.model.facts import get_scenario  # noqa: E402
from planner.model.input import load_fixture  # noqa: E402
from planner.model.result import plan_map  # noqa: E402
from evaluation.run_scenarios import DEFAULT_FIXTURE  # noqa: E402
from planner.solvers.cpsat import solve_cpsat  # noqa: E402
from planner.solvers.asp.adapter import solve_asp  # noqa: E402
from planner.solvers.asp_opt.adapter import prepare, solve as solve_optimized  # noqa: E402
from evaluation.constraint_cases.case_input import to_input  # noqa: E402
from evaluation.validate import validate_plan  # noqa: E402


@pytest.fixture()
def toy():
    return copy.deepcopy(load_fixture(DEFAULT_FIXTURE))


def scen(fx, **extra):
    s = copy.deepcopy(get_scenario(fx, "base"))
    s.update(extra)
    return s


def req(result, kind):
    return [r for r in result["requests"] if r["kind"] == kind]


def lock(code, sem):
    return {"course_code": code, "semester_code": sem}


def test_pin_breaking_prerequisite_is_unsat(toy):
    # Every school rule applies to pins (absolute pins removed 2026-12-02).
    assert solve_cpsat(toy, scen(toy, locked=[lock("CS401", "262")]))["status"] == "UNSAT"


def test_unsat_explanation_names_the_rules_a_pin_breaks(toy):
    out = run({**toy, "scenario": scen(toy, locked=[lock("CS401", "262")])}, "cpsat", 10)
    assert out["status"] == "UNSAT"
    reason = out["infeasible_reason"]
    assert "Ghim CS401 ở 262 trái luật" in reason
    assert "tiên quyết CS301" in reason and "tiên quyết CS302" in reason
    unpin = next(f for f in out["infeasible_fixes"] if f["kind"] == "unpin")
    assert unpin["course"] == "CS401" and any("CS301" in b for b in unpin["breaks"])
    assert out["requests"][0]["status"] == "unmet"


def test_pin_on_passed_course_is_a_retake(toy):
    # Nguoi duyet 22/11: "no muon hoc cu cho no hoc" -> hoc cai thien o dung ky ghim.
    base_r = solve_cpsat(toy, scen(toy))
    r = solve_cpsat(toy, scen(toy, locked=[lock("MA101", "262")]))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert plan_map(r)["MA101"] == "262"
    row = req(r, "pin")[0]
    assert row["status"] == "met" and "cải thiện" in row["detail"]
    # Khong cong TC tich luy: cac mon khac van phai hoc du nhu khi khong ghim.
    # Elective choice is an equal-objective tie; degree requirements must stay identical.
    others = lambda res: sorted(c for c in plan_map(res) if c not in ("MA101", "EL302", "EL303", "EL304"))  # noqa: E731
    assert others(r) == others(base_r)


def test_planned_elective_excess_counts_as_free_elective(toy):
    # Toy: khoi tu chon can 6 TC; them khoi tu do 3 TC. Ghim 3 mon tu chon (9 TC) thi du 3 TC bu o tu do.
    toy["course_groups"].append({"name": "Tu do", "kind": "elective", "required_count": None,
                                 "required_credits": 3, "pool_scope": "any", "pool_course_credits": 3, "members": []})
    r = solve_cpsat(toy, scen(toy, locked=[lock("EL302", "272"), lock("EL303", "272"), lock("EL304", "262")]))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert not any(c.startswith("FREE_") for c in plan_map(r))


def test_skip_semester_gets_no_course(toy):
    r = solve_cpsat(toy, scen(toy, skip_semesters=["271"]))
    assert "271" not in {s["semester_code"] for s in r["semesters"]}
    assert req(r, "skip")[0]["status"] == "met"


def test_pin_inside_skipped_semester_is_rejected_by_every_engine(toy):
    for solver in (solve_cpsat, solve_asp, solve_optimized):
        r = solver(toy, scen(toy, skip_semesters=["262"], locked=[lock("MA102", "262")]))
        assert r["status"] == "UNSAT", solver.__name__
        assert not plan_map(r)


def test_frozen_semester_keeps_only_pins(toy):
    r = solve_cpsat(toy, scen(toy, frozen_semesters=["262"], locked=[lock("MA102", "262")]))
    courses_262 = [c for s in r["semesters"] if s["semester_code"] == "262" for c in s["courses"]]
    assert courses_262 == ["MA102"]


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
    assert any("skipped term" in error for error in validate_plan(fx, closed[0], valid_rows))
    assert any("sinh vien chua bat" in error for error in validate_plan(fx, closed[1], valid_rows))
    assert any("frozen term" in error for error in validate_plan(fx, closed[2], valid_rows))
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
    from planner.solvers.asp_opt.driver import Planner
    fx, sc = two_course_input()
    sc["assumed_fail"] = [lock("A", "261")]
    sc["skip_semesters"] = ["261"]
    planner = Planner(*prepare(fx, sc))
    violations = planner.check('draft("A",5). draft("B",5).')
    assert violations and all("skip" in violation for violation in violations)


def test_semester_target_is_reported_honestly(toy):
    r = solve_cpsat(toy, scen(toy, semester_targets={"262": 9}))
    got = next((s["credits"] for s in r["semesters"] if s["semester_code"] == "262"), 0)
    row = req(r, "target")[0]
    assert (row["status"] == "met") == (got == 9)
    assert str(got) in row["detail"]


def test_semester_target_does_not_beat_max_credits(toy):
    # R1: target la mong muon mem; no khong duoc nang gioi han cung 6 TC cua sinh vien.
    r = solve_cpsat(toy, scen(toy, max_credits=6, semester_targets={"262": 9}))
    assert r["status"] == "UNSAT"


def test_user_priority_order_is_accepted(toy):
    r = solve_cpsat(toy, scen(toy, preferences={"order": ["S5", "S1"]}))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")


def test_pin_that_breaks_no_rule_has_no_breaks(toy):
    # A pin blocked only together with another choice (the deadline) names no broken rule.
    payload = {**toy, "scenario": scen(toy, graduate_by="271", locked=[lock("CS401", "272")])}
    out = run(payload, "cpsat", 10)
    assert out["status"] == "UNSAT"
    assert "trái luật" not in out["infeasible_reason"]
    assert all("breaks" not in f for f in out["infeasible_fixes"])


def test_cli_marks_unchosen_electives_as_block_slots(toy):
    out = run({**toy, "scenario": scen(toy, locked=[lock("EL304", "262")])}, "cpsat", 10)
    rows = {c["code"]: c for sem in out["semesters"] for c in sem["courses"]}
    assert rows["EL304"]["slot"] is False and rows["EL304"]["block"] == "Tu chon"
    assert any(c["slot"] for c in rows.values() if c["code"].startswith("EL") and c["code"] != "EL304")
    assert all(not c["slot"] for c in rows.values() if c["code"].startswith(("CS", "MA")))


def test_cli_labels_excess_elective_by_the_requirement_it_fills(toy):
    # 24/11 (cach A): khoi tu chon can 6 TC; ghim 3 mon (9 TC) thi 1 mon du lap khoi tu do, nhan phai la "Tu do"
    # chu khong phai khoi goc "Tu chon" (truoc day tai khoan thu B thay 2 o "Quan ly" ma that ra lap tu do).
    toy["course_groups"].append({"name": "Tu do", "kind": "elective", "required_count": None,
                                 "required_credits": 3, "pool_scope": "any", "pool_course_credits": 3, "members": []})
    pins = [lock("EL302", "272"), lock("EL303", "272"), lock("EL304", "262")]
    out = run({**toy, "scenario": scen(toy, locked=pins)}, "cpsat", 10)
    rows = {c["code"]: c for sem in out["semesters"] for c in sem["courses"]}
    labels = sorted(rows[c]["block"] for c in ("EL302", "EL303", "EL304"))
    assert labels == ["Tu chon", "Tu chon", "Tu do"]
    assert not any(code.startswith("FREE_") for code in rows)
