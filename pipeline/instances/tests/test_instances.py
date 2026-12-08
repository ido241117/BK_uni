"""Canonical instance format: loader/validator, the HCMUT converter and the solver adapters."""

from __future__ import annotations

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PIPELINE))

from instances.importers.hcmut import fetch_curriculum  # noqa: E402
from instances.importers.hcmut.convert import from_planner_fixture  # noqa: E402
from planner.model.input import (  # noqa: E402
    ConversionError,
    hcmut_to_term,
    term_sequence,
    term_to_hcmut,
    to_planner_fixture,
)
from instances.loader import InstanceError, curriculum_view, load_university  # noqa: E402
from instances.policy import fee_tiers, grade_cutoffs, term_fee  # noqa: E402

INSTANCES = PIPELINE / "instances"
TOY = ("toy", "TOY-2025", "toy-demo")
KHMT = ("hcmut", "CS-2023-KHMT", "khmt2023-demo")


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# --- terms -------------------------------------------------------------------


def test_term_sequence_with_and_without_summer():
    assert term_sequence("2023-1", 4, True) == ["2023-1", "2023-2", "2023-3", "2024-1"]
    assert term_sequence("2025-2", 3, False) == ["2025-2", "2026-1", "2026-2"]
    assert term_sequence("2025-1", 0, False) == []


def test_term_sequence_rejects_summer_start_without_summer_terms():
    with pytest.raises(ConversionError):
        term_sequence("2025-3", 2, False)


def test_hcmut_term_codes_round_trip():
    assert hcmut_to_term("233") == "2023-3"
    assert term_to_hcmut("2023-3") == "233"
    with pytest.raises(ConversionError):
        hcmut_to_term("234")


# --- committed instances -----------------------------------------------------


@pytest.mark.parametrize("university", ["hcmut", "toy"])
def test_committed_instances_validate(university):
    uni = load_university(INSTANCES / university)
    assert uni.curricula


def test_khmt_instance_counts():
    cur = _read(INSTANCES / "hcmut/curricula/CS-2023-KHMT/curriculum.json")
    types = [r["type"] for r in cur["relations"]]
    assert len(cur["courses"]) == 96
    assert (types.count("prerequisite"), types.count("corequisite"), types.count("recommended")) == (11, 1, 18)
    assert [m["id"] for m in cur["majors"]] == ["CNDL", "CNPM", "MMANM", "TTNT", "XLA"]
    assert {m["refines_group"] for m in cur["majors"]} == {"G4"}  # elective group C
    free = [g for g in cur["groups"] if g.get("scope") == "any"]
    assert len(free) == 1 and free[0]["slot_credits"] == 3


# --- validator catches broken input ------------------------------------------


@pytest.fixture()
def toy_copy(tmp_path):
    dst = tmp_path / "toy"
    shutil.copytree(INSTANCES / "toy", dst)
    return dst


def _edit(path: Path, fn):
    obj = _read(path)
    fn(obj)
    path.write_text(json.dumps(obj), encoding="utf-8")


@pytest.mark.parametrize("break_it, expected", [
    (lambda c: c["relations"].append({"course": "CS101", "type": "prerequisite", "any_of": ["NOPE"]}), "unknown course 'NOPE'"),
    (lambda c: c["relations"].append({"course": "CS101", "type": "required", "any_of": ["MA101"]}), "unknown type"),
    (lambda c: c["relations"].append({"course": "CS101", "type": "prerequisite", "any_of": []}), "at least one course"),
    (lambda c: c["courses"].append(dict(c["courses"][0])), "duplicate course id"),
    (lambda c: c["groups"][0]["course_ids"].append("NOPE"), "unknown course 'NOPE'"),
    (lambda c: c.update(planning={"min_load": 3}), "planning rules are in policy/regulation.json"),
    (lambda c: c["milestones"].append({"course": "CS101", "kind": "thesis", "min_credit_percent": 85}),
     "percentage is in policy/regulation.json"),
    (lambda c: c["courses"][0].update(offered_terms=[4]), "subset"),
])
def test_validator_rejects_broken_curriculum(toy_copy, break_it, expected):
    _edit(toy_copy / "curricula/TOY-2025/curriculum.json", break_it)
    with pytest.raises(InstanceError, match=expected):
        load_university(toy_copy)


def test_validator_rejects_broken_regulation(toy_copy):
    _edit(toy_copy / "policy/regulation.json", lambda r: r.update(min_main_load=20))
    with pytest.raises(InstanceError, match="min_main_load > max_main_load"):
        load_university(toy_copy)
    (toy_copy / "policy/regulation.json").unlink()
    with pytest.raises(InstanceError, match="regulation.json: missing"):
        load_university(toy_copy)


