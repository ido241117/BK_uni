"""Explanation and repair on full-size infeasible inputs: the ASP planner's modes against the CLI's CP-SAT heuristic.

    cd pipeline
    python -m evaluation.solver_comparison.explain_compare run [--ids ID ...]
    python -m evaluation.solver_comparison.explain_compare run-branch   # the CP-SAT heuristic on the branch solver
    python -m evaluation.solver_comparison.explain_compare report      # -> results/explain_compare.md

Two methods, run on the same inputs:

* ASP: the repair and explain modes of ``planner/solvers/asp/asp/planner.lp`` through
  ``evaluation.mode_cases.engine_modes.EngineModes`` (repairs = minimal sets of the student's decisions
  to give up, explanations = minimal unsatisfiable sets of constraint instances), with the settings of
  ``benchmark.py run modes`` (K, MODE_LIMIT, CHECK_LIMIT).
* CP-SAT heuristic: ``planner.cli._explain_unsat`` as the CLI runs it after an UNSAT answer, with the
  CLI's default time limit (``evaluation/mode_cases/cpsat_repair.py``). ``run-branch`` runs the same heuristic on the CP-SAT solver of
  branch ``cp_sat_solver`` (comparison only).

Inputs: family C of the frozen instance set (20 inputs, no plan by construction), with its construction
labels as ground truth. Goals: ``study_goals`` for both. Whether the answers are right is tested on the
small mode cases (``python -m evaluation.mode_cases.run_cases``).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
OUT = RESULTS / "explain_compare.jsonl"
OUT_BRANCH = RESULTS / "explain_compare_branch.jsonl"
REPORT = RESULTS / "explain_compare.md"
K, MODE_LIMIT, CHECK_LIMIT = 3, 60.0, 5.0          # as benchmark.py run modes
WORKERS = 4

def flat(key) -> list:
    """A reference / engine key -> a JSON list: ("pin", ("B", "261")) -> ["pin", "B", "261"]."""
    fam, k = key
    return [fam, *k] if isinstance(k, tuple) else [fam, k]


# --- one input -----------------------------------------------------------------------------

def family_c() -> dict:
    from evaluation.instance_set import load
    return {i.id: i for i in load() if i.family == "C"}


def run_one(iid: str) -> dict:
    import copy
    from evaluation.goals import study_goals
    from evaluation.mode_cases.engine_modes import EngineModes
    inst = family_c()[iid]
    fx, sc = inst.fixture, inst.scenario
    rec = {"kind": "C", "id": iid, "labels": inst.labels}
    with study_goals():
        # --- ASP planner modes
        t0 = time.perf_counter()
        em = EngineModes(copy.deepcopy(fx), copy.deepcopy(sc))
        reps = em.repairs(K, time_limit=MODE_LIMIT)
        rec["asp_repair"] = {"found": [sorted(map(flat, r)) for r in reps],
                             "status": em.planner.repair_status, "seconds": round(time.perf_counter() - t0, 3)}
        t0 = time.perf_counter()
        em = EngineModes(copy.deepcopy(fx), copy.deepcopy(sc))
        found = em.planner.explanations(K, check_limit=CHECK_LIMIT, time_limit=MODE_LIMIT)
        rec["asp_explain"] = {"found": [sorted(map(flat, em._keys(m))) for m in found],
                              "status": em.planner.explain_status, "seconds": round(time.perf_counter() - t0, 3)}
        rec["cpsat_heuristic"] = heuristic(fx, sc, "CP-SAT")
    return rec


def heuristic(fx: dict, sc: dict, solver: str) -> dict:
    """The CLI's routine: only after an UNSAT answer. Call under ``study_goals``."""
    import copy
    from evaluation.mode_cases.cpsat_repair import CLI_LIMIT, SOLVERS, cpsat
    solve = SOLVERS[solver]
    t0 = time.perf_counter()
    first = solve(copy.deepcopy(fx), copy.deepcopy(sc), None, CLI_LIMIT)
    h = {"status": first["status"], "solve_s": round(time.perf_counter() - t0, 3)}
    if first["status"] == "UNSAT":
        from planner import cli
        calls = {"n": 0}

        def counted(*a, **kw):
            calls["n"] += 1
            return solve(*a, **kw)
        t0 = time.perf_counter()
        answer = cpsat(fx, sc, counted)
        h["seconds"] = round(time.perf_counter() - t0, 3)
        h["calls"] = calls["n"]
        h["knobs"] = [f["kind"] for f, _ in cli._knobs(fx, sc)]
        h["fixes"] = [{"kind": f["kind"], "breaks": f.get("breaks", [])} for f in answer["fixes"]]
        h["blocking"] = answer["blocking"]
    return h


