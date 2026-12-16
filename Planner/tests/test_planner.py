"""Dap an duoi day duoc XEP TAY tu fixture toy.json, khong lay tu output cua solver.

Dap an tinh theo luat cua planner (toi da 12 TC/ky cua toy.json), nen chay bang CP-SAT.
Bo giai ASP co bo luat rieng: test o test_asp.py.
"""

from __future__ import annotations

import copy

import pytest

from Planner.cp_sat.facts import FixtureError, get_scenario, load_fixture, validate_input
from Planner.cp_sat.normalize import normalize
from Planner.cp_sat.result import plan_map
from Planner.cp_sat.solve_cpsat import solve_cpsat
from Planner.cp_sat.validate import validate_plan
from samples import TOY


@pytest.fixture(scope="module")
def fixture():
    return load_fixture(TOY)


@pytest.fixture(scope="module")
def results(fixture):
    """Kich ban dau tien la co so; cac kich ban sau co gang giu lo trinh co so."""
    out: dict[str, dict] = {}
    previous = None
    for scenario in fixture["scenarios"]:
        result = solve_cpsat(fixture, scenario, previous)
        result["violations"] = validate_plan(fixture, scenario, result["semesters"]) if result["semesters"] else []
        previous = previous or plan_map(result) or None
        out[scenario["id"]] = result
    return out


# Ly do (xep tay):
# base: con 20 TC, toi da 12 TC/ky -> it nhat 2 ky; xep duoc trong 2 ky.
# lock-electives: 262 da co EL303+EL304+CS301 (song hanh) = 9 TC, chi con cho cho
#   MA102 hoac CS302; mon con lai keo chuoi cua no sang 272.
# fail-cs201: CS201 hoc lai 262 -> CS301/CS302 som nhat 271 -> CS401 som nhat 272.
# cs302-not-offered: CS302 som nhat 271 -> CS401 som nhat 272.
@pytest.mark.parametrize(
    "scenario_id, graduation",
    [
        ("base", "271"),
        ("lock-electives", "272"),
        ("fail-cs201", "272"),
        ("cs302-not-offered", "272"),
    ],
)
def test_graduation_semester(results, scenario_id, graduation):
    result = results[scenario_id]
    assert result["status"] == "OPTIMAL"
    assert result["graduation_semester"] == graduation
    assert result["violations"] == []


def test_no_extra_credits(results):
    # Con thieu 14 TC bat buoc + 6 TC tu chon = 20; khong duoc hoc thua.
    assert sum(s["credits"] for s in results["base"]["semesters"]) == 20


def test_impossible_lock_is_unsat(results):
    assert results["lock-impossible"]["status"] == "UNSAT"


def test_failed_course_is_retaken(results):
    assert "CS201" in results["fail-cs201"]["semesters"][0]["courses"]


def test_missing_in_progress_assumption_is_rejected(fixture):
    scenario = {"id": "x", "in_progress_results": {"CS201": "pass"}}
    with pytest.raises(FixtureError):
        validate_input(normalize(fixture), scenario)


def test_overlapping_groups_are_rejected(fixture):
    broken = copy.deepcopy(fixture)
    broken["course_groups"][1]["members"].append("CS401")
    with pytest.raises(FixtureError):
        validate_input(normalize(broken), get_scenario(broken, "base"))


# --- Validator phai bat duoc lo trinh sai (viet tay) ----------------------

GOOD = [
    {"semester_code": "262", "courses": ["CS301", "CS302", "MA102"]},
    {"semester_code": "271", "courses": ["CS401", "EL302", "EL304", "MA201"]},
]


def check(fixture, plan, scenario_id="base"):
    return validate_plan(fixture, get_scenario(fixture, scenario_id), plan)


def test_validator_accepts_hand_plan(fixture):
    assert check(fixture, GOOD) == []


@pytest.mark.parametrize(
    "plan, expected",
    [
        # MA201 cung ky voi tien quyet MA102
        ([{"semester_code": "262", "courses": ["CS301", "CS302", "MA102", "MA201"]},
          {"semester_code": "271", "courses": ["CS401", "EL302", "EL304"]}],
         "MA201: chua dat tien quyet MA102"),
        # EL303 khong mo ky 271
        ([{"semester_code": "262", "courses": ["CS301", "CS302", "MA102"]},
          {"semester_code": "271", "courses": ["CS401", "EL303", "EL304", "MA201"]}],
         "EL303: khong mo ky 271"),
        # 262 co 15 TC > 12
        ([{"semester_code": "262", "courses": ["CS301", "CS302", "MA102", "EL303", "EL304"]},
          {"semester_code": "271", "courses": ["CS401", "MA201"]}],
         "ky 262: 15 TC vuot toi da 12"),
        # thieu CS401
        ([{"semester_code": "262", "courses": ["CS301", "CS302", "MA102"]},
          {"semester_code": "271", "courses": ["EL302", "EL304", "MA201"]}],
         "thieu mon bat buoc CS401"),
        # chi 3 TC tu chon
        ([{"semester_code": "262", "courses": ["CS301", "CS302", "MA102"]},
          {"semester_code": "271", "courses": ["CS401", "EL304", "MA201"]}],
         "khoi 'Tu chon': 3/6 TC"),
    ],
)
def test_validator_catches(fixture, plan, expected):
    assert expected in check(fixture, plan)


def test_validator_uses_scenario_assumptions(fixture):
    # Lo trinh co so khong con hop le neu CS201 rot.
    errors = check(fixture, GOOD, "fail-cs201")
    assert "CS301: chua dat tien quyet CS201" in errors
    assert "thieu mon bat buoc CS201" in errors
