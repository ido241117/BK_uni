"""Build the frozen test set of partial student records (Part B of docs/test-case-construction-plan.md).

    cd pipeline
    python -m evaluation.solver_vs_llm.build --pool main          # synthetic/data/main (200 students)

Steps (README.md beside this file; the records come from synthetic steps 1-2):

3  State pool    every cut of every record after k = 1..7 finished main semesters, while the student
                 is still enrolled, labelled with its natural factors (factors.py)
4  Combinations  ``N_COMBOS`` factor combinations, seeded, no repeats, pairwise coverage first
5  Cases         per combination a matching state (each student once), then the set factors:
                 load -> ``max_credits``, interests -> ``interests``
6  Solve, filter CP-SAT and the optimized ASP encoding, goals S11, S1, S2, one thread, ``TIME_LIMIT``;
                 every course, including the internship, follows the same offering and summer opt-in rules;
                 kept if a solver returns a plan and the validator accepts every returned plan; the
                 reference is the better plan (proven or not); both proven -> their optima must agree
7  Bind          horizon exact / plus1 -> ``graduate_by`` = the solver's graduation term / one main
                 semester later; re-solve and re-filter
8  Features      remaining required courses, minimum terms (S1), remaining credits, solve times
9  Tiers, sets   tertiles of remaining required courses; ``PER_TIER`` per tier for test, ``DEV`` for
                 development (spread over tiers), disjoint, duplicates removed
10 Infeasible    ``N_INFEASIBLE`` unused kept cases, one mutation each (deadline before the minimum,
                 load cap too low, a required course not offered up to the deadline), confirmed by
                 both solvers
11 Review/freeze ``frozen/testset.json`` (settings, seeds, versions, every case with its planner input,
                 solver results, features and prompt); ``frozen/review.md`` (22 records to check by hand)

Every discard is logged with its reason. A solver disagreement is an encoding bug to look at.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from evaluation.goals import STUDY_GOALS
from evaluation.solver_vs_llm.factors import LOAD_CREDITS, combinations, fails_level, progress_level
from evaluation.solver_vs_llm.prompt import render

PIPELINE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "frozen"
SEED = 2026
N_COMBOS = 120
PER_TIER, DEV, N_INFEASIBLE = 20, 10, 10
TIME_LIMIT = 30.0
MAX_K = 7
TIERS = ("low", "medium", "high")
MUTATIONS = ("deadline_before_minimum", "load_cap_too_low", "course_not_offered")


# --- step 3: state pool -----------------------------------------------------------

def state_pool(cur, students, sems: pd.DataFrame, tx: pd.DataFrame) -> pd.DataFrame:
    from synthetic.cases import cut_state, main_rows, skip_after
    rows = []
    tx_by = {sid: g for sid, g in tx.groupby("student")}
    for s in students:
        g = sems[sems["student"] == s.id]
        mains = main_rows(cur, g)
        t = tx_by.get(s.id, tx.iloc[0:0])
        for k in range(1, MAX_K + 1):
            if len(mains) < k:
                break
            current = mains["semester"].iloc[k - 1]
            if g["semester"].max() <= current:              # left the program (or graduated) by then
                break
            st = cut_state(cur, t, g, current)
            failed = [c for c in st["failed"].split("|") if c]
            moved = t[(t["semester"] <= current) & t["transfer"].astype(bool)]
            rows.append({"student": s.id, "k": k, "current": current,
                         "skip": "|".join(skip_after(cur, g, current)),
                         "passed": st["passed"], "failed": st["failed"],
                         "transferred": "|".join(sorted(moved["course"])),
                         "progress": progress_level(k), "fails": fails_level(len(failed)),
                         "transfer": "english" if len(moved) else "none"})
    return pd.DataFrame(rows)


# --- steps 5-7: cases, solving, binding ---------------------------------------------

def scenario_of(cur, student, row: dict, combo: dict, graduate_by: str | None = None,
                max_credits: int | None = None, not_offered=()) -> tuple[dict, dict]:
    from synthetic.cases import split, state_input
    load = LOAD_CREDITS.get(combo["load"], student.preferred_load[1])
    fx, sc = state_input(cur, student, split(row["passed"]), split(row["failed"]), row["current"],
                         split(row["skip"]), max_credits if max_credits is not None else load)
    if combo["interests"] == "none":
        sc.pop("interests", None)
    if graduate_by:
        sc["graduate_by"] = graduate_by
    if not_offered:
        sc["not_offered"] = [{"course_code": c, "semester_code": t} for c, t in not_offered]
    return fx, sc


def graduation_term(fx: dict, res: dict) -> str:
    """Read the solver term directly, or map the named S1 position to the plan horizon."""
    r = res[res.get("reference", "cpsat")]
    if term := r.get("graduation_semester"):
        return term
    s1_position = STUDY_GOALS.index("S1")
    from planner.model.facts import plan_semesters
    from planner.model.normalize import normalize
    if s1_position >= len(r["value"]):
        raise ValueError(f"result has no S1 goal at position {s1_position}: {r}")
    return plan_semesters(normalize(fx))[r["value"][s1_position] - 1]


def next_main(cur, term: str) -> str | None:
    later = [s for s in cur.semesters if s > term and not cur.is_summer(s)]
    return later[0] if later else None


def features(cur, student, row: dict, fx: dict, res: dict) -> dict:
    from planner.model.normalize import normalize
    nfx = normalize(fx)
    passed = set(row["passed"].split("|")) - {""}
    required = {c for g in nfx["course_groups"] if g["kind"] == "required" and not g.get("_free_slots")
                for c in g["members"]}
    credits = {c["code"]: c["credits"] for c in nfx["courses"]}
    earned = sum(credits.get(c, 0) for c in passed)
    return {"remaining_required": len(required - passed),
            "remaining_credits": max(0, nfx.get("_total_credits", 128) - earned),
            "min_terms": res[res["reference"]]["value"][STUDY_GOALS.index("S1")],
            "graduation_term": graduation_term(fx, res), "reference": res["reference"], "proven": res["proven"],
            "seconds_cpsat": res["cpsat"]["seconds"], "seconds_opt": res["opt"]["seconds"]}


# --- step 10: infeasible mutations ---------------------------------------------------

def mutate(cur, student, case: dict, kind: str, solve_both, verdict) -> dict | None:
    """Mutated scenario of a kept case that both solvers prove infeasible, or None."""
    from planner.model.facts import plan_semesters
    from planner.model.normalize import normalize
    row, combo = case["state"], case["factors"]
    g = case["features"]["graduation_term"]
    fx0, _ = scenario_of(cur, student, row, combo)
    terms = plan_semesters(normalize(fx0))
    tries: list[dict] = []
    if kind == "deadline_before_minimum":
        i = terms.index(g)
        if i >= 1:
            tries.append({"graduate_by": terms[i - 1]})
    elif kind == "load_cap_too_low":
        cap = case["scenario"].get("max_credits") or 25
        tries += [{"graduate_by": g, "max_credits": m} for m in range(cap - 2, 5, -2)]
    elif kind == "course_not_offered":
        nfx = normalize(fx0)
        passed = set(row["passed"].split("|")) - {""}
        required = sorted({c for gr in nfx["course_groups"] if gr["kind"] == "required" and not gr.get("_free_slots")
                           for c in gr["members"]} - passed)
        upto = [t for t in terms if t <= g]
        tries += [{"graduate_by": g, "not_offered": [(c, t) for t in upto]} for c in required[:3]]
    for change in tries:
        fx, sc = scenario_of(cur, student, row, combo, change.get("graduate_by"), change.get("max_credits"),
                             change.get("not_offered", ()))
        res = solve_both(fx, sc)
        if verdict(res).startswith("infeasible"):
            return {"mutation": kind, "change": {k: v for k, v in change.items()}, "scenario": sc,
                    "fixture_state": row, "result": res}
    return None


# --- solve and filter (moved here from the deleted evaluation/benchmark/build.py) ---------------

def solve_both(fx: dict, sc: dict, time_limit: float) -> dict:
    """Solve one planner input with CP-SAT and the optimized ASP under the same summer rules."""
    from evaluation.asp_speed_study.engines import plan_rows, solve, study_input
    from evaluation.goals import study_goals
    from evaluation.validate import validate_plan
    from planner.model.report import objective
    from planner.model.result import plan_map
    from planner.solvers.cpsat import solve_cpsat
    out = {}
    with study_goals():
        t0 = time.perf_counter()
        r = solve_cpsat(fx, sc, time_limit=time_limit)
        out["cpsat"] = {"status": r["status"], "seconds": round(time.perf_counter() - t0, 3),
                        "value": list(objective(fx, sc, plan_map(r))) if r["semesters"] else None,
                        "invalid": validate_plan(fx, sc, r["semesters"]) if r["semesters"] else []}
    t0 = time.perf_counter()
    facts, ctx = study_input(fx, sc)
    run = solve("opt", facts, ctx, time_limit=time_limit)
    rows = plan_rows(run, ctx)
    with study_goals():
        out["opt"] = {"status": run["status"], "seconds": round(time.perf_counter() - t0, 3),
                      "value": list(objective(ctx["fixture"], sc, {c: x["semester_code"] for x in rows
                                                                    for c in x["courses"]}))
                      if run["plan"] is not None else None,
                      "invalid": validate_plan(ctx["fixture"], sc, rows) if run["plan"] is not None else []}
    return out


def verdict(res: dict) -> str:
    """Keep a case with at least one plan, all returned plans valid; unproven plans are kept.

    On "kept", sets ``res["reference"]`` (the solver whose plan has the smaller goal vector) and
    ``res["proven"]`` (whether that solver proved it optimal)."""
    c, o = res["cpsat"], res["opt"]
    if c["status"] == "UNSAT" and o["status"] == "UNSAT":
        return "infeasible (both prove no plan)"
    if "UNSAT" in (c["status"], o["status"]) and (c["value"] or o["value"]):
        return f"solvers disagree (CP-SAT {c['status']}, optimized ASP {o['status']})"
    if c["value"] is None and o["value"] is None:
        return f"no plan within the time limit (CP-SAT {c['status']}, optimized ASP {o['status']})"
    if c["invalid"] or o["invalid"]:
        return "plan rejected by the validator"
    if c["status"] == o["status"] == "OPTIMAL" and c["value"] != o["value"]:
        return f"solvers disagree (CP-SAT {c['value']}, optimized ASP {o['value']})"
    have = [k for k in ("cpsat", "opt") if res[k]["value"] is not None]
    res["reference"] = min(have, key=lambda k: (res[k]["value"], res[k]["status"] != "OPTIMAL"))
    res["proven"] = res[res["reference"]]["status"] == "OPTIMAL"
    return "kept"


# --- driver -----------------------------------------------------------------------

def build(pool: str) -> dict:
    from synthetic.curriculum import Curriculum
    from synthetic.run import DATA, load_pool, make_students, read_records
    t0 = time.perf_counter()
    path = DATA / pool
    cfg, n, pool_seed = load_pool(path)
    cur = Curriculum(cfg)
    students = make_students(cfg, n, pool_seed, cur)
    by_id = {s.id: s for s in students}
    _, sems, tx = read_records(path)
    # offered in summer and allowed there (projects never go in summer, docs/CONSTRAINTS.md 1.2)
    summer_ok = {c["id"] for c in json.loads((PIPELINE / cfg["run"]["curriculum"]).read_text(encoding="utf-8"))["courses"]
                 if 3 in (c.get("offered_terms") or [1, 2, 3]) and 3 in (c.get("allowed_terms") or [1, 2, 3])}

    def solve_both_(fx, sc):
        return solve_both(fx, sc, TIME_LIMIT)
    states = state_pool(cur, students, sems, tx)
    print(f"step 3: {len(states)} states from {n} students", flush=True)
    print(states.groupby(["progress", "fails"]).size().unstack(fill_value=0).to_string(), flush=True)

    combos = combinations(N_COMBOS, SEED)
    rng = np.random.default_rng([SEED, 1])
    used, cases, discarded = set(), [], []
    for i, combo in enumerate(combos):
        match = states[(states["progress"] == combo["progress"]) & (states["fails"] == combo["fails"])
                       & (states["transfer"] == combo["transfer"]) & ~states["student"].isin(used)]
        if match.empty:
            discarded.append({"combo": combo, "reason": "no matching state with an unused student"})
            continue
        row = match.iloc[int(rng.integers(len(match)))].to_dict()
        st = by_id[row["student"]]
        used.add(row["student"])
        fx, sc = scenario_of(cur, st, row, combo)
        res = solve_both_(fx, sc)
        why = verdict(res)
        if why != "kept":
            discarded.append({"combo": combo, "student": row["student"], "k": row["k"], "reason": why,
                              "result": res})
            continue
        feats = features(cur, st, row, fx, res)
        if combo["horizon"] != "none":
            g = feats["graduation_term"]
            deadline = g if combo["horizon"] == "exact" else next_main(cur, g)
            fx, sc = scenario_of(cur, st, row, combo, deadline)
            res = solve_both_(fx, sc)
            why = verdict(res)
            if why != "kept":
                discarded.append({"combo": combo, "student": row["student"], "k": row["k"],
                                  "reason": f"after binding: {why}", "result": res})
                continue
            feats.update(seconds_cpsat=res["cpsat"]["seconds"], seconds_opt=res["opt"]["seconds"])
        cases.append({"id": f"s{row['student']:03d}-k{row['k']}", "factors": combo, "state": row,
                      "scenario": sc, "result": res, "features": feats})
        if (i + 1) % 10 == 0:
            print(f"  {i + 1}/{len(combos)} combinations ({time.perf_counter() - t0:.0f} s)", flush=True)

    # step 9: tiers and sets
    seen, unique = set(), []
    for c in cases:
        key = json.dumps([c["state"]["passed"], c["state"]["failed"], c["state"]["current"],
                          c["state"]["skip"], c["scenario"]], sort_keys=True)
        if key in seen:
            discarded.append({"combo": c["factors"], "student": c["state"]["student"], "reason": "duplicate"})
            continue
        seen.add(key)
        unique.append(c)
    rem = np.array([c["features"]["remaining_required"] for c in unique])
    cuts = np.quantile(rem, [1 / 3, 2 / 3]) if len(rem) else [0, 0]
    for c in unique:
        r = c["features"]["remaining_required"]
        c["tier"] = TIERS[int(r > cuts[0]) + int(r > cuts[1])]
    order = rng.permutation(len(unique))
    by_tier = {t: [unique[i] for i in order if unique[i]["tier"] == t] for t in TIERS}
    for t in TIERS:
        for c in by_tier[t][:PER_TIER]:
            c["split"] = "test"
    spare = [c for t in TIERS for c in by_tier[t][PER_TIER:]]
    spare.sort(key=lambda c: TIERS.index(c["tier"]))
    for j, c in enumerate([spare[i] for i in range(0, len(spare), max(1, len(spare) // DEV))][:DEV]):
        c["split"] = "dev"
    shortfall = {t: max(0, PER_TIER - len(by_tier[t])) for t in TIERS}

    # step 10: infeasible cases from kept, unused ones
    infeasible = []
    unused = [c for c in unique if "split" not in c]
    for c in unused:
        if len(infeasible) >= N_INFEASIBLE:
            break
        kind = MUTATIONS[len(infeasible) % len(MUTATIONS)]
        m = mutate(cur, by_id[c["state"]["student"]], c, kind, solve_both_, verdict)
        if m:
            c["split"] = "infeasible"
            infeasible.append({"id": f"{c['id']}-{kind}", "source": c["id"], "tier": c["tier"],
                               "factors": c["factors"], **m})

    def prompt_of(st_row, sc):
        st = by_id[st_row["student"]]
        fx, _ = scenario_of(cur, st, st_row, {"load": "preferred", "interests": "stated"})
        return render(fx, sc, [x for x in st_row["transferred"].split("|") if x], summer_ok)

    final = [c for c in unique if c.get("split") in ("test", "dev")]
    for c in final:
        c["prompt"] = prompt_of(c["state"], c["scenario"])
    for m in infeasible:
        m["prompt"] = prompt_of(m["fixture_state"], m["scenario"])
    import clingo
    import ortools
    return {
        "settings": {"pool": pool, "pool_n": n, "pool_seed": pool_seed, "seed": SEED, "n_combos": N_COMBOS,
                     "per_tier": PER_TIER, "dev": DEV, "n_infeasible": N_INFEASIBLE, "time_limit": TIME_LIMIT,
                     "goals": list(STUDY_GOALS), "solvers": {"cpsat": f"ortools {ortools.__version__}",
                                                              "opt": f"clingo {clingo.__version__}"},
                     "tier_cuts_remaining_required": [float(x) for x in cuts],
                     "synthetic_config_sha256": hashlib.sha256((path / "pool.json").read_bytes()).hexdigest()[:16],
                     "built": f"{datetime.now():%Y-%m-%d %H:%M}", "seconds": round(time.perf_counter() - t0)},
        "summary": {"states": len(states), "combinations": len(combos), "kept": len(unique),
                    "discarded": len(discarded), "tier_shortfall": shortfall,
                    "split": {s: sum(c.get("split") == s for c in unique) for s in ("test", "dev", "infeasible")}},
        "cases": final,
        "infeasible": infeasible,
        "discarded": discarded,
    }


def review_sheet(data: dict) -> str:
    """22 records (4 per tier from test, all infeasible) with the B10 checklist."""
    out = ["# Test set: plausibility review (Part B step B10)", "",
           "Check each record against the documentation: could a real HCMUT CS K2023 student have "
           "this record and these settings? Fix the generator, not the record, then rebuild.", "",
           "| Case | Split | Tier | k | Factors | Passed (n) | Failed | Deadline | Max credits | Plausible? | Note |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    picks = []
    for t in TIERS:
        picks += [c for c in data["cases"] if c["split"] == "test" and c["tier"] == t][:4]
    for c in picks:
        s, sc = c["state"], c["scenario"]
        out.append(f"| {c['id']} | test | {c['tier']} | {s['k']} | "
                   f"{', '.join(f'{k}={v}' for k, v in c['factors'].items())} | "
                   f"{len([x for x in s['passed'].split('|') if x])} | {s['failed'] or '-'} | "
                   f"{sc.get('graduate_by', '-')} | {sc.get('max_credits', '-')} | | |")
    for m in data["infeasible"]:
        s, sc = m["fixture_state"], m["scenario"]
        out.append(f"| {m['id']} | infeasible | {m['tier']} | {s['k']} | mutation={m['mutation']} | "
                   f"{len([x for x in s['passed'].split('|') if x])} | {s['failed'] or '-'} | "
                   f"{sc.get('graduate_by', '-')} | {sc.get('max_credits', '-')} | | |")
    return "\n".join(out) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True, help="folder under synthetic/data/")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    data = build(args.pool)
    OUT.mkdir(exist_ok=True)
    (OUT / "testset.json").write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    (OUT / "review.md").write_text(review_sheet(data), encoding="utf-8")
    print(json.dumps(data["summary"], indent=1))
    from collections import Counter
    print("discards:", dict(Counter(d["reason"].split(" (")[0] for d in data["discarded"])))
    print(f"-> {OUT / 'testset.json'}, {OUT / 'review.md'}")


if __name__ == "__main__":
    main()