def run_branch_one(iid: str) -> dict:
    from evaluation.goals import study_goals
    inst = family_c()[iid]
    with study_goals():
        return {"kind": "C", "id": iid, "labels": inst.labels,
                "cpsat_heuristic": heuristic(inst.fixture, inst.scenario, "CP-SAT branch")}


def run_branch() -> None:
    import multiprocessing as mp
    with ProcessPoolExecutor(WORKERS, mp_context=mp.get_context("spawn")) as ex:
        recs = list(ex.map(run_branch_one, family_c()))
    OUT_BRANCH.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    print(f"{len(recs)} inputs -> {OUT_BRANCH}")


def branch_lines(ours: list[dict]) -> list[str]:
    """The heuristic on the branch solver against the heuristic on CP-SAT, input by input."""
    import statistics
    if not OUT_BRANCH.exists():
        return []
    recs = [json.loads(x) for x in OUT_BRANCH.read_text(encoding="utf-8").splitlines()]
    kinds = lambda r: [f["kind"] for f in r["cpsat_heuristic"].get("fixes", [])]
    mine = {r["id"]: r for r in ours}
    differ = [r["id"] for r in recs if kinds(r) != kinds(mine[r["id"]])]
    causes = [(c, bool(set(kinds(r)) & cause_keys(c)["fix"])) for r in recs
              for c in (r["labels"]["causes"] if r["labels"]["cause"] == "two_causes" else [r["labels"]])]
    by = {name: f"{sum(n for c, n in causes if c['cause'] == name)} of {sum(c['cause'] == name for c, _ in causes)}"
          for name in dict.fromkeys(c["cause"] for c, _ in causes)}
    s = [r["cpsat_heuristic"].get("seconds", 0.0) for r in recs]
    calls = [r["cpsat_heuristic"].get("calls", 0) for r in recs]
    return ["## The CP-SAT heuristic on the branch solver", "",
            f"Inputs: {len(recs)}; proven without a plan: {sum(r['cpsat_heuristic']['status'] == 'UNSAT' for r in recs)}. "
            f"Causes named: {sum(n for _, n in causes)} of {len(causes)} "
            f"({'; '.join(f'{k} {v}' for k, v in by.items())}). At least one fix on {sum(bool(kinds(r)) for r in recs)}; "
            f"a rule group named on {sum(bool(r['cpsat_heuristic'].get('blocking')) for r in recs)}.",
            f"Solver calls per input {min(calls)} to {max(calls)}; median seconds {statistics.median(s):.1f} (max {max(s):.1f}).",
            f"Inputs where its fixes differ from those on CP-SAT: {len(differ)}",
            *[f"- {i}: branch {kinds(next(r for r in recs if r['id'] == i))}, CP-SAT {kinds(mine[i])}" for i in differ], ""]


# --- run ---------------------------------------------------------------------------------

