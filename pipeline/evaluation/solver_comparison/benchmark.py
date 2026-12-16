"""Solver benchmark runs on the frozen instance set (docs/Solver benchmark plan.md, sections 5, 6, 8, 10).

    cd pipeline
    python -m evaluation.solver_comparison.benchmark pilot              # 10 instances, both solvers, core, seed 1
    python -m evaluation.solver_comparison.benchmark run generate       # A, B, D x core, full x 2 solvers x 3 seeds, 60 s
    python -m evaluation.solver_comparison.benchmark run single         # A x S2, S8 alone x 2 solvers x seed 1, 60 s
    python -m evaluation.solver_comparison.benchmark run rerun          # 300 s for every (instance, config) still open
    python -m evaluation.solver_comparison.benchmark run modes          # ASP check on F; repair, explain on C and F
    python -m evaluation.solver_comparison.benchmark run branch         # CP-SAT of branch cp_sat_solver: the runs of
                                                                        # CP-SAT above, and family C (core, seed 1)
    python -m evaluation.solver_comparison.benchmark report             # -> results/benchmark.md

Instances: ``evaluation/instance_set.py`` (frozen; never filtered by a result). Goals: ``core`` = S11, S1, S2
(``evaluation.goals.study_goals``); ``full`` = the planner's own order without the ASP-only goals
(``shared_goals``); ``S2``, ``S8`` = one goal alone. One thread per run, ``WORKERS`` runs at a time. Each
run records status, goal vector (``planner.model.report.objective`` under the same goals), validator
messages, the three times (first plan, best plan, proof), end-to-end seconds, and model size (ASP ground
atoms and rules; CP-SAT variables and constraints before search; CP-SAT stages proven). Runs are appended
to ``results/benchmark_<block>.jsonl`` and a resumed block skips finished runs.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from functools import lru_cache
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
REPORT = RESULTS / "benchmark.md"
LIMIT, RERUN_LIMIT = 60.0, 300.0
SEEDS = (1, 2, 3)
WORKERS = 4
SOLVERS = ("asp", "cpsat")
BRANCH = "cpsat_branch"   # planner/solvers/cp_sat/cpsat_branch, comparison only; its runs have a block of their own
CONFIGS = ("core", "full")
SINGLE = ("S2", "S8")
MODE_LIMIT, CHECK_LIMIT, K = 60.0, 5.0, 3
PILOT = 10


@lru_cache(maxsize=1)
def _instances() -> dict:
    from evaluation.instance_set import load
    return {i.id: i for i in load()}


def goals(config: str):
    from evaluation.goals import shared_goals, study_goals
    if config == "core":
        return study_goals()
    if config == "full":
        return shared_goals()
    if config in SINGLE:
        return study_goals((config,))
    raise ValueError(config)


def run_one(job: tuple) -> dict:
    """job = (instance id, config, solver, seed, limit) -> one run record."""
    iid, config, solver, seed, limit = job
    from evaluation.validate import validate_plan
    from planner.model.report import objective
    inst = _instances()[iid]
    fx, sc = inst.fixture, inst.scenario
    rec = {"instance": iid, "family": inst.family, "variant": inst.variant, "config": config, "solver": solver,
           "seed": seed, "limit": limit}
    t0 = time.perf_counter()
    with goals(config):
        if solver in ("cpsat", BRANCH):
            from planner.model.result import plan_map
            if solver == BRANCH:
                from planner.solvers.cp_sat.cpsat_branch.adapter import solve_branch as solve_fn
            else:
                from planner.solvers.cp_sat.cpsat.solver import solve_cpsat as solve_fn
            r = solve_fn(fx, sc, time_limit=limit, seed=seed)
            rec["seconds"] = round(time.perf_counter() - t0, 3)
            plan = plan_map(r) if r["semesters"] else None
            rows = r["semesters"] if plan else []
            vfx = fx
            rec |= {"status": r["status"], "timing": r.get("timing"), "size": r.get("solver_details")}
        else:
            from planner.solvers.asp.asp.adapter import plan_rows, prepare, run_generate
            facts, ctx = prepare(fx, sc)
            run = run_generate(facts, ctx, limit, 1, None, seed)
            rec["seconds"] = round(time.perf_counter() - t0, 3)
            rows = plan_rows(run, ctx) if run["plan"] is not None else []
            plan = {c: x["semester_code"] for x in rows for c in x["courses"]} if run["plan"] is not None else None
            vfx = ctx["fixture"]
            rec |= {"status": run["status"], "timing": run["timing"],
                    "size": {"atoms": run["atoms"], "rules": run["rules"], "ground_s": round(run["ground_s"], 3)}}
        rec["value"] = list(objective(vfx, sc, plan)) if plan is not None else None
        rec["invalid"] = validate_plan(vfx, sc, rows) if plan is not None else []
    if rec.get("timing"):
        rec["timing"] = {k: None if v is None else round(v, 3) for k, v in rec["timing"].items()}
    return rec


def mode_one(job: tuple) -> dict:
    """job = (instance id, mode) -> ASP check (F), repairs or explanations (C, F)."""
    iid, mode = job
    from evaluation.goals import study_goals
    from evaluation.mode_cases.engine_modes import EngineModes
    inst = _instances()[iid]
    rec = {"instance": iid, "family": inst.family, "mode": mode}
    t0 = time.perf_counter()
    with study_goals():
        em = EngineModes(inst.fixture, inst.scenario)
        try:
            if mode == "check":
                draft = {c: x["semester_code"] for x in inst.labels["draft"] for c in x["courses"]}
                rec["found"] = [list(map(str, k)) for k in sorted(em.check(draft), key=str)]
            elif mode == "repair":
                rec["found"] = [sorted(map(str, s)) for s in em.repairs(K, time_limit=MODE_LIMIT)]
                rec["repair_status"] = em.planner.repair_status
            else:
                found = em.planner.explanations(K, check_limit=CHECK_LIMIT, time_limit=MODE_LIMIT)
                rec["found"] = [sorted(map(str, em._keys(m))) for m in found]
                rec["explain_status"] = em.planner.explain_status
        except ValueError as e:
            rec["error"] = str(e)
    rec["seconds"] = round(time.perf_counter() - t0, 3)
    return rec


# --- blocks -------------------------------------------------------------------------------

def jobs_for(block: str) -> list[tuple]:
    from evaluation.instance_set import GENERATE_FAMILIES
    inst = _instances()
    gen = [i for i in inst.values() if i.family in GENERATE_FAMILIES]
    if block == "generate":
        return [(i.id, c, s, seed, LIMIT) for i in gen for c in CONFIGS for s in SOLVERS for seed in SEEDS]
    if block == "single":
        return [(i.id, g, s, 1, LIMIT) for i in gen if i.family == "A" for g in SINGLE for s in SOLVERS]
    if block == "rerun":
        done = _read("generate") + _read("single")
        closed = {(r["instance"], r["config"]) for r in done if r["status"] in ("OPTIMAL", "UNSAT")}
        open_ = sorted({(r["instance"], r["config"]) for r in done} - closed)
        return [(iid, c, s, 1, RERUN_LIMIT) for iid, c in open_ for s in SOLVERS]
    if block == "modes":
        out = [(i.id, "check") for i in inst.values() if i.family == "F"]
        out += [(i.id, m) for i in inst.values() if i.family in ("C", "F") for m in ("repair", "explain")]
        return out
    if block == "branch":
        mirrored = [r for b in ("generate", "single", "rerun") for r in _read(b) if r.get("solver") == "cpsat"]
        return ([(r["instance"], r["config"], BRANCH, r["seed"], r["limit"]) for r in mirrored]
                + [(i.id, "core", BRANCH, 1, LIMIT) for i in inst.values() if i.family == "C"])
    if block == "pilot":
        return pilot_jobs()
    raise ValueError(block)


def pilot_jobs() -> list[tuple]:
    """10 instances spread over the families (first of each in frozen order, then round robin)."""
    inst = list(_instances().values())
    by: dict[str, list] = {}
    for i in inst:
        by.setdefault(i.family, []).append(i)
    picked = []
    while len(picked) < PILOT and any(by.values()):
        for f in ("A", "B", "C", "D", "F"):
            if by.get(f) and len(picked) < PILOT:
                picked.append(by[f].pop(0))
    jobs = []
    for i in picked:
        if i.family in ("A", "B", "D"):
            jobs += [(i.id, "core", s, 1, LIMIT) for s in SOLVERS]
        elif i.family == "C":
            jobs += [(i.id, "core", s, 1, LIMIT) for s in SOLVERS] + [(i.id, "explain"), (i.id, "repair")]
        else:
            jobs += [(i.id, "check")]
    return jobs


def _path(block: str) -> Path:
    return RESULTS / f"benchmark_{block}.jsonl"


def _key(r: dict) -> tuple:
    return (r["instance"], r.get("mode"), r.get("config"), r.get("solver"), r.get("seed"), r.get("limit"))


def _job_key(j: tuple) -> tuple:
    return (j[0], j[1], None, None, None, None) if len(j) == 2 else (j[0], None, *j[1:])


def _read(block: str) -> list[dict]:
    p = _path(block)
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []
    return [r for r in rows if "run_header" not in r]


def _dispatch(job: tuple) -> dict:
    return mode_one(job) if len(job) == 2 else run_one(job)


def run_block(block: str, workers: int = WORKERS) -> None:
    import clingo
    import ortools
    jobs = jobs_for(block)
    done = {_key(r) for r in _read(block)}
    todo = [j for j in jobs if _job_key(j) not in done]
    print(f"{block}: {len(jobs)} runs, {len(jobs) - len(todo)} done, {len(todo)} to run, {workers} at a time",
          flush=True)
    path = _path(block)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"run_header": {"started": f"{datetime.now():%Y-%m-%d %H:%M}", "workers": workers,
                                           "clingo": clingo.__version__, "ortools": ortools.__version__}}) + "\n")
    t0 = time.perf_counter()
    with ProcessPoolExecutor(workers) as pool, path.open("a", encoding="utf-8") as f:
        futures = [pool.submit(_dispatch, j) for j in todo]
        for k, fut in enumerate(as_completed(futures), 1):    # written as each run ends, not in job order
            rec = fut.result()
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            if k % 20 == 0 or k == len(todo):
                print(f"  {k}/{len(todo)} ({time.perf_counter() - t0:.0f} s)", flush=True)


# --- report -------------------------------------------------------------------------------

def _runs(block: str) -> list[dict]:
    return _read(block)


def summary_lines(runs: list[dict]) -> list[str]:
    """Per family, config and solver: runs, valid, proven, open, median seconds, PAR-2."""
    L = ["| Family | Config | Solver | Runs | Valid plan | Proven | UNSAT | Open | Invalid | Median s | PAR-2 s |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    groups: dict[tuple, list] = {}
    for r in runs:
        if "solver" in r:
            groups.setdefault((r["family"], r["config"], r["solver"]), []).append(r)
    for (fam, cfg, sol), rs in sorted(groups.items()):
        proven = [r for r in rs if r["status"] in ("OPTIMAL", "UNSAT")]
        par2 = statistics.mean(r["seconds"] if r in proven else 2 * r["limit"] for r in rs)
        L.append(f"| {fam} | {cfg} | {sol} | {len(rs)} | {sum(r['value'] is not None and not r['invalid'] for r in rs)} "
                 f"| {sum(r['status'] == 'OPTIMAL' for r in rs)} | {sum(r['status'] == 'UNSAT' for r in rs)} "
                 f"| {len(rs) - len(proven)} | {sum(bool(r['invalid']) for r in rs)} "
                 f"| {statistics.median(r['seconds'] for r in rs):.2f} | {par2:.1f} |")
    return L


def agreement(runs: list[dict]) -> list[str]:
    """Contradictions: two proofs that differ, a plan better than a proof, UNSAT against a plan."""
    by: dict[tuple, list] = {}
    for r in runs:
        if "solver" in r:
            by.setdefault((r["instance"], r["config"]), []).append(r)
    out = []
    for (iid, cfg), rs in sorted(by.items()):
        opt = {tuple(r["value"]) for r in rs if r["status"] == "OPTIMAL"}
        vals = [tuple(r["value"]) for r in rs if r["value"] is not None]
        if len(opt) > 1:
            out.append(f"{iid} {cfg}: proven optima differ {sorted(opt)}")
        if opt and vals and min(vals) < min(opt):
            out.append(f"{iid} {cfg}: a plan {min(vals)} beats a proof {min(opt)}")
        if any(r["status"] == "UNSAT" for r in rs) and vals:
            out.append(f"{iid} {cfg}: UNSAT against a plan")
    return out


def branch_lines(branch: list[dict]) -> list[str]:
    """The branch's CP-SAT against this branch's CP-SAT on the same (instance, config, seed, limit)."""
    ours = {_key(r)[:3] + _key(r)[4:]: r for b in ("generate", "single", "rerun") for r in _read(b)
            if r.get("solver") == "cpsat"}
    known: dict[tuple, list] = {}      # legal goal values of every solver per (instance, config)
    for r in [*(x for b in ("generate", "single", "rerun") for x in _read(b)), *branch]:
        if r["value"] is not None and not r["invalid"]:
            known.setdefault((r["instance"], r["config"]), []).append(tuple(r["value"]))
    L = ["| Limit s | Family | Config | Solver | Runs | Plans | Illegal | Proven | Best known value | Median s | PAR-2 s |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    groups: dict[tuple, list] = {}
    for r in branch:
        groups.setdefault((r["limit"], r["family"], r["config"]), []).append(r)
    for (limit, fam, cfg), rs in sorted(groups.items()):
        pairs = {"CP-SAT branch": rs, "CP-SAT": [ours[k] for r in rs if (k := _key(r)[:3] + _key(r)[4:]) in ours]}
        for name, xs in pairs.items():
            if not xs:
                continue
            proven = [x["status"] in ("OPTIMAL", "UNSAT") for x in xs]
            best = sum(x["value"] is not None and not x["invalid"]
                       and tuple(x["value"]) == min(known[x["instance"], x["config"]]) for x in xs)
            par2 = statistics.mean(x["seconds"] if p else 2 * x["limit"] for x, p in zip(xs, proven))
            L.append(f"| {limit:.0f} | {fam} | {cfg} | {name} | {len(xs)} | {sum(x['value'] is not None for x in xs)} "
                     f"| {sum(bool(x['invalid']) for x in xs)} | {sum(proven)} | {best} "
                     f"| {statistics.median(x['seconds'] for x in xs):.2f} | {par2:.1f} |")
    solvers = {"CP-SAT branch": branch, "CP-SAT": [*ours.values()]}
    main = {name: [r for r in rs if r["limit"] == LIMIT and r["family"] in "ABD" and r["config"] in ("core", "full")]
            for name, rs in solvers.items()}
    L += ["", f"Families A, B and D together, {LIMIT:.0f} s. Unproven runs: position of the first goal worse than the "
          "best known value (1 = the first goal).", "",
          "| Config | Solver | Runs | Proven | Unproven, best known value | Unproven, first worse goal: runs |",
          "|---|---|---|---|---|---|"]
    L_lost: list[str] = []
    for cfg in ("core", "full"):
        for name, rs in main.items():
            rs = [r for r in rs if r["config"] == cfg]
            worse: dict[int, int] = {}      # 0 = equal to the best known value
            for r in rs:
                if r["status"] != "OPTIMAL":
                    best = min(known[r["instance"], cfg])
                    at = next((i for i, (a, b) in enumerate(zip(r["value"], best), 1) if a != b), 0)
                    worse[at] = worse.get(at, 0) + 1
            cells = ", ".join(f"{k}: {v}" for k, v in sorted(worse.items()) if k)
            L.append(f"| {cfg} | {name} | {len(rs)} | {sum(r['status'] == 'OPTIMAL' for r in rs)} "
                     f"| {worse.get(0, 0)} | {cells} |")
            L_lost.append(f"{cfg}, {name}: {worse.get(1, 0) + worse.get(2, 0)} of {sum(worse.values())}")
    L += ["", "Unproven runs already worse on one of the first two goals (S11, S1): " + "; ".join(L_lost) + "."]
    for name, rs in solvers.items():
        rs = [r for r in rs if r["limit"] == RERUN_LIMIT]
        still = sorted(f"{r['instance']} {r['config']}" for r in rs if r["status"] != "OPTIMAL")
        L.append(f"{name}, {RERUN_LIMIT:.0f} s: {len(rs) - len(still)} of {len(rs)} pairs proven; open: {', '.join(still)}.")
    both = [(r, o) for r in branch if (o := ours.get(_key(r)[:3] + _key(r)[4:]))
            and r["status"] == o["status"] == "OPTIMAL"]
    equal = sum(r["value"] == o["value"] for r, o in both)
    illegal = sorted({(r["instance"], r["config"], r["invalid"][0]) for r in branch if r["invalid"]})
    return [*L, "", f"Both proven optimal: {len(both)} runs, equal goal values: {equal}.",
            f"Runs of the branch without a plan and without a proof: "
            f"{sum(r['value'] is None and r['status'] != 'UNSAT' for r in branch)}.",
            f"Illegal plans: {len(illegal)} (instance, config, message)",
            *[f"- {i} {c}: {m}" for i, c, m in illegal]]


def report(blocks=("pilot", "generate", "single", "rerun", "modes")) -> Path:
    L = ["# Solver benchmark", "", f"Generated {datetime.now():%Y-%m-%d %H:%M} by "
         "`python -m evaluation.solver_comparison.benchmark report`. Do not edit by hand.", ""]
    for b in blocks:
        rs = _runs(b)
        if not rs:
            continue
        L += [f"## {b}", "", *summary_lines(rs), ""]
        bad = agreement(rs)
        L += [f"Contradictions: {len(bad)}", *[f"- {x}" for x in bad], ""]
        modes = [r for r in rs if "mode" in r]
        if modes:
            L += ["| Instance | Mode | Found | Seconds | Note |", "|---|---|---|---|---|"]
            for r in modes:
                L.append(f"| {r['instance']} | {r['mode']} | {len(r.get('found') or [])} | {r['seconds']} "
                         f"| {r.get('error') or r.get('explain_status') or r.get('repair_status') or ''} |")
            L.append("")
    branch = _runs("branch")
    if branch:
        every = [r for b in ("generate", "single", "rerun") for r in _runs(b)] + branch
        bad = agreement([r for r in every if not r["invalid"]])
        L += ["## branch: CP-SAT of branch `cp_sat_solver` (comparison only)", "", *branch_lines(branch), "",
              f"Contradictions with every other run (legal plans only): {len(bad)}", *[f"- {x}" for x in bad], ""]
    gen, rerun, modes = _runs("generate"), _runs("rerun"), _runs("modes")
    if gen:
        from evaluation.solver_comparison import tables
        L += ["## Report tables (plan section 13)", "",
              "### Table 1: instances per family, configuration and solver (generate 60 s x 3 seeds, rerun 300 s)",
              "", *tables.instance_lines(gen, rerun), "",
              f"Open in both solvers after 300 s: {len(tables.open_pairs(gen, rerun))} "
              f"({', '.join(f'{i} {c}' for i, c in tables.open_pairs(gen, rerun))})", "",
              "### Timing noise (generate and rerun)", "", *tables.timing_lines(gen, rerun), "",
              "### Table 3: deepest goal level proven (best seed)", "", *tables.depth_lines(gen, rerun), "",
              "Figure 2: " + ", ".join(f"`{p.name}`" for p in tables.figures(gen, RESULTS)), ""]
        if modes:
            L += ["### Table 4: modes against the construction labels", "",
                  *tables.mode_lines(modes, _instances()), ""]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    return REPORT


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("pilot", "run", "report"))
    ap.add_argument("block", nargs="?", choices=("generate", "single", "rerun", "modes", "branch"))
    ap.add_argument("--workers", type=int, default=WORKERS)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.what == "pilot":
        run_block("pilot", a.workers)
    elif a.what == "run":
        run_block(a.block, a.workers)
    print(f"report: {report()}")


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
