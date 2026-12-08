"""Solver-independent reports added to the optimized ASP result. Expected values are computed by hand."""

from __future__ import annotations

import json

from planner.model.input import INSTANCES
from planner.model.normalize import normalize
from planner.model.result import plan_map
from planner.model.student_report import build_student_report
from planner.solvers.asp_opt.adapter import solve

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
            {"name": "Required", "kind": "required", "required_count": None, "required_credits": None,
             "members": list(REQUIRED)},
            {"name": "Electives", "kind": "elective", "required_count": None, "required_credits": 7,
             "members": list(ELECTIVES)},
        ],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {"current_semester": "252", "student_courses": []},
    }


def hcmut_policy(*names: str) -> dict:
    files = {"grading": "policy/grading.json", "tuition": "policy/tuition.json",
             "external": "policy/external.json"}
    return {name: json.loads((INSTANCES / "hcmut" / files[name]).read_text(encoding="utf-8"))
            for name in names}


def scenario(**extra) -> dict:
    return {"id": "t", "in_progress_results": {}, **extra}


def scored() -> dict:
    fx = small()
    fx["policy"] = hcmut_policy("grading")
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


def test_scores_produce_both_gpa_scales_without_changing_status_planning():
    result = solve(scored(), scenario())

    # (8.0 + 3.0 + 2.5) / 3 = 4.50; (3.5 + 0 + 0) / 3 = 1.17.
    assert result["engine_report"]["gpa"] == {"score_10": 4.50, "gpa_4": 1.17}
    assert "RQ1001" not in plan_map(result)
    # Optimized ASP follows CP-SAT statuses: a score on a nominally unstarted course
    # contributes to the GPA report but does not change the status-derived record.
    assert {"RQ1002", "RQ2003"} <= set(plan_map(result))


def test_full_record_counts_the_best_passed_attempt():
    fx = small()
    fx["policy"] = hcmut_policy("grading")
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
    fx["policy"] = hcmut_policy("grading")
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


def test_tuition_and_engine_objective_are_decoded():
    fx = small()
    fx["curriculum"]["program"] = "Computer Science"
    fx["policy"] = hcmut_policy("tuition")

    result = solve(fx, scenario())

    # S11 selects 21 + 14 over one overloaded 35-credit term. Fees are 13.750
    # plus 0.805 per credit above 18: 16.165 and 13.750 million, in thousandths.
    assert result["engine_report"]["fees"] == {"261": 16165, "262": 13750}
    objective = result["engine_report"]["objective"]
    assert objective[0]["level"] == "S11"
    assert "FEE" in [item["level"] for item in objective]
    assert all(set(item) == {"level", "priority", "value"} for item in objective)


def test_specialization_progress_is_derived_from_the_returned_plan():
    fx = small()
    fx["course_groups"].append({"name": "Electives - X", "kind": "elective", "required_count": 1,
                                "required_credits": 7, "parent": "Electives", "specialization": "X",
                                "members": ["EL3002", "EL3003"]})
    fx["student"]["target_specialization"] = "X"

    free_candidates = {c for g in normalize(fx)["course_groups"] for c in (g.get("_free_candidates") or [])}
    assert "EL3001" not in free_candidates  # deselected specialization courses do not become free
    result = solve(fx, scenario())

    assert result["engine_report"]["majors"] == [{"code": "X", "credits": 7, "earned": True}]
    assert set(plan_map(result)) & set(ELECTIVES) <= {"EL3002", "EL3003"}


def conditions_small() -> dict:
    fx = small()
    fx["conditions"] = ["ENG_GC", "SA4001"]
    fx["courses"] += [{"code": "ENG_GC", "name": "ENG", "credits": 0},
                      {"code": "SA4001", "name": "SA", "credits": 0}]
    fx["curriculum_courses"] += [{"course_code": "ENG_GC"}, {"course_code": "SA4001"}]
    fx["course_groups"][0]["members"] += ["ENG_GC", "SA4001"]
    fx["student"]["graduation_conditions"] = [{"code": "ENG_GC_600", "passed": True},
                                              {"code": "SA4001", "passed": False}]
    return fx


def test_external_requirements_and_readiness_are_postprocessed():
    fx = conditions_small()
    fx["policy"] = hcmut_policy("external")
    fx["student"]["external_progress"] = [
        {"requirement": "social_work_days", "semester_code": "251", "amount": 5},
        {"requirement": "social_work_days", "semester_code": "252", "amount": 4},
    ]

    result = solve(fx, scenario())
    report = result["engine_report"]

    assert report["degree_complete"] is True
    assert report["ready_to_graduate"] is False
    assert set(report["graduation_blocked"]) >= {"student_activities", "social_work_days"}
    assert "english_graduation" not in report["graduation_blocked"]
    assert any(w.startswith("External requirement ") for w in result["warnings"])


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


def test_goals_used_note_and_missing_policy_warnings():
    result = solve(small(), scenario())

    assert any(note.startswith("Goals used by asp") for note in result["assumptions"])
    assert result["engine_report"]["gpa"] == {}
    assert result["engine_report"]["fees"] == {}
    assert any("No grading policy" in warning for warning in result["warnings"])


def test_no_plan_retains_input_policy_warnings():
    request = scenario(locked=[{"course_code": "RQ1001", "semester_code": "253"}])  # closed summer

    result = solve(small(), request)

    assert result["status"] == "UNSAT"
    assert result["engine_report"]["degree_complete"] is False
    assert any("No grading policy" in warning for warning in result["warnings"])
