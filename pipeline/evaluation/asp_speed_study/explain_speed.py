"""Explain mode of the ASP planner: time to k explanations, each re-verified (docs/ASP-SPEED-FIXES.md).

    python -m evaluation.asp_speed_study.explain_speed      # -> results/explain_speed.md (~2 min)

Input: the KHMT demo student (benchmark R2-khmt) made infeasible with graduate_by = the first planned
regular term. For k in KS: Planner.explanations(k) with its default limits (5 s per check, 60 s per
call), the number of solves and of checks that hit the limit, and explain_status. Every explanation is
then re-verified outside the driver with 60 s checks: no plan with its instances on, a plan with any
one of them removed. One clasp thread.
"""
from __future__ import annotations

import copy
import time
from datetime import datetime
from pathlib import Path

from evaluation.benchmark.realistic import benchmark
from planner.solvers.asp_opt.adapter import prepare
from planner.solvers.asp_opt.driver import Planner

REPORT = Path(__file__).parent / "results" / "explain_speed.md"
KS = (1, 2, 3, 5)
VERIFY_LIMIT = 60.0


def planner() -> Planner:
    fx, sc = benchmark()["R2-khmt"]
    _, ctx = prepare(fx, sc)
    first = next(s for s in ctx["plan"] if not s.endswith("3"))
    sc = copy.deepcopy(sc)
    sc["graduate_by"] = first
    return Planner(*prepare(fx, sc))


def verify(p: Planner, mus: list[str]) -> tuple[str, str]:
    ctl, enf = p._control("explain", opt="ignore")
    keys = sorted(enf)
    res = Planner._solve(ctl, enf, mus, [k for k in keys if k not in mus], limit=VERIFY_LIMIT)[0]
    unsat = "unknown" if res is None else str(res is False)
    rem = [Planner._solve(ctl, enf, [x for x in mus if x != d], [k for k in keys if k not in mus or k == d],
                          limit=VERIFY_LIMIT)[0] for d in mus]
    return unsat, "unknown" if None in rem else str(all(rem))


def main() -> None:
    p = planner()
    ctl, enf = p._control("explain", opt="ignore")
    rows = []
    orig = Planner._solve
    for k in KS:
        calls = {"solves": 0, "timeouts": 0}

        def counted(ctl, enf, on=(), off=(), want_core=False, limit=None):
            calls["solves"] += 1
            r = orig(ctl, enf, on, off, want_core, limit)
            calls["timeouts"] += r[0] is None
            return r
        Planner._solve = staticmethod(counted)
        t = time.perf_counter()
        muses = p.explanations(k)
        el = time.perf_counter() - t
        Planner._solve = staticmethod(orig)
        checks = [verify(p, m) for m in muses]
        rows.append((k, len(muses), el, calls, dict(p.explain_status), muses, checks))
        print(f"k={k}: {len(muses)} in {el:.1f} s, {calls}", flush=True)
    L = ["# Explain mode on an infeasible input", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} by `python -m evaluation.asp_speed_study.explain_speed`. "
         "Do not edit by hand.", "",
         f"Input: R2-khmt with `graduate_by` = the first planned regular term; {len(enf)} rule instances "
         f"(switches). Default limits: 5 s per check, 60 s per call. Re-verification: {VERIFY_LIMIT:.0f} s checks.", "",
         "| k | Returned | Time (s) | Solves | Checks timed out | Complete | Unverified | Re-verified unsat / minimal |",
         "|---|---|---|---|---|---|---|---|"]
    for k, n, el, calls, status, muses, checks in rows:
        L.append(f"| {k} | {n} | {el:.1f} | {calls['solves']} | {calls['timeouts']} | {status['complete']} | "
                 f"{status['unverified']} | {'; '.join(f'{u}/{m}' for u, m in checks)} |")
    k, n, el, calls, status, muses, checks = rows[-1]
    L += ["", f"Explanations for k = {k}:", ""] + [f"- {', '.join(m)}" for m in muses]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report -> {REPORT}")


if __name__ == "__main__":
    main()
