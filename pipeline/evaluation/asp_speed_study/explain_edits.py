"""Explain mode of the ASP planner with its speed fixes switched off by text edits (docs/ASP-SPEED-FIXES.md).

    python -m evaluation.asp_speed_study.explain_edits run      # -> results/explain_edits_runs.json (~15 min)
    python -m evaluation.asp_speed_study.explain_edits report   # -> results/explain_edits.md

Input: the same infeasible KHMT request as explain_speed.py (R2-khmt, graduate_by = the first planned
regular term). Encodings (``planner/solvers/asp_opt/planner.lp`` edited as text):
  current   as it is
  -F3       a switch for every rule instance (the key rules without the conditions F3 added)
  -F2-F3    and without the switch-aware capacity bound F2
"No limits" replaces the F5 limits (5 s per check, 60 s per call) by CAP seconds for the whole call
and for each check, so a call that hits CAP did not finish. Measured: the number of switches; the check
that stalled before F2 (the requirement of the compulsory group G1 off, every other instance on), with STALL_LIMIT
seconds; and the time and solves to k explanations. One clasp thread.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from evaluation.asp_speed_study.explain_speed import planner
from planner.solvers.asp_opt import adapter
from planner.solvers.asp_opt.driver import Planner

RESULTS = Path(__file__).parent / "results"
RUNS = RESULTS / "explain_edits_runs.json"
REPORT = RESULTS / "explain_edits.md"
CAP = 300.0
STALL_LIMIT = 20.0
STALL_OFF = "enf(grad,(comp,g1))"   # the compulsory group G1 of the curriculum
F3_KEYS = [  # (rule with the F3 condition, the rule without it)
    ("key(m1,C) :- nogen, course(C), plan(S), not offered(C,S).", "key(m1,C) :- nogen, course(C)."),
    ("key(nb,C) :- nogen, not_before(C,J), plan(S), S < J.", "key(nb,C) :- nogen, not_before(C,J)."),
    ("key(m2,C) :- nogen, need_before(C,Q), rec_cr(H), Q > H.", "key(m2,C) :- nogen, need_before(C,Q)."),
    ("key(m2,C) :- nogen, need_upto(C,Q), rec_cr(H), own_rec(C,X), Q - H + X > 0.",
     "key(m2,C) :- nogen, need_upto(C,Q)."),
    ("key(m3,(C,K)) :- nogen, pre(C,K,A), not pre_rec(C,K).", "key(m3,(C,K)) :- nogen, pre(C,K,A)."),
    ("key(m4,(C,K)) :- nogen, co(C,K,A), not co_rec(C,K).", "key(m4,(C,K)) :- nogen, co(C,K,A)."),
    ("key(skip,S) :- nogen, skip(S).          key(skip,S) :- nogen, plan(S), type(S,summer), not allow_summer(S).",
     "key(skip,S) :- nogen, plan(S)."),
    ("key(p4,C) :- nogen, rec(C), not rtk(C).", "key(p4,C) :- nogen, rec(C)."),
    ("key(surplus,C) :- nogen, open_c(C), not comp(C).", "key(surplus,C) :- nogen, open_c(C)."),
]
F2_RULE = re.compile(r"^ub_all\(U\) :- nogen.*?< K - H\.\n", re.S | re.M)
CONFIGS = [  # (encoding, limits, k)
    ("current", "default", 2), ("current", "default", 3),
    ("-F2-F3", "none", 2), ("-F3", "none", 2), ("current", "none", 2), ("current", "none", 3),
]


def encodings() -> dict[str, str]:
    text = adapter.ENCODING.read_text(encoding="utf-8")
    no_f3 = text
    for old, new in F3_KEYS:
        assert no_f3.count(old) == 1, f"F3 key rule not found once: {old}"
        no_f3 = no_f3.replace(old, new)
    assert len(F2_RULE.findall(no_f3)) == 1, "F2 rule not found once"
    return {"current": text, "-F3": no_f3, "-F2-F3": F2_RULE.sub("", no_f3)}


class _Text:
    """Stands in for adapter.ENCODING (a Path) so that ground() reads edited text."""
    def __init__(self, text: str):
        self.text = text

    def read_text(self, encoding: str = "utf-8") -> str:
        return self.text


def with_encoding(text: str, fn):
    saved = adapter.ENCODING
    adapter.ENCODING = _Text(text)
    try:
        return fn()
    finally:
        adapter.ENCODING = saved


def stall_check(p: Planner) -> dict:
    ctl, enf = p._control("explain", opt="ignore")
    off = [STALL_OFF]
    t = time.perf_counter()
    res = Planner._solve(ctl, enf, [k for k in enf if k not in off], off, limit=STALL_LIMIT)[0]
    return {"switches": len(enf), "off": off, "result": "no answer" if res is None else ("SAT" if res else "UNSAT"),
            "seconds": round(time.perf_counter() - t, 3)}


def explain(p: Planner, k: int, limits: str) -> dict:
    calls = {"solves": 0, "timeouts": 0, "longest": 0.0}
    orig = Planner._solve

    def counted(ctl, enf, on=(), off=(), want_core=False, limit=None):
        t = time.perf_counter()
        r = orig(ctl, enf, on, off, want_core, limit)
        calls["solves"] += 1
        calls["timeouts"] += r[0] is None
        calls["longest"] = max(calls["longest"], time.perf_counter() - t)
        return r
    Planner._solve = staticmethod(counted)
    try:
        t = time.perf_counter()
        kw = {} if limits == "default" else {"check_limit": CAP, "time_limit": CAP}
        muses = p.explanations(k, **kw)
        el = time.perf_counter() - t
    finally:
        Planner._solve = staticmethod(orig)
    return {"returned": len(muses), "seconds": round(el, 2), "solves": calls["solves"],
            "timeouts": calls["timeouts"], "longest_check": round(calls["longest"], 2),
            "complete": p.explain_status.get("complete"), "explanations": muses}


def run() -> None:
    started = f"{datetime.now():%Y-%m-%d %H:%M}"
    texts = encodings()
    p = planner()
    stalls = {v: with_encoding(t, lambda: stall_check(p)) for v, t in texts.items()}
    print(stalls, flush=True)
    rows = []
    for enc, limits, k in CONFIGS:
        r = with_encoding(texts[enc], lambda: explain(p, k, limits))
        rows.append({"encoding": enc, "limits": limits, "k": k, **r})
        print(enc, limits, k, {x: r[x] for x in ("returned", "seconds", "solves", "timeouts", "longest_check")},
              flush=True)
    RESULTS.mkdir(exist_ok=True)
    RUNS.write_text(json.dumps({"settings": {"cap": CAP, "stall_limit": STALL_LIMIT, "started": started},
                                "stall": stalls, "rows": rows}, indent=1), encoding="utf-8")
    print(f"runs -> {RUNS}")


def report() -> None:
    d = json.loads(RUNS.read_text(encoding="utf-8"))
    st = d["settings"]
    L = ["# Explain mode with its speed fixes switched off", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} from `results/explain_edits_runs.json` (runs started "
         f"{st['started']}) by `python -m evaluation.asp_speed_study.explain_edits report`. Do not edit by hand.", "",
         "Input: R2-khmt with `graduate_by` = the first planned regular term. Encodings: `current` (planner.lp), "
         "`-F3` (a switch for every rule instance), `-F2-F3` (also without the switch-aware capacity bound). "
         f"Limits `default`: 5 s per check, 60 s per call (F5); `none`: {st['cap']:.0f} s per check and per call.", "",
         "## Switches and the stalling check", "",
         f"The requirement of the compulsory group G1 off, every other instance on; {st['stall_limit']:.0f} s.", "",
         "| Encoding | Switches | Check result | Seconds |", "|---|---|---|---|"]
    for v, s in d["stall"].items():
        L.append(f"| {v} | {s['switches']} | {s['result']} | {s['seconds']:.2f} |")
    L += ["", "## Time to k explanations", "",
          "| Encoding | Limits | k | Returned | Seconds | Solves | Checks timed out | Longest check (s) | Complete |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in d["rows"]:
        L.append(f"| {r['encoding']} | {r['limits']} | {r['k']} | {r['returned']} | {r['seconds']:.1f} | {r['solves']} | "
                 f"{r['timeouts']} | {r['longest_check']:.1f} | {r['complete']} |")
    L.append("")
    REPORT.write_text("\n".join(L), encoding="utf-8")
    print(f"report -> {REPORT}")


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "report"]()
