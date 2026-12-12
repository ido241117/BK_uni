"""Run the modes of planner/solvers/asp_opt/planner.lp (through its driver) on a planner input and
translate the answers into the family keys of evaluation/mode_cases/reference.py.

The facts come from the planner's own adapter (planner/solvers/asp_opt/adapter.py).
"""
from __future__ import annotations

import clingo

from planner.solvers.asp_opt.adapter import prepare
from planner.solvers.asp_opt.driver import Planner


class EngineModes:
    def __init__(self, fixture: dict, scenario: dict) -> None:
        facts, ctx = prepare(fixture, scenario)
        self.ctx = ctx
        self.cal = ctx["calendar"]
        fx = ctx["fixture"]
        self.groups = {f"g{k}": g["name"] for k, g in enumerate(fx["course_groups"], start=1)}
        self.clauses = {f"r{k}": (r["course_code"], r["related_course_code"])
                        for k, r in enumerate(fx["course_relations"], start=1)}
        self.planner = Planner(facts, ctx)

    # -- translation ------------------------------------------------------------------
    def _term(self, sym: clingo.Symbol) -> str:
        return self.cal.code(sym.number)

    def key(self, family: str, k: clingo.Symbol):
        if family in ("m1", "m2", "nb", "p2", "p4", "surplus", "rtk", "afl"):
            return (family, k.string)
        if family in ("wl", "cap", "skip", "smin", "frz"):
            return (family, self._term(k))
        if family in ("pin", "draft"):
            return (family, (k.arguments[0].string, self._term(k.arguments[1])))
        if family == "gmax":
            return (family, self.groups[str(k)])
        if family in ("m3", "m4"):
            return (family, self.clauses[str(k.arguments[1])])
        if family == "grad":
            if k.type == clingo.SymbolType.Function and k.arguments:
                part = str(k.arguments[1])
                return (family, (str(k.arguments[0]), self.groups.get(part, part.strip('"'))))
            return (family, str(k))
        return (family, str(k))

    def _keys(self, atoms: list[str]) -> frozenset:
        out = set()
        for text in atoms:
            sym = clingo.parse_term(text)
            out.add(self.key(sym.arguments[0].name, sym.arguments[1]))
        return frozenset(out)

    # -- modes ------------------------------------------------------------------------
    def check(self, plan: dict[str, str]) -> frozenset:
        return self._keys(self.planner.check(self._draft(plan)))

    def _draft(self, plan: dict[str, str]) -> str:
        idx = {self.cal.code(i): i for i in range(1, self.ctx["n"] + 1)}
        outside = sorted({s for s in plan.values() if s not in idx})
        if outside:   # the calendar ends at the deadline: a course placed later cannot be represented
            raise ValueError(f"the draft cannot be checked: terms {outside} are outside the engine's calendar "
                             f"({self.cal.code(1)}-{self.cal.code(self.ctx['n'])})")
        return " ".join(f'draft("{c}",{idx[s]}).' for c, s in plan.items())

    def repairs(self, k: int = 10, draft: dict[str, str] | None = None,
                time_limit: float | None = None) -> list[frozenset]:
        return [self._keys(r) for r, _ in self.planner.repairs(k, self._draft(draft or {}), time_limit)]

    def explanations(self, k: int = 10) -> list[frozenset]:
        return [self._keys(m) for m in self.planner.explanations(k)]
