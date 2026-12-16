"""The LLM solver's prompt: one fixed template, filled from the planner input (fixture + scenario).

No LLM writes scenario text: every line comes from the fixture and the scenario the solvers get,
so the prompt and the solver input cannot disagree. Rules are stated as in ``docs/CONSTRAINTS.md``
(H1-H15, HS); the goal order is S11 (school-load deviation), then S1 (earliest graduation), then S2 (planned credits).

One version (``adapter.PROMPT_VERSION``): the test set stores the prompt the model receives
(``evaluation/solver_vs_llm/frozen/testset.json``). Every value comes from the planner input;
transferred courses are not part of it, so they appear only as passed courses.
"""

from __future__ import annotations

from typing import Any

from planner.model.allocation import effective_members
from planner.model.facts import offered_types, plan_semesters
from planner.model.normalize import normalize

TEMPLATE = """You are planning the remaining study of one student in a university program.

## Program rules
- Every required course must be passed; each elective group must reach its credits.
- A prerequisite must be passed in an earlier term; a corequisite must be passed earlier or taken in the same term.
- A course is planned at most once. A failed course must be taken again.
- School reference loads: main terms {main_min}–{main_max} credits and summer terms at most {summer_max} credits. Underload/overload is allowed, costs S11 deviation and warrants a warning; it is not by itself invalid.
{student_load_rule}- Summer terms (code ending in 3): only the summers listed under "Summers the student will study", only courses marked "summer" or specifically permitted by a named offering below. The internship {intern} follows these same rules; projects never go in summer.
{level_rule}
- Offering: {offering_rule}
- Graduation courses need a share of the {total} program credits passed, counted through the course's own term, the course itself excluded: internship {intern} ({intern_pct}%), specialized project {project} ({project_pct}%), thesis {thesis} ({thesis_pct}%).
- Free-elective slots are the codes starting with FREE_ ({free_credits} credits each, no prerequisites).
- Free allocation also admits known courses outside the curriculum and surplus origin electives: a whole course is allocated to at most one group, never counted twice. A group admits only the courses listed for it. A course beyond a group's required credits counts nowhere unless another group lists it: it adds no credits to the totals, and a plan that contains one is invalid. Passed courses count first. FREE_ slots whose code ends in r1 or r2 have 1 or 2 credits: use at most one, to fill a gap exactly.
- Group C electives must come from the student's specialization list; an outside-major course can count only as free, not toward group C's 15 specialized credits.
- Skipped terms stay empty.

## Named offerings
{offering_records}

## Courses (code, credits, summer if offered in summer, prerequisites P, corequisites C)
{catalog}

## Requirement groups
{groups}

## Student
- Program: {program}; specialization: {major}.
- Current term (finished): {current}.
- Terms you may plan, in order (no other term exists): {horizon}
- Passed: {passed}
- Failed, not yet passed: {failed}
- Summers the student will study: {summers}
- Skipped terms: {skipped}
- Interests: {interests}
- Deadline: {deadline}

## Goal
Find a plan that keeps every hard requirement. First minimize S11 deviation from school reference loads (regular underload before the last used term plus regular/summer overload in every term): a slower load-respecting plan beats an overloaded earlier plan. Then graduate as early as possible (S1). Then plan as few total credits as possible (S2). A school reference violation is allowed only with a warning; an explicit student cap or minimum remains hard and a target cannot override it. Free assignments use whole courses, never a fraction of one course or two groups for the same course.
If no plan exists, say so and name the rule that cannot be met.

## Answer format
You may reason first. End your answer with exactly one JSON object and nothing after it. Use only course codes listed above and term codes from "Terms you may plan"; list each course at most once; do not report goal values. The JSON object is either {{"semesters": [{{"semester_code": "...", "courses": ["..."]}}]}} or {{"infeasible": true, "reason": "..."}}
"""


