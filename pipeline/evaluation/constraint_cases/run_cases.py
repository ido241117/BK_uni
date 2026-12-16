"""Plays every constraint case (cases/) on a set of solvers, on evaluation/validate.py and on the
brute force, and writes a report.

    python -m evaluation.constraint_cases.run_cases       # CP-SAT, ASP, legacy ASP -> results/report.md
    python -m evaluation.constraint_cases.run_cases branch    # CP-SAT of branch cp_sat_solver -> results/report-cpsat-branch.md

A solver is an adapter of ``solvers.py``. Other studies reuse ``run_case`` and ``write_report`` with
their own adapters (``evaluation/asp_speed_study/version_grid.py``: every ASP version).
"""
from __future__ import annotations

import copy
import sys
from datetime import datetime
from pathlib import Path

from evaluation.constraint_cases.bruteforce import optimum
from evaluation.constraint_cases.case_input import WITHOUT, case_name, case_paths, load, to_input, validator_problems
from evaluation.constraint_cases.solvers import Asp, AspVersion, CpSat, CpSatBranch
from evaluation.goals import STUDY_GOALS as GOALS
from evaluation.goals import study_goals
from evaluation.validate import validate_plan
from planner.model.normalize import normalize
from planner.model.report import warning_items

REPORT = Path(__file__).parent / "results" / "report.md"
# label -> adapter. "ASP" is the ASP planner (planner/solvers/asp/asp/planner.lp: generate mode
# for solve rows, check mode for check rows), "ASP legacy" the old engine (planner/solvers/asp/asp_set/core).
SOLVERS = {"CP-SAT": CpSat(), "ASP": Asp(), "ASP legacy": AspVersion("old")}
# Comparison only, in a report of its own: it has known gaps (planner/solvers/cp_sat/README.md).
BRANCH = {"CP-SAT branch": CpSatBranch()}
BRANCH_REPORT = REPORT.with_name("report-cpsat-branch.md")


def goal_text(value: tuple | None) -> str:
    """(3, 6, 0) -> 'S1=3, S2=6'; zeros left out."""
    if value is None:
        return "no plan"
    return ", ".join(f"{n}={v}" for n, v in zip(GOALS, value) if v) or "all 0"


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
    if "attempts" in run:  # attempt number of a planned course, when the solver reports it
        for course, n in expect.get("attempts", {}).items():
            got = run["attempts"].get(course)
            if got != n:
                problems.append(f"{course} attempt {got}, expected {n}")
    return problems


def warning_problems(fx: dict, sc: dict, semesters: list[dict], spec: dict) -> list[str]:
    """Missing or forbidden shared warning kinds for a case's actual plan.

    TOML check/solve blocks may declare ``warnings = [...]`` (required) and
    ``no_warnings = [...]`` (forbidden), so an overloaded plan cannot pass silently.
    """
    plan = {c: row["semester_code"] for row in semesters for c in row["courses"]}
    kinds = {item["kind"] for item in warning_items(normalize(fx, sc), sc, plan)}
    out = [f"missing {kind} warning" for kind in spec.get("warnings", []) if kind not in kinds]
    out += [f"unexpected {kind} warning" for kind in spec.get("no_warnings", []) if kind in kinds]
    return out


def solve_rows(name: str, case: dict, inst: dict, expect: dict, solvers: dict) -> dict:
    fx, sc = to_input(inst)
    rules = case.get("rules", [])
    layers = case["solve"].get("layers", [])
    best = None
    bf = "not used"
    if "bruteforce" in layers:
        with study_goals():
            best, ties, valid = optimum(normalize(fx, sc), sc)
        bf = f"{goal_text(best)}; {ties} of {valid} valid plans tie"
    exp = expect["graduation"] + "".join(f", {g}={expect[g]}" for g in GOALS[1:] if g in expect)
    exp += "".join(f", {c} attempt {n}" for c, n in expect.get("attempts", {}).items())
    row = {"case": name, "expected": exp, "bruteforce": bf, "engines": {}}
    for label, solver in solvers.items():
        if solver.unsupported & set(rules):
            row["engines"][label] = {"text": "n/a", "problems": []}
            continue
        run = solver.solve(inst, fx, sc)
        problems = judge(run, expect, layers, best)
        problems += warning_problems(fx, sc, run.get("semesters", []), case["solve"])
        row["engines"][label] = {"text": f"{run['grad']} ({run['status']}); {goal_text(run['value'])}",
                                 "problems": problems}
    return row


def check_row(name: str, inst: dict, chk: dict, solvers: dict, rules: list[str] = ()) -> dict:
    """A given plan: does each solver accept it? The validator must name exactly the rules the
    case says the plan breaks (``violates``)."""
    fx, sc = to_input(inst)
    plan = [{"semester_code": str(s), "courses": cs} for s, cs in chk["plan"].items()]
    cells = {(c, p["semester_code"]) for p in plan for c in p["courses"]}
    with study_goals():
        errors = validate_plan(normalize(fx, sc), sc, plan)
    val_ok = not errors
    val_problems = validator_problems(errors, chk.get("violates", []))
    verdict = {True: "accepted", False: "rejected"}
    row = {"case": name, "expected": verdict[chk["valid"]], "bruteforce": "not used", "engines": {}}
    for label, solver in solvers.items():
        if solver.unsupported & set(rules):
            row["engines"][label] = {"text": "n/a", "problems": []}
            continue
        r = solver.check(inst, fx, sc, cells)
        problems = list(val_problems)
        problems += warning_problems(fx, sc, plan, chk)
        if r["accepted"] != chk["valid"]:
            problems.append(f"solver {verdict[r['accepted']]}")
        if r["accepted"] and r["plan"] != cells:
            problems.append("solver plan differs from the given plan")
        if val_ok != chk["valid"]:
            problems.append(f"validator {verdict[val_ok]}")
        row["engines"][label] = {"text": f"{verdict[r['accepted']]} ({r['status']}); validator {verdict[val_ok]}",
                                 "problems": problems}
    return row


