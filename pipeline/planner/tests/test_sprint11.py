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
from planner.model.facts import FixtureError, get_scenario  # noqa: E402
from planner.model.input import load_fixture  # noqa: E402
from planner.model.result import plan_map  # noqa: E402
from evaluation.run_scenarios import DEFAULT_FIXTURE  # noqa: E402
from planner.solvers.cpsat import solve_cpsat  # noqa: E402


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


def test_pin_breaking_prerequisite_is_unsat_and_explained(toy):
    # H9 (formulation 06/12): ghim pha luat cung thi khong co lo trinh; giai thich neu luat bi pha va cach go.
    out = run({**toy, "scenario": scen(toy, locked=[lock("CS401", "262")])}, "cpsat", 10)
    assert out["status"] == "UNSAT"
    assert "CS301" in out["infeasible_reason"] and "tien quyet" in out["infeasible_reason"]
    assert [f["kind"] for f in out["infeasible_fixes"]] == ["unpin"]


@pytest.mark.parametrize("flag", [True, False])
def test_pins_absolute_flag_is_ignored(toy, flag):
    toy["rules"] = {**(toy.get("rules") or {}), "pins_absolute": flag}
    assert solve_cpsat(toy, scen(toy, locked=[lock("CS401", "262")]))["status"] == "UNSAT"


def test_improve_request_lets_solver_pick_the_term(toy):
    # HI: mon da dat sinh vien xin hoc cai thien: xep dung mot lan, khong cong TC tich luy.
    base_r = solve_cpsat(toy, scen(toy))
    r = solve_cpsat(toy, scen(toy, improve=["MA101"]))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert "MA101" in plan_map(r)
    others = lambda res: sum(s["credits"] for s in res["semesters"]) - (3 if res is r else 0)  # noqa: E731
    assert others(r) == others(base_r)  # chi them dung TC cua MA101, khong bot mon nao
    out = run({**toy, "scenario": scen(toy, improve=["MA101"])}, "cpsat", 10)
    assert out["violations"] == []


def test_improve_rejects_course_not_in_curriculum(toy):
    with pytest.raises(FixtureError):
        solve_cpsat(toy, scen(toy, improve=["XX999"]))


def test_improve_on_unpassed_course_forces_it(toy):
    # #8 (10/12, report Quynh): xin hoc lai mon chua dat thi mon do bat buoc duoc xep (truoc day bao loi dau vao).
    r = solve_cpsat(toy, scen(toy, improve=["EL302"]))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert "EL302" in plan_map(r)


def test_school_max_is_soft_with_warning(toy):
    # #1 (10/12, report Quynh): muc toi da cua truong (toy 12 TC) la mem: sinh vien ghim 15 TC vao 262 thi van
    # giai, kem canh bao high_credits, validator khong bao loi; tran sinh vien tu dat (max_credits) van cung.
    from evaluation.validate import validate_plan
    pins = [lock(c, "262") for c in ("CS301", "CS302", "MA102", "EL303", "EL304")]
    r = solve_cpsat(toy, scen(toy, locked=pins))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert any("vượt mức 12 TC của trường" in w for w in r["warnings"])
    plan = {}
    for c, t in plan_map(r).items():
        plan.setdefault(t, []).append(c)
    rows = [{"semester_code": t, "courses": cs} for t, cs in plan.items()]
    assert not any("vuot toi da" in e for e in validate_plan(toy, scen(toy, locked=pins), rows))
    assert solve_cpsat(toy, scen(toy, locked=pins, max_credits=12))["status"] in ("INFEASIBLE", "UNSAT")


def test_pin_on_passed_course_is_a_retake(toy):
    # Nguoi duyet 22/11: "no muon hoc cu cho no hoc" -> hoc cai thien o dung ky ghim.
    base_r = solve_cpsat(toy, scen(toy))
    r = solve_cpsat(toy, scen(toy, locked=[lock("MA101", "262")]))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert plan_map(r)["MA101"] == "262"
    row = req(r, "pin")[0]
    assert row["status"] == "met" and "cải thiện" in row["detail"]
    # Khong cong TC tich luy: cac mon khac van phai hoc du nhu khi khong ghim.
    # 10/12: tu chon nao (EL302/EL303) la hoa diem khi tran truong thanh mem; so sanh mon khong phai tu chon va so mon.
    others = lambda res: sorted(c for c in plan_map(res) if c != "MA101" and not c.startswith("EL"))  # noqa: E731
    assert others(r) == others(base_r)
    assert len(plan_map(r)) == len(plan_map(base_r)) + 1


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


def test_pin_inside_skipped_semester_is_unsat(toy):
    # HS: ky nghi de trong hoan toan; ghim vao ky nghi thi de xuat bo ghim hoac khong nghi.
    out = run({**toy, "scenario": scen(toy, skip_semesters=["262"], locked=[lock("MA102", "262")])}, "cpsat", 10)
    assert out["status"] == "UNSAT"
    assert {f["kind"] for f in out["infeasible_fixes"]} == {"unpin", "unskip"}


def test_frozen_semester_keeps_only_pins(toy):
    r = solve_cpsat(toy, scen(toy, frozen_semesters=["262"], locked=[lock("MA102", "262")]))
    courses_262 = [c for s in r["semesters"] if s["semester_code"] == "262" for c in s["courses"]]
    assert courses_262 == ["MA102"]


def test_semester_target_is_reported_honestly(toy):
    r = solve_cpsat(toy, scen(toy, semester_targets={"262": 9}))
    got = next((s["credits"] for s in r["semesters"] if s["semester_code"] == "262"), 0)
    row = req(r, "target")[0]
    assert (row["status"] == "met") == (got == 9)
    assert str(got) in row["detail"]


def test_semester_target_beats_max_credits(toy):
    # Loi 23/11: o TC dau ky (muon 9) phai thang "Toi da moi ky" (6); truoc day bien max_load
    # lay can tren tu muc toi da cu nen ky 262 bi chan o 6 ma khong bao gi.
    r = solve_cpsat(toy, scen(toy, max_credits=6, semester_targets={"262": 9}))
    got = next((s["credits"] for s in r["semesters"] if s["semester_code"] == "262"), 0)
    assert got == 9
    assert req(r, "target")[0]["status"] == "met"


def test_user_priority_order_is_accepted(toy):
    r = solve_cpsat(toy, scen(toy, preferences={"order": ["S5", "S1"]}))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")


def test_unsat_explanation_offers_dropping_a_pin(toy):
    # H9 (06/12): ghim khong con tuyet doi nen bo ghim la mot cach go.
    payload = {**toy, "scenario": scen(toy, locked=[lock("CS401", "262")])}
    out = run(payload, "cpsat", 10)
    assert out["status"] == "UNSAT"
    assert any(f["kind"] == "unpin" and f["course"] == "CS401" for f in out["infeasible_fixes"])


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
