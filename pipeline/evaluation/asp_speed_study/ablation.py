"""Performance ablation: every engine version on the realistic tier (evaluation/instance_set.py; none at present), against CP-SAT.

    python -m evaluation.asp_speed_study.ablation pilot    # one instance, every version, one seed; prints, writes nothing
    python -m evaluation.asp_speed_study.ablation run      # solve everything -> results/ablation_runs.json (resumes)
    python -m evaluation.asp_speed_study.ablation run 12   # the same on the first 12 instances only
    python -m evaluation.asp_speed_study.ablation report   # render results/ablation.md from the json (complete instances only)

Settings (fixed so runs are comparable): 1 clasp thread, TIME_LIMIT seconds per run (grounding
included), seeds SEEDS with --rand-freq=RAND_FREQ (a little randomness, so one lucky search
path does not decide a comparison), WORKERS runs in parallel processes. Two goal settings:
the active study goals S11, S1, S2 and the historical S1-alone ablation. CP-SAT (planner/solvers/cp_sat/cpsat/solver.py, same goals)
gives the reference optimum of each instance.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

from evaluation.asp_speed_study.engines import PATCHES, PATCH_ORDER, plan_rows, solve, study_input
from evaluation.asp_speed_study.version_grid import VARIANTS
from evaluation.instance_set import instances
from evaluation.goals import study_goals
from evaluation.validate import validate_plan
from planner.model.report import objective
from planner.model.result import plan_map

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "ablation_runs.json"
REPORT = RESULTS / "ablation.md"
TIME_LIMIT = 30.0
SEEDS = (1, 2, 3)
RAND_FREQ = 0.01
WORKERS = 4
GOAL_SETS = {"S1-S2-S11": ("S11", "S1", "S2"), "S1": ("S1",)}  # retain the ablation's legacy label


def _value(fx, sc, rows, goals):
    with study_goals(goals):
        return list(objective(fx, sc, {c: x["semester_code"] for x in rows for c in x["courses"]}))


def _cpsat(job):
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    name, gname = job
    fx, sc = instances()[name]
    goals = GOAL_SETS[gname]
    with study_goals(goals):
        t0 = time.perf_counter()
        r = solve_cpsat(fx, sc, time_limit=TIME_LIMIT)
        dt = time.perf_counter() - t0
        value = list(objective(fx, sc, plan_map(r))) if r["semesters"] else None
    return {"instance": name, "goals": gname, "status": r["status"], "value": value, "seconds": dt}


def _asp(job):
    name, gname, variant, seed = job
    fx, sc = instances()[name]
    goals = GOAL_SETS[gname]
    facts, ctx = study_input(fx, sc, goals)
    r = solve(variant, facts, ctx, time_limit=TIME_LIMIT,
              extra_args=(f"--seed={seed}", f"--rand-freq={RAND_FREQ}"))
    rows = plan_rows(r, ctx)
    with study_goals(goals):
        invalid = validate_plan(ctx["fixture"], sc, rows) if r["plan"] is not None else []
    value = _value(ctx["fixture"], sc, rows, goals) if r["plan"] is not None else None
    keep = ("status", "time_to_best", "ground_s", "solve_s", "total_s", "atoms", "rules", "choices",
            "conflicts", "models")
    return {"instance": name, "goals": gname, "variant": variant, "seed": seed, "value": value,
            "invalid": invalid, **{k: r[k] for k in keep}}


def _key(r: dict) -> tuple:
    return r["instance"], r["goals"], r["variant"], r["seed"]


def pilot() -> None:
    """Stops with an error if a version returns an invalid plan or a value better than a proven CP-SAT optimum."""
    name = next(iter(instances()))
    for g in GOAL_SETS:
        ref = _cpsat((name, g))
        print(name, g, "CP-SAT", ref["status"], ref["value"], flush=True)
        for v in VARIANTS:
            r = _asp((name, g, v, SEEDS[0]))
            print(f"  {label(v)}: {r['status']} {r['value']} {r['total_s']:.1f} s", flush=True)
            if r["invalid"] or (r["value"] and ref["status"] == "OPTIMAL" and r["value"] < ref["value"]):
                raise SystemExit(f"{v}: invalid {r['invalid']} or better than the optimum")


def run(first: int | None = None) -> None:
    names = list(instances())[:first]
    cp_jobs = [(n, g) for n in names for g in GOAL_SETS]
    jobs = list(dict.fromkeys((n, g, v, s) for n in names for g in GOAL_SETS for v in VARIANTS for s in SEEDS))
    if RUNS.exists():
        out = json.loads(RUNS.read_text(encoding="utf-8"))
    else:
        out = {"settings": {"time_limit": TIME_LIMIT, "seeds": SEEDS, "rand_freq": RAND_FREQ,
                            "workers": WORKERS, "threads": 1, "started": f"{datetime.now():%Y-%m-%d %H:%M}"},
               "cpsat": [], "asp": []}
    done = {_key(r) for r in out["asp"]}
    jobs = [j for j in jobs if j not in done]
    cp_jobs = [j for j in cp_jobs if j not in {(r["instance"], r["goals"]) for r in out["cpsat"]}]
    print(f"{len(cp_jobs)} CP-SAT runs, {len(jobs)} ASP runs to do, {len(done)} ASP runs done, {WORKERS} workers",
          flush=True)
    t0 = time.perf_counter()

    def store() -> None:    # replace, so an interruption never leaves half a file
        tmp = RUNS.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, indent=0), encoding="utf-8")
        tmp.replace(RUNS)

    for j in cp_jobs:
        out["cpsat"].append(_cpsat(j))
        store()
    with ProcessPoolExecutor(WORKERS) as pool:
        for k, res in enumerate(pool.map(_asp, jobs, chunksize=1), start=1):
            out["asp"].append(res)
            if k % 20 == 0:
                print(f"  {k}/{len(jobs)} ({time.perf_counter() - t0:.0f} s)", flush=True)
                store()
    store()
    print(f"done in {time.perf_counter() - t0:.0f} s -> {RUNS}")


# --- report -----------------------------------------------------------------------------

def label(v: str) -> str:
    if v.startswith("patched:"):
        ps = v.split(":", 1)[1].split("+")
        if len(ps) == len(PATCH_ORDER):
            return "old + all patches"
        if len(ps) == len(PATCH_ORDER) - 1:
            return f"all patches − {next(p for p in PATCH_ORDER if p not in ps)}"
        if len(ps) == 1:
            return f"old + {ps[0]}"
        return "old + " + "+".join(ps)
    return {"old": "old", "new": "new", "new:noenf": "new − enf (D6)", "new:sym": "new + elective classes"}[v]


def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def dedupe(runs: list[dict]) -> list[dict]:
    """First run per (instance, goals, variant, seed): a variant listed twice was solved twice."""
    seen, out = set(), []
    for r in runs:
        key = (r["instance"], r["goals"], r["variant"], r["seed"])
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def summarize(data: dict) -> dict:
    """(goals, variant, instance) -> aggregated metrics over the seeds."""
    ref = {(c["instance"], c["goals"]): c for c in data["cpsat"]}
    groups: dict = {}
    for r in dedupe(data["asp"]):
        groups.setdefault((r["goals"], r["variant"], r["instance"]), []).append(r)
    out = {}
    for key, rs in groups.items():
        goals, variant, inst = key
        opt = ref[(inst, goals)]["value"]
        reached = [r["value"] == opt for r in rs]
        out[key] = {
            "runs": len(rs), "proven": sum(r["status"] == "OPTIMAL" for r in rs),
            "reached": sum(reached), "invalid": sum(bool(r["invalid"]) for r in rs),
            "no_plan": sum(r["value"] is None for r in rs),
            "better_than_cpsat": sum(r["value"] is not None and opt is not None and r["value"] < opt for r in rs),
            "cpsat_proven": ref[(inst, goals)]["status"] == "OPTIMAL",
            "t_opt": _med([r["time_to_best"] + r["ground_s"] if ok else None for r, ok in zip(rs, reached)]),
            "t_proof": _med([r["total_s"] if r["status"] == "OPTIMAL" else None for r in rs]),
            "ground_s": _med([r["ground_s"] for r in rs]), "atoms": _med([r["atoms"] for r in rs]),
            "rules": _med([r["rules"] for r in rs]), "conflicts": _med([r["conflicts"] for r in rs]),
            "worst": max((r["value"] for r in rs if r["value"] is not None), default=None),
        }
    return out


def complete_instances(data: dict) -> list[str]:
    """Instances with every (goals, variant, seed) run; an interrupted run leaves the others out."""
    want = {(g, v, s) for g in GOAL_SETS for v in VARIANTS for s in data["settings"]["seeds"]}
    have: dict = {}
    for r in data["asp"]:
        have.setdefault(r["instance"], set()).add((r["goals"], r["variant"], r["seed"]))
    return sorted(n for n, keys in have.items() if keys >= want)


def _fmt(x, nd=2):
    return "–" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _derived(data: dict, variants: list[str]) -> list[str]:
    """Figures docs/latex/main.tex quotes that combine table cells."""
    g = "S1-S2-S11"
    med = {v: {k: _med([r[k] for r in data["asp"] if r["goals"] == g and r["variant"] == v])
               for k in ("atoms", "rules", "ground_s")} for v in variants}
    ref = {(c["instance"], c["goals"]): c["value"] for c in data["cpsat"]}
    reached = {v: sum(r["value"] == ref[(r["instance"], g)] for r in data["asp"] if r["goals"] == g and r["variant"] == v)
               for v in variants}
    four = "patched:" + "+".join(PATCH_ORDER[:4])
    sums = "patched:sums"

    def change(v, k):
        return 100 * (med[v][k] - med["old"][k]) / med["old"][k]
    return ["## Derived figures", "",
            f"- ASP runs: {len(data['asp'])}; CP-SAT's slowest proof: "
            f"{max(c['seconds'] for c in data['cpsat'] if c['status'] == 'OPTIMAL'):.2f} s.",
            *_derived_by_goals(data, variants),
            f"- Goals {g}, runs that reach CP-SAT's goal values per version: {min(reached.values())} to "
            f"{max(reached.values())} of {len(data['asp']) // (2 * len(variants))}.",
            f"- Goals {g}, {label(four)} against old: atoms {change(four, 'atoms'):+.1f}%, rules {change(four, 'rules'):+.1f}%.",
            f"- Goals {g}, {label(sums)} against old: rules x{med[sums]['rules'] / med['old']['rules']:.2f} "
            f"({med['old']['rules']:.0f} to {med[sums]['rules']:.0f}), median grounding {med['old']['ground_s']:.2f} to "
            f"{med[sums]['ground_s']:.2f} s."]


def _derived_by_goals(data: dict, variants: list[str]) -> list[str]:
    """Counts per goal set, and the versions with and without the patch `sums` side by side."""
    ref = {(c["instance"], c["goals"]): c for c in data["cpsat"]}
    out = [f"- Longest ASP run: {max(r['total_s'] for r in data['asp']):.1f} s; runs over 33 s: "
           f"{sum(r['total_s'] > 33 for r in data['asp'])}, of them with `sums`: "
           f"{sum(r['total_s'] > 33 and 'sums' in r['variant'] for r in data['asp'])}."]
    for g in GOAL_SETS:
        rs = [r for r in data["asp"] if r["goals"] == g]
        hit = [r for r in rs if r["value"] == ref[r["instance"], g]["value"]]
        proven = {n for n, q in ref if q == g and ref[n, q]["status"] == "OPTIMAL"}
        on = [r for r in rs if r["instance"] in proven]
        open_ = [r for r in rs if r["instance"] not in proven]
        out += [f"- Goals {g}: CP-SAT proves {len(proven)} of {len({r['instance'] for r in rs})} instances; ASP runs "
                f"proven {sum(r['status'] == 'OPTIMAL' for r in rs)} of {len(rs)}, without a plan "
                f"{sum(r['value'] is None for r in rs)}; optimum reached in "
                f"{sum(r in hit for r in on)} of {len(on)} runs where CP-SAT proves it; better than CP-SAT's plan in "
                f"{sum(r['value'] is not None and r['value'] < ref[r['instance'], g]['value'] for r in open_)} of "
                f"{len(open_)} runs where it does not."]
        for name, keep in (("old or patched, without `sums`", lambda v: not v.startswith("new") and "sums" not in v),
                           ("patched, with `sums`", lambda v: "sums" in v),
                           ("new, all three", lambda v: v.startswith("new"))):
            vs = [v for v in variants if keep(v)]
            t = [_med([r["time_to_best"] + r["ground_s"] for r in hit if r["variant"] == v]) for v in vs]
            n = [sum(r["variant"] == v for r in hit) for v in vs]
            t = [x for x in t if x is not None]
            out.append(f"  - {name} ({len(vs)} versions): reached {min(n)} to {max(n)} runs, median time to reach "
                       f"{min(t):.2f} to {max(t):.2f} s.")
    return out


def report() -> None:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    data["asp"] = dedupe(data["asp"])
    names = complete_instances(data)
    total = len({c["instance"] for c in data["cpsat"]})
    for k in ("asp", "cpsat"):
        data[k] = [r for r in data[k] if r["instance"] in names]
    s = summarize(data)
    st = data["settings"]
    variants = [v for v in VARIANTS if any(k[1] == v for k in s)]
    L = ["# ASP ablation report", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} from `results/ablation_runs.json` (runs started "
         f"{st['started']}) by `python -m evaluation.asp_speed_study.ablation report`. Do not edit by hand.", "",
         f"Settings: 1 clasp thread, {st['time_limit']:.0f} s per run including grounding, seeds "
         f"{', '.join(map(str, st['seeds']))} with `--rand-freq={st['rand_freq']}`, {st['workers']} runs in "
         f"parallel processes. Instances: {len(names)} of the {total} of family A (`evaluation/instance_set.py`), those "
         "with every run. Versions: `engines/__init__.py` (patches) and "
         "`version_grid.py` VARIANTS. Every plan is checked with `evaluation/validate.py` and rescored with "
         "`planner.model.report.objective`; the reference is CP-SAT's plan, proven optimal where its status below is OPTIMAL.", "",
         "## Patches", "", "| Patch | Change |", "|---|---|"]
    L += [f"| `{p}` | {PATCHES[p][0]} |" for p in PATCH_ORDER]
    L += ["| `new − enf` | new engine with every constraint family always on (no `enf/2` externals) |", ""]
    L += ["## Reference: CP-SAT", "", "| Instance | Goals | Status | Optimum | Seconds |", "|---|---|---|---|---|"]
    for c in sorted(data["cpsat"], key=lambda c: (c["goals"], c["instance"])):
        L.append(f"| {c['instance']} | {c['goals']} | {c['status']} | {c['value']} | {c['seconds']:.2f} |")
    for gname in GOAL_SETS:
        L += ["", f"## Goals {gname}", "",
              f"Totals over {len(names)} instances x {len(st['seeds'])} seeds = {len(names) * len(st['seeds'])} "
              "runs per version. **Proven**: runs that proved optimality. **Reached**: runs whose best plan "
              "has CP-SAT's goal values. **Better**: runs whose plan beats CP-SAT's. **No plan**: runs without a plan. **Median time to optimum**: grounding plus time to the plan "
              "with those values, median over the runs that reached it (seconds). **Median proof**: total time "
              "of the proven runs. Size and conflicts are medians over all runs of the version.", "",
              "| Version | Proven | Reached | Better | No plan | Invalid | Median time to optimum (s) | Median proof (s) | "
              "Median ground (s) | Median atoms | Median rules | Median conflicts |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for v in variants:
            ks = [s[(gname, v, n)] for n in names if (gname, v, n) in s]
            allr = [r for r in data["asp"] if r["goals"] == gname and r["variant"] == v]
            reached_t = [r["time_to_best"] + r["ground_s"] for r in allr
                         if r["value"] == next(c["value"] for c in data["cpsat"]
                                               if c["instance"] == r["instance"] and c["goals"] == gname)]
            L.append("| " + " | ".join([
                label(v), f"{sum(k['proven'] for k in ks)}/{sum(k['runs'] for k in ks)}",
                f"{sum(k['reached'] for k in ks)}/{sum(k['runs'] for k in ks)}",
                *(str(sum(k[c] for k in ks)) for c in ("better_than_cpsat", "no_plan", "invalid")),
                _fmt(_med(reached_t)),
                _fmt(_med([r["total_s"] for r in allr if r["status"] == "OPTIMAL"])),
                _fmt(_med([r["ground_s"] for r in allr])), _fmt(_med([r["atoms"] for r in allr]), 0),
                _fmt(_med([r["rules"] for r in allr]), 0), _fmt(_med([r["conflicts"] for r in allr]), 0),
            ]) + " |")
        L += ["", f"Per instance (goals {gname}): proven / reached out of {len(st['seeds'])} seeds, then the "
              "median time to optimum in seconds.", "",
              "| Version | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
        for v in variants:
            cells = []
            for n in names:
                k = s.get((gname, v, n))
                cells.append("–" if k is None else f"{k['proven']}/{k['reached']}, {_fmt(k['t_opt'])}")
            L.append(f"| {label(v)} | " + " | ".join(cells) + " |")
    bad = [r for r in data["asp"] if r["invalid"]]
    better = [(k, x) for k, x in s.items() if x["better_than_cpsat"] and x["cpsat_proven"]]
    L += ["", "## Checks", "",
          f"- Plans rejected by the validator: {len(bad)}.",
          f"- Runs with goal values better than CP-SAT's proven optimum (would mean a wrong encoding): "
          f"{sum(x['better_than_cpsat'] for _, x in better)}."]
    L += [""] + _derived(data, variants)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report -> {REPORT}")


if __name__ == "__main__":
    cmd = {"pilot": pilot, "run": run, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "report"]
    cmd(*map(int, sys.argv[2:3]))
