"""Two rules of the ASP planner (planner/solvers/asp/asp/planner.lp), each removed by a text edit, on the
benchmark: does the rule change optima, proofs or time?

    python -m evaluation.asp_speed_study.planner_edits run      # -> results/planner_edits_runs.json (~12 min)
    python -m evaluation.asp_speed_study.planner_edits report   # -> results/planner_edits.md
    python -m evaluation.asp_speed_study.planner_edits s8       # -> results/planner_edits_s8.md (~5 min)

Variants:
  current     planner.lp as it is
  -F1         without the closed-term term of the capacity bound ocap/2 (docs/ASP-SPEED-FIXES.md, F1)
  -S6guard    symmetry-breaking exemptions of recommended relations not guarded by goal S6
Goals S11, S1, S2 (evaluation/goals.py, so S6 is off), generate mode, family A of the frozen instance set
(``instance_set.instances()``, 47 instances; before 2026-12-11 the deleted 47-instance benchmark), seeds 1-3 with --rand-freq=0.01, one thread, TIME_LIMIT seconds per run including grounding,
runs one after another.

``s8``: the implied bound for goal S8 removed, on the realistic tier (R1-R3) under goals S11, S1, S2, S8,
S8_LIMIT seconds per run, the same seeds.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import clingo

from evaluation.instance_set import benchmark, instances
from evaluation.goals import study_goals
from planner.solvers.asp.asp.adapter import ENCODING, prepare

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "planner_edits_runs.json"
REPORT = RESULTS / "planner_edits.md"
TIME_LIMIT = 30.0
SEEDS = (1, 2, 3)
RAND_FREQ = 0.01
EDITS = {  # name: (rule as in planner.lp, replacement, description)
    "-F1": (" ; Y : closed_cr(S,Y) }", " }", "capacity bound without the credits that fit a closed term (F1)"),
    "-S6guard": ("related(C) :- rcm(C,_), goal(s6,_).   related(A) :- rcm(_,A), goal(s6,_).",
                 "related(C) :- rcm(C,_).   related(A) :- rcm(_,A).",
                 "recommended relations exempt from symmetry breaking even when S6 is off"),
}


S8_LIMIT = 20.0
S8_GOALS = ("S11", "S1", "S2", "S8")
S8_BOUND = re.compile(r"^:- gen, goal\(s8,_\), band\(_,H\), lb\(B\),.*?\} < B\.\n", re.S | re.M)


def s8() -> None:
    global TIME_LIMIT
    text = ENCODING.read_text(encoding="utf-8")
    assert len(S8_BOUND.findall(text)) == 1, "S8 bound not found once"
    texts = {"current": text, "-S8bound": S8_BOUND.sub("", text)}
    saved, TIME_LIMIT = TIME_LIMIT, S8_LIMIT
    rows = []
    try:
        with study_goals(S8_GOALS):
            for name, (fx, sc) in benchmark().items():
                if not name.startswith("R"):
                    continue
                facts, ctx = prepare(fx, sc)
                for v, t in texts.items():
                    for seed in SEEDS:
                        rows.append({"instance": name, "variant": v, "seed": seed, **solve(t, facts, ctx, seed)})
                print(name, [(r["variant"], r["proven"], r["seconds"]) for r in rows[-6:]], flush=True)
    finally:
        TIME_LIMIT = saved
    L = ["# Planner rule edits: the implied bound for S8", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} by `python -m evaluation.asp_speed_study.planner_edits s8`. "
         "Do not edit by hand.", "",
         f"`planner.lp` with and without the implied bound for S8. Goals {', '.join(S8_GOALS)}, generate mode, the "
         f"realistic tier, seeds {', '.join(map(str, SEEDS))}, one thread, {S8_LIMIT:.0f} s per run including grounding.",
         "", "| Instance | current: proven, median s | -S8bound: proven, median s | same best cost |", "|---|---|---|---|"]
    for n in sorted({r["instance"] for r in rows}):
        c = [r for r in rows if r["instance"] == n and r["variant"] == "current"]
        e = [r for r in rows if r["instance"] == n and r["variant"] == "-S8bound"]
        L.append(f"| {n} | {sum(r['proven'] for r in c)}/{len(c)}, {statistics.median(r['seconds'] for r in c):.2f} | "
                 f"{sum(r['proven'] for r in e)}/{len(e)}, {statistics.median(r['seconds'] for r in e):.2f} | "
                 f"{all(a['cost'] == b['cost'] for a, b in zip(c, e))} |")
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "planner_edits_s8.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def encodings() -> dict[str, str]:
    text = ENCODING.read_text(encoding="utf-8")
    out = {"current": text}
    for name, (old, new, _) in EDITS.items():
        assert text.count(old) == 1, f"{name}: rule not found once in {ENCODING}"
        out[name] = text.replace(old, new)
    return out


def solve(text: str, facts: str, ctx: dict, seed: int) -> dict:
    t0 = time.perf_counter()
    ctl = clingo.Control(["--warn=none", f"-c horizon={ctx['n']}", "--opt-mode=opt", "--parallel-mode=1",
                          f"--seed={seed}", f"--rand-freq={RAND_FREQ}"])
    ctl.add("base", [], text)
    ctl.add("base", [], facts + "mode(generate).\n")
    ctl.ground([("base", [])])
    cost, proven = None, False

    def on_model(m):
        nonlocal cost, proven
        cost, proven = list(m.cost), m.optimality_proven

    with ctl.solve(on_model=on_model, async_=True) as h:
        if not h.wait(max(0.1, TIME_LIMIT - (time.perf_counter() - t0))):
            h.cancel()
        res = h.get()
    proven = proven or (cost is not None and res.exhausted)
    return {"proven": proven, "cost": cost, "seconds": round(time.perf_counter() - t0, 3)}


def run() -> None:
    started = f"{datetime.now():%Y-%m-%d %H:%M}"
    texts = encodings()
    rows = []
    with study_goals():
        for name, (fx, sc) in instances().items():      # family A, the 47 states without requests
            facts, ctx = prepare(fx, sc)
            for variant, text in texts.items():
                for seed in SEEDS:
                    rows.append({"instance": name, "variant": variant, "seed": seed, **solve(text, facts, ctx, seed)})
            print(name, [(r["variant"], r["proven"], r["seconds"]) for r in rows[-len(texts) * len(SEEDS):]],
                  flush=True)
    RESULTS.mkdir(exist_ok=True)
    RUNS.write_text(json.dumps({"settings": {"time_limit": TIME_LIMIT, "seeds": SEEDS, "rand_freq": RAND_FREQ,
                                             "started": started}, "rows": rows}, indent=1), encoding="utf-8")
    print(f"runs -> {RUNS}")


def report() -> None:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    rows, st = data["rows"], data["settings"]
    by: dict[tuple, dict] = {}
    for r in rows:
        by.setdefault((r["instance"], r["seed"]), {})[r["variant"]] = r
    names = sorted({r["instance"] for r in rows})
    cur = [r for r in rows if r["variant"] == "current"]
    always = [n for n in names if all(by[(n, s)]["current"]["proven"] for s in st["seeds"])]
    L = ["# Planner rule edits", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} from `results/planner_edits_runs.json` (runs started "
         f"{st['started']}) by `python -m evaluation.asp_speed_study.planner_edits report`. Do not edit by hand.", "",
         f"`planner/solvers/asp/asp/planner.lp` with one rule removed by a text edit. Goals S11, S1, S2, generate "
         f"mode, {len(names)} instances (family A, `instance_set.instances()`), seeds {', '.join(map(str, st['seeds']))} "
         f"(`--rand-freq={st['rand_freq']}`), one thread, {st['time_limit']:.0f} s per run including grounding.", "",
         "## Current planner", "",
         f"- Proven in every seed: {len(always)} of {len(names)} instances; not: "
         + (", ".join(n for n in names if n not in always) or "none") + ".",
         f"- Median time per run: {statistics.median(r['seconds'] for r in cur):.2f} s; unproven runs: "
         f"{sum(not r['proven'] for r in cur)}.", ""]
    for name, (_, _, desc) in EDITS.items():
        pairs = [(d["current"], d[name]) for d in by.values()]
        diff = sorted({c["instance"] for c, e in pairs if c["proven"] and e["proven"] and c["cost"] != e["cost"]})
        ratio = statistics.median(c["seconds"] / e["seconds"] for c, e in pairs)
        L += [f"## {name}: {desc}", "",
              f"- Unproven runs: current {sum(not c['proven'] for c, _ in pairs)}, {name} "
              f"{sum(not e['proven'] for _, e in pairs)}.",
              "- Different optimum where both proven: " + (", ".join(diff) or "none") + ".",
              f"- Median time ratio current / {name}: {ratio:.2f}.", "",
              f"Instances where either variant leaves a run unproven, or the median time differs by more than 0.02 s "
              f"(medians over seeds, seconds; proven / runs):", "",
              f"| Instance | current | {name} | current cost | {name} cost |", "|---|---|---|---|---|"]
        for n in names:
            c = [by[(n, s)]["current"] for s in st["seeds"]]
            e = [by[(n, s)][name] for s in st["seeds"]]
            mc, me = (statistics.median(r["seconds"] for r in x) for x in (c, e))
            if all(r["proven"] for r in c + e) and abs(mc - me) <= 0.02:
                continue
            L.append(f"| {n} | {mc:.2f} ({sum(r['proven'] for r in c)}/{len(c)}) | {me:.2f} "
                     f"({sum(r['proven'] for r in e)}/{len(e)}) | {c[0]['cost']} | {e[0]['cost']} |")
        L.append("")
    REPORT.write_text("\n".join(L), encoding="utf-8")
    print(f"report -> {REPORT}")


if __name__ == "__main__":
    {"run": run, "report": report, "s8": s8}[sys.argv[1] if len(sys.argv) > 1 else "report"]()
