"""The ASP planner with every goal against CP-SAT and the legacy ASP engine.

    python -m evaluation.solver_comparison.all_goals run      # -> results/all_goals_runs.json (~40 min)
    python -m evaluation.solver_comparison.all_goals report   # -> results/all_goals.md
    python -m evaluation.solver_comparison.all_goals pin      # -> results/all_goals_pins.md (seconds)

Unlike versus_cpsat.py (goals S11, S1, S2 only), every solver runs with the planner's own goal order
(planner.model.facts.preference_order), and every plan is scored by an independent scorer written
from the goal definitions: cp_sat/cpsat/solver.py for the shared goals (ST, R1, S1, S2, S4-S8, S10, S11, OH),
the legacy ASP engine
(planner/solvers/asp/asp_set/core/optimize.lp) for RT, FEE, LO, TA. No solver's own cost is used.

Part 1, shared goals: ASP planner vs CP-SAT on INSTANCES x VARIANTS. A variant turns goals on:
  base          the instance as it is (S6, S8, S4 and, with summer opt-ins, S7, S10 are on)
  s5_s4_summer  balanced load (S5), two wanted electives (S4), the first two summers opted in
  st            credit targets 14 and 20 in the first two regular terms (soft goal ST)
  recfirst_oh   recommendations first (S6 above S1), offering history soft (OH)
  prev          a previous plan (revision R1): CP-SAT's base plan with two courses moved one term later
When CP-SAT's plan scores better, the planner's check mode is run on it: if a hard rule of the
planner rejects it, the row is a "gap" (the two solvers' rules differ), else a "goal mismatch".
Part 2, all goals: ASP planner vs legacy ASP on INSTANCES, base variant, the full order with RT, FEE,
LO, TA. One thread per solver; TIME_LIMIT seconds (part 1) and LEGACY_LIMIT (part 2) per run.
`pin` re-checks the part-1 runs where the planner beats a CP-SAT optimum CP-SAT reports as proven: the
planner's plan is locked into CP-SAT, which is solved again and its plan rescored.
"""
from __future__ import annotations

import copy
import json
import statistics
import sys
import time
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from evaluation.instance_set import benchmark
from evaluation.validate import validate_plan
from instances.policy import fee_tiers
from planner.model.calendar import Calendar
from planner.model.facts import (SOLVER_GOALS, requested_courses, assumed_fails, base_credit_limits, course_level, is_summer,
                                 offered_pairs, offered_terms, offering_soft, pinned, plan_semesters,
                                 school_credit_limit,
                                 goal_order, preferences, preferred_load, retake_requests, internship_courses,
                                 summer_preferred_load, with_pinned_retakes)
from planner.model.normalize import normalize
from planner.model.result import plan_map

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "all_goals_runs.json"
REPORT = RESULTS / "all_goals.md"
PINS = RESULTS / "all_goals_pins.md"
TIME_LIMIT = 10.0
LEGACY_LIMIT = 20.0
VARIANTS = ("base", "s5_s4_summer", "st", "recfirst_oh", "prev")
TAGS_FILE = Path(__file__).resolve().parents[2] / "instances" / "hcmut" / "course-tags.json"


def instances() -> list[str]:
    """Every second instance of family A (states without requests) of the frozen instance set: 24
    instances. (Before 2026-12-11: the realistic tier R1-R3 and every third B case of the deleted benchmark.)"""
    return sorted(n for n in benchmark() if n.startswith("A"))[::2]


# ---------------------------------------------------------------- independent scorer
def _passed(fx: dict, sc: dict) -> set[str]:
    return {s["course_code"] for s in fx["student"]["student_courses"] if s["status"] == "completed"
            or (s["status"] == "in-progress" and sc["in_progress_results"][s["course_code"]] == "pass")}


