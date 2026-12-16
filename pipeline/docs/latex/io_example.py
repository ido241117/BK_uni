"""The input/output example of docs/latex/main.tex, section "Input and Output".

    cd pipeline
    python docs/latex/io_example.py     # -> docs/latex/figures/tab_io_example.tex and stdout

Solves one case of the frozen test set with the ASP planner (every default goal, one thread) and writes
the whole tabular: a LaTeX row cannot start with multicolumn right after input. Stops if the plan is not
proven optimal or the validator rejects it. The student is synthetic, and the generator is not
calibrated against real records.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pipeline/, for a run as a script

from evaluation.solver_vs_llm.restore import load_cases  # noqa: E402
from evaluation.validate import validate_plan  # noqa: E402
from planner.model.normalize import normalize  # noqa: E402
from planner.model.surplus import plan_allocation  # noqa: E402
from planner.solvers.asp.asp.adapter import solve  # noqa: E402
from profiling.facts import CURRICULUM, ELECTIVE_NAMES, MAJOR_NAMES  # noqa: E402

CASE = "s069-k7"
OUT = Path(__file__).resolve().parent / "figures" / "tab_io_example.tex"
LIMIT = 60.0


def cs(codes) -> str:
    """Course codes; a placeholder slot is shown as "free course"."""
    return ", ".join("free course" if c.startswith(("FREE_", "ELECTIVE_")) else rf"\cs{{{c}}}" for c in codes)


def term(code: str) -> str:
    return f"{code} (summer)" if code.endswith("3") else code


def main() -> None:
    case = next(c for c in load_cases() if c.id == CASE)
    fx, sc = case.fixture, case.scenario
    res = solve(fx, sc, time_limit=LIMIT)
    bad = validate_plan(fx, sc, res["semesters"])
    if res["status"] != "OPTIMAL" or bad:
        raise SystemExit(f"{CASE}: {res['status']}, {bad}")
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    status = {r["course_code"]: r["status"] for r in fx["student"]["student_courses"]}
    passed = sorted(c for c, s in status.items() if s == "completed")
    failed = sorted(c for c, s in status.items() if s == "failed")
    major = MAJOR_NAMES.get(fx["student"].get("target_specialization"), "none")

    norm = normalize(fx, sc)
    plan = {c: s["semester_code"] for s in res["semesters"] for c in s["courses"]}
    found = plan_allocation(norm, sc, plan)
    names = {g["name"]: ELECTIVE_NAMES[g["id"]]
             for g in json.loads(CURRICULUM.read_text(encoding="utf-8"))["groups"] if g["type"] == "elective"}
    symbols = list(names.values())
    # normalize appends the major or the slot kind to a group's name
    groups = [(next((s for n, s in names.items() if g["name"].startswith(n)), None), k) for k, g in enumerate(norm["course_groups"]) if g["kind"] == "elective"]
    if sorted(n or "" for n, _ in groups) != sorted(symbols):
        raise SystemExit(f"groups not recognised: {[norm['course_groups'][k]['name'] for _, k in groups]}")
    planned_cr = sum(credits.get(c, 3) for c in plan)
    fees = {k: v / 1000 for k, v in res["engine_report"]["fees"].items()}

    rows = [r"\multicolumn{2}{@{}l}{\emph{Input}}\\",
            rf"Record & semester {fx['student']['current_semester']} is the last one finished; {len(passed)} courses passed "
            rf"({sum(credits[c] for c in passed)} credits); {cs(failed)} failed\\",
            rf"Declared major & {major}\\",
            rf"Requests & at most {sc['max_credits']} credits per semester; finish by semester {sc['graduate_by']}; "
            rf"study in summers {', '.join(sc['summer_opt_in'])}\\",
            rf"Preferences & interests: {', '.join(sc['interests'])}\\", r"\midrule",
            r"\multicolumn{2}{@{}l}{\emph{Output}}\\", r"Status & plan found and proven best for the goals\\"]
    for s in res["semesters"]:
        rows.append(rf"Semester {term(s['semester_code'])} & {cs(s['courses'])} ({s['credits']} credits)\\")
    for name, k in groups:
        got = sorted(c for c, j in found.items() if j == k)
        new = [c for c in got if c in plan]
        if new:
            old = [c for c in got if c not in plan]
            rows.append(rf"Counts toward ${name}$ & {cs(new)}" + (f"; already passed: {cs(old)}" if old else "") + r"\\")
    unused = sorted(c for c in plan if c not in found and any(
        c in g["members"] for g in norm["course_groups"] if g["kind"] == "elective"))
    rows += [rf"Totals & {planned_cr} credits planned; last semester {res['graduation_semester']}; "
             rf"tuition {sum(fees.values()):.2f} million VND\\",
             rf"Warnings & {len(res['engine_report']['graduation_blocked'])} non-course requirements not yet recorded as met\\"]
    column = r">{\raggedright\arraybackslash}p"
    table = ["% Written by python docs/latex/io_example.py; do not edit.",
             rf"\begin{{tabular}}{{@{{}}{column}{{3.6cm}}{column}{{11.8cm}}@{{}}}}",
             r"\toprule", *rows, r"\bottomrule", r"\end{tabular}"]
    OUT.write_text("\n".join(table) + "\n", encoding="utf-8")
    print("\n".join(rows))
    print("goals:", [(o["level"], o["value"]) for o in res["engine_report"]["objective"]])
    print("unused planned electives:", unused, "| fees:", fees, "| blocked:", res["engine_report"]["graduation_blocked"])


if __name__ == "__main__":
    main()