def run(ids: list[str] | None) -> None:
    import multiprocessing as mp
    RESULTS.mkdir(exist_ok=True)
    done = set()
    if OUT.exists():
        done = {r["id"] for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines()) if "id" in r}
    jobs = [j for j in family_c() if j not in done and (not ids or j in ids)]
    print(f"{len(jobs)} inputs to run ({len(done)} already done), {WORKERS} workers", flush=True)
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"run_header": {"started": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                           "workers": WORKERS, "mode_limit": MODE_LIMIT,
                                           "k": K}}) + "\n")
        with ProcessPoolExecutor(WORKERS, mp_context=mp.get_context("spawn")) as ex:
            futs = {ex.submit(run_one, j): j for j in jobs}
            for fut in as_completed(futs):
                rec = fut.result()
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                h = rec["cpsat_heuristic"]
                print(f"{rec['id']}: ASP {len(rec['asp_repair']['found'])} repairs "
                      f"{rec['asp_repair']['seconds']} s, {len(rec['asp_explain']['found'])} explanations "
                      f"{rec['asp_explain']['seconds']} s | CP-SAT {h['status']}, "
                      f"{len(h.get('fixes', []))} fixes, blocking {h.get('blocking')}, "
                      f"{h.get('calls')} calls {h.get('seconds')} s", flush=True)


# --- scoring -----------------------------------------------------------------------------

def cause_keys(c: dict) -> dict:
    """What names the constructed cause, per method: (CLI fix kinds, planner family keys)."""
    cause = c["cause"]
    if cause == "deadline_before_minimum":
        return {"fix": {"remove_graduate_by"}, "asp": set()}            # the deadline is the horizon: no family
    if cause == "load_cap_too_low":
        return {"fix": {"remove_max_credits"}, "asp": {("cap",)}}
    if cause == "course_not_offered":
        return {"fix": {"remove_not_offered"}, "asp": {("m1", c["course"])}}
    if cause == "pin_before_prerequisite":
        return {"fix": {"unpin"}, "asp": {("pin", c["course"], c["term"]), ("m3", c["course"], c["prerequisite"])}}
    raise ValueError(cause)


def _names(keys, wanted: set) -> bool:
    return any(tuple(k) in wanted or (tuple(k[:1]) in wanted) for k in keys)


def score_c(rec: dict) -> dict:
    lab = rec["labels"]
    causes = lab["causes"] if lab["cause"] == "two_causes" else [lab]
    h = rec["cpsat_heuristic"]
    fix_kinds = {f["kind"] for f in h.get("fixes", [])}
    asp_keys = [k for r in rec["asp_repair"]["found"] for k in r] + [k for m in rec["asp_explain"]["found"] for k in m]
    per = []
    for c in causes:
        want = cause_keys(c)
        per.append({"cause": c["cause"], "h_names": bool(fix_kinds & want["fix"]),
                    "asp_names": _names(asp_keys, want["asp"]) if want["asp"] else None})
    return {"causes": per, "h_fixes": len(h.get("fixes", [])), "h_blocking": h.get("blocking", []),
            "asp_repairs": len(rec["asp_repair"]["found"]), "asp_explanations": len(rec["asp_explain"]["found"]),
            "asp_repair_complete": rec["asp_repair"]["status"].get("complete"),
            "asp_explain_complete": rec["asp_explain"]["status"].get("complete")}


