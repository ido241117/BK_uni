"""Runner for the case files in cases/: plays each case on every engine version of the study
(old, patched, new; engines/__init__.py), on evaluation/validate.py and on the brute force, and
writes results/report.md.
Run from pipeline/: python -m evaluation.asp_ablation.run_cases
"""
from __future__ import annotations

import copy
import tomllib
from datetime import datetime
from pathlib import Path

from evaluation.asp_ablation.bruteforce.search import optimum
from evaluation.asp_ablation.engines import (OPT_EDITS, PATCH_ORDER, plan_rows, solve, study_goals,
                                              study_input)
from evaluation.validate import validate_plan
from planner.model.report import objective

CASES = Path(__file__).parent / "cases"
REPORT = Path(__file__).parent / "results" / "report.md"
GOALS = ("S1", "S2", "S11")  # engines.STUDY_GOALS
ALL = "+".join(PATCH_ORDER)
# Engines in the main table, then every variant of the ablation (results/ablation.md).
MAIN = {"Old": "old", "Patched (all)": f"patched:{ALL}", "New": "new"}
VARIANTS = (["old"] + [f"patched:{p}" for p in PATCH_ORDER]
            + [f"patched:{'+'.join(PATCH_ORDER[:k])}" for k in range(2, len(PATCH_ORDER))]
            + [f"patched:{ALL}"]
            + [f"patched:{'+'.join(q for q in PATCH_ORDER if q != p)}" for p in PATCH_ORDER]
            + ["new", "new:noenf", "new:sym"])
VARIANTS = list(dict.fromkeys(VARIANTS))  # the 5-patch prefix is also 'all patches - grad'
# Part 2: the optimized encoding and its versions with one optimization removed.
OPTIMIZED = ["opt"] + [f"opt:{e}" for e in OPT_EDITS]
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
    "summer_history": lambda i: i.pop("summer_history", None),
    "summer_excluded": lambda i: i.pop("summer_excluded", None),
}


def load(path: Path) -> dict:
    case = tomllib.loads(path.read_text(encoding="utf-8"))
    inst = tomllib.loads((CASES / "bases" / f"{case['base']}.toml").read_text(encoding="utf-8"))
    inst.update(case.get("instance", {}))
    case["instance"] = inst
    return case


def to_input(inst: dict) -> tuple[dict, dict]:
    """Case instance -> (fixture, scenario) in the planner input format (docs/USER-INPUT.md)."""
    electives = inst.get("electives", [])
    groups = [{"name": "Required", "kind": "required", "required_count": None,
               "required_credits": None, "members": inst["required"]}]
    groups += [{"name": e["name"], "kind": "elective", "required_count": e.get("count"),
                "required_credits": e.get("credits"), "members": e["members"]} for e in electives]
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
    fixture = {
        "curriculum": {"code": "CASE", "name": "Case", "cohort": 2025, "duration_years": 4,
                       "min_semester_credits": inst["min_load"], "max_semester_credits": inst["max_load"]},
        "rules": rules,
        "semesters": inst["terms"],
        "courses": [{"code": c, "name": c, "credits": cr} for c, cr in inst["courses"].items()],
        "curriculum_courses": [{"course_code": c} for c in inst["courses"]],
        "course_relations": relations,
        "course_groups": groups,
        "offerings": {"unknown_policy": "assume-open", "records": [
            {"course_code": c, "semester_code": s, "status": status}
            for key, status in (("not_offered", "not-offered"), ("confirmed", "confirmed"))
            for c, terms in inst.get(key, {}).items() for s in terms]},
        "student": {"current_semester": inst["current"], "student_courses": [
            {"course_code": c, "status": st} for c, st in inst.get("record", {}).items()]},
    }
    if "milestone" in inst:
        fixture["graduation_courses"] = dict(zip(KINDS, inst["milestone"]))
    for key in ("summer_history", "summer_excluded"):  # offering data: courses run / never run in summer
        if key in inst:
            fixture[key] = list(inst[key])
    scenario = {"id": "case", "in_progress_results": dict(inst.get("in_progress_results", {}))}
    if inst.get("summer_opt_in"):
        scenario["summer_opt_in"] = list(inst["summer_opt_in"])
    for key, field in (("skip", "skip_semesters"), ("max_credits", "max_credits"), ("graduate_by", "graduate_by")):
        if key in inst:
            scenario[field] = copy.deepcopy(inst[key])
    if "term_max" in inst:  # personal maximum of single terms
        scenario["semester_limits"] = {s: {"max": m} for s, m in inst["term_max"].items()}
    if inst.get("retakes"):
        scenario["retakes"] = list(inst["retakes"])
    if inst.get("locked"):
        scenario["locked"] = [{"course_code": c, "semester_code": s} for c, s in inst["locked"].items()]
    return fixture, scenario


