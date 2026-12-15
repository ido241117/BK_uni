"""Brute-force optimum for small cases: an answer no solver produced.

Every remaining course (and every requested retake) is tried in every remaining term, or left out.
Full free-elective slots are identical, so of the plans that only swap them one is tried. A plan is kept when
evaluation/validate.py finds no violation (this includes completing the degree), and is scored
with planner.model.report.objective, the goal values in priority order that the solver parity
tests already use. The smallest tuple is the optimum.
"""
from __future__ import annotations

import itertools
from typing import Any

from evaluation.validate import validate_plan
from planner.model.facts import plan_semesters, with_pinned_retakes
from planner.model.normalize import normalize
from planner.model.report import objective

MAX_PLANS = 200_000  # (terms + 1) ** courses; above this the case is too big for brute force


def optimum(fixture: dict[str, Any], scenario: dict[str, Any]) -> tuple[tuple | None, int, int]:
    """Return (best goal values, number of plans that reach them, number of valid plans).
    Best is None when no plan is valid."""
    terms = plan_semesters(fixture)
    passed = {sc["course_code"] for sc in fixture["student"]["student_courses"]
              if sc["status"] == "completed"}
    # a requested retake of a passed course is tried too (a pinned passed course is one)
    retakes = set(with_pinned_retakes(fixture, scenario).get("retakes") or [])
    courses = [c["code"] for c in fixture["courses"] if c["code"] not in passed or c["code"] in retakes]
    slots = [c for g in normalize(fixture, scenario)["course_groups"] if g.get("_free_slots")
             for c in g["members"] if c not in g["_small_slots"] and c in courses]
    courses = [c for c in courses if c not in slots]
    slot_choices = list(itertools.combinations_with_replacement([None, *terms], len(slots)))
    size = (len(terms) + 1) ** len(courses) * len(slot_choices)
    if size > MAX_PLANS:
        raise ValueError(f"{size} plans to try (limit {MAX_PLANS}): case too big for brute force")
    best, ties, valid = None, 0, 0
    for choice in itertools.product(*[[None, *terms]] * len(courses), slot_choices):
        plan = {c: s for c, s in zip([*courses, *slots], [*choice[:-1], *choice[-1]]) if s is not None}
        by_term: dict[str, list[str]] = {}
        for c, s in plan.items():
            by_term.setdefault(s, []).append(c)
        rows = [{"semester_code": s, "courses": cs} for s, cs in by_term.items()]
        if validate_plan(fixture, scenario, rows):
            continue
        valid += 1
        value = objective(fixture, scenario, plan)
        if best is None or value < best:
            best, ties = value, 1
        elif value == best:
            ties += 1
    return best, ties, valid
