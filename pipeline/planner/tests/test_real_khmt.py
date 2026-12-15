"""Bo giai tren chuong trinh that KHMT 2023 (instances/hcmut, CS-2023-KHMT, lay qua API doc
cong khai ngay 18/11/2026), with a student whose record is empty (``curriculum_fixture``).

Chi chay CP-SAT o day: Clingo khong chung minh xong toi uu trong 30 giay o co nay
(xem docs/luu-tru/2026-11-15-planner-3-so-sanh.md). Doi chieu cheo hai bo giai van chay
tren du lieu sinh ngau nhien trong test_planner.py.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from planner.model.facts import FixtureError, get_scenario, is_summer  # noqa: E402
from planner.model.input import curriculum_fixture  # noqa: E402
from planner.model.normalize import normalize  # noqa: E402
from planner.model.result import plan_map  # noqa: E402
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat  # noqa: E402
from evaluation.validate import validate_plan  # noqa: E402


@pytest.fixture()
def khmt():
    return copy.deepcopy(curriculum_fixture())


def solve_ok(fixture, scenario=None):
    scenario = scenario or get_scenario(fixture, "base")
    r = solve_cpsat(fixture, scenario)
    # A full plan from enrollment: optimality is proven only near the 30 s limit, and these tests
    # check properties of any valid plan, so an unproven plan is accepted.
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert validate_plan(fixture, scenario, r["semesters"]) == []
    return r


def test_normalize_total_is_128_like_pdf(khmt):
    fx = normalize(khmt)
    assert fx["_total_credits"] == 128
    assert not any(c["course_code"] in ("ENG_GC", "SA4001") for c in fx["curriculum_courses"])
    free = [g for g in fx["course_groups"] if g.get("_free_slots")]
    assert len(free) == 1 and len(free[0]["members"]) == 3  # 9 TC / 3 TC moi o


def test_real_plan_is_valid_and_respects_summer(khmt):
    r = solve_ok(khmt)
    assert not [s for s in r["semesters"] if is_summer(s["semester_code"])]


def test_specialization_restricts_group_c(khmt):
    khmt["student"]["target_specialization"] = "CNPM"
    child = next(g for g in khmt["course_groups"] if g.get("specialization") == "CNPM")
    parent = next(g for g in khmt["course_groups"] if g["name"] == child["parent"])
    r = solve_ok(khmt)
    chosen = set(plan_map(r)) & set(parent["members"])
    passed = {sc["course_code"] for sc in khmt["student"]["student_courses"] if sc["status"] == "completed"}
    assert chosen | (passed & set(parent["members"])) <= set(child["members"]) | passed


def test_unknown_specialization_is_rejected(khmt):
    khmt["student"]["target_specialization"] = "KHONG_CO"
    with pytest.raises(FixtureError):
        solve_cpsat(khmt, get_scenario(khmt, "base"))


def test_validator_rejects_regular_course_in_summer(khmt):
    r = solve_ok(khmt)
    plan = copy.deepcopy(r["semesters"])
    regular = next(c for s in plan if not is_summer(s["semester_code"]) for c in s["courses"]
                   if not c.startswith("FREE_"))
    for s in plan:
        if regular in s["courses"]:
            s["courses"].remove(regular)
    plan.insert(0, {"semester_code": "253", "courses": [regular]})
    errors = validate_plan(khmt, get_scenario(khmt, "base"), plan)
    assert any("ky he 253" in e for e in errors)
