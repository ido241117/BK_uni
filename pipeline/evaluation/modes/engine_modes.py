"""Run the modes of planner/solvers/asp_opt/engine.lp (through its driver) on a planner input and
translate the answers into the family keys of evaluation/modes/reference.py.

The engine reads the facts of the production adapter through evaluation/asp_ablation/engines/bridge.lp,
as in the ASP study.
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

import clingo

from evaluation.asp_ablation.engines import BRIDGE, NEW_ENGINE, OLD_CORE, study_input
from planner.solvers.asp_opt.driver import Planner


class EngineModes:
    def __init__(self, fixture: dict, scenario: dict) -> None:
        facts, ctx = study_input(fixture, scenario)
        self.ctx = ctx
        self.cal = ctx["calendar"]
        self.groups = dict(re.findall(r"^group\((\w+)\)\.\s+%\s*(.+?)\s*$", facts, re.M))
        self.clauses = {k: (c, a) for c, k, a in re.findall(r'^(?:pre|co)\("([^"]+)", (\w+), "([^"]+)"\)\.', facts, re.M)}
        self._dir = tempfile.TemporaryDirectory()
        facts_file = Path(self._dir.name) / "facts.lp"
        facts_file.write_text(f"#const t={ctx['t']}.\n" + facts, encoding="utf-8")
        files = [str(NEW_ENGINE), str(BRIDGE), str(OLD_CORE / "translate.lp"), str(facts_file)]
        self.planner = Planner(files, horizon=ctx["n"])

    # -- translation ------------------------------------------------------------------
    def _term(self, sym: clingo.Symbol) -> str:
        return self.cal.code(sym.number)

    def key(self, family: str, k: clingo.Symbol):
        if family in ("m1", "m2", "nb", "p2", "p4", "surplus", "rtk", "p1"):
            return (family, k.string)
        if family in ("wl", "cap", "capx", "skip"):
            return (family, self._term(k))
        if family in ("pin", "ban", "draft"):
            return (family, (k.arguments[0].string, self._term(k.arguments[1])))
        if family in ("m3", "m4", "m5"):
            return (family, self.clauses[str(k.arguments[1])])
        if family == "grad":
            if k.type == clingo.SymbolType.Function and k.arguments:
                return (family, (str(k.arguments[0]), self.groups[str(k.arguments[1])]))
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
        return " ".join(f'draft("{c}",{idx[s]}).' for c, s in plan.items())

    def repairs(self, k: int = 10, draft: dict[str, str] | None = None) -> list[frozenset]:
        return [self._keys(r) for r, _ in self.planner.repairs(k, self._draft(draft or {}))]

    def explanations(self, k: int = 10) -> list[frozenset]:
        return [self._keys(m) for m in self.planner.explanations(k)]