def _money(v) -> int:
    return int(Decimal(str(v)).scaleb(3).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def score(fx: dict, sc: dict, plan: dict[str, str], prev: dict[str, str] | None) -> dict[str, int]:
    """Value of every goal for ``plan`` ({course: term}); lower is better for each."""
    fx = normalize(fx)
    sc = with_pinned_retakes(fx, sc)
    sems = plan_semesters(fx)
    pos = {s: i for i, s in enumerate(sems, 1)}
    cr = {c["code"]: c["credits"] for c in fx["courses"]}
    passed = _passed(fx, sc)
    fails = {c: s for c, s in assumed_fails(sc).items() if s in pos}
    load = {s: 0 for s in sems}
    for c, s in plan.items():
        load[s] += cr[c]
    for c, s in fails.items():
        load[s] += cr[c]
    used = [s for s in sems if load[s] > 0]
    last = pos[used[-1]] if used else 0
    intern = internship_courses(fx)
    base_min = base_credit_limits(fx)[0]
    v: dict[str, int] = {"S1": last, "S2": sum(cr[c] for c in plan if c not in passed)}
    v["R1"] = sum(1 for c, s in (prev or {}).items() if s in pos and plan.get(c) != s)
    v["S4"] = sum(1 for c in preferences(sc)["wanted_courses"] if c not in passed and c not in plan)
    v["S5"] = max(load.values(), default=0)
    v["S6"] = sum(1 for r in fx["course_relations"] if r["type"] == "recommended" and r["course_code"] in plan
                  and r["related_course_code"] not in passed
                  and not (r["related_course_code"] in plan
                           and pos[plan[r["related_course_code"]]] < pos[plan[r["course_code"]]]))
    lo, hi = summer_preferred_load(fx)
    v["S7"] = 0
    for s in sems:
        if is_summer(s):
            x = sum(cr[c] for c, t in plan.items() if t == s and c not in intern)
            v["S7"] += max(0, x - hi) + (max(0, lo - x) if x > 0 else 0)
    band = preferred_load(fx, sc)
    v["S8"] = 0
    if band:
        for s in sems:
            if not is_summer(s):
                v["S8"] += max(0, load[s] - band[1]) + (max(0, band[0] - load[s]) if pos[s] < last else 0)
    v["S10"] = sum(cr[c] for c, s in plan.items() if is_summer(s) and c not in intern)
    v["S11"] = (sum(max(0, base_min - load[s]) for s in sems if not is_summer(s) and pos[s] < last)
                + sum(max(0, load[s] - school_credit_limit(fx, s)) for s in sems))
    v["ST"] = sum(abs(load[s] - w) for s, w in (sc.get("semester_targets") or {}).items() if s in pos)
    v["OH"] = 0
    if offering_soft(fx):
        ok, pins = offered_pairs(sc), pinned(sc)
        for c, s in plan.items():
            t = offered_terms(fx, c)
            v["OH"] += t is not None and s[-1] not in t and pins.get(c) != s and (c, s) not in ok
    # solver-specific goals (legacy ASP engine)
    cal = Calendar(fx["semesters"])
    comp = {c for g in fx["course_groups"] if g["kind"] == "required" for c in g["members"]}
    failed = {x["course_code"] for x in fx["student"]["student_courses"] if x["course_code"] not in passed and
              (x["status"] == "failed" or (x["status"] == "in-progress"
                                           and sc["in_progress_results"][x["course_code"]] == "fail"))}
    must = (failed & comp) | retake_requests(sc)
    v["RT"] = sum(cal.index(t) for c, t in plan.items() if c in must) + sum(c in failed and c not in must for c in plan)
    v["LO"] = sum(cal.index(t) for c, t in plan.items() if (course_level(c) or 99) <= 2)
    ints = set(sc.get("interests") or [])
    v["TA"] = 0
    if ints:
        data = json.loads(TAGS_FILE.read_text(encoding="utf-8"))
        fam = (data.get("families") or {}).get(fx["curriculum"].get("code"))
        by_tag = (data.get("by_family") or {}).get(fam) if fam else None
        tags: dict[str, set[str]] = {}
        for tag, codes in (by_tag if by_tag is not None else data.get("tags") or {}).items():
            for code in codes:
                tags.setdefault(code, set()).add(tag)
        elect = {c for g in fx["course_groups"] if g["kind"] != "required" for c in g["members"]}
        v["TA"] = -sum(len((tags.get(c, set()) | {c}) & ints) for c in plan if c in elect)
    v["FEE"] = 0
    tuition, program = (fx.get("policy") or {}).get("tuition"), fx["curriculum"].get("program")
    if tuition and program:
        tiers = fee_tiers(tuition, program)
        for s, x in load.items():
            if x > 0:
                _, _, base, rate, over = next(t for t in tiers["summer" if is_summer(s) else "regular"]
                                              if t[0] <= x <= t[1])
                v["FEE"] += _money(base) + _money(rate) * max(0, x - over)
    return v


def value(fx: dict, sc: dict, plan: dict | None, prev: dict | None, shared_only: bool) -> list[int] | None:
    if plan is None:
        return None
    v = score(fx, sc, plan, prev)
    return [v[g] for g in goal_order(normalize(fx), sc, prev) if not (shared_only and g in SOLVER_GOALS)]


# ---------------------------------------------------------------- runs
def variants(fx: dict, sc: dict, base_plan: dict | None) -> dict[str, tuple]:
    f = normalize(fx)
    sems = plan_semesters(f)
    passed = _passed(f, sc)
    electives = sorted(c for g in f["course_groups"] if g["kind"] != "required" for c in g["members"]
                       if c not in passed)
    regular = [s for s in sems if not is_summer(s)]
    out = {"base": (fx, sc, None)}
    s = copy.deepcopy(sc)
    s.setdefault("preferences", {}).update(balanced_load=True, wanted_courses=electives[:2])
    s["summer_opt_in"] = [x for x in sems if is_summer(x)][:2]
    out["s5_s4_summer"] = (fx, s, None)
    s = copy.deepcopy(sc)
    s["semester_targets"] = {regular[0]: 14, regular[1]: 20} if len(regular) > 1 else {}
    out["st"] = (fx, s, None)
    s = copy.deepcopy(sc)
    s.setdefault("preferences", {})["recommendations_first"] = True
    f2 = copy.deepcopy(fx)
    f2.setdefault("rules", {})["offering_soft"] = True
    out["recfirst_oh"] = (f2, s, None)
    if base_plan:
        prev = dict(base_plan)
        for k in sorted(base_plan)[:2]:
            prev[k] = sems[(sems.index(base_plan[k]) + 1) % len(sems)]
        out["prev"] = (fx, sc, prev)
    return out


def _solve(fn, fx, sc, prev, limit) -> dict:
    t = time.perf_counter()
    r = fn(fx, sc, prev, limit)
    plan = plan_map(r) if r["semesters"] else None
    return {"status": r["status"], "seconds": round(time.perf_counter() - t, 3), "plan": plan,
            "invalid": bool(plan is not None and validate_plan(fx, sc, r["semesters"]))}


def _gap(fx, sc, prev, plan) -> list[str]:
    """Rule families of the planner that reject ``plan`` (check mode); [] if it accepts it."""
    from planner.solvers.asp.asp.adapter import prepare
    from planner.solvers.asp.asp.driver import Planner
    facts, ctx = prepare(fx, sc, prev)
    idx = ctx["plan_index"]
    try:
        broken = Planner(facts, ctx).check("".join(f'draft("{c}",{idx[s]}).' for c, s in plan.items()))
    except ValueError:
        return ["unrepresentable"]
    return sorted({b[5:].split(",")[0] for b in broken})


def run() -> None:
    from planner.solvers.asp.asp_set.adapter import solve_asp
    from planner.solvers.asp.asp.adapter import solve as solve_planner
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    b = benchmark()
    rows = []
    started = f"{datetime.now():%Y-%m-%d %H:%M}"
    for name in instances():
        fx, sc = b[name]
        base = solve_cpsat(fx, sc, None, TIME_LIMIT)
        for var, (f, s, prev) in variants(fx, sc, plan_map(base) if base["semesters"] else None).items():
            row = {"part": 1, "instance": name, "variant": var,
                   "order": [g for g in goal_order(normalize(f), s, prev) if g not in SOLVER_GOALS]}
            for label, fn in (("asp", solve_planner), ("cpsat", solve_cpsat)):
                row[label] = _solve(fn, f, s, prev, TIME_LIMIT)
                row[label]["value"] = value(f, s, row[label]["plan"], prev, True)
            a, c = row["asp"]["value"], row["cpsat"]["value"]
            row["gap"] = _gap(f, s, prev, row["cpsat"]["plan"]) if a and c and c < a else []
            rows.append(row)
            print(f"part 1 {name:26s} {var:13s} asp {row['asp']['status'][:7]} {a}  cpsat {row['cpsat']['status'][:7]} {c}"
                  + (f"  gap {row['gap']}" if row["gap"] else ""), flush=True)
        row = {"part": 2, "instance": name, "variant": "base", "order": goal_order(normalize(fx), sc)}
        for label, fn in (("asp", solve_planner), ("legacy", solve_asp)):
            row[label] = _solve(fn, fx, sc, None, LEGACY_LIMIT)
            row[label]["value"] = value(fx, sc, row[label]["plan"], None, False)
        rows.append(row)
        print(f"part 2 {name:26s} asp {row['asp']['status'][:7]} {row['asp']['value']}  "
              f"legacy {row['legacy']['status'][:7]} {row['legacy']['value']}", flush=True)
    RESULTS.mkdir(exist_ok=True)
    RUNS.write_text(json.dumps({"settings": {"time_limit": TIME_LIMIT, "legacy_limit": LEGACY_LIMIT,
                                             "started": started}, "rows": rows}, indent=1), encoding="utf-8")
    print(f"runs -> {RUNS}")


# ---------------------------------------------------------------- report
def verdict(row: dict, other: str) -> str:
    a, o = row["asp"]["value"], row[other]["value"]
    if a is None or o is None:
        return "no plan" if a is None else f"no {other} plan ({row[other]['status']})"
    if a == o:
        return "agree"
    if a < o:
        return "planner better"
    if other == "cpsat":
        return "gap: " + ",".join(row["gap"]) if row["gap"] else "goal mismatch"
    return f"{other} better"


def _proven(r: dict, k: str) -> bool:
    return r[k]["status"] == "OPTIMAL"


def _first_diff(r: dict, other: str) -> str:
    a, o = r["asp"]["value"], r[other]["value"]
    return next(r["order"][i] for i in range(len(a)) if a[i] != o[i])


def _derived_part1(p1: list[dict]) -> list[str]:
    both = [r for r in p1 if _proven(r, "asp") and _proven(r, "cpsat")]
    unequal = [verdict(r, "cpsat") for r in both if r["asp"]["value"] != r["cpsat"]["value"]]
    gaps = [r for r in p1 if r["gap"]]
    rule = [r for r in gaps if {"grad", "surplus"} & set(r["gap"])]
    unrep = [r for r in gaps if "unrepresentable" in r["gap"]]
    none = sorted((r["cpsat"]["seconds"] for r in p1 if r["cpsat"]["value"] is None))
    fast = [t for t in none if t < 1.0]
    better = [r for r in p1 if verdict(r, "cpsat") == "planner better"]
    pp = [r for r in p1 if _proven(r, "asp")]
    cp_only = [r for r in p1 if _proven(r, "cpsat") and not _proven(r, "asp")]
    return ["### Derived figures (part 1)", "",
            f"- Both proven: {len(both)}; equal goal values in {len(both) - len(unequal)}; the other {len(unequal)}: "
            f"gap {sum(v.startswith('gap') for v in unequal)}, planner better {unequal.count('planner better')}, "
            f"goal mismatch {unequal.count('goal mismatch')}.",
            f"- Gaps: {len(gaps)}; rejected by the graduation or surplus rule: {len(rule)}; unrepresentable: "
            f"{len(unrep)} (variants: {', '.join(sorted({r['variant'] for r in unrep})) or 'none'}).",
            f"- No CP-SAT plan: {len(none)} runs; {len(fast)} of them end within {max(fast, default=0):.2f} s, "
            f"{len(none) - len(fast)} at the time limit.",
            "- Planner better than CP-SAT: " + ("; ".join(
                f"{r['instance']} {r['variant']} (CP-SAT {r['cpsat']['status']}, first differing goal "
                f"{_first_diff(r, 'cpsat')})" for r in better) or "none") + ". Checked by `all_goals pin`.",
            f"- Planner proven: {len(pp)} of {len(p1)}, median {statistics.median(r['asp']['seconds'] for r in pp):.2f} s "
            f"when proven; CP-SAT proven: {sum(_proven(r, 'cpsat') for r in p1)}.",
            f"- CP-SAT proven, planner not: {len(cp_only)}; the planner's best plan has CP-SAT's goal values in "
            f"{sum(r['asp']['value'] == r['cpsat']['value'] for r in cp_only)}, is better in "
            f"{sum(verdict(r, 'cpsat') == 'planner better' for r in cp_only)}."]


def _derived_part2(p2: list[dict]) -> list[str]:
    both = [r for r in p2 if _proven(r, "asp") and _proven(r, "legacy")]
    rest = [r for r in p2 if r not in both]
    v = [verdict(r, "legacy") for r in rest]
    return ["### Derived figures (part 2)", "",
            f"- Both proven: {len(both)} of {len(p2)}; equal goal values in "
            f"{sum(r['asp']['value'] == r['legacy']['value'] for r in both)}.",
            f"- The other {len(rest)}: planner proven in {sum(_proven(r, 'asp') for r in rest)}, legacy proven in "
            f"{sum(_proven(r, 'legacy') for r in rest)}; planner better {v.count('planner better')}, equal "
            f"{v.count('agree')}, legacy better {v.count('legacy better')}, no plan "
            f"{sum(x.startswith('no') for x in v)}.",
            f"- Proven: planner {sum(_proven(r, 'asp') for r in p2)}, legacy {sum(_proven(r, 'legacy') for r in p2)}."]


def pin() -> None:
    """Lock the planner's plan into CP-SAT for the part-1 runs where it beats a proven CP-SAT optimum."""
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    targets = [r for r in data["rows"] if r["part"] == 1 and _proven(r, "cpsat")
               and verdict(r, "cpsat") == "planner better"]
    b = benchmark()
    L = ["# Pin check: planner plans that beat a proven CP-SAT optimum", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} from `results/all_goals_runs.json` (runs started "
         f"{data['settings']['started']}) by `python -m evaluation.solver_comparison.all_goals pin`. Do not edit by hand.",
         "", "Each planner plan is locked into CP-SAT (every course pinned to its term), CP-SAT is solved again "
         f"({TIME_LIMIT:.0f} s) and its plan is rescored by the independent scorer. If CP-SAT returns the planner's "
         "plan with the better values, CP-SAT's earlier proof of optimality was wrong.", "",
         "| Instance | Variant | CP-SAT unpinned | Planner | Pinned CP-SAT status | Same plan | Pinned value |",
         "|---|---|---|---|---|---|---|"]
    for r in targets:
        if r["variant"] == "prev":  # the previous plan came from a CP-SAT run and is not stored
            L.append(f"| {r['instance']} | prev | {r['cpsat']['status']} {r['cpsat']['value']} | "
                     f"{r['asp']['value']} | not checked | | |")
            continue
        fx, sc = b[r["instance"]]
        f, s, prev = variants(fx, sc, None)[r["variant"]]
        plan = r["asp"]["plan"]
        s2 = copy.deepcopy(s)
        s2["_requested"] = sorted(requested_courses(f, s))  # the locks below fix a plan, they ask for nothing
        s2["locked"] = [{"course_code": c, "semester_code": t} for c, t in sorted(plan.items())]
        res = solve_cpsat(f, s2, prev, TIME_LIMIT)
        got = plan_map(res) if res["semesters"] else None
        L.append(f"| {r['instance']} | {r['variant']} | {r['cpsat']['status']} {r['cpsat']['value']} | "
                 f"{r['asp']['value']} | {res['status']} | {got == plan} | {value(f, s, got, prev, True)} |")
    if not targets:
        L.append("| (none) | | | | | | |")
    RESULTS.mkdir(exist_ok=True)
    PINS.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"pins -> {PINS}")


