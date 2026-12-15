"""Driver for planner.lp: generate, check, several repairs, several explanations.

    from planner.solvers.asp.asp.adapter import prepare
    from planner.solvers.asp.asp.driver import Planner
    p = Planner(*prepare(fixture, scenario))
    p.generate()                     # best plan (adapter.run_generate)
    p.check('draft("CO1007",2).')    # broken rule instances of a draft: ["viol(m3,...,2)", ...]
    p.repairs(3)                     # minimal correction sets over the student's decisions
    p.explanations(3)                # minimal unsatisfiable subsets of rule instances (MARCO)

Families are the atoms enf(F,K) (planner.lp creates them only in repair and explain). Hard
families: the regulation and the exogenous input. Soft families: the student's decisions.
"""
from __future__ import annotations

import time
from typing import Any

import clingo

from planner.solvers.asp.asp.adapter import ground, run_generate


class Planner:
    def __init__(self, facts: str, ctx: dict[str, Any]):
        self.facts, self.ctx = facts, ctx

    # ---------------------------------------------------------------- utils
    def _control(self, mode: str, extra: str = "", opt: str = "opt", parts: tuple = ()):
        ctl = ground(self.facts, self.ctx, mode, extra + "\n" + "\n".join(text for _, text in parts),
                     args=(f"--opt-mode={opt}",))
        enf = {str(a.symbol): a.symbol for a in ctl.symbolic_atoms.by_signature("enf", 2) if a.is_external}
        for s in enf.values():
            ctl.assign_external(s, None)       # free: the solver or the assumptions decide
        return ctl, enf

    @staticmethod
    def _solve(ctl, enf, on=(), off=(), want_core=False, limit=None):
        """(satisfiable, model, core); satisfiable is None when ``limit`` seconds pass first."""
        model, core = [], []
        lit = {a.literal: str(a.symbol) for a in ctl.symbolic_atoms.by_signature("enf", 2) if a.is_external}

        def on_model(m):
            model[:] = [str(s) for s in m.symbols(shown=True)]

        def on_core(c):
            core[:] = [lit[x] for x in c if x in lit]
        assumptions = [(enf[k], True) for k in on] + [(enf[k], False) for k in off]
        with ctl.solve(assumptions=assumptions, on_model=on_model, on_core=on_core if want_core else None,
                       async_=True) as handle:
            if not handle.wait(limit):
                handle.cancel()
                handle.get()
                return None, [], []
            res = handle.get()
        return res.satisfiable, model, core

    # ---------------------------------------------------------------- modes
    def generate(self, time_limit: float = 30.0) -> dict[str, Any]:
        return run_generate(self.facts, self.ctx, time_limit)

    def check(self, draft: str) -> list[str]:
        """The broken rule instances of the plan ``draft`` (draft(C,S) facts), with the counting of
        electives that breaks fewest."""
        ctl, enf = self._control("check", draft)
        ok, model, _ = self._solve(ctl, enf)
        if not ok:  # a cell outside the plan space (unknown course or term, a course twice)
            raise ValueError("the draft cannot be checked: it has a cell the engine cannot represent")
        return [a for a in model if a.startswith("viol(")]

    def repairs(self, k: int = 3, draft: str = "",
                time_limit: float | None = None) -> list[tuple[list[str], list[str]]]:
        """Up to k minimal correction sets, smallest first, each with its plan. Each found set is
        blocked as a whole, so the next optimum is not a superset of an earlier one; minimum
        cardinality then makes it minimal.

        ``time_limit`` (seconds, shared by the whole call; None = no limit) stops the search; the set
        being optimized when it hits is dropped, since an unproven optimum need not be minimal.
        ``self.repair_status["complete"]`` is False when the limit cut the call short."""
        deadline = None if time_limit is None else time.monotonic() + time_limit
        self.repair_status = {"complete": True}
        ctl, enf = self._control("repair", draft)
        found = []
        for i in range(k):
            left = None if deadline is None else deadline - time.monotonic()
            ok, model, _ = (None, [], []) if left is not None and left <= 0 else self._solve(ctl, enf, limit=left)
            if ok is None:
                self.repair_status["complete"] = False
                break
            if not ok:
                break
            relaxed = sorted(a for a in model if a.startswith("relaxed("))
            found.append((relaxed, [a for a in model if a.startswith("take(")]))
            if not relaxed:
                break                      # nothing to give up: the input is feasible
            body = ", ".join(f"viol({a[8:-1]},X{j})" for j, a in enumerate(relaxed))
            ctl.add(f"block{i}", [], f":- {body}.")
            ctl.ground([(f"block{i}", [])])
        return found

    def explanations(self, k: int = 3, max_iter: int = 200, check_limit: float = 5.0,
                     time_limit: float = 60.0) -> list[list[str]]:
        """Up to k minimal unsatisfiable subsets of rule instances (MARCO).

        Each check stops after ``check_limit`` seconds and the call after ``time_limit`` (F5,
        docs/ASP-SPEED-FIXES.md). A check without an answer counts as satisfiable: a seed is then
        skipped and a shrink keeps the instance, so every set returned is still unsatisfiable but
        may not be minimal. ``self.explain_status`` says what happened: ``complete`` (no limit
        was hit, every subset explored or k sets found), ``unverified`` (indices of returned
        sets whose minimality could not be verified), ``unknown_checks`` (checks the per-check limit
        cut off without an answer). A set whose shrink the call's deadline cuts
        off is dropped, not returned."""
        deadline = time.monotonic() + time_limit
        status = {"complete": True, "unverified": [], "unknown_checks": 0}
        self.explain_status = status

        def limit():
            return max(0.0, min(check_limit, deadline - time.monotonic()))

        sat_ctl, enf = self._control("explain", opt="ignore")
        keys = sorted(enf)
        idx = {key: i for i, key in enumerate(keys)}
        grow_ctl, genf = self._control("explain", parts=(("grow", "#minimize{ 1@20,F,K : viol(F,K,X), key(F,K) }."),))
        blocks, muses = [], []
        for _ in range(max_iter):
            if time.monotonic() >= deadline:
                status["complete"] = False
                break
            seed = self._maximal_seed(len(keys), blocks)
            if seed is None:
                break                                   # every subset explored
            on = [keys[i] for i in seed]
            off = [key for key in keys if idx[key] not in seed]
            ok, _, core = self._solve(sat_ctl, enf, on, off, want_core=True, limit=limit())
            if ok is None:                              # unknown: skip this seed's region
                status["complete"] = False
                status["unknown_checks"] += 1
                blocks.append(("down", [i for i in range(len(keys)) if i not in seed]))
            elif ok:                                    # grow to a maximal satisfiable set
                grown, model, _ = self._solve(grow_ctl, genf, on, limit=limit())
                status["unknown_checks"] += grown is None
                violated = {f"enf({a[5:a.rfind(',')]})" for a in model if a.startswith("viol(")}
                comp = [idx[v] for v in violated if v in idx] or [i for i in range(len(keys)) if i not in seed]
                blocks.append(("down", comp))           # some family of the complement
            else:                                       # shrink the core to a MUS
                mus, minimal, cut = list(core) or on, True, False
                for key in list(mus):
                    trial = [x for x in mus if x != key]
                    res = self._solve(sat_ctl, enf, trial, [x for x in keys if x not in trial], limit=limit())[0]
                    if res is False:
                        mus = trial
                    elif res is None:                   # unknown: keep the instance
                        minimal = False
                        status["unknown_checks"] += 1
                        cut = cut or time.monotonic() >= deadline
                if cut:                                 # shrink cut off by the deadline
                    status["complete"] = False
                    break
                if not minimal:
                    status["complete"] = False
                    status["unverified"].append(len(muses))
                muses.append(sorted(mus))
                blocks.append(("up", [idx[x] for x in mus]))
                if len(muses) == k:
                    break
        return muses

    @staticmethod
    def _maximal_seed(n, blocks):
        prog = [f"{{ on(0..{n-1}) }}.", "#maximize{ 1,I : on(I) }."]
        for kind, ids in blocks:
            if kind == "up":
                prog.append(":- " + ", ".join(f"on({i})" for i in ids) + ".")
            else:
                prog.append(":- " + ", ".join(f"not on({i})" for i in ids) + ".")
        ctl = clingo.Control(["--opt-mode=opt"])
        ctl.add("base", [], "\n".join(prog))
        ctl.ground([("base", [])])
        best = []
        res = ctl.solve(on_model=lambda m: best.__setitem__(
            slice(None), [s.arguments[0].number for s in m.symbols(atoms=True) if s.name == "on"]))
        return set(best) if res.satisfiable else None