def _rels(fx: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    out: dict[str, dict[str, list[str]]] = {}
    for r in fx["course_relations"]:
        if r["type"] in ("prerequisite", "corequisite"):
            out.setdefault(r["course_code"], {}).setdefault(r["type"], []).append(r["related_course_code"])
    return out


def _level_rule(rules: dict[str, Any], cohort: int) -> str:
    thresholds = rules.get("year_by_credits")
    if thresholds:
        return ("- Course level (first digit of the code): level 1 any time; level 2 requires at least "
                f"{thresholds[0]} accumulated credits passed before its term; levels 3 and above require at least "
                f"{thresholds[min(1, len(thresholds) - 1)]}. Study year follows these accumulated-credit thresholds, "
                "not the cohort year.")
    return ("- Course level (first digit of the code): level 1 any time, level 2 from study year 2, level 3 and above "
            f"from study year 3. Term YYS is study year YY - {cohort % 100} + 1.")


def _offering_rules(fx: dict[str, Any], scenario: dict[str, Any]) -> tuple[str, str]:
    fallback = ("offering history is a soft preference and does not forbid a term"
                if fx.get("rules", {}).get("offering_soft") else
                "offering history restricts known term types; unknown history allows every term type")
    rule = ("Rule-based term exclusions apply first. For named course-term pairs, student not offered takes precedence "
            "over student offered, which takes precedence over a curriculum record. Without a named record, " + fallback + ".")
    records = []
    for rec in scenario.get("not_offered") or []:
        records.append(f"- {rec['course_code']} in {rec['semester_code']}: student not offered "
                       "(forbidden; highest named-record precedence).")
    for rec in scenario.get("offered") or []:
        records.append(f"- {rec['course_code']} in {rec['semester_code']}: student offered "
                       "(permitted unless a rule excludes the term type or student not offered also names the pair).")
    for rec in fx["offerings"]["records"]:
        status = rec["status"]
        detail = ("permitted unless overridden above or a rule excludes the term type" if status == "confirmed" else
                  "forbidden unless student offered overrides it" if status == "not-offered" else "status " + status)
        records.append(f"- {rec['course_code']} in {rec['semester_code']}: curriculum {status} ({detail}).")
    return rule, "\n".join(records) or "none"


def summer_courses(fx: dict[str, Any]) -> frozenset[str]:
    """Courses whose offering allows a summer term (H8 term types, minus ``summer_excluded``)."""
    excluded = set(fx.get("summer_excluded") or [])
    return frozenset(c["code"] for c in fx["courses"] if "3" in offered_types(fx, c["code"]) and c["code"] not in excluded)


def render(fixture: dict[str, Any], scenario: dict[str, Any]) -> str:
    """The prompt of one case, from the planner input only."""
    fx = normalize(fixture)
    free = sorted({c["credits"] for c in fx["courses"] if c["code"].startswith("FREE_")})
    return TEMPLATE.format(**_fields(fx, scenario, "/".join(map(str, free)) or "-"))


def _fields(fx: dict[str, Any], scenario: dict[str, Any], free_credits: str) -> dict[str, Any]:
    rules, cur = fx["rules"], fx["curriculum"]
    th = rules.get("graduation_thresholds", {})
    grad = fx.get("graduation_courses") or {}
    st = fx["student"]
    passed = sorted(c["course_code"] for c in st["student_courses"] if c["status"] == "completed")
    failed = sorted(c["course_code"] for c in st["student_courses"] if c["status"] == "failed")
    members = {c for g in fx["course_groups"] for c in effective_members(g)}
    rels = _rels(fx)
    summer_ok = summer_courses(fx)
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
            groups.append(f"- {g['name']}: {g['required_credits']} credits, "
                          f"from {' '.join(effective_members(g))}")
    max_cr = scenario.get("max_credits")
    student_load_rule = (f"- Student hard limit: at most {max_cr} credits every term; targets cannot override it.\n"
                         if max_cr is not None else "")
    offering_rule, offering_records = _offering_rules(fx, scenario)
    pct = lambda x: round(100 * x, 1) if x is not None else "?"  # noqa: E731
    return dict(
        main_min=rules.get("credits_min", cur["min_semester_credits"]),
        main_max=rules.get("credits_max", cur["max_semester_credits"]),
        student_load_rule=student_load_rule,
        level_rule=_level_rule(rules, cur["cohort"]),
        offering_rule=offering_rule, offering_records=offering_records,
        summer_max=rules.get("summer_credits_max", 12),
        total=fx.get("_total_credits"), intern=grad.get("internship", "-"), intern_pct=pct(th.get("internship")),
        project=grad.get("specialized_project", "-"), project_pct=pct(th.get("specialized_project")),
        thesis=grad.get("thesis", "-"), thesis_pct=pct(th.get("thesis")),
        free_credits=free_credits, catalog="\n".join(lines), groups="\n".join(groups),
        program=cur.get("name") or cur.get("code"), major=st.get("target_specialization") or "none declared (fall-back: any group C courses count)",
        current=st["current_semester"], horizon=" ".join(plan_semesters(fx)) or "none",
        passed=" ".join(passed) or "none", failed=" ".join(failed) or "none",
        summers=" ".join(scenario.get("summer_opt_in") or []) or "none",
        skipped=" ".join(scenario.get("skip_semesters") or []) or "none",
        interests=", ".join(scenario.get("interests") or []) or "none stated",
        deadline=f"finish by {scenario['graduate_by']}" if scenario.get("graduate_by") else "none",
    )