def report() -> None:
    data = json.loads(RUNS.read_text(encoding="utf-8"))
    rows, st = data["rows"], data["settings"]
    p1 = [r for r in rows if r["part"] == 1]
    p2 = [r for r in rows if r["part"] == 2]

    def proven(r, k):
        return r[k]["status"] == "OPTIMAL"

    def summary(rs, other):
        both = [r for r in rs if proven(r, "asp") and proven(r, other)]
        counts: dict[str, int] = {}
        for r in rs:
            key = verdict(r, other).split(":")[0]
            counts[key] = counts.get(key, 0) + 1
        return [f"- Runs: {len(rs)}; planner proven optimal: {sum(proven(r, 'asp') for r in rs)}; "
                f"{other} proven optimal: {sum(proven(r, other) for r in rs)}.",
                f"- Both proven: {len(both)}, of which equal goal values: "
                f"{sum(r['asp']['value'] == r[other]['value'] for r in both)}.",
                "- Verdicts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + ".",
                f"- Invalid plans (validator): planner {sum(r['asp']['invalid'] for r in rs)}, "
                f"{other} {sum(r[other]['invalid'] for r in rs)}."]
    L = ["# ASP planner with every goal vs CP-SAT and legacy ASP", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} from `results/all_goals_runs.json` (runs started "
         f"{st['started']}) by `python -m evaluation.solver_comparison.all_goals report`. Do not edit by hand.", "",
         f"Instances: {len(instances())} (`all_goals.instances()`). One thread per solver; part 1 "
         f"{st['time_limit']:.0f} s, part 2 {st['legacy_limit']:.0f} s per run. Values: the independent scorer "
         "of `all_goals.py`, in the instance's goal order. **gap** = CP-SAT's plan scores better but a hard rule "
         "of the planner rejects it (the families are listed); **goal mismatch** = the planner accepts CP-SAT's "
         "better plan but did not return it.", "",
         "## Part 1: shared goals, planner vs CP-SAT", ""] + summary(p1, "cpsat")
    L += ["", "| Variant | Runs | Agree | Planner better | Gap | Goal mismatch | No CP-SAT plan | Planner proven |",
          "|---|---|---|---|---|---|---|---|"]
    for var in VARIANTS:
        rs = [r for r in p1 if r["variant"] == var]
        vs = [verdict(r, "cpsat") for r in rs]
        L.append(f"| {var} | {len(rs)} | {vs.count('agree')} | {vs.count('planner better')} | "
                 f"{sum(v.startswith('gap') for v in vs)} | {vs.count('goal mismatch')} | "
                 f"{sum(v.startswith('no cpsat') for v in vs)} | {sum(proven(r, 'asp') for r in rs)} |")
    L += ["", "| Instance | Variant | Order | Planner | CP-SAT | Verdict |", "|---|---|---|---|---|---|"]
    for r in p1:
        L.append(f"| {r['instance']} | {r['variant']} | {'>'.join(r['order'])} | {r['asp']['status']} {r['asp']['seconds']:.1f}s "
                 f"{r['asp']['value']} | {r['cpsat']['status']} {r['cpsat']['seconds']:.1f}s {r['cpsat']['value']} | "
                 f"{verdict(r, 'cpsat')} |")
    L += [""] + _derived_part1(p1)
    L += ["", "## Part 2: all goals (with RT, FEE, LO, TA), planner vs legacy ASP", ""] + summary(p2, "legacy")
    L += ["", "| Instance | Order | Planner | Legacy | Verdict |", "|---|---|---|---|---|"]
    for r in p2:
        L.append(f"| {r['instance']} | {'>'.join(r['order'])} | {r['asp']['status']} {r['asp']['seconds']:.1f}s "
                 f"{r['asp']['value']} | {r['legacy']['status']} {r['legacy']['seconds']:.1f}s {r['legacy']['value']} | "
                 f"{verdict(r, 'legacy')} |")
    L += [""] + _derived_part2(p2)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report -> {REPORT}")


if __name__ == "__main__":
    {"run": run, "report": report, "pin": pin}[sys.argv[1] if len(sys.argv) > 1 else "report"]()