def goal_text(value: tuple | None) -> str:
    """(3, 6, 0) -> 'S1=3, S2=6'; zeros left out."""
    if value is None:
        return "no plan"
    return ", ".join(f"{n}={v}" for n, v in zip(GOALS, value) if v) or "all 0"


def engine_solve(variant: str, facts: str, ctx: dict, sc: dict) -> dict:
    """One solve: graduation term, goal values, validity and status."""
    r = solve(variant, facts, ctx, time_limit=30.0)
    rows = plan_rows(r, ctx)
    fx = ctx["fixture"]
    with study_goals():
        problems = validate_plan(fx, sc, rows) if r["plan"] is not None else []
        value = objective(fx, sc, {c: x["semester_code"] for x in rows for c in x["courses"]}) \
            if r["plan"] is not None else None
    grad = rows[-1]["semester_code"] if rows else ("none" if r["plan"] is None else ctx["calendar"].code(ctx["t"]))
    return {"status": r["status"], "grad": grad, "value": value, "invalid": problems,
            "attempts": r.get("attempts")}


def judge(run: dict, expect: dict, layers: list[str], best: tuple | None) -> list[str]:
    problems = []
    if run["invalid"]:
        problems.append("validator rejects the plan")
    if run["grad"] != expect["graduation"]:
        problems.append(f"graduation {run['grad']}")
    for k, goal in enumerate(GOALS[1:], start=1):
        if goal in expect and (run["value"] is None or run["value"][k] != expect[goal]):
            problems.append(f"{goal} differs")
    if "goals" in layers and run["value"] is not None and run["status"] != "OPTIMAL":
        problems.append("optimality not proven")
    if "bruteforce" in layers and best != run["value"]:
        problems.append("differs from brute force")
    for course, n in expect.get("attempts", {}).items():  # attempt number of a planned course
        got = (run["attempts"] or {}).get(course)
        if got != n:
            problems.append(f"{course} attempt {got}, expected {n}")
    return problems


def solve_rows(name: str, case: dict, inst: dict, expect: dict, variants: list[str]) -> dict:
    fx, sc = to_input(inst)
    facts, ctx = study_input(fx, sc)
    layers = case["solve"].get("layers", [])
    best = None
    bf = "not used"
    if "bruteforce" in layers:
        with study_goals():
            best, ties, valid = optimum(ctx["fixture"], sc)
        bf = f"{goal_text(best)}; {ties} of {valid} valid plans tie"
    exp = expect["graduation"] + "".join(f", {g}={expect[g]}" for g in GOALS[1:] if g in expect)
    exp += "".join(f", {c} attempt {n}" for c, n in expect.get("attempts", {}).items())
    row = {"case": name, "expected": exp, "bruteforce": bf, "engines": {}}
    for v in variants:
        run = engine_solve(v, facts, ctx, sc)
        row["engines"][v] = {"text": f"{run['grad']} ({run['status']}); {goal_text(run['value'])}",
                             "problems": judge(run, expect, layers, best)}
    return row


def check_row(name: str, inst: dict, chk: dict, variants: list[str]) -> dict:
    """A given plan: every planned cell pinned, every other future cell banned."""
    fx, sc = to_input(inst)
    facts, ctx = study_input(fx, sc)
    plan = [{"semester_code": str(s), "courses": cs} for s, cs in chk["plan"].items()]
    with study_goals():
        val_ok = validate_plan(ctx["fixture"], sc, plan) == []
    cells = {(c, ctx["plan_index"][p["semester_code"]]) for p in plan for c in p["courses"]
             if p["semester_code"] in ctx["plan_index"]}
    pins = [f'pin("{c}", {i}).' for c, i in sorted(cells)]
    bans = [f'ban("{c}", {i}).' for c in inst["courses"] for i in ctx["plan_index"].values()
            if (c, i) not in cells]
    unknown = [p["semester_code"] for p in plan if p["semester_code"] not in ctx["plan_index"]]
    verdict = {True: "accepted", False: "rejected"}
    row = {"case": name, "expected": verdict[chk["valid"]], "bruteforce": "not used", "engines": {}}
    for v in variants:
        r = solve(v, facts + "\n".join(pins + bans) + "\n", ctx, time_limit=30.0)
        eng_ok = r["plan"] is not None and not unknown
        problems = []
        if eng_ok != chk["valid"]:
            problems.append(f"engine {verdict[eng_ok]}")
        if val_ok != chk["valid"]:
            problems.append(f"validator {verdict[val_ok]}")
        row["engines"][v] = {"text": f"{verdict[eng_ok]} ({r['status']}); validator {verdict[val_ok]}",
                             "problems": problems}
    return row