def test_curriculum_view_takes_the_planning_rules_from_the_regulation():
    """Each rule is stored once: the database values in curriculum.json, the hand-written ones
    in policy/regulation.json. The view rebuilds the planning block the planner reads."""
    uni = load_university(INSTANCES / "hcmut")
    cur = uni.curricula["CS-2023-KHMT"]["curriculum"]
    assert cur["planning"] == {
        "first_term": "2023-1", "horizon": 18, "summer_terms": True, "duration_years": 4,
        "min_load": 11, "max_load": 25, "summer_max_load": 12, "preferred_load": [15, 18],
        "summer_preferred_load": [6, 9],
        "level_min_year": {"1": 1, "2": 2, "3": 3},
        "year_credit_thresholds": [28, 56, 84]}
    assert {m["course"]: m["min_credit_percent"] for m in cur["milestones"]} == {
        "CO3335": 65, "CO4029": 70, "CO4337": 82.5}
    toy = load_university(INSTANCES / "toy").curricula["TOY-2025"]["curriculum"]["planning"]
    assert (toy["first_term"], toy["horizon"], toy["summer_terms"], toy["min_load"], toy["max_load"]) == \
        ("2025-1", 6, False, 3, 12)


def test_validator_rejects_broken_student_and_request(toy_copy):
    _edit(toy_copy / "students/toy-demo.json", lambda s: s["attempts"][0].update(term="261", result="done"))
    _edit(toy_copy / "requests/toy-demo.json", lambda r: r[0].update(student_id="ghost"))
    with pytest.raises(InstanceError) as exc:
        load_university(toy_copy)
    text = str(exc.value)
    assert "term must look like YYYY-P" in text
    assert "unknown result 'done'" in text
    assert "unknown student 'ghost'" in text


# --- converters --------------------------------------------------------------


def _instance(university: str, curriculum_id: str, name: str):
    """(curriculum file, its view with the regulation's planning rules, students, requests)."""
    root = INSTANCES / university
    curriculum = _read(root / "curricula" / curriculum_id / "curriculum.json")
    return (curriculum, curriculum_view(curriculum, _read(root / "policy" / "regulation.json")),
            _read(root / "students" / f"{name}.json"), _read(root / "requests" / f"{name}.json"))


@pytest.mark.parametrize("case", [TOY, KHMT], ids=["toy", "khmt"])
def test_hcmut_layout_round_trip_reproduces_the_instance(case):
    """Instance -> planner input (HCMUT web layout) -> instance gives back the committed files
    (the planning rules of the input are dropped: they belong to policy/regulation.json)."""
    curriculum, view, students, requests = _instance(*case)
    student_id = students["students"][0]["student_id"]
    fx = to_planner_fixture(view, students, student_id, requests)
    expected_offerings = {c["id"]: [str(t) for t in c["offered_terms"]]
                          for c in view["courses"] if c.get("offered_terms")}
    assert fx.get("offering_history", {}) == expected_offerings
    assert "summer_history" not in fx
    assert "summer_courses" not in fx["rules"]
    conv = from_planner_fixture(fx, student_id, students["students"][0]["grading_policy"])
    conv["curriculum"]["_provenance"] = curriculum["_provenance"]
    assert conv == {"curriculum": curriculum, "students": students, "requests": requests}


def test_hcmut_layout_rejects_gaps_in_semesters():
    _, view, students, requests = _instance(*TOY)
    fx = to_planner_fixture(view, students, "toy-demo", requests)
    fx["semesters"].remove("261")
    with pytest.raises(ConversionError, match="not consecutive"):
        from_planner_fixture(fx, "toy-demo")


def test_fetch_curriculum_writes_a_loadable_instance(tmp_path, monkeypatch):
    curriculum, view, students, requests = _instance(*KHMT)
    fx = to_planner_fixture(view, students, "khmt2023-demo", requests)
    fx["_note"] = curriculum["_provenance"]["note"]
    monkeypatch.setattr(fetch_curriculum, "build", lambda code: copy.deepcopy(fx))
    shutil.copytree(INSTANCES / "hcmut" / "policy", tmp_path / "hcmut" / "policy")
    fetch_curriculum.main(["CS-2023-KHMT", str(tmp_path / "hcmut"), "khmt2023-demo"])
    uni = load_university(tmp_path / "hcmut")
    written = json.loads((tmp_path / "hcmut/curricula/CS-2023-KHMT/curriculum.json").read_text(encoding="utf-8"))
    assert written == curriculum
    assert uni.curricula["CS-2023-KHMT"]["curriculum"] == view
    assert uni.requests["khmt2023-demo"] == requests


# --- policy reader --------------------------------------------------------------