def report() -> None:
    import statistics
    rows = [r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines()) if r.get("kind") == "C"]
    latest = {r["id"]: r for r in rows}
    L = ["# Explanation and repair on family C: ASP planner modes vs the CLI's CP-SAT heuristic", "",
         "Generated by `python -m evaluation.solver_comparison.explain_compare report` from `explain_compare.jsonl`.",
         f"ASP: K={K} answers per mode, {MODE_LIMIT:.0f} s per mode, "
         f"{CHECK_LIMIT:.0f} s per explain check. CP-SAT heuristic: `planner.cli._explain_unsat`, "
         "30 s per CP-SAT call (CLI default). Goals: study goals.", ""]
    cc = [r for _, r in sorted(latest.items())]
    if cc:
        L += ["## Family C (construction labels)", "",
              "| Instance | Cause(s) | CP-SAT fixes (kinds) | CP-SAT blocking | CP-SAT names cause | CP-SAT calls | "
              "CP-SAT s | ASP repairs | ASP explanations | ASP complete (repair/explain) | ASP names cause | ASP s |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        agg = {}
        for r in cc:
            s, h = score_c(r), r["cpsat_heuristic"]
            kinds = sorted({f["kind"] for f in h.get("fixes", [])})
            asp_s = r["asp_repair"]["seconds"] + r["asp_explain"]["seconds"]
            for c in s["causes"]:
                a = agg.setdefault(c["cause"], {"n": 0, "h": 0, "asp": 0, "asp_na": 0})
                a["n"] += 1
                a["h"] += c["h_names"]
                if c["asp_names"] is None:
                    a["asp_na"] += 1
                else:
                    a["asp"] += c["asp_names"]
            L.append(f"| {r['id']} | {', '.join(c['cause'] for c in s['causes'])} | "
                     f"{len(kinds) and ', '.join(kinds) or '-'} ({s['h_fixes']}) | {len(s['h_blocking'])} | "
                     f"{', '.join('yes' if c['h_names'] else 'no' for c in s['causes'])} | {h.get('calls')} | "
                     f"{h.get('seconds')} | {s['asp_repairs']} | {s['asp_explanations']} | "
                     f"{s['asp_repair_complete']}/{s['asp_explain_complete']} | "
                     f"{', '.join('n/a' if c['asp_names'] is None else 'yes' if c['asp_names'] else 'no' for c in s['causes'])} | "
                     f"{asp_s:.1f} |")
        L += ["", "### Causes named, by cause", "", "| Cause | Inputs | CP-SAT heuristic | ASP planner | ASP: no family |",
              "|---|---|---|---|---|"]
        for cause, a in agg.items():
            L.append(f"| {cause} | {a['n']} | {a['h']} | {a['asp']} | {a['asp_na']} |")
        sc = [score_c(r) for r in cc]
        causes = [c for x in sc for c in x["causes"]]
        rep_done = [x for x in sc if x["asp_repair_complete"]]
        L += ["", f"Totals: {len(cc)} inputs, {len(causes)} constructed causes. Causes named: CP-SAT heuristic "
                  f"{sum(c['h_names'] for c in causes)} of {len(causes)}; ASP planner "
                  f"{sum(bool(c['asp_names']) for c in causes)} of {sum(c['asp_names'] is not None for c in causes)} "
                  f"that have a planner family. ASP repair: some repair on {sum(x['asp_repairs'] > 0 for x in sc)} inputs; "
                  f"search complete on {len(rep_done)} (of them with no repair {sum(x['asp_repairs'] == 0 for x in rep_done)}), "
                  f"stopped at the limit on {len(sc) - len(rep_done)}. ASP explain: complete on "
                  f"{sum(bool(x['asp_explain_complete']) for x in sc)}, at least one explanation on "
                  f"{sum(x['asp_explanations'] > 0 for x in sc)}. CP-SAT heuristic: at least one fix on "
                  f"{sum(x['h_fixes'] > 0 for x in sc)}; CP-SAT calls per input "
                  f"{min(r['cpsat_heuristic']['calls'] for r in cc)} to {max(r['cpsat_heuristic']['calls'] for r in cc)}."]
        hs = [r["cpsat_heuristic"]["seconds"] for r in cc if r["cpsat_heuristic"].get("seconds") is not None]
        asps = [r["asp_repair"]["seconds"] + r["asp_explain"]["seconds"] for r in cc]
        L += ["", f"Median seconds: CP-SAT heuristic {statistics.median(hs):.1f} (max {max(hs):.1f}); "
                  f"ASP repair + explain {statistics.median(asps):.1f} (max {max(asps):.1f}). "
                  f"Inputs where CP-SAT returned no fix and no blocking group: "
                  f"{sum(1 for r in cc if not r['cpsat_heuristic'].get('fixes') and not r['cpsat_heuristic'].get('blocking'))}; "
                  f"ASP returned no repair: {sum(1 for r in cc if not r['asp_repair']['found'])}, "
                  f"no explanation: {sum(1 for r in cc if not r['asp_explain']['found'])}.", ""]
    L += branch_lines(cc)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "run-branch", "report"))
    ap.add_argument("--ids", nargs="*")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.ids)
    elif a.cmd == "run-branch":
        run_branch()
    else:
        report()


if __name__ == "__main__":
    main()
