"""The ASP planner (``planner/asp``): modes, report, web request. Expected values by hand.

``small()``: 7 courses of 7 credits; required RQ1001, RQ1002, RQ2003, RQ2004 (28 credits) plus 7
elective credits among EL3001..EL3003; reference maximum 21 credits a term. Current term 252, nothing
passed, summers closed. 35 credits remain, so at least two regular terms.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from planner.asp.adapter import feasible, prepare, solve
from planner.asp.driver import Planner
from planner.asp.model.normalize import normalize
from planner.asp.model.result import plan_map
from planner.asp.model.student_report import build_student_report
from planner.asp.run import GRADING_FILE
from planner.asp.validate import validate_plan
from planner.cli import run
from planner.facts import get_scenario, load_fixture
from planner.run_scenarios import DEFAULT_FIXTURE

KHMT = Path(__file__).resolve().parents[1] / "fixtures" / "khmt2023.json"
GRADING = json.loads(GRADING_FILE.read_text(encoding="utf-8"))
REQUIRED = ["RQ1001", "RQ1002", "RQ2003", "RQ2004"]
ELECTIVES = ["EL3001", "EL3002", "EL3003"]


def small() -> dict:
    """Four required 7-credit courses plus one 7-credit elective; current term 252."""
    codes = REQUIRED + ELECTIVES
    return {
        "curriculum": {"code": "SMALL", "name": "Small", "cohort": 2025, "duration_years": 4,
                       "min_semester_credits": 14, "max_semester_credits": 21},
        "semesters": ["251", "252", "253", "261", "262", "263", "271", "272"],
        "courses": [{"code": c, "name": c, "credits": 7} for c in codes],
        "curriculum_courses": [{"course_code": c} for c in codes],
        "course_relations": [],
        "course_groups": [
            {"name": "Required", "kind": "required", "required_credits": None,
             "members": list(REQUIRED)},
            {"name": "Electives", "kind": "elective", "required_credits": 7,
             "members": list(ELECTIVES)},
        ],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {"current_semester": "252", "student_courses": []},
    }


def scenario(**extra) -> dict:
    return {"id": "t", "in_progress_results": {}, **extra}


def scored() -> dict:
    fx = small()
    fx["policy"] = {"grading": GRADING}
    fx["student"]["student_courses"] = [
        {"course_code": "RQ1001", "status": "completed"},
        {"course_code": "RQ1002", "status": "failed"},
    ]
    fx["student"]["scores"] = [
        {"code": "RQ1001", "score": "8.0", "letter": "B+"},
        {"code": "RQ1002", "score": "3,0", "letter": "F"},
        {"code": "RQ2003", "score": "2.5", "letter": "F"},
    ]
    return fx


def test_generate_prefers_reference_load_over_single_overloaded_term() -> None:
    fx = small()
    r = solve(fx, scenario())
    assert r["status"] == "OPTIMAL"
    # 35 in 261 is feasible but has S11 excess 14; 21 + 14 has S11 = 0 and wins before S1.
    assert r["graduation_semester"] == "262"
    assert [s["credits"] for s in r["semesters"]] == [21, 14]
    assert r["engine_report"]["objective"][0]["level"] == "S11"
    assert validate_plan(fx, scenario(), [{"semester_code": s["semester_code"], "courses": s["courses"]}
                                          for s in r["semesters"]]) == []


def test_check_allows_the_school_overloaded_term() -> None:
    p = Planner(*prepare(small(), scenario()))
    draft = " ".join(f'draft("{c}",4).' for c in REQUIRED + ["EL3001"])   # 35 credits in 261
    assert p.check(draft) == []  # no explicit student cap; school overload is only soft S11


def test_check_refuses_an_unrepresentable_draft() -> None:
    p = Planner(*prepare(small(), scenario()))
    with pytest.raises(ValueError):
        p.check('draft("NOPE",4).')


def test_repairs_of_a_lock_in_a_closed_summer() -> None:
    """RQ1001 locked in summer 253, which the student did not open: give up the lock, or open
    the summer. Each alone is a minimal correction set."""
    sc = scenario(locked=[{"course_code": "RQ1001", "semester_code": "253"}])
    p = Planner(*prepare(small(), sc))
    found = sorted(tuple(r) for r, _ in p.repairs(5))
    assert found == [('relaxed(pin,("RQ1001",3))',), ("relaxed(skip,3)",)]


def test_explanation_of_a_lock_in_a_closed_summer() -> None:
    sc = scenario(locked=[{"course_code": "RQ1001", "semester_code": "253"}])
    p = Planner(*prepare(small(), sc))
    assert p.explanations(3) == [['enf(pin,("RQ1001",3))', "enf(skip,3)"]]


def test_scores_produce_both_gpa_scales_without_changing_status_planning():
    result = solve(scored(), scenario())

    # (8.0 + 3.0 + 2.5) / 3 = 4.50; (3.5 + 0 + 0) / 3 = 1.17.
    assert result["engine_report"]["gpa"] == {"score_10": 4.50, "gpa_4": 1.17}
    assert "RQ1001" not in plan_map(result)
    # The record follows the course statuses: a score on a nominally unstarted course
    # contributes to the GPA report but does not change the status-derived record.
    assert {"RQ1002", "RQ2003"} <= set(plan_map(result))


def test_full_record_counts_the_best_passed_attempt():
    fx = small()
    fx["policy"] = {"grading": GRADING}
    fx["student"]["student_courses"] = [
        {"course_code": "RQ1001", "status": "completed"},
        {"course_code": "RQ1002", "status": "completed"},
    ]
    fx["student"]["attempts"] = [
        {"attempt_id": "a1", "course_code": "RQ1001", "semester_code": "251", "grade": "F"},
        {"attempt_id": "a2", "course_code": "RQ1001", "semester_code": "252", "grade": "A"},
        {"attempt_id": "a3", "course_code": "RQ1002", "semester_code": "252", "grade": "B+"},
    ]

    result = solve(fx, scenario())

    # A and B+ count: GPA 4 = 3.75. Score-band midpoints are 9.00 and 8.25 -> 8.63.
    assert result["engine_report"]["gpa"] == {"score_10": 8.63, "gpa_4": 3.75}


def test_full_record_assumed_failure_changes_the_gpa_projection():
    fx = small()
    fx["policy"] = {"grading": GRADING}
    fx["student"]["student_courses"] = [
        {"course_code": "RQ1001", "status": "completed"},
        {"course_code": "RQ1002", "status": "in-progress"},
    ]
    fx["student"]["attempts"] = [
        {"course_code": "RQ1001", "semester_code": "251", "grade": "B+"},
        {"course_code": "RQ1002", "semester_code": "252", "result": "in_progress"},
    ]
    empty = {"status": "OPTIMAL", "semesters": []}

    # Isolated postprocessing: a pending RQ1002 could be an A, while an assumed failure cannot.
    pending, _ = build_student_report(normalize(fx), scenario(), empty)
    failed, _ = build_student_report(normalize(fx), scenario(in_progress_results={"RQ1002": "fail"}), empty)
    # B+ on 7 credits plus a possible A on 7 credits gives (3.5 + 4.0) / 2 = 3.75.
    assert pending["gpa_best_case"] == 3.75
    assert failed["gpa_best_case"] == 3.5


def test_specialization_progress_is_derived_from_the_returned_plan():
    fx = small()
    fx["course_groups"].append({"name": "Electives - X", "kind": "elective",
                                "required_credits": 7, "parent": "Electives", "specialization": "X",
                                "members": ["EL3002", "EL3003"]})
    fx["student"]["target_specialization"] = "X"

    free_candidates = {c for g in normalize(fx)["course_groups"] for c in (g.get("_free_candidates") or [])}
    assert "EL3001" not in free_candidates  # deselected specialization courses do not become free
    result = solve(fx, scenario())

    assert result["engine_report"]["majors"] == [{"code": "X", "credits": 7, "earned": True}]
    assert set(plan_map(result)) & set(ELECTIVES) <= {"EL3002", "EL3003"}


def test_completed_empty_plan_still_reports_degree_readiness():
    fx = small()
    fx["student"]["student_courses"] = [
        {"course_code": code, "status": "completed"} for code in REQUIRED + ["EL3001"]
    ]

    result = solve(fx, scenario())

    assert result["status"] == "OPTIMAL"
    assert result["semesters"] == []
    assert result["engine_report"]["degree_complete"] is True
    assert result["engine_report"]["ready_to_graduate"] is True


# --- The web request (planner.cli, --solver clingo) ------------------------------------------

@pytest.fixture()
def toy():
    fx = copy.deepcopy(load_fixture(DEFAULT_FIXTURE))
    fx["rules"] = {**(fx.get("rules") or {}), "pins_absolute": True}   # as the backend sends it
    return fx


def request(fx, previous=None, **extra):
    sc = {**copy.deepcopy(get_scenario(fx, "base")), **extra}
    return run({**fx, "scenario": sc, **({"previous_plan": previous} if previous else {})}, "clingo", 30.0)


def lock(code, sem):
    return [{"course_code": code, "semester_code": sem}]


WEB_ORDER = {"wanted_courses": [], "order": ["S1", "S8", "S2", "S6", "S4", "OH", "S3"], "disabled": []}


def test_the_order_the_web_sends_is_accepted(toy):
    out = request(toy, preferences=WEB_ORDER)  # S3 is read as R1
    assert (out["status"], out["graduation_semester"], out["violations"]) == ("OPTIMAL", "271", [])


def test_unknown_goal_is_still_rejected(toy):
    with pytest.raises(ValueError, match="S99"):
        request(toy, preferences={"order": ["S99"]})


def test_previous_plan_is_kept_when_possible(toy):
    # The base plan is free to move CS401 and MA201; R1 keeps them, even ranked last.
    previous = {"CS301": "262", "CS302": "262", "MA102": "262",
                "CS401": "271", "MA201": "271", "EL302": "271", "EL304": "271"}
    out = request(toy, previous=previous, preferences=WEB_ORDER)
    assert out["diff_vs_previous"] == []


def test_previous_plan_takes_the_rank_of_the_request(toy):
    """The 3-term previous plan is kept when S3 ranks first and gives way when S1 does."""
    previous = {"CS301": "262", "CS302": "262", "MA102": "262", "MA201": "271", "EL303": "271",
                "EL304": "271", "CS401": "272"}
    ends = {}
    for order in (["S3", "S1"], ["S1", "S3"]):
        out = request(toy, previous=previous, preferences={"order": order})
        assert out["status"] == "OPTIMAL" and out["violations"] == []
        ends[order[0]] = out["graduation_semester"]
    assert ends == {"S3": "272", "S1": "271"}


def test_a_group_with_only_a_count_requires_nothing(toy):
    """Course counts are left out: only the remaining required courses have to be planned."""
    for group in toy["course_groups"]:
        if group["kind"] == "elective":
            group["required_credits"], group["required_count"] = None, 2
    out = request(toy)
    assert out["status"] == "OPTIMAL" and out["violations"] == []
    codes = {c["code"] for s in out["semesters"] for c in s["courses"]}
    assert codes == {"CS301", "CS302", "MA102", "MA201", "CS401"}


def test_a_pin_never_overrides_a_school_rule(toy):
    # CS401 needs CS301 and CS302 first, so 262 is impossible even with pins_absolute.
    out = request(toy, locked=lock("CS401", "262"))
    assert out["status"] == "UNSAT"
    fix = next(f for f in out["infeasible_fixes"] if f["kind"] == "unpin")
    assert any("CS301" in b for b in fix["breaks"])


def test_prior_relation_is_a_prerequisite(toy):
    toy["course_relations"].append({"course_code": "MA201", "related_course_code": "CS301", "type": "prior"})
    plan = {c["code"]: s["semester_code"] for s in request(toy)["semesters"] for c in s["courses"]}
    assert plan["CS301"] < plan["MA201"]


def test_report_has_gpa_from_the_web_scores(toy):
    toy["student"]["scores"] = [{"code": "MA101", "score": "8.0", "letter": "B+"}]
    gpa = request(toy)["engine_report"]["gpa"]
    # MA102 is failed without a score: no grade, so only MA101 counts.
    assert gpa == {"score_10": 8.0, "gpa_4": 3.5}


def test_course_facts_use_the_values_the_page_knows(toy):
    facts = request(toy)["course_facts"]
    assert {f["summer"] for f in facts.values()} <= {"excluded", "history", "no_history"}


def test_feasible_matches_solve(toy):
    sc = get_scenario(toy, "base")
    assert feasible(toy, sc)
    assert not feasible(toy, {**sc, "graduate_by": "262"})


def test_khmt_real_size_is_optimal_and_valid():
    khmt = load_fixture(KHMT)
    sc = get_scenario(khmt, "base")
    r = solve(khmt, sc, None, 30.0)
    assert r["status"] == "OPTIMAL"
    assert validate_plan(khmt, sc, r["semesters"]) == []


def test_time_limit_is_respected():
    khmt = load_fixture(KHMT)
    r = solve(khmt, get_scenario(khmt, "base"), None, 0.05)
    assert r["status"] in ("TIMEOUT", "SAT_NOT_PROVEN_OPTIMAL", "OPTIMAL")
    assert r["engine_report"]["ground_and_solve_ms"] < 10000
