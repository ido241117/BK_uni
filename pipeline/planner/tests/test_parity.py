"""Solver parity (docs/PLANNER-PARITY.md): one input, one rule set, the same goals for every solver.

Each test states its expected answer and how it was computed.
"""

from __future__ import annotations

import copy
import json

import pytest

from evaluation.validate import validate_plan
from instances.loader import load_university
from planner.model.facts import assumptions
from planner.model.input import INSTANCES, to_planner_fixture, university_policy
from planner.model.result import plan_map
from planner.solvers.asp.asp_set.adapter import solve_asp
from planner.solvers.asp.asp_set.policy import compile_policy
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat

SOLVERS = {"asp": lambda fx, sc: solve_asp(fx, sc, None, 30.0, threads=1),
           "cpsat": lambda fx, sc: solve_cpsat(fx, sc, None, 30.0)}


def hcmut(name: str) -> dict:
    return json.loads((INSTANCES / "hcmut" / name).read_text(encoding="utf-8"))


# --- Policy compiler (D2, D11) ----------------------------------------------------------------
# Known answer: the facts of the former hand-maintained policy.lp (git history, 2026-11-28), apart
# from the load bounds (now from the input), the external requirements (now policy/external.json)
# and the retake rule: since 2026-11-30 the counted attempt is the best passed one, with no grade
# cap (grading.retake.counted_attempt, docs/ASP_CHANGES.md), so cnt_rule(best_pass) replaces
# retake_grade_cap(b), gpa_attempt_selection(latest) and grade_rank/2.

def test_policy_compiler_reproduces_the_former_policy_lp():
    # The minimum graduation GPA is grading.gpa.graduation_min (graduation.json removed, 2026-11-30).
    policy = {"grading": hcmut("policy/grading.json"), "tuition": hcmut("policy/tuition.json")}
    text, warnings = compile_policy(policy, "Computer Science", 2023)
    facts = set(text.split("\n"))
    assert warnings == []
    expected = {
        "scale(gpa_4, 0, 400).", "scale(score_10, 0, 1000).", "default_scale(gpa_4).",
        "grade_min_score(score_10, a_plus, 950).", "grade_min_score(score_10, d, 400).",
        "grade_min_score(score_10, f, 0).", "grade_points(gpa_4, b_plus, 350).",
        "grade_points(score_10, a, 900).",          # (8.5 + 9.49) / 2 = 8.995 -> 9.00 half-up
        "grade_points(score_10, a_plus, 975).", "grade_passing(d).",
        "cnt_rule(best_pass).", "min_gpa(gpa_4, 250).",
        "fee_rule(regular, 0, 6, 7563, 0, 0).",       # 13.75 * (1 - 0.45) = 7.5625 -> 7.563
        "fee_rule(regular, 19, 999, 13750, 805, 18).", "fee_rule(summer, 0, 999, 0, 1230, 0).",
        "term_part_type(3, summer).", "extra_semester_type(summer).",
    }
    assert expected <= facts
    assert not [f for f in facts if f.startswith(("#const", "load_bound", "external_"))]
    assert "grade_passing(f)." not in facts
    assert not [f for f in facts if f.startswith(("retake_grade_cap", "gpa_attempt_selection", "grade_rank"))]


def test_external_requirements_follow_the_cohort():
    ext = {"external": hcmut("policy/external.json")}
    old, _ = compile_policy(ext, None, 2019)
    new, _ = compile_policy(ext, None, 2023)
    assert 'external_requirement("mos", certificate, cumulative, blocking).' in new
    assert '"mos"' not in old and '"english_graduation"' not in old   # from 2021 and 2020 on
    assert 'external_milestone("physical_education", end_of_year, 2, 2).' in new


# --- Course level by accumulated credits (D6, rules.year_by_credits) -------------------------
# Four 7-credit courses, levels 1, 1, 2, 3; school reference maximum 14 TC; thresholds: year 2 from 14 TC,
# year 3 from 21 TC. RQ2003 needs 14 TC before its term -> not 261 -> 262 (after RQ1001 + RQ1002
# in 261). RQ3004 needs 21 TC before -> 271. S11 splits the other courses 14 + 14,
# so graduation is 262 without the level rule (a single 28-credit term would cost 14).

def levels() -> dict:
    codes = {"RQ1001": 7, "RQ1002": 7, "RQ2003": 7, "RQ3004": 7}
    return {
        "curriculum": {"code": "LV", "name": "Levels", "cohort": 2025, "duration_years": 4,
                       "min_semester_credits": 0, "max_semester_credits": 14},
        "rules": {"course_level": True, "year_by_credits": [14, 21]},
        "semesters": ["251", "252", "261", "262", "271", "272"],
        "courses": [{"code": c, "name": c, "credits": k} for c, k in codes.items()],
        "curriculum_courses": [{"course_code": c} for c in codes],
        "course_relations": [],
        "course_groups": [{"name": "Required", "kind": "required",
                           "required_credits": None, "members": list(codes)}],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {"current_semester": "252", "student_courses": []},
    }


