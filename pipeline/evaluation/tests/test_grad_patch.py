"""The graduation ablation must preserve requested improvement retakes."""

from evaluation.asp_speed_study.engines import plan_rows, solve, study_input
from evaluation.constraint_cases.case_input import CASES, load, to_input
from evaluation.validate import validate_plan


def test_grad_allows_improvement_retake_after_degree_coursework():
    """A passed A pinned in 262 is retaken there; B still finishes the degree in 261."""
    case = load(CASES / "pins" / "02-pin-of-passed-course-is-retake.toml")
    fixture, scenario = to_input(case["instance"])
    facts, ctx = study_input(fixture, scenario)

    result = solve("patched:grad", facts, ctx, time_limit=30.0)
    rows = plan_rows(result, ctx)

    assert result["status"] == "OPTIMAL"
    assert rows == [{"semester_code": "261", "courses": ["B"]},
                    {"semester_code": "262", "courses": ["A"]}]
    assert result["attempts"] == {"A": 2, "B": 1}
    assert validate_plan(fixture, scenario, rows) == []
