"""The constraint cases (cases/<rule>/*.toml): loading, conversion to the planner input, and the
validator's message for each rule. Solver-neutral: no solver is imported here.

    from evaluation.constraint_cases.case_input import case_paths, load, to_input
    for path in case_paths():
        case = load(path)                     # the case, its base instance merged in
        fixture, scenario = to_input(case["instance"])
"""
from __future__ import annotations

import copy
import re
import tomllib
from pathlib import Path

CASES = Path(__file__).parent / "cases"
KINDS = ("thesis", "specialized_project", "internship")  # graduation-course kinds of the input
# rule -> how 'without' removes it from the instance
WITHOUT = {
    "prerequisite": lambda i: i.pop("prereq", None), "corequisite": lambda i: i.pop("coreq", None),
    "offering": lambda i: i.pop("not_offered", None), "milestone": lambda i: i.pop("milestone", None),
    "summer": lambda i: i.pop("summer_opt_in", None), "elective": lambda i: i.pop("electives", None),
    "locked": lambda i: i.pop("locked", None), "max_load": lambda i: i.update(max_load=30),
    "record": lambda i: (i.pop("record", None), i.pop("in_progress_results", None)),
    "retake": lambda i: i.pop("retakes", None),
    "skip": lambda i: i.pop("skip", None), "max_credits": lambda i: i.pop("max_credits", None),
    "term_max": lambda i: i.pop("term_max", None), "graduate_by": lambda i: i.pop("graduate_by", None),
    "offered_terms": lambda i: i.pop("offered_terms", None),
    "summer_excluded": lambda i: i.pop("summer_excluded", None),
    "specialization": lambda i: i.pop("specialization", None),
    "term_min": lambda i: i.pop("term_min", None), "frozen": lambda i: i.pop("frozen", None),
    "assumed_fail": lambda i: i.pop("assumed_fail", None),
    "level": lambda i: i.pop("course_level", None), "offered": lambda i: i.pop("offered", None),
}

# Validator message of each rule (evaluation/validate.py): a rejected check case names the rules
# it breaks (``violates``), and every validator error must be one of theirs.
RULE_PATTERNS = {
    "degree": r"thieu mon bat buoc", "elective": r"^khoi '.*': \d+/\d+ TC$",
    "surplus": r"counts toward no group and was not requested|more credits than are still needed",
    "free": r"TC tu chon tu do$", "prerequisite": r"chua dat tien quyet",
    "corequisite": r"thieu mon song hanh", "offering": r"khong mo ky",
    "locked": r"khong nam o ky da khoa", "skip": r"is skipped by the student",
    "graduate_by": r"xep sau han tot nghiep", "level": r"cap \d can nam",
    "year_by_credits": r"accumulated credits before term",
    "summer": r"sinh vien chua bat",
    "milestone": r"TC tich luy den het ky hoc", "max_load": r"vuot toi da",
    "term_min": r"duoi toi thieu", "record": r"da dat nhung van xep lai",
    "once": r"xep nhieu hon mot ky", "retake": r"requested retake is not planned",
    "frozen": r"is frozen \(locked courses only\)", "assumed_fail": r"after the assumed failure",
    "condition": r"condition course", "specialization": r"^khoi '.*\[.*\]': \d+/\d+ TC$",
    "term": r"khong phai ky tuong lai hop le",
}


def case_paths() -> list[Path]:
    """Every case file, sorted; the shared base instances (cases/bases) are not cases."""
    return sorted(p for p in CASES.rglob("*.toml") if p.parent.name != "bases")


def case_name(path: Path) -> str:
    """cases/load/01-over-max-rejected.toml -> 'load/01-over-max-rejected'."""
    return path.relative_to(CASES).with_suffix("").as_posix()


def validator_problems(errors: list[str], violates: list[str]) -> list[str]:
    """Problems with the validator's errors on a plan: each error must come from a rule in
    ``violates``; each rule in ``violates`` must produce an error."""
    out = []
    for e in errors:
        if not any(re.search(RULE_PATTERNS[r], e) for r in violates):
            out.append(f"validator: unexpected '{e}'")
    for r in violates:
        if not any(re.search(RULE_PATTERNS[r], e) for e in errors):
            out.append(f"validator misses {r}")
    return out


def load(path: Path) -> dict:
    case = tomllib.loads(path.read_text(encoding="utf-8"))
    inst = tomllib.loads((CASES / "bases" / f"{case['base']}.toml").read_text(encoding="utf-8"))
    inst.update(case.get("instance", {}))
    case["instance"] = inst
    return case