def run_case(path: Path, variants: list[str]) -> list[dict]:
    """Result rows of one case: the main row, then one row per 'without' re-solve."""
    case = load(path)
    inst, name = case["instance"], path.relative_to(CASES).with_suffix("").as_posix()
    rows = []
    if "check" in case:
        rows.append({"kind": "check", "claim": case["claim"],
                     **check_row(name, inst, case["check"], variants)})
    if "solve" in case:
        sol = case["solve"]
        rows.append({"kind": "solve", "claim": case["claim"],
                     **solve_rows(name, case, inst, sol["expect"], variants)})
        for rule, exp in sol.get("without", {}).items():
            reduced = copy.deepcopy(inst)
            WITHOUT[rule](reduced)
            rows.append({"kind": "", "claim": "",
                         **solve_rows(f"↳ without {rule}", case, reduced, exp, variants)})
    return rows


def write_report(rows: list[dict], variants: list[str], path: Path) -> None:
    cases = [r for r in rows if r["kind"]]
    failed = [r for r in rows if any(e["problems"] for e in r["engines"].values())]
    lines = [
        "# ASP case report",
        "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} by `python -m evaluation.asp_ablation.run_cases`. "
        "Do not edit by hand.",
        "",
        f"Cases: {len(cases)}. Rows (cases plus 'without' re-solves): {len(rows)}. "
        f"Engine versions: {len(variants)}. Rows with a failure on any version: {len(failed)}.",
        "",
        "Reading the columns: **Expected** is the hand answer in the case file (graduation term and "
        "any goal values it states, or the verdict on a given plan). Each engine column gives the "
        "graduation term (or verdict), the solver status, and the goal values of its plan rescored "
        "with `planner.model.report.objective` under the study goals S1, S2, S11; zero goals are left "
        "out. S1 is the position of the graduation term among the remaining terms, S2 the planned "
        "credits, S11 the credits short of the soft minimum load. **Brute force** is the best goal "
        "values over every valid plan (`bruteforce/README.md`). A 'without' row re-solves the case with "
        "that rule removed. A check case pins every cell of the given plan and bans every other cell; "
        "the engine accepts the plan when it then finds a solution.",
        "",
        "## Main versions",
        "",
        "| Case | Kind | Claim | Expected | Brute force | " + " | ".join(MAIN) + " | Result |",
        "|---|---|---|---|---|" + "---|" * len(MAIN) + "---|",
    ]
    for r in rows:
        cells = [r["engines"][v]["text"] for v in MAIN.values()]
        probs = [f"{label}: {'; '.join(r['engines'][v]['problems'])}" for label, v in MAIN.items()
                 if r["engines"][v]["problems"]]
        lines.append("| " + " | ".join([r["case"], r["kind"], r["claim"], r["expected"], r["bruteforce"],
                                       *cells, "pass" if not probs else "FAIL: " + "; ".join(probs)]) + " |")
    lines += ["", "## Every version of the ablation", "",
              "Patch names: `engines/__init__.py` PATCHES (old + the listed patches); `new:noenf` is new "
              "without the enf/2 switches; `opt` is `planner/solvers/asp_opt/optimized.lp` and `opt:<x>` "
              "the same with optimization x removed (OPT_EDITS).", "",
              "| Version | Rows passed | Failed rows |", "|---|---|---|"]
    for v in variants:
        bad = [f"{r['case']} ({'; '.join(r['engines'][v]['problems'])})" for r in rows if r["engines"][v]["problems"]]
        lines.append(f"| `{v}` | {len(rows) - len(bad)}/{len(rows)} | {', '.join(bad) or '-'} |")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    rows = []
    for p in sorted(p for p in CASES.rglob("*.toml") if p.parent.name != "bases"):
        rows += run_case(p, VARIANTS + OPTIMIZED)
    write_report(rows, VARIANTS + OPTIMIZED, REPORT)
    failed = sum(any(e["problems"] for e in r["engines"].values()) for r in rows)
    print(f"{len(rows)} rows, {len(VARIANTS + OPTIMIZED)} versions, {failed} rows with a failure. Report: {REPORT}")