def run_case(path: Path, solvers: dict) -> list[dict]:
    """Result rows of one case: the main row, then one row per 'without' re-solve."""
    case = load(path)
    inst, name = case["instance"], case_name(path)
    rows = []
    if "check" in case:
        rows.append({"kind": "check", "claim": case["claim"],
                     **check_row(name, inst, case["check"], solvers, case.get("rules", []))})
    if "solve" in case:
        sol = case["solve"]
        rows.append({"kind": "solve", "claim": case["claim"],
                     **solve_rows(name, case, inst, sol["expect"], solvers)})
        for rule, exp in sol.get("without", {}).items():
            reduced = copy.deepcopy(inst)
            reduced_case = copy.deepcopy(case)
            reduced_case["solve"].update(sol.get("without_warnings", {}).get(rule, {}))
            WITHOUT[rule](reduced)
            rows.append({"kind": "", "claim": "",
                         **solve_rows(f"↳ without {rule}", reduced_case, reduced, exp, solvers)})
    return rows


def run_all(solvers: dict) -> list[dict]:
    rows = []
    for p in case_paths():
        rows += run_case(p, solvers)
    return rows


def write_report(rows: list[dict], path: Path, *, title: str, command: str, main: dict[str, str],
                 notes: list[str] = ()) -> None:
    """``main``: column header -> solver label, for the per-case table; every solver of the rows
    gets a line in the summary table."""
    labels = list(rows[0]["engines"]) if rows else []
    cases = [r for r in rows if r["kind"]]
    failed = [r for r in rows if any(e["problems"] for e in r["engines"].values())]
    lines = [
        f"# {title}",
        "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} by `{command}`. Do not edit by hand.",
        "",
        f"Cases: {len(cases)}. Rows (cases plus 'without' re-solves): {len(rows)}. "
        f"Solvers: {len(labels)}. Rows with a failure on any solver: {len(failed)}.",
        "",
        "Reading the columns: **Expected** is the hand answer in the case file (graduation term and "
        "any goal values it states, or the verdict on a given plan). Each solver column gives the "
        "graduation term (or verdict), the solver status, and the goal values of its plan rescored "
        "with `planner.model.report.objective` under the study goals S11, S1, S2; zero goals are left "
        "out. S11 is the school-load deficit plus regular/summer excess, S1 the position of the "
        "graduation term, and S2 planned credits. **Brute force** is the best goal "
        "values over every valid plan (`evaluation/constraint_cases/BRUTEFORCE.md`). A 'without' row "
        "re-solves the case with that rule removed. A check case fixes the given plan "
        "(`constraint_cases/solvers.py`, `check`); the solver accepts the plan when it then finds a "
        "solution. `n/a`: the case uses a rule this solver does not implement.",
        *[x for n in notes for x in ("", n)],
        "",
        "## Per case",
        "",
        "| Case | Kind | Claim | Expected | Brute force | " + " | ".join(main) + " | Result |",
        "|---|---|---|---|---|" + "---|" * len(main) + "---|",
    ]
    for r in rows:
        cells = [r["engines"][v]["text"] for v in main.values()]
        probs = [f"{head}: {'; '.join(r['engines'][v]['problems'])}" for head, v in main.items()
                 if r["engines"][v]["problems"]]
        lines.append("| " + " | ".join([r["case"], r["kind"], r["claim"], r["expected"], r["bruteforce"],
                                       *cells, "pass" if not probs else "FAIL: " + "; ".join(probs)]) + " |")
    lines += ["", "## Every solver", "", "| Solver | Generate rows passed | Check rows passed | Rows passed | n/a | Failed rows |",
              "|---|---|---|---|---|---|"]
    for v in labels:
        bad = [f"{r['case']} ({'; '.join(r['engines'][v]['problems'])})" for r in rows if r["engines"][v]["problems"]]
        na = sum(r["engines"][v]["text"] == "n/a" for r in rows)
        parts = []
        for part in ([r for r in rows if r["kind"] != "check"], [r for r in rows if r["kind"] == "check"]):
            stated = [r for r in part if r["engines"][v]["text"] != "n/a"]
            parts.append(f"{sum(not r['engines'][v]['problems'] for r in stated)}/{len(stated)}")
        lines.append(f"| `{v}` | {parts[0]} | {parts[1]} | {len(rows) - na - len(bad)}/{len(rows) - na} | {na} | {', '.join(bad) or '-'} |")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    branch = sys.argv[1:] == ["branch"]
    solvers, report = (BRANCH, BRANCH_REPORT) if branch else (SOLVERS, REPORT)
    rows = run_all(solvers)
    write_report(rows, report, title="Constraint case report", main={k: k for k in solvers},
                 command="python -m evaluation.constraint_cases.run_cases" + (" branch" if branch else ""))
    failed = sum(any(e["problems"] for e in r["engines"].values()) for r in rows)
    print(f"{len(rows)} rows, {len(solvers)} solvers, {failed} rows with a failure. Report: {report}")
