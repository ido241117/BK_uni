"""Explain a limited set of directly provable conflicts in an experiment."""
from __future__ import annotations

from typing import Any

from .toy_credits import normalize_toy_credits
from .toy_moves import normalize_fixed_courses


def explain_fixed_conflicts(courses: list[str], terms: list[dict[str, Any]], relations: list[dict[str, str]],
                            completed: list[str] | None, moves: list[dict[str, str]] | None,
                            credit_constraints: dict[str, Any] | None) -> dict[str, Any]:
    """Only report direct contradictions; absence of a finding is not a proof."""
    enabled = [t["code"].strip() for t in terms if t["enabled"]]
    order = {term: index for index, term in enumerate(enabled)}
    normalized_courses = [c.strip().upper() for c in courses]
    fixed = normalize_fixed_courses(moves, normalized_courses, enabled)
    done = {c.strip().upper() for c in (completed or [])}
    findings = []
    for relation in relations:
        target, dependency = relation["course"].strip().upper(), relation["related_course"].strip().upper()
        kind = relation["type"]
        if target not in fixed or dependency in done:
            continue
        target_term = fixed[target]
        if dependency in fixed:
            dep_term = fixed[dependency]
            invalid = (order[dep_term] >= order[target_term] if kind == "prerequisite"
                       else order[dep_term] > order[target_term])
            if invalid:
                findings.append({"code": "fixed_relation_conflict", "course": target,
                                 "course_term": target_term, "related_course": dependency,
                                 "related_term": dep_term, "relation_type": kind})
        elif kind == "prerequisite" and order[target_term] == 0:
            findings.append({"code": "no_earlier_enabled_term", "course": target,
                             "course_term": target_term, "related_course": dependency,
                             "relation_type": kind})
    credits = normalize_toy_credits(credit_constraints, normalized_courses, enabled)
    if credits is not None:
        course_credits, maxima = credits
        for term in enabled:
            selected = [course for course, target in fixed.items() if target == term]
            total = sum(course_credits[course] for course in selected)
            if total > maxima[term]:
                findings.append({"code": "fixed_courses_exceed_credit_limit", "term": term,
                                 "courses": selected, "credits_thousandths": total,
                                 "maximum_thousandths": maxima[term]})
    return {"findings": findings, "complete_explanation": False,
            "scope": "direct_conflicts_only_not_exhaustive"}
