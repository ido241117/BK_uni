"""The ASP planner's adapter (planner/solvers/asp_opt/adapter.py) gives the same input facts as the
study's path: legacy adapter + evaluation/asp_speed_study/versions/bridge.lp + legacy translate.lp
(+ engines.study_facts), on every constraint case and every benchmark instance.

Offering (offer/2, offer_x/3) is left out of that comparison: since 2026-12-06 the planner reads
it from facts.is_offered (H8), which the study path does not. Instead its offered pairs must be
exactly those of facts.is_offered.

Compared on the encoding's input vocabulary only (VOCAB), as ground facts. Group and relation ids
(g<k>, r<k>) are the same by construction.
"""
from __future__ import annotations

import clingo
import pytest

from evaluation.asp_speed_study.engines import BRIDGE, OLD_CORE, study_input
from evaluation.benchmark.realistic import benchmark
from evaluation.constraint_cases.case_input import case_name, case_paths, load, to_input
from evaluation.goals import study_goals
from planner.model.facts import is_offered
from planner.solvers.asp_opt.adapter import prepare

VOCAB = {"hist_end": 1, "g_pass": 1, "type": 2, "skip": 1, "allow_summer": 1, "compulsory": 1, "elective": 1,
         "in_group": 2, "min_credits": 2, "max_credits": 2, "min_count": 2, "max_count": 2, "credits": 2,
         "total_req": 1, "pre": 3, "co": 3, "declared": 1, "major_min": 1, "major_list": 2, "need_before": 2,
         "not_before": 2, "need_upto": 2, "load_max": 2,
         "formal_min": 2, "load_cap": 2, "sem_min": 2, "hist": 3, "enrolled": 2, "pin": 2, "must_retake": 1,
         "frozen": 1, "afail": 2, "goal": 2}


def _facts(program: str, t: int, n: int) -> set[str]:
    ctl = clingo.Control(["--warn=none", f"-c t={t}", f"-c horizon={n}"])
    ctl.add("base", [], program + "\nsem(1..horizon).\n")
    ctl.ground([("base", [])])
    out = set()
    for name, arity in VOCAB.items():
        for a in ctl.symbolic_atoms.by_signature(name, arity):
            assert a.is_fact, f"{a.symbol} is not a fact"
            out.add(str(a.symbol))
    return out


def _instances() -> list[tuple[str, dict, dict]]:
    out = [(case_name(p), *to_input(load(p)["instance"])) for p in case_paths()]
    out += [(name, fx, sc) for name, (fx, sc) in sorted(benchmark().items())]
    return out


INSTANCES = _instances()


@pytest.mark.parametrize("name, fx, sc", INSTANCES, ids=[i[0] for i in INSTANCES])
def test_same_facts_as_the_study_path(name: str, fx: dict, sc: dict) -> None:
    with study_goals():
        old, ctx = study_input(fx, sc)
        new, nctx = prepare(fx, sc)
    legacy = old + BRIDGE.read_text(encoding="utf-8") + (OLD_CORE / "translate.lp").read_text(encoding="utf-8")
    a, b = _facts(legacy, ctx["t"], ctx["n"]), _facts(new, nctx["t"], nctx["n"])
    assert a, "no facts at all"
    assert a == b, (sorted(a - b)[:5], sorted(b - a)[:5])


@pytest.mark.parametrize("name, fx, sc", INSTANCES, ids=[i[0] for i in INSTANCES])
def test_offered_pairs_are_those_of_is_offered(name: str, fx: dict, sc: dict) -> None:
    facts, ctx = prepare(fx, sc)
    ctl = clingo.Control(["--warn=none"])
    ctl.add("base", [], facts + "\noffered(C,S) :- offer(C,S), not offer_x(C,S,false)."
                                "\noffered(C,S) :- offer_x(C,S,true).\n#defined offer/2. #defined offer_x/3.")
    ctl.ground([("base", [])])
    got = {(str(a.symbol.arguments[0].string), a.symbol.arguments[1].number)
           for a in ctl.symbolic_atoms.by_signature("offered", 2)}
    courses = {a.symbol.arguments[0].string for a in ctl.symbolic_atoms.by_signature("credits", 2)}
    cal = ctx["calendar"]
    want = {(c, i) for c in courses for i in range(1, ctx["n"] + 1)
            if is_offered(ctx["fixture"], ctx["scenario"], c, cal.code(i))}
    assert courses, "no courses"
    assert got == want, (sorted(got - want)[:5], sorted(want - got)[:5])
