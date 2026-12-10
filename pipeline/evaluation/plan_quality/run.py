"""Evaluate solvers on a synthetic cohort (DESIGN.md Part A, steps 3-5 and figures).

    cd pipeline
    .venv/Scripts/python -m synthetic.run --pool base --n 200 --seed 1          # steps 1-2
    .venv/Scripts/python -m evaluation.plan_quality.run --pool base --solver cpsat --workers 8
    .venv/Scripts/python -m evaluation.plan_quality.run --pool base --steps 4 --replay   # re-evaluate only
    .venv/Scripts/python -m evaluation.plan_quality.run --pool base --resolve 5          # solver reproducible?
    .venv/Scripts/python -m evaluation.plan_quality.run --pool main --load-mapping preferred  # condition B

Steps: 3a solve full plans, 3r re-solve the flagged plans (S11 > 0 or S2 > 0) at
``[solver] resolve_time_limit`` seconds and keep the better plan, 4 evaluate, 5 break-even scans of the workload and year effects
(``breakeven.py``, plan Part G), viz figures and report. Default: all.
Solver plans from partial records (cut after k semesters) are the test set's job:
``evaluation/solver_vs_llm``.

Reads the pool ``synthetic/data/<pool>/``; writes ``evaluation/results/<pool>/``:
per solver, ``solver-<label>/``: solver_full.json, eval_full.csv, summary.json, breakeven.json,
figures/, report.md. Metric definitions: EVALUATION.md. Settings: config.toml next to
this file ([solver], [evaluation]); the pool keeps its own.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path


from synthetic.curriculum import Curriculum
from synthetic.run import DATA, load_pool, make_students, read_records

CONFIG = Path(__file__).with_name("config.toml")
RESULTS = Path(__file__).resolve().parents[1] / "results"
STEPS = ("3a", "3r", "4", "5", "viz")


def load_eval_config(pool: Path, solver: str | None = None, label: str | None = None,
                     load_mapping: str | None = None) -> tuple[dict, int, int]:
    """Pool config (steps 1-2) plus this module's evaluation sections. A ``load_mapping`` other than
    ``"none"`` without a ``label`` gets the label ``<solver label>-<mapping>``, so its outputs never
    overwrite those of the configured mapping."""
    cfg, n, seed = load_pool(pool)
    with open(CONFIG, "rb") as fh:
        cfg.update(tomllib.load(fh))
    if solver:
        cfg["solver"]["name"], cfg["solver"]["label"] = solver, ""
    if label:
        cfg["solver"]["label"] = label
    if load_mapping:
        from evaluation.plan_quality.solve import LOAD_MAPPINGS
        from planner.solvers.registry import solver_label
        if load_mapping not in LOAD_MAPPINGS:
            raise SystemExit(f"unknown --load-mapping {load_mapping!r}; one of {LOAD_MAPPINGS}")
        if load_mapping != cfg["solver"]["load_mapping"] and not label:
            cfg["solver"]["label"] = f"{solver_label(cfg)}-{load_mapping}"
        cfg["solver"]["load_mapping"] = load_mapping
    return cfg, n, seed


def results_dir(pool_name: str) -> Path:
    return RESULTS / pool_name


def solver_dir(pool_name: str, cfg) -> Path:
    from planner.solvers.registry import solver_label
    return results_dir(pool_name) / f"solver-{solver_label(cfg)}"


def _json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


def resolve_check(cfg, cur, students, full: dict, m: int) -> str:
    """Solve the first ``m`` cases again without the cache; how many give the stored plan."""
    from evaluation.plan_quality.solve import solver_input
    from planner.solvers.registry import get_solver, solver_name, solver_settings
    adapter, st = get_solver(solver_name(cfg)), solver_settings(cfg)
    same = []
    for stu in students[:m]:
        fx, sc = solver_input(cur, cfg, stu)
        r = adapter.solve(fx, sc, st)
        plan = {x["semester_code"]: sorted(x["courses"]) for x in (r.get("semesters") or [])}
        same.append(plan == full[str(stu.id)]["plan"])
    return f"{sum(same)}/{len(same)}"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True, help="pool folder name under synthetic/data/")
    ap.add_argument("--steps", default=None, help="comma list of 3a,3r,4,5,viz")
    ap.add_argument("--solver", default=None,
                    help="solver name (asp, cpsat, module:factory); default [solver] name")
    ap.add_argument("--label", default=None, help="output label; default the solver name")
    ap.add_argument("--load-mapping", default=None,
                    help='preferred load -> solver: none, max_credits, preferred; default [solver] load_mapping')
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--replay", action="store_true", help="step 4: also replay after a fail")
    ap.add_argument("--resolve", type=int, default=0,
                    help="only re-solve this many stored cases and report how many match")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # paths with non-ASCII letters
    pool = DATA / args.pool
    cfg, n, seed = load_eval_config(pool, args.solver, args.label, args.load_mapping)
    sdir = solver_dir(args.pool, cfg)
    cur = Curriculum(cfg)
    students = make_students(cfg, n, seed, cur)
    log = lambda msg: print(msg, flush=True)   # noqa: E731

    if args.resolve:
        full = json.loads((sdir / "solver_full.json").read_text(encoding="utf-8"))
        log(json.dumps({"solver_reproducible": resolve_check(cfg, cur, students, full, args.resolve)}))
        return

    steps = args.steps.split(",") if args.steps else list(STEPS)
    if bad := [s for s in steps if s not in STEPS]:
        raise SystemExit(f"unknown steps {bad}")
    sdir.mkdir(parents=True, exist_ok=True)

    if "3a" in steps:
        from evaluation.plan_quality.solve import solve_all, solver_input
        cases = {str(s.id): solver_input(cur, cfg, s) for s in students}
        _json(sdir / "solver_full.json", solve_all(cases, cfg, args.workers, log))
        log("step 3a: done")
    if "3r" in steps:
        from evaluation.plan_quality.solve import resolve_pass, solver_input
        full = json.loads((sdir / "solver_full.json").read_text(encoding="utf-8"))
        cases = {str(s.id): solver_input(cur, cfg, s) for s in students}
        full = resolve_pass(full, cases, cfg, float(cfg["solver"]["resolve_time_limit"]), args.workers, log)
        _json(sdir / "solver_full.json", full)
    if "4" in steps:
        from evaluation.plan_quality.evaluate import evaluate_full, summarize_full
        from synthetic.plans import load_official
        from synthetic.simulate import Context
        ctx, official = Context(cfg, cur, seed), load_official(cfg)
        o, s, tx = read_records(pool)
        full = json.loads((sdir / "solver_full.json").read_text(encoding="utf-8")) \
            if (sdir / "solver_full.json").exists() else {}
        ev = evaluate_full(ctx, students, official, full, tx, o, args.replay)
        ev.to_csv(sdir / "eval_full.csv", index=False)
        e = cfg["evaluation"]
        mapping = cfg["solver"]["load_mapping"]
        summary = {"full": summarize_full(ev, e["bootstrap"], e["on_time_main_semesters"],
                                          load_vs_record=mapping == "none")}
        summary["solver"] = {"name": cfg["solver"]["name"], "label": sdir.name, "load_mapping": mapping}
        _json(sdir / "summary.json", summary)
        log(json.dumps(summary, indent=1, default=str))
    if "5" in steps:
        from evaluation.plan_quality.breakeven import analyze, markdown
        from synthetic.plans import load_official
        from synthetic.simulate import Context
        full = json.loads((sdir / "solver_full.json").read_text(encoding="utf-8"))
        res = analyze(Context(cfg, cur, seed), students, load_official(cfg), full, cfg["evaluation"]["bootstrap"])
        _json(sdir / "breakeven.json", res)
        log(markdown(res))
    if "viz" in steps:
        from evaluation.plan_quality.visualize import build
        for f in build(pool, sdir):
            log(f"wrote {f}")
    log(f"results: {sdir}")


if __name__ == "__main__":
    main()
