"""Exact-solver preflight (llm-solver-construction-plan.md section 9.1).

Re-solves every restored case of the frozen test set with CP-SAT and the optimized study ASP
(``build.solve_both``, the frozen time limit) and compares the fresh results with the frozen ones.
Writes ``preflight/preflight.json``; the frozen file is never written.

    cd pipeline
    python -m evaluation.solver_vs_llm.preflight            # all 80 cases, about 1 h at most
    python -m evaluation.solver_vs_llm.preflight --cpsat-only   # CP-SAT alone (the ASP slot keeps the
                                                                # frozen result); preflight_cpsat.json

Per case and solver a failure is: an UNSAT proof on one side and not the other; two optimality
proofs with different vectors; a plan better than a proven optimum; a plan rejected by the validator. Per case: the best fresh vector
equals the frozen reference vector when the reference was proven; an infeasible case gets two
UNSAT proofs. Unproven plans may legitimately differ between runs (time-limited search); those
differences are listed, not failed.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from evaluation.solver_vs_llm.build import solve_both
from evaluation.solver_vs_llm.restore import frozen_sha256, load_cases

OUT = Path(__file__).with_name("preflight") / "preflight.json"
SOLVERS = ("cpsat", "opt")


def best(res: dict) -> list | None:
    vals = [res[s]["value"] for s in SOLVERS if res[s]["value"] is not None]
    return min(vals) if vals else None


def compare(split: str, frozen: dict, fresh: dict) -> tuple[list[str], list[str]]:
    """Return (failures, notes) for one case."""
    fail, note = [], []
    for s in SOLVERS:
        f, n = frozen[s], fresh[s]
        if n["invalid"]:
            fail.append(f"{s}: plan rejected by validator: {n['invalid'][:2]}")
        if f["status"] != n["status"]:      # one infeasibility proof against a plan: a contradiction
            (fail if (f["status"] == "UNSAT") != (n["status"] == "UNSAT") else note).append(
                f"{s}: status {f['status']} -> {n['status']}")
        if f["value"] != n["value"] and None not in (f["value"], n["value"]):
            both = f["status"] == n["status"] == "OPTIMAL"
            beats = (f["status"] == "OPTIMAL" and n["value"] < f["value"]) or \
                    (n["status"] == "OPTIMAL" and f["value"] < n["value"])
            (fail if both or beats else note).append(f"{s}: vector {f['value']} -> {n['value']}")
    if split == "infeasible":
        if not all(fresh[s]["status"] == "UNSAT" for s in SOLVERS):
            fail.append("infeasible case without two UNSAT proofs")
    elif any(frozen[s]["status"] == "OPTIMAL" for s in SOLVERS) and best(fresh) != best(frozen):
        fail.append(f"proven reference {best(frozen)} not reproduced (fresh best {best(fresh)})")
    return fail, note


def solve_cpsat_only(fx: dict, sc: dict, time_limit: float) -> dict:
    """CP-SAT as in ``build.solve_both``, with its timing."""
    from evaluation.goals import study_goals
    from evaluation.validate import validate_plan
    from planner.model.report import objective
    from planner.model.result import plan_map
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    with study_goals():
        t0 = time.perf_counter()
        r = solve_cpsat(fx, sc, time_limit=time_limit)
        return {"status": r["status"], "seconds": round(time.perf_counter() - t0, 3),
                "value": list(objective(fx, sc, plan_map(r))) if r["semesters"] else None,
                "invalid": validate_plan(fx, sc, r["semesters"]) if r["semesters"] else [],
                "timing": r.get("timing")}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpsat-only", action="store_true", help="re-solve with CP-SAT only")
    args = ap.parse_args(argv)
    out = OUT.with_name("preflight_cpsat.json") if args.cpsat_only else OUT
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cases = load_cases()
    data = json.loads((Path(__file__).with_name("frozen") / "testset.json").read_text(encoding="utf-8"))
    limit = float(data["settings"]["time_limit"])
    rows, t0 = [], time.perf_counter()
    for i, c in enumerate(cases, 1):
        fresh = ({"cpsat": solve_cpsat_only(c.fixture, c.scenario, limit), "opt": c.reference["opt"]}
                 if args.cpsat_only else solve_both(c.fixture, c.scenario, limit))
        fail, note = compare(c.split, c.reference, fresh)
        rows.append({"id": c.id, "split": c.split, "tier": c.tier, "frozen": c.reference, "fresh": fresh,
                     "failures": fail, "notes": note})
        print(f"{i:2d}/{len(cases)} {c.id:12s} {c.split:10s} "
              f"cpsat {fresh['cpsat']['status']:22s} {fresh['cpsat']['seconds']:6.1f}s  "
              f"opt {fresh['opt']['status']:22s} {fresh['opt']['seconds']:6.1f}s  "
              f"{'FAIL ' + '; '.join(fail) if fail else 'ok'}{'  (' + '; '.join(note) + ')' if note else ''}",
              flush=True)
    summary = {"cases": len(rows), "failed": sum(bool(r["failures"]) for r in rows),
               "with_notes": sum(bool(r["notes"]) for r in rows), "time_limit": limit,
               "frozen_sha256": frozen_sha256(), "seconds": round(time.perf_counter() - t0, 1),
               "solvers": ["cpsat"] if args.cpsat_only else list(SOLVERS)}
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "cases": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