@pytest.mark.parametrize("name", list(SOLVERS))
def test_level_by_credits_is_the_same_rule_everywhere(name):
    fx, sc = levels(), {"id": "t", "in_progress_results": {}}
    r = SOLVERS[name](fx, sc)
    assert validate_plan(fx, sc, r["semesters"]) == []
    assert r["graduation_semester"] == "271"
    assert plan_map(r)["RQ2003"] == "262" and plan_map(r)["RQ3004"] == "271"
    free = levels()
    free["rules"] = {}
    without_gate = SOLVERS[name](free, sc)
    # No artificial cap: a 28-credit term is feasible, but two within-reference terms win under S11.
    assert without_gate["graduation_semester"] == "262"
    assert [s["credits"] for s in without_gate["semesters"]] == [14, 14]


def test_validator_checks_level_by_credits():
    fx, sc = levels(), {"id": "t", "in_progress_results": {}}
    early = [{"semester_code": "261", "courses": ["RQ1001", "RQ1002"]},
             {"semester_code": "262", "courses": ["RQ2003", "RQ3004"]}]
    assert validate_plan(fx, sc, early) == ["RQ3004: level 3 needs 21 accumulated credits before term 262, has 14"]


def test_level_assumption_names_accumulated_credit_thresholds():
    fx = levels()
    fx["rules"]["year_by_credits"] = [28, 56, 84]  # active HCMUT configuration
    sc = {"id": "t", "in_progress_results": {}}
    note = next(a for a in assumptions(fx, sc) if a.startswith("Năm học tính theo"))
    assert "tín chỉ tích lũy" in note
    assert "môn cấp 2 cần 28 TC" in note and "môn cấp 3–5 cần 56 TC" in note
    assert "theo khóa" not in note

    fx["rules"].pop("year_by_credits")
    note = next(a for a in assumptions(fx, sc) if a.startswith("Năm học tính theo"))
    assert note == "Năm học tính theo khóa; cấp độ môn lấy từ chữ số đầu của mã môn"


# --- GPA from the full record (D8): the oracle answers ----------------------------------------
# instances/hcmut/students/khmt2023-oracle.json holds hand-computed CGPAs (``expected``), formerly
# checked by data_tools. The engine computes the GPA from the record in the planner input.
# Re-derived 2026-11-30 for the best-passed-attempt rule without a retake cap: S001 3.82
# (A*3 + A*4 + B+*4 = 42 / 11), S003 4.00 (A), S004 3.50 (A*3 + B*3 = 21 / 6); others unchanged.

def test_engine_gpa_matches_the_oracle():
    uni = load_university(INSTANCES / "hcmut")
    doc = uni.students["khmt2023-oracle"]
    for e in doc["expected"]:
        d = copy.deepcopy(doc)
        next(s for s in d["students"] if s["student_id"] == e["student_id"])["current_term"] = e["as_of_term"]
        fx = to_planner_fixture(uni.curricula["CS-2023-KHMT"]["curriculum"], d, e["student_id"],
                                [{"id": "gpa", "in_progress_results": {}}], university_policy(uni))
        # GPA depends on the history only: keep just the attempted courses as one mandatory group,
        # so the plan (failed courses retaken) is found at once instead of planning the whole program.
        taken = sorted({a["course_code"] for a in fx["student"]["attempts"]})
        fx["course_groups"] = [{"name": "Attempted", "kind": "required",
                                "required_credits": None, "members": taken}]
        fx["curriculum_courses"] = [cc for cc in fx["curriculum_courses"] if cc["course_code"] in taken]
        fx["course_relations"] = [r for r in fx["course_relations"]
                                  if r["course_code"] in taken and r["related_course_code"] in taken]
        fx["graduation_courses"] = {}
        r = solve_asp(fx, fx["scenarios"][0], None, 10.0, threads=1)
        assert r["engine_report"]["gpa"]["gpa_4"] == pytest.approx(float(e["cgpa"])), e["student_id"]


# --- "prior" is a prerequisite (decision of 28/11/2026) -----------------------------------
# levels() without the level rule plans RQ1001 + RQ1002 in 261 and RQ2003 + RQ3004 in 262. With
# "RQ1001 prior to RQ1002", RQ1002 must follow RQ1001: 261 RQ1001 + one more, 262 RQ1002 + one
# more: still 262, RQ1002 after RQ1001; the validator rejects RQ1002 next to RQ1001.

@pytest.mark.parametrize("name", list(SOLVERS))
def test_prior_relation_is_a_prerequisite(name):
    fx, sc = levels(), {"id": "t", "in_progress_results": {}}
    fx["rules"] = {}
    fx["course_relations"] = [{"course_code": "RQ1002", "related_course_code": "RQ1001", "type": "prior"}]
    r = SOLVERS[name](fx, sc)
    plan = plan_map(r)
    assert plan["RQ1001"] < plan["RQ1002"] and r["graduation_semester"] == "262"
    assert validate_plan(fx, sc, r["semesters"]) == []
    same = [{"semester_code": "261", "courses": ["RQ1001", "RQ1002"]},
            {"semester_code": "262", "courses": ["RQ2003", "RQ3004"]}]
    assert "RQ1002: chua dat tien quyet RQ1001" in validate_plan(fx, sc, same)
