r"""Mỗi bước của stepwise có test riêng, và đường từng bước phải cho cùng kết quả với đường web.

Chạy: .venv\\Scripts\\python.exe -m pytest stepwise -q   (từ thư mục pipeline)
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from planner.model.facts import FixtureError
from stepwise.contract import check
from stepwise.run import (
    DATA,
    snapshot,
    step1_contract,
    step2_prepare,
    step3_normalize,
    step4_solve,
    step5_package,
)

CASES = sorted(p.name for p in DATA.iterdir() if (p / "input.json").exists())
SOLVABLE = [c for c in CASES if c != "toy-ghim-sai"]


def load(case: str) -> dict:
    return json.loads((DATA / case / "input.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def snap():
    return snapshot()


# --- Bước 1: hợp đồng -----------------------------------------------------------------------

@pytest.mark.parametrize("case", CASES)
def test_step1_every_sample_matches_the_contract(case):
    assert step1_contract(load(case))["loi"] == []


def test_step1_reports_a_missing_field():
    payload = load("toy-base")
    del payload["student"]
    assert "thiếu trường bắt buộc 'student'" in check(payload)["loi"]


def test_step1_reports_a_missing_course_field():
    payload = load("toy-base")
    del payload["courses"][0]["credits"]
    assert "courses[0] thiếu 'credits'" in check(payload)["loi"]


def test_step1_flags_unknown_fields_without_failing():
    payload = load("toy-base")
    payload["gpa_typo"] = 3.2
    payload["scenario"]["lockd"] = []
    out = check(payload)
    assert out["loi"] == []
    assert any("gpa_typo" in w for w in out["chu_y"])
    assert any("lockd" in w for w in out["chu_y"])


def test_step1_rejects_non_object():
    assert check([1, 2])["loi"] == ["đầu vào phải là một object JSON"]


# --- Bước 2: chuẩn bị -----------------------------------------------------------------------

def test_step2_marks_only_passed_in_progress_courses(snap):
    assert step2_prepare(load("toy-base"), snap)["raw"]["student"]["_assumed_pass"] == ["CS201", "CS202"]
    assert step2_prepare(load("toy-rot-cs201"), snap)["raw"]["student"]["_assumed_pass"] == ["CS202"]


def test_step2_separates_scenario_and_does_not_touch_input(snap):
    payload = load("toy-base")
    before = copy.deepcopy(payload)
    out = step2_prepare(payload, snap)
    assert "scenario" not in out["raw"] and out["scenario"]["id"] == "request"
    assert payload == before


def test_step2_drops_inferred_relations_by_default(snap):
    out = step2_prepare(load("khmt-base"), snap)
    assert all(r.get("source") != "inferred" for r in out["raw"]["course_relations"])


# --- Bước 3: chuẩn hóa ----------------------------------------------------------------------

def test_step3_counts_program_credits(snap):
    assert step3_normalize(step2_prepare(load("toy-base"), snap))["fixture"]["_total_credits"] == 36
    assert step3_normalize(step2_prepare(load("khmt-base"), snap))["fixture"]["_total_credits"] == 128


def test_step3_rejects_unknown_course(snap):
    with pytest.raises(FixtureError, match="XX999"):
        step3_normalize(step2_prepare(load("toy-ghim-sai"), snap))


# --- Bước 4 + 5: giải và đóng gói -----------------------------------------------------------

def plan(semesters: list[dict]) -> dict[str, list[str]]:
    return {s["semester_code"]: sorted(c if isinstance(c, str) else c["code"] for c in s["courses"]
                                       if isinstance(c, str) or not c.get("assumed_fail"))
            for s in semesters}


@pytest.mark.parametrize("case", SOLVABLE)
def test_step4_equals_the_web_path(case, snap):
    """Đường từng bước (bước 2→3→4) và đường web (cli.run) phải ra cùng lộ trình."""
    payload = load(case)
    prepared = step2_prepare(payload, snap)
    raw = step4_solve(step3_normalize(prepared)["fixture"], prepared)
    web = step5_package(payload, snap)
    assert raw["status"] == web["status"]
    assert raw["graduation_semester"] == web["graduation_semester"]
    assert plan(raw["semesters"]) == plan(web["semesters"])
    assert web["violations"] == []


def test_step4_what_if_delays_graduation(snap):
    grad = {}
    for case in ("toy-base", "toy-rot-cs201"):
        prepared = step2_prepare(load(case), snap)
        grad[case] = step4_solve(step3_normalize(prepared)["fixture"], prepared)["graduation_semester"]
    assert grad == {"toy-base": "271", "toy-rot-cs201": "272"}


def test_step5_input_error_is_returned_not_raised(snap):
    out = step5_package(load("toy-ghim-sai"), snap)
    assert out["status"] == "INPUT_ERROR" and "XX999" in out["error"]
