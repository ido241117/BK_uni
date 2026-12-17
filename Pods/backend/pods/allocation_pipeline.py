"""Run and independently check the experimental group-allocation solver."""
from __future__ import annotations

from typing import Any
from .allocation_solver import solve_allocation_experiment
from .allocation_validator import validate_allocation_experiment
from .course_offerings import normalize_offerings


def solve_and_validate_allocation(data: dict[str, Any]) -> dict[str, Any]:
    result = solve_allocation_experiment(data)
    validation = validate_allocation_experiment(data, result)
    diagnostics = None
    if result["status"] == "infeasible":
        courses = [row["code"].strip().upper() for row in data["courses"]]
        terms = [term["code"].strip() for term in data["terms"]]
        enabled = [term["code"].strip() for term in data["terms"] if term["enabled"]]
        offering = normalize_offerings(data.get("offerings"), courses, terms)
        findings = []
        for move in data.get("moves") or []:
            course, term = move["course_code"].strip().upper(), move["term_code"].strip()
            if offering.get((course, term)) == "confirmed_closed":
                findings.append({"code": "fixed_course_confirmed_closed", "course_code": course, "term_code": term})
        for item in data["courses"]:
            course = item["code"].strip().upper()
            if item["mandatory"] and all(offering.get((course, term)) == "confirmed_closed" for term in enabled):
                findings.append({"code": "required_course_closed_in_all_enabled_terms", "course_code": course})
        diagnostics = {"findings": findings, "complete_explanation": False}
    return {"scope": "allocation_experiment_not_graduation_plan", "result": result,
            "validation": validation, "diagnostics": diagnostics, "schedule_accepted": validation["valid"] is True}
