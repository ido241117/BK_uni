"""One fixed prompt template per test case (Part B step B11), filled from the case's planner input.

No LLM writes scenario text: every line comes from the fixture and the scenario the solvers get,
so the prompt and the solver input cannot disagree. Rules are stated as in ``docs/CONSTRAINTS.md``
(H1-H15, HS); the goal order is the study's S1, S2, S11.
"""

from __future__ import annotations

from typing import Any

from planner.model.facts import plan_semesters
from planner.model.normalize import normalize

TEMPLATE = """You are planning the remaining study of one student in a university program.

## Program rules
- Every required course must be passed; each elective group must reach its course count and credits.
- A prerequisite must be passed in an earlier term; a corequisite must be passed earlier or taken in the same term.
- A course is planned at most once. A failed course must be taken again.
- Main terms: at most {max_credits} credits. Summer terms (code ending in 3): only the summers listed under "Summers the student will study", at most {summer_max} credits, only courses marked "summer". Exception: the internship {intern} may go in any summer, listed or not. Projects never go in summer.
- Course level (first digit of the code): level 1 any time, level 2 from study year 2, level 3 and above from study year 3. Term YYS is study year YY - {cohort_yy} + 1.
- Graduation courses need a share of the {total} program credits passed, counted through the course's own term, the course itself excluded: internship {intern} ({intern_pct}%), specialized project {project} ({project_pct}%), thesis {thesis} ({thesis_pct}%).
- Free-elective slots are the codes starting with FREE_ ({free_credits} credits each, no prerequisites).
- Group C electives must come from the student's specialization list.
- Skipped terms stay empty.

## Courses (code, credits, summer if offered in summer, prerequisites P, corequisites C)
{catalog}

## Requirement groups
{groups}

## Student
- Program: {program}; specialization: {major}.
- Current term (finished): {current}. Plan terms from {first_term} on.
- Passed: {passed}
- Failed, not yet passed: {failed}
- Transferred (counted as passed, no grade): {transfer}
- Summers the student will study: {summers}
- Skipped terms: {skipped}
- Interests: {interests}
- Deadline: {deadline}

## Goal
Find a plan that keeps every rule. Among those, graduate as early as possible; then plan as few total credits as possible; then keep each main term before the last as close to at least 11 credits as possible.
If no plan exists, say so and name the rule that cannot be met.

## Answer format
JSON only: {{"semesters": [{{"semester_code": "...", "courses": ["..."]}}]}} or {{"infeasible": true, "reason": "..."}}
"""


def _rels(fx: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    out: dict[str, dict[str, list[str]]] = {}
    for r in fx["course_relations"]:
        if r["type"] in ("prerequisite", "corequisite"):
            out.setdefault(r["course_code"], {}).setdefault(r["type"], []).append(r["related_course_code"])
    return out


def render(fixture: dict[str, Any], scenario: dict[str, Any], transferred=(), summer_ok=frozenset()) -> str:
    """Prompt text of one case. ``transferred``: passed courses that came by transfer credit;
    ``summer_ok``: course codes offered in summer."""
    fx = normalize(fixture)
    rules, cur = fx["rules"], fx["curriculum"]
    th = rules.get("graduation_thresholds", {})
    grad = fx.get("graduation_courses") or {}
    st = fx["student"]
    passed = sorted(c["course_code"] for c in st["student_courses"] if c["status"] == "completed")
    failed = sorted(c["course_code"] for c in st["student_courses"] if c["status"] == "failed")
    members = {c for g in fx["course_groups"] for c in g["members"]}
    rels = _rels(fx)
    lines = []
    for c in sorted(fx["courses"], key=lambda c: c["code"]):
        if c["code"] not in members or c["code"] in passed:
            continue
        r = rels.get(c["code"], {})
        bits = [c["code"], str(c["credits"])]
        if c["code"] in summer_ok:
            bits.append("summer")
        if r.get("prerequisite"):
            bits.append("P " + " ".join(sorted(r["prerequisite"])))
        if r.get("corequisite"):
            bits.append("C " + " ".join(sorted(r["corequisite"])))
        lines.append("- " + ", ".join(bits))
    groups = []
    for g in fx["course_groups"]:
        left = [c for c in g["members"] if c not in passed]
        if g["kind"] == "required":
            if left:
                groups.append(f"- Required: {' '.join(left)}")
        else:
            groups.append(f"- {g['name']}: {g['required_count']} course(s), {g['required_credits']} credits, "
                          f"from {' '.join(g['members'])}")
    terms = plan_semesters(fx)
    max_cr = scenario.get("max_credits") or cur.get("max_semester_credits")
    pct = lambda x: round(100 * x, 1) if x is not None else "?"  # noqa: E731
    return TEMPLATE.format(
        max_credits=max_cr,
        summer_max=rules.get("summer_credits_max", 12), cohort_yy=cur["cohort"] % 100,
        total=fx.get("_total_credits"), intern=grad.get("internship", "-"), intern_pct=pct(th.get("internship")),
        project=grad.get("specialized_project", "-"), project_pct=pct(th.get("specialized_project")),
        thesis=grad.get("thesis", "-"), thesis_pct=pct(th.get("thesis")),
        free_credits=3, catalog="\n".join(lines), groups="\n".join(groups),
        program=cur.get("name") or cur.get("code"), major=st.get("target_specialization") or "-",
        current=st["current_semester"], first_term=terms[0] if terms else "-",
        passed=" ".join(passed) or "none", failed=" ".join(failed) or "none",
        transfer=" ".join(sorted(transferred)) or "none",
        summers=" ".join(scenario.get("summer_opt_in") or []) or "none",
        skipped=" ".join(scenario.get("skip_semesters") or []) or "none",
        interests=", ".join(scenario.get("interests") or []) or "none stated",
        deadline=f"finish by {scenario['graduate_by']}" if scenario.get("graduate_by") else "none",
    )