def test_fee_tiers_round_half_up_and_match_programs():
    tuition = {"precision": 3, "tuition_rules": [
        {"programs": ["P"], "semester_types": ["regular"], "fee_model": {"type": "piecewise", "tiers": [
            {"condition": {"min_credits": 0, "max_credits": 6}, "fee_type": "flat", "discount": 0.45,
             "flat_fee": 13.75},
            {"condition": {"min_credits": 7}, "fee_type": "per_credit", "applies_to": "excess_over",
             "excess_over": 6, "base_fee": 10, "rate_per_credit": 0.5}]}},
        {"programs": ["*"], "semester_types": ["summer"], "fee_model": {"type": "per_credit", "rate_per_credit": 1.2}},
        {"programs": ["Q"], "semester_types": ["regular"], "fee_model": {"type": "per_credit", "rate_per_credit": 9}}]}
    tiers = fee_tiers(tuition, "P")
    assert tiers["regular"] == [(0, 6, 7.563, 0.0, 0), (7, 999, 10.0, 0.5, 6)]   # 13.75 * 0.55 = 7.5625
    assert term_fee(tiers, 0, "regular") == 0.0
    assert term_fee(tiers, 9, "regular") == pytest.approx(11.5)
    assert term_fee(tiers, 5, "summer") == pytest.approx(6.0)
    with pytest.raises(ValueError):
        fee_tiers({"tuition_rules": tuition["tuition_rules"] + [tuition["tuition_rules"][1]]}, "P")
    # The discount key is "discount" only; the former "percentage" is rejected, not read as 0.
    old = {"tuition_rules": [{"programs": ["P"], "semester_types": ["regular"], "fee_model": {
        "type": "piecewise", "tiers": [{"condition": {"min_credits": 0}, "fee_type": "flat",
                                        "percentage": 0.45, "flat_fee": 13.75}]}}]}
    with pytest.raises(ValueError, match="renamed 'discount'"):
        fee_tiers(old, "P")


def test_hcmut_policy_files_read():
    policy = INSTANCES / "hcmut" / "policy"
    cut = grade_cutoffs(json.loads((policy / "grading.json").read_text(encoding="utf-8")))
    assert cut[0] == (9.5, 4.0) and cut[-1] == (0.0, 0.0)
    tiers = fee_tiers(json.loads((policy / "tuition.json").read_text(encoding="utf-8")), "Computer Science")
    assert term_fee(tiers, 20, "regular") == pytest.approx(13.75 + 2 * 0.805)


def test_official_plan_validator():
    from instances.loader import validate_official_plan
    cur = {"courses": [{"id": "A"}], "groups": [{"id": "G1"}]}
    ok = {"semesters": [{"semester": 1, "slots": {"G1": 1}}]}
    assert validate_official_plan(ok, cur, "x") == []
    # required courses are not stored (they are the curriculum's recommended terms); unknown group
    bad = {"semesters": [{"semester": 1, "required": ["A"], "slots": {"G9": 1}}]}
    assert len(validate_official_plan(bad, cur, "x")) == 2


def test_official_plan_required_courses_come_from_the_recommended_terms():
    from instances.loader import with_required_courses
    cur = {"courses": [{"id": "A", "typical_year": 1, "typical_part": 1}, {"id": "B", "typical_year": 1, "typical_part": 2},
                       {"id": "C", "typical_year": 2, "typical_part": 1}, {"id": "D"}]}
    plan = with_required_courses({"semesters": [{"semester": k, "slots": {}} for k in (1, 2, 3, 4)]}, cur)
    assert [t["required"] for t in plan["semesters"]] == [["A"], ["B"], ["C"], []]
    # The KHMT plan: the 37 required courses of the program PDF (as transcribed before 30/11),
    # each in its PDF semester.
    off = load_university(INSTANCES / "hcmut").curricula["CS-2023-KHMT"]["official_plan"]
    pdf = {1: {"LA1003", "PE1003", "MT1003", "PH1003", "CO1005", "CO1023"},
           2: {"LA1005", "PE1005", "MT1005", "MT1007", "CO1007", "CO1027", "PH1007", "MI1003"},
           3: {"LA1007", "SP1031", "CO2007", "CO2011", "CO2003"}, 4: {"LA1009", "SP1033", "CO2017", "CO2039", "MT2013"},
           5: {"SP1035", "CO3093", "CO2013", "CO3001", "CH1003"}, 6: {"SP1039", "CO2001", "CO3005", "CO3335"},
           7: {"SP1037", "CO4029"}, 8: {"SP1007", "CO4337"}}
    assert {t["semester"]: set(t["required"]) for t in off["semesters"]} == pdf
