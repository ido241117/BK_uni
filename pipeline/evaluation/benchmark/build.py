"""Build the frozen synthetic benchmark of the study from the synthetic pipeline's records.

    python -m evaluation.benchmark.build            # writes evaluation/benchmark/synthetic.json

1. Pool: ``synthetic`` steps 1-2 in memory (``POOL_N`` students, seed ``POOL_SEED``, the
   current ``synthetic/config.toml``): traits, then one agent record per student.
2. Candidates: ``synthetic.cases.select_cases``, ``CANDIDATES_PER_K`` records cut after k = 0..7
   finished main semesters, round-robin over the record types, each student once.
3. Solve each candidate with CP-SAT and the optimized ASP encoding, goals S1, S2, S11,
   one thread, ``TIME_LIMIT`` seconds. Keep it only if both prove optimality, find the same goal
   values, and the validator accepts both plans; every discard is logged with its reason
   (a disagreement is an encoding bug to look at, not only a case to drop).
4. Choose, in candidate order: ``R3_KS`` (one case per k, the realistic tier of the ablation)
   then ``B_PER_K`` cases per k (the part 2 benchmark), disjoint.
5. Freeze: ``benchmark/synthetic.json`` holds the settings, the solver results and features of
   every kept case and the state of each chosen case (passed, failed, current term, skipped
   terms, the student's traits). ``realistic.py`` (beside this file) rebuilds the planner input from it.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from evaluation.asp_speed_study.engines import plan_rows, solve, study_input
from evaluation.goals import study_goals
from evaluation.validate import validate_plan
from planner.model.report import objective
from planner.model.result import plan_map

PIPELINE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "synthetic.json"
POOL_N, POOL_SEED, CASE_SEED = 200, 2026, 2026
CANDIDATES_PER_K = 8
R3_KS = (2, 4, 5, 6, 7)
B_PER_K = 5
TIME_LIMIT = 30.0


def pool():
    from synthetic.curriculum import Curriculum, load_config
    from synthetic.run import make_students, run_records
    cfg = load_config()
    cur = Curriculum(cfg)
    students = make_students(cfg, POOL_N, POOL_SEED, cur)
    outcomes, sems, tx = run_records(cfg, students, POOL_SEED, workers=4)
    return cfg, cur, students, outcomes, sems, tx


def case_input(cur, student, row: dict) -> tuple[dict, dict]:
    from synthetic.cases import split, state_input
    return state_input(cur, student, split(row["passed"]), split(row["failed"]), row["current"],
                       split(row["skip"]))


def solve_both(fx: dict, sc: dict, summer_courses: bool = False) -> dict:
    """``summer_courses``: give the optimized ASP the internship's summer exception, which CP-SAT
    and the validator always have (the test set needs it; this benchmark keeps it off)."""
    from planner.solvers.cpsat import solve_cpsat
    out = {}
    with study_goals():
        t0 = time.perf_counter()
        r = solve_cpsat(fx, sc, time_limit=TIME_LIMIT)
        out["cpsat"] = {"status": r["status"], "seconds": round(time.perf_counter() - t0, 3),
                        "value": list(objective(fx, sc, plan_map(r))) if r["semesters"] else None,
                        "invalid": validate_plan(fx, sc, r["semesters"]) if r["semesters"] else []}
    t0 = time.perf_counter()
    facts, ctx = study_input(fx, sc, summer_courses=summer_courses)
    run = solve("opt", facts, ctx, time_limit=TIME_LIMIT)
    rows = plan_rows(run, ctx)
    with study_goals():
        out["opt"] = {"status": run["status"], "seconds": round(time.perf_counter() - t0, 3),
                      "value": list(objective(ctx["fixture"], sc, {c: x["semester_code"] for x in rows
                                                                    for c in x["courses"]}))
                      if run["plan"] is not None else None,
                      "invalid": validate_plan(ctx["fixture"], sc, rows) if run["plan"] is not None else []}
    return out


def verdict(res: dict) -> str:
    c, o = res["cpsat"], res["opt"]
    if c["status"] == "UNSAT" and o["status"] == "UNSAT":
        return "infeasible (both prove no plan)"
    if c["status"] != "OPTIMAL" or o["status"] != "OPTIMAL":
        return f"not proven (CP-SAT {c['status']}, optimized ASP {o['status']})"
    if c["invalid"] or o["invalid"]:
        return "plan rejected by the validator"
    if c["value"] != o["value"]:
        return f"solvers disagree (CP-SAT {c['value']}, optimized ASP {o['value']})"
    return "kept"


def config_hash() -> str:
    return hashlib.sha256((PIPELINE / "synthetic" / "config.toml").read_bytes()).hexdigest()[:16]


def build() -> dict:
    from synthetic.cases import select_cases
    t0 = time.perf_counter()
    cfg, cur, students, outcomes, sems, tx = pool()
    cands = select_cases(cur, students, sems, tx, {k: CANDIDATES_PER_K for k in range(8)}, CASE_SEED)
    print(f"pool: {POOL_N} students ({time.perf_counter() - t0:.0f} s); {len(cands)} candidates", flush=True)
    by_id = {s.id: s for s in students}
    kept, discarded = [], []
    for i, row in enumerate(cands.to_dict("records"), start=1):
        fx, sc = case_input(cur, by_id[row["student"]], row)
        res = solve_both(fx, sc)
        why = verdict(res)
        entry = {**row, "result": res}
        (kept if why == "kept" else discarded).append({**entry, "reason": why})
        if i % 10 == 0:
            print(f"  {i}/{len(cands)} solved ({time.perf_counter() - t0:.0f} s)", flush=True)
    chosen, used = {}, set()
    for k in R3_KS:
        row = next((r for r in kept if r["k"] == k and r["case"] not in used), None)
        if row:
            used.add(row["case"])
            chosen[f"R3-{row['case']}"] = row
    for k in range(8):
        rows = [r for r in kept if r["k"] == k and r["case"] not in used][:B_PER_K]
        for row in rows:
            used.add(row["case"])
            suffix = "" if row["record_type"] in ("clean", "enrollment") else f"-{row['record_type']}"
            chosen[f"B-{row['case']}{suffix}"] = row
    trait = lambda s: {"specialization": s.specialization, "summer_opt_in": s.summer_opt_in,  # noqa: E731
                       "interests": list(s.interests), "english_met": s.english_met}
    return {
        "settings": {"pool_n": POOL_N, "pool_seed": POOL_SEED, "case_seed": CASE_SEED,
                     "candidates_per_k": CANDIDATES_PER_K, "time_limit": TIME_LIMIT,
                     "synthetic_config_sha256": config_hash(), "built": f"{datetime.now():%Y-%m-%d %H:%M}"},
        "pool": {"graduated": int((outcomes["status"] == "graduated").sum()),
                 "withdrawn": int((outcomes["status"] == "withdrawn").sum())},
        "cases": {name: {**{k: r[k] for k in ("case", "student", "k", "current", "skip", "passed", "failed",
                                               "record_type", "failed_attempts")},
                         "student_traits": trait(by_id[r["student"]]), "result": r["result"]}
                  for name, r in chosen.items()},
        "discarded": [{k: r[k] for k in ("case", "k", "record_type", "reason")} | {"result": r["result"]}
                      for r in discarded],
        "kept_not_chosen": len(kept) - len(chosen),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    data = build()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(data['cases'])} cases chosen, {len(data['discarded'])} discarded -> {OUT}")
    for d in data["discarded"]:
        print(f"  discarded {d['case']}: {d['reason']}")


if __name__ == "__main__":
    main()
