"""Kết hợp bài thử CP-SAT với bước kiểm tra kết quả độc lập."""
from __future__ import annotations

from typing import Any

from .toy_solver import solve_toy
from .toy_validator import validate_toy_schedule
from .toy_diagnostics import explain_fixed_conflicts


def solve_and_validate_toy(
    courses: list[str], terms: list[dict[str, Any]], relations: list[dict[str, str]],
    completed: list[str] | None = None, time_limit_seconds: float = 5.0,
    credit_constraints: dict[str, Any] | None = None,
    group_constraints: dict[str, Any] | None = None,
    fixed_courses: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    result = solve_toy(courses, terms, relations, completed, time_limit_seconds, credit_constraints, group_constraints, fixed_courses)
    validation = validate_toy_schedule(courses, terms, relations, completed, result, credit_constraints, group_constraints, fixed_courses)
    diagnostics = (explain_fixed_conflicts(courses, terms, relations, completed, fixed_courses, credit_constraints)
                   if result["status"] == "infeasible" else None)
    return {"scope": "synthetic_prototype_not_graduation_plan", "solver_result": result,
            "validation": validation, "diagnostics": diagnostics, "schedule_accepted": validation["valid"] is True}
