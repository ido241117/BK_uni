"""Part 2: the optimized ASP encoding (evaluation/asp_speed_study/versions/optimized.lp) against CP-SAT.

    python -m evaluation.solver_comparison.versus_cpsat run [workers]   # -> results/versus_cpsat_runs.json (resumes)
    python -m evaluation.solver_comparison.versus_cpsat report   # -> results/versus_cpsat.md

Instances: family A of the frozen instance set (``instance_set.instances()``, 47 cut states without requests;
before 2026-12-11 the deleted 47-instance benchmark). Goals S1, S2,
S11 for every engine (engines.study_goals). One thread each: clasp --parallel-mode=1, CP-SAT
num_workers=1 (planner/solvers/cp_sat/cpsat/solver.py). TIME_LIMIT seconds per run. Engines:
  cpsat              planner/solvers/cp_sat/cpsat/solver.py, once per instance
  opt                optimized.lp, seeds 1-3 (--rand-freq=0.01)
  opt:-<edit>        optimized.lp with one optimization removed (OPT_EDITS), seeds 1-3
  opt:LB+sym         both S2 ingredients removed (each alone is redundant given the other)
  old, new, new:sym  the engines of the ablation (new:sym = new + derived elective classes), seed 1 only
Times: `end_to_end` = fixture -> plan, Python input handling included, the same for both
solvers; `engine` = ground + solve for ASP, the CP-SAT search time (solver.wall_time) for CP-SAT.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

from evaluation.asp_speed_study.engines import OPT_EDITS, plan_rows, solve, study_input
from evaluation.instance_set import instances
from evaluation.goals import study_goals
from evaluation.validate import validate_plan
from planner.model.report import objective
from planner.model.result import plan_map

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "versus_cpsat_runs.json"
REPORT = RESULTS / "versus_cpsat.md"
TIME_LIMIT = 30.0
SEEDS = (1, 2, 3)
RAND_FREQ = 0.01
WORKERS = 4
OPT_VARIANTS = ["opt"] + [f"opt:{e}" for e in OPT_EDITS] + ["opt:LB+sym"]  # LB and sym overlap for S2
BASELINES = ["old", "new", "new:sym"]


def _cpsat(name: str) -> dict:
    from ortools.sat.python import cp_model
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    wall = {}
    original = cp_model.CpSolver.solve

    def timed(self, *a, **k):
        status = original(self, *a, **k)
        wall["s"] = self.wall_time
        return status

    cp_model.CpSolver.solve = timed
    try:
        fx, sc = instances()[name]
        with study_goals():
            t0 = time.perf_counter()
            r = solve_cpsat(fx, sc, time_limit=TIME_LIMIT)
            e2e = time.perf_counter() - t0
            value = list(objective(fx, sc, plan_map(r))) if r["semesters"] else None
            invalid = validate_plan(fx, sc, r["semesters"]) if r["semesters"] else []
    finally:
        cp_model.CpSolver.solve = original
    return {"instance": name, "engine": "cpsat", "seed": 0, "status": r["status"], "value": value,
            "invalid": invalid, "end_to_end": e2e, "engine_s": wall.get("s")}


def _asp(job) -> dict:
    name, variant, seed = job
    fx, sc = instances()[name]
    t0 = time.perf_counter()
    facts, ctx = study_input(fx, sc)
    r = solve(variant, facts, ctx, time_limit=TIME_LIMIT,
              extra_args=(f"--seed={seed}", f"--rand-freq={RAND_FREQ}"))
    e2e = time.perf_counter() - t0
    rows = plan_rows(r, ctx)
    with study_goals():
        invalid = validate_plan(ctx["fixture"], sc, rows) if r["plan"] is not None else []
        value = list(objective(ctx["fixture"], sc, {c: x["semester_code"] for x in rows for c in x["courses"]})) \
            if r["plan"] is not None else None
    return {"instance": name, "engine": variant, "seed": seed, "status": r["status"], "value": value,
            "invalid": invalid, "end_to_end": e2e, "engine_s": r["total_s"], "ground_s": r["ground_s"],
            "atoms": r["atoms"], "rules": r["rules"], "conflicts": r["conflicts"]}


def run(workers: int = WORKERS) -> None:
    """Resumable: runs already in RUNS (same time limit, seeds and rand-freq) are kept and skipped; each
    start is recorded in ``settings.sessions`` with its worker count."""
    names = list(instances())
    jobs = [(n, v, s) for n in names for v in OPT_VARIANTS for s in SEEDS]
    jobs += [(n, v, 1) for n in names for v in BASELINES]
    session = {"started": f"{datetime.now():%Y-%m-%d %H:%M}", "workers": workers}
    out = None
    if RUNS.exists():
        old = json.loads(RUNS.read_text(encoding="utf-8"))
        st = old["settings"]
        if (st["time_limit"], list(st["seeds"]), st["rand_freq"]) == (TIME_LIMIT, list(SEEDS), RAND_FREQ):
            out = old
            out["settings"].setdefault("sessions", [{"started": st["started"], "workers": st["workers"]}])
            out["settings"]["sessions"].append(session)
    if out is None:
        out = {"settings": {"time_limit": TIME_LIMIT, "seeds": SEEDS, "rand_freq": RAND_FREQ, "workers": workers,
                            "started": session["started"], "sessions": [session]}, "runs": []}
    done = {(r["instance"], r["engine"], r["seed"]) for r in out["runs"]}
    cp_todo = [n for n in names if not any(r["instance"] == n and r["engine"] == "cpsat" for r in out["runs"])]
    todo = [j for j in jobs if j not in done]
    print(f"{len(names)} instances: CP-SAT {len(cp_todo)} of {len(names)} to run, ASP {len(todo)} of {len(jobs)} "
          f"to run, {workers} workers", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool:
        for res in pool.map(_cpsat, cp_todo):
            out["runs"].append(res)
        RUNS.write_text(json.dumps(out, indent=0), encoding="utf-8")
        print(f"  CP-SAT done ({time.perf_counter() - t0:.0f} s)", flush=True)
        for k, res in enumerate(pool.map(_asp, todo, chunksize=1), start=1):
            out["runs"].append(res)
            if k % 10 == 0:
                RUNS.write_text(json.dumps(out, indent=0), encoding="utf-8")
            if k % 50 == 0:
                print(f"  {k}/{len(todo)} ({time.perf_counter() - t0:.0f} s)", flush=True)
    RUNS.write_text(json.dumps(out, indent=0), encoding="utf-8")
    print(f"done in {time.perf_counter() - t0:.0f} s -> {RUNS}")


# --- report ------------------------------------------------------------------------------

def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _gmean(xs):
    xs = [x for x in xs if x is not None and x > 0]
    return math.exp(sum(map(math.log, xs)) / len(xs)) if xs else None


def _f(x, nd=2):
    return "–" if x is None else f"{x:.{nd}f}"


def category(name: str) -> str:
    """Group by the cut k in the instance name (``A07-s197-k2``: cut after 2 finished main semesters)."""
    m = re.search(r"-k(\d+)$", name)
    if m is None:
        return "other"
    cut = int(m.group(1))
    return "at enrollment (cut 0)" if cut == 0 else "early (cut 1-3)" if cut <= 3 else "late (cut 4-7)"


def _derived(runs: list[dict], ref: dict, names: list[str]) -> list[str]:
    """Per-instance comparison of CP-SAT with the optimized encoding (median end to end over its seeds)."""
    opt = {n: _med([r["end_to_end"] for r in runs if r["engine"] == "opt" and r["instance"] == n]) for n in names}
    cp = {n: ref[n]["end_to_end"] for n in names}
    ratio = {n: cp[n] / opt[n] for n in names}
    slower = [n for n in names if opt[n] >= cp[n]]
    enrol = [n for n in names if category(n).startswith("at enrollment")]
    saved = [cp[n] - opt[n] for n in names]
    slowest = max(names, key=lambda n: cp[n])
    atoms = [r["atoms"] for r in runs if r["engine"] == "opt"]
    seeds = {n: [r["end_to_end"] for r in runs if r["engine"] == "opt" and r["instance"] == n] for n in names}
    spread = {n: max(v) - min(v) for n, v in seeds.items()}
    return ["## Derived figures (CP-SAT vs optimized, per instance)", "",
            f"- Optimized faster on {len(names) - len(slower)} of {len(names)} instances; not faster on: "
            + (", ".join(f"{n} (CP-SAT {cp[n]:.2f} s, optimized {opt[n]:.2f} s)" for n in slower) or "none") + ".",
            f"- Time ratio CP-SAT / optimized: {min(ratio.values()):.1f} to {max(ratio.values()):.1f}, "
            f"median {_med(list(ratio.values())):.1f}.",
            (f"- At enrollment ({len(enrol)} instances): CP-SAT {min(cp[n] for n in enrol):.1f} to "
             f"{max(cp[n] for n in enrol):.1f} s, optimized {min(opt[n] for n in enrol):.2f} to "
             f"{max(opt[n] for n in enrol):.2f} s." if enrol else "- At enrollment: no instance."),
            f"- CP-SAT's slowest instance: {slowest} ({cp[slowest]:.2f} s, {category(slowest)}).",
            f"- Optimized ground program: median {_med(atoms) / 1000:.1f}k atoms over its runs.",
            f"- Time saved by the optimized encoding: at most {max(saved):.2f} s per instance; more than 1 s on "
            f"{sum(s > 1 for s in saved)} instances.",
            f"- Spread of the optimized encoding between the seeds of one instance (max - min end to end): largest "
            f"{max(spread.values()):.2f} s ({max(spread, key=spread.get)}), median {_med(list(spread.values())):.2f} s."]


def _every_seed(rs: list) -> int:
    by = {}
    for r in rs:
        by.setdefault(r["instance"], []).append(r["status"] == "OPTIMAL")
    return sum(all(v) for v in by.values())


def _planner(runs, ref, names) -> list:
    """Proof status of the current planner on the same instances, from planner_edits.py (another run)."""
    src = Path(__file__).resolve().parents[1] / "asp_speed_study" / "results" / "planner_edits_runs.json"
    if not src.exists():
        return []
    pe = json.loads(src.read_text(encoding="utf-8"))
    pl = {}
    for r in pe["rows"]:
        if r["variant"] == "current" and r["instance"] in names:
            pl.setdefault(r["instance"], []).append(r["proven"])
    opt = {}
    for r in runs:
        if r["engine"] == "opt":
            opt.setdefault(r["instance"], []).append(r["status"] == "OPTIMAL")
    p_all = {n for n, v in pl.items() if all(v)}
    o_all = {n for n, v in opt.items() if all(v)}
    cp = {n for n in names if ref[n]["status"] == "OPTIMAL"}
    return ["## Planner on the same instances (proofs only)", "",
            f"From `asp_speed_study/results/planner_edits_runs.json` (variant `current`, runs started "
            f"{pe['settings']['started']}, {pe['settings']['time_limit']:.0f} s, seeds "
            f"{', '.join(map(str, pe['settings']['seeds']))}). Goal values are not compared: the planner reports "
            "its clingo cost vector, not the scorer's values.", "",
            f"- Proven in every seed: planner {len(p_all)}, optimized {len(o_all)}, both {len(p_all & o_all)}; "
            f"optimized only: {', '.join(sorted(o_all - p_all)) or 'none'}.",
            f"- Planner runs proven: {sum(sum(v) for v in pl.values())} of {sum(len(v) for v in pl.values())}.",
            f"- CP-SAT proven {len(cp)}; planner (every seed) and CP-SAT {len(p_all & cp)}; planner not CP-SAT: "
            f"{', '.join(sorted(p_all - cp)) or 'none'}; CP-SAT not planner: {', '.join(sorted(cp - p_all)) or 'none'}."]


def report() -> None:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    runs, st = data["runs"], data["settings"]
    ref = {r["instance"]: r for r in runs if r["engine"] == "cpsat"}
    names = sorted(ref)
    engines = ["cpsat"] + OPT_VARIANTS + BASELINES
    engines = [e for e in engines if any(r["engine"] == e for r in runs)]
    desc = {"cpsat": "CP-SAT (1 worker)", "opt": "optimized ASP", "old": "old ASP", "new": "new ASP",
            "new:sym": "new ASP + elective classes (O5)", "opt:LB+sym": "optimized − LB − sym"}
    desc.update({f"opt:{e}": f"optimized − {e}: {OPT_EDITS[e][0]}" for e in OPT_EDITS})
    L = ["# Optimized ASP vs CP-SAT", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} from `results/versus_cpsat_runs.json` (runs started "
         f"{st['started']}) by `python -m evaluation.solver_comparison.versus_cpsat report`. Do not edit by hand.", "",
         f"Instances: {len(names)} (family A, `instance_set.instances()`). Goals S11, S1, S2. One thread per solver, "
         f"{st['time_limit']:.0f} s per run, {st['workers']} runs in parallel processes. ASP seeds "
         f"{', '.join(map(str, st['seeds']))} (`--rand-freq={st['rand_freq']}`) for the optimized versions, "
         "seed 1 for old and new. **Agrees** = the plan has the goal values of CP-SAT's plan. **End to end** "
         "= fixture to plan, input handling included (same scope for every solver); **engine** = ground + "
         "solve (ASP) or the CP-SAT search time (since the goals are solved one at a time, the wall time of the last "
         "goal stage only; use end to end for CP-SAT).", "",
         "## Summary", "",
         "| Engine | Runs | Proven optimal | Agrees with CP-SAT | Better than CP-SAT | Invalid | Median end to end (s) | "
         "Max end to end (s) | Median engine (s) | Geo. mean end-to-end ratio vs CP-SAT | Instances proven in every seed | "
         "Median end to end of proven runs (s) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in engines:
        rs = [r for r in runs if r["engine"] == e]
        agree = [r for r in rs if r["value"] == ref[r["instance"]]["value"]]
        better = [r for r in rs if r["value"] is not None and ref[r["instance"]]["value"] is not None
                  and r["value"] < ref[r["instance"]]["value"]]
        ratio = _gmean([r["end_to_end"] / ref[r["instance"]]["end_to_end"] for r in rs]) if e != "cpsat" else 1.0
        L.append("| " + " | ".join([desc[e], str(len(rs)), str(sum(r["status"] == "OPTIMAL" for r in rs)),
                                    str(len(agree)), str(len(better)), str(sum(bool(r["invalid"]) for r in rs)),
                                    _f(_med([r["end_to_end"] for r in rs])),
                                    _f(max(r["end_to_end"] for r in rs)), _f(_med([r["engine_s"] for r in rs])),
                                    _f(ratio), str(_every_seed(rs)),
                                    _f(_med([r["end_to_end"] for r in rs if r["status"] == "OPTIMAL"]))]) + " |")
    cats = sorted({category(n) for n in names})
    L += ["", "## By instance group (median end to end, seconds; proven / runs)", "",
          "| Engine | " + " | ".join(f"{c} ({sum(category(n) == c for n in names)})" for c in cats) + " |",
          "|---|" + "---|" * len(cats)]
    for e in engines:
        cells = []
        for c in cats:
            rs = [r for r in runs if r["engine"] == e and category(r["instance"]) == c]
            cells.append(f"{_f(_med([r['end_to_end'] for r in rs]))} ({sum(r['status'] == 'OPTIMAL' for r in rs)}/{len(rs)})")
        L.append(f"| {desc[e]} | " + " | ".join(cells) + " |")
    L += ["", "## Per instance", "",
          "CP-SAT optimum and time; optimized ASP median end-to-end time over its seeds and its status.", "",
          "| Instance | CP-SAT optimum | CP-SAT (s) | Optimized (s) | Optimized status | Ground atoms (opt) |",
          "|---|---|---|---|---|---|"]
    for n in names:
        rs = [r for r in runs if r["engine"] == "opt" and r["instance"] == n]
        stat = ", ".join(sorted({r["status"] for r in rs}))
        L.append(f"| {n} | {ref[n]['value']} | {_f(ref[n]['end_to_end'])} | {_f(_med([r['end_to_end'] for r in rs]))} "
                 f"| {stat} | {_f(_med([r['atoms'] for r in rs]), 0)} |")
    L += [""] + _derived(runs, ref, names) + [""] + _planner(runs, ref, names)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report -> {REPORT}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "report"
    if what == "run":
        run(int(sys.argv[2]) if len(sys.argv) > 2 else WORKERS)     # optional worker count
    else:
        report()
