"""Explanation and repair on infeasible inputs: the ASP planner's modes against the CLI's CP-SAT heuristic.

    cd pipeline
    python -m evaluation.solver_comparison.explain_compare run [--only mode|C] [--ids ID ...]
    python -m evaluation.solver_comparison.explain_compare report      # -> results/explain_compare.md

Two methods, run on the same inputs:

* ASP: the repair and explain modes of ``planner/solvers/asp/asp/planner.lp`` through
  ``evaluation.mode_cases.engine_modes.EngineModes`` (repairs = minimal sets of the student's decisions
  to give up, explanations = minimal unsatisfiable sets of constraint instances), with the settings of
  ``benchmark.py run modes`` (K, MODE_LIMIT, CHECK_LIMIT).
* CP-SAT heuristic: ``planner.cli._explain_unsat`` as the CLI runs it after an UNSAT answer, with the
  CLI's default time limit. It drops the student's choices one at a time (``_knobs``) and keeps each
  choice whose removal gives a plan; if none does, it relaxes three groups of school constraints one at
  a time (``_blocking_rules``). Its fixes are translated into the planner's family keys where the
  planner has a family for them (``FIX_KEYS``); the others are kept under their own name.

Inputs: the mode cases (``mode_cases/cases``) that have no plan, with the brute-force reference
(``mode_cases/reference.py``) as ground truth; and family C of the frozen instance set (20 inputs, no
plan by construction), with its construction labels as ground truth. Goals: ``study_goals`` for both.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import tomllib
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
OUT = RESULTS / "explain_compare.jsonl"
REPORT = RESULTS / "explain_compare.md"
CASES = Path(__file__).resolve().parents[1] / "mode_cases" / "cases"
K, MODE_LIMIT, CHECK_LIMIT = 3, 60.0, 5.0          # as benchmark.py run modes
CASE_K = 50                                       # mode cases: every answer (as test_modes_cases)
CLI_LIMIT = 30.0                                  # planner/cli.py --time-limit default
WORKERS = 4

# Blocking-rule labels of planner.cli._blocking_rules -> the planner families they relax.
BLOCK_FAMILIES = {"cấp độ môn": ("nb", "m2"), "ngưỡng tín chỉ": ("m2",), "tiên quyết, song hành": ("m3", "m4")}


def fix_keys(fix: dict) -> list[list]:
    """A CLI fix -> the planner family instances it gives up ('*': every instance of the family).
    A fix the planner has no family for keeps its own kind ('deadline', 'not_offered', ...)."""
    k = fix["kind"]
    if k == "unpin":
        return [["pin", fix["course"], fix["semester"]]]
    if k in ("unskip", "enable_summer"):
        return [["skip", fix["semester"]]]
    if k == "remove_assumed_fail":
        return [["afl", fix["course"]]]
    if k == "remove_max_credits":
        return [["cap", "*"]]
    if k == "remove_semester_limits":
        return [["cap", "*"], ["smin", "*"]]
    if k == "remove_frozen":
        return [["frz", "*"]]
    if k == "remove_graduate_by":
        return [["deadline"]]
    if k == "remove_not_offered":
        return [["not_offered", fix["course"], fix["semester"]]]
    return [[k] + [fix[x] for x in ("course", "semester") if x in fix]]


def flat(key) -> list:
    """A reference / engine key -> a JSON list: ("pin", ("B", "261")) -> ["pin", "B", "261"]."""
    fam, k = key
    return [fam, *k] if isinstance(k, tuple) else [fam, k]


# --- one input -----------------------------------------------------------------------------

def inputs(only: str | None) -> list[tuple[str, str]]:
    from evaluation.mode_cases import reference as ref
    from evaluation.constraint_cases.case_input import to_input
    out = []
    if only in (None, "mode"):
        for p in sorted(CASES.glob("*.toml")):
            case = tomllib.loads(p.read_text(encoding="utf-8"))
            inst = ref.Instance(*to_input(case["instance"]))
            if frozenset() not in ref.all_violation_sets(inst):      # no plan breaks nothing
                out.append(("mode", p.stem))
    if only in (None, "C"):
        from evaluation.instance_set import load
        out += [("C", i.id) for i in load() if i.family == "C"]
    return out


def _load(kind: str, iid: str):
    if kind == "mode":
        from evaluation.constraint_cases.case_input import to_input
        case = tomllib.loads((CASES / f"{iid}.toml").read_text(encoding="utf-8"))
        fx, sc = to_input(case["instance"])
        return fx, sc, None
    from evaluation.instance_set import load
    inst = next(i for i in load() if i.id == iid)
    return inst.fixture, inst.scenario, inst.labels


def run_one(job: tuple[str, str]) -> dict:
    import copy
    from evaluation.goals import study_goals
    from evaluation.mode_cases.engine_modes import EngineModes
    from planner import cli
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    kind, iid = job
    fx, sc, labels = _load(kind, iid)
    rec = {"kind": kind, "id": iid, "labels": labels}
    with study_goals():
        # --- ASP planner modes
        k = CASE_K if kind == "mode" else K
        t0 = time.perf_counter()
        em = EngineModes(copy.deepcopy(fx), copy.deepcopy(sc))
        reps = em.repairs(k, time_limit=MODE_LIMIT)
        rec["asp_repair"] = {"found": [sorted(map(flat, r)) for r in reps],
                             "status": em.planner.repair_status, "seconds": round(time.perf_counter() - t0, 3)}
        t0 = time.perf_counter()
        em = EngineModes(copy.deepcopy(fx), copy.deepcopy(sc))
        found = em.planner.explanations(k, check_limit=CHECK_LIMIT, time_limit=MODE_LIMIT)
        rec["asp_explain"] = {"found": [sorted(map(flat, em._keys(m))) for m in found],
                              "status": em.planner.explain_status, "seconds": round(time.perf_counter() - t0, 3)}
        # --- CP-SAT heuristic, as the CLI runs it: only after an UNSAT answer
        t0 = time.perf_counter()
        first = solve_cpsat(copy.deepcopy(fx), copy.deepcopy(sc), None, CLI_LIMIT)
        h = {"status": first["status"], "solve_s": round(time.perf_counter() - t0, 3)}
        if first["status"] == "UNSAT":
            calls = {"n": 0}
            real = cli.solve_cpsat

            def counted(*a, **kw):
                calls["n"] += 1
                return real(*a, **kw)
            seen: list[list[str]] = []
            real_blocking = cli._blocking_rules

            def recorded(*a, **kw):          # the CLI's own call, recorded (called only when no fix works)
                out = real_blocking(*a, **kw)
                seen.append(out)
                return out
            cli.solve_cpsat, cli._blocking_rules = counted, recorded
            try:
                t0 = time.perf_counter()
                _, fixes = cli._explain_unsat(copy.deepcopy(fx), copy.deepcopy(sc), CLI_LIMIT)
                h["seconds"] = round(time.perf_counter() - t0, 3)
            finally:
                cli.solve_cpsat, cli._blocking_rules = real, real_blocking
            blocking = seen[0] if seen else []
            h["calls"] = calls["n"]
            h["knobs"] = [f["kind"] for f, _ in cli._knobs(fx, sc)]
            h["fixes"] = [{"kind": f["kind"], "keys": fix_keys(f), "breaks": f.get("breaks", [])} for f in fixes]
            h["blocking"] = blocking
        rec["cpsat_heuristic"] = h
    return rec


# --- run ---------------------------------------------------------------------------------

def run(only: str | None, ids: list[str] | None) -> None:
    import multiprocessing as mp
    RESULTS.mkdir(exist_ok=True)
    done = set()
    if OUT.exists():
        done = {(r["kind"], r["id"]) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())
                if "id" in r}
    jobs = [j for j in inputs(only) if j not in done and (not ids or j[1] in ids)]
    print(f"{len(jobs)} inputs to run ({len(done)} already done), {WORKERS} workers", flush=True)
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"run_header": {"started": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                           "workers": WORKERS, "cli_limit": CLI_LIMIT, "mode_limit": MODE_LIMIT,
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

def _set(items) -> frozenset:
    return frozenset(tuple(x) if isinstance(x, list) else x for x in items)


def score_mode(rec: dict) -> dict:
    """Against the brute-force reference of the mode case."""
    from evaluation.mode_cases import reference as ref
    from evaluation.constraint_cases.case_input import to_input
    case = tomllib.loads((CASES / f"{rec['id']}.toml").read_text(encoding="utf-8"))
    inst = ref.Instance(*to_input(case["instance"]))
    vsets = ref.all_violation_sets(inst)
    R = {frozenset(tuple(flat(k)) for k in r) for r in ref.repairs(inst, vsets)}
    E = {frozenset(tuple(flat(k)) for k in m) for m in ref.explanations(inst, vsets)}
    asp_R = {_set(map(tuple, r)) for r in rec["asp_repair"]["found"]}
    asp_E = {_set(map(tuple, m)) for m in rec["asp_explain"]["found"]}
    h = rec["cpsat_heuristic"]
    fixes = {_set(map(tuple, f["keys"])) for f in h.get("fixes", [])}
    ref_fams = {k[0] for m in E for k in m}
    named = {fam for b in h.get("blocking", []) for lab, fams in BLOCK_FAMILIES.items() if lab in b for fam in fams}
    return {"ref_repairs": len(R), "ref_repair_sizes": sorted(len(r) for r in R), "ref_explanations": len(E),
            "asp_repairs_exact": asp_R == R, "asp_explanations_exact": asp_E == E,
            "h_fixes": len(fixes), "h_fixes_in_ref": sum(f in R for f in fixes),
            "h_ref_repairs_found": sum(r in fixes for r in R),
            "ref_repairs_size1": sum(len(r) == 1 for r in R),
            "h_blocking_families": sorted(named), "ref_school_families": sorted(ref_fams - {"pin", "skip", "cap", "smin",
                                                                                             "frz", "afl", "rtk", "p4"})}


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
    rows = [r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines()) if "id" in r]
    latest = {(r["kind"], r["id"]): r for r in rows}
    L = ["# Explanation and repair: ASP planner modes vs the CLI's CP-SAT heuristic", "",
         "Generated by `python -m evaluation.solver_comparison.explain_compare report` from `explain_compare.jsonl`.",
         f"ASP: K={K} answers per mode on family C ({CASE_K} on mode cases), {MODE_LIMIT:.0f} s per mode, "
         f"{CHECK_LIMIT:.0f} s per explain check. CP-SAT heuristic: `planner.cli._explain_unsat`, "
         f"{CLI_LIMIT:.0f} s per CP-SAT call (CLI default). Goals: study goals.", ""]
    mode = [r for (k, _), r in sorted(latest.items()) if k == "mode"]
    if mode:
        L += ["## Mode cases (brute-force reference)", "",
              "| Case | Ref. repairs (sizes) | ASP repairs = ref. | CP-SAT fixes | fixes that are ref. repairs | "
              "ref. repairs found by CP-SAT | Ref. explanations | ASP explanations = ref. | school families in ref. "
              "explanations | families named by CP-SAT blocking |", "|---|---|---|---|---|---|---|---|---|---|"]
        for r in mode:
            s = score_mode(r)
            L.append(f"| {r['id']} | {s['ref_repairs']} ({', '.join(map(str, s['ref_repair_sizes']))}) | "
                     f"{'yes' if s['asp_repairs_exact'] else 'no'} | {s['h_fixes']} | {s['h_fixes_in_ref']} | "
                     f"{s['h_ref_repairs_found']} | {s['ref_explanations']} | "
                     f"{'yes' if s['asp_explanations_exact'] else 'no'} | {', '.join(s['ref_school_families']) or '-'} | "
                     f"{', '.join(s['h_blocking_families']) or '-'} |")
        tot = [score_mode(r) for r in mode]
        L += ["", f"Totals: {len(mode)} cases; reference repairs {sum(s['ref_repairs'] for s in tot)} "
                  f"(size 1: {sum(s['ref_repairs_size1'] for s in tot)}); "
                  f"ASP repairs exact in {sum(s['asp_repairs_exact'] for s in tot)}, explanations exact in "
                  f"{sum(s['asp_explanations_exact'] for s in tot)}; CP-SAT fixes {sum(s['h_fixes'] for s in tot)}, "
                  f"of them reference repairs {sum(s['h_fixes_in_ref'] for s in tot)}; reference repairs found by "
                  f"CP-SAT {sum(s['h_ref_repairs_found'] for s in tot)}.", ""]
    cc = [r for (k, _), r in sorted(latest.items()) if k == "C"]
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
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "report"))
    ap.add_argument("--only", choices=("mode", "C"))
    ap.add_argument("--ids", nargs="*")
    a = ap.parse_args()
    run(a.only, a.ids) if a.cmd == "run" else report()


if __name__ == "__main__":
    main()