def to_input(inst: dict) -> tuple[dict, dict]:
    """Case instance -> (fixture, scenario) in the planner input format (docs/USER-INPUT.md)."""
    electives = inst.get("electives", [])
    groups = [{"name": "Required", "kind": "required",
               "required_credits": None, "members": inst["required"]}]
    # Surplus of a group counts in the free block unless ``transferable = false``; ``surplus_to`` names
    # other groups instead.
    groups += [{"name": e["name"], "kind": "elective", "required_credits": e.get("credits"),
                **({"surplus_transferable": e["transferable"]} if "transferable" in e else {}),
                **({"surplus_to": e["surplus_to"]} if "surplus_to" in e else {}),
                "members": e["members"]} for e in electives]
    # Specializations: child groups of an elective group (normalize keeps the declared one's list).
    groups += [{"name": f"{s['parent']} - {s['code']}", "kind": "elective", "parent": s["parent"],
                "specialization": s["code"],
                "required_credits": s.get("credits"), "members": s["members"]}
               for s in inst.get("specializations", [])]
    relations = [{"course_code": c, "related_course_code": a, "type": "prerequisite"}
                 for c, a in inst.get("prereq", [])]
    relations += [{"course_code": c, "related_course_code": a, "type": "corequisite"}
                  for c, a in inst.get("coreq", [])]
    rules: dict = {}
    if "milestone" in inst:
        rules["graduation_thresholds"] = {k: f for k, f in zip(KINDS, inst["milestone"].values())}
    if "year_by_credits" in inst:
        rules["course_level"] = True
        rules["year_by_credits"] = inst["year_by_credits"]
    if inst.get("course_level"):  # level by the cohort year (H11): level 2 from year 2, 3 from year 3
        rules["course_level"] = True
    if "free" in inst:  # free-elective block: required credits, filled by slots of `per` credits
        groups.append({"name": "Free", "kind": "elective", "pool_scope": "any",
                       "required_credits": inst["free"]["credits"],
                       "pool_course_credits": inst["free"]["per"], "members": []})
    fixture = {
        "curriculum": {"code": "CASE", "name": "Case", "cohort": inst.get("cohort", 2025), "duration_years": 4,
                       "min_semester_credits": inst["min_load"], "max_semester_credits": inst["max_load"]},
        "rules": rules,
        "semesters": inst["terms"],
        "courses": [{"code": c, "name": c, "credits": cr} for c, cr in inst["courses"].items()],
        "curriculum_courses": [{"course_code": c} for c in inst["courses"] if c not in inst.get("outside", [])],
        "course_relations": relations,
        "course_groups": groups,
        "offerings": {"unknown_policy": "assume-open", "records": [
            {"course_code": c, "semester_code": s, "status": status}
            for key, status in (("not_offered", "not-offered"), ("confirmed", "confirmed"))
            for c, terms in inst.get(key, {}).items() for s in terms]},
        "student": {"current_semester": inst["current"], "target_specialization": inst.get("specialization"),
                    "student_courses": [
            {"course_code": c, "status": st} for c, st in inst.get("record", {}).items()]},
    }
    if "milestone" in inst:
        fixture["graduation_courses"] = dict(zip(KINDS, inst["milestone"]))
    if "internship" in inst:  # milestone identity only; adds no placement exception or threshold
        fixture.setdefault("graduation_courses", {})["internship"] = inst["internship"]
    if inst.get("conditions"):  # external requirements (HC), never planned
        fixture["conditions"] = list(inst["conditions"])
    if inst.get("free_choices"):  # courses outside the curriculum typed into the free electives
        fixture["student"]["free_choices"] = list(inst["free_choices"])
    if inst.get("overrides"):  # the group the student chose for a course, or "unused"
        fixture["student"]["block_overrides"] = dict(inst["overrides"])
    if "offered_terms" in inst:
        fixture["offering_history"] = {c: [str(t) for t in terms]
                                       for c, terms in inst["offered_terms"].items()}
    if "summer_excluded" in inst:  # allowed terms: these courses never run in summer
        fixture["summer_excluded"] = list(inst["summer_excluded"])
    scenario = {"id": "case", "in_progress_results": dict(inst.get("in_progress_results", {}))}
    if inst.get("summer_opt_in"):
        scenario["summer_opt_in"] = list(inst["summer_opt_in"])
    for key, field in (("skip", "skip_semesters"), ("max_credits", "max_credits"), ("graduate_by", "graduate_by")):
        if key in inst:
            scenario[field] = copy.deepcopy(inst[key])
    limits: dict = {}
    for key, field in (("term_max", "max"), ("term_min", "min")):  # personal bounds of single terms (H7, HM)
        for s, v in inst.get(key, {}).items():
            limits.setdefault(s, {})[field] = v
    if limits:
        scenario["semester_limits"] = limits
    if inst.get("frozen"):
        scenario["frozen_semesters"] = list(inst["frozen"])
    if inst.get("assumed_fail"):
        scenario["assumed_fail"] = [{"course_code": c, "semester_code": s} for c, s in inst["assumed_fail"].items()]
    if inst.get("offered"):  # the student reports a course as offered (overrides offered_terms)
        scenario["offered"] = [{"course_code": c, "semester_code": s} for c, terms in inst["offered"].items()
                               for s in terms]
    if inst.get("reported_not_offered"):  # the student reports a course as not offered
        scenario["not_offered"] = [{"course_code": c, "semester_code": s}
                                   for c, terms in inst["reported_not_offered"].items() for s in terms]
    if inst.get("retakes"):
        scenario["retakes"] = list(inst["retakes"])
    if inst.get("locked"):
        scenario["locked"] = [{"course_code": c, "semester_code": s} for c, s in inst["locked"].items()]
    return fixture, scenario

