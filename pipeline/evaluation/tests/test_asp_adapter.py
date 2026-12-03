"""The ASP planner's adapter (planner/solvers/asp_opt/adapter.py) gives the same input facts as the
study's path: legacy adapter + evaluation/asp_speed_study/versions/bridge.lp + legacy translate.lp
(+ engines.study_facts), on every constraint case and every benchmark instance.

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
from planner.solvers.asp_opt.adapter import prepare

VOCAB = {"hist_end": 1, "g_pass": 1, "type": 2, "skip": 1, "allow_summer": 1, "compulsory": 1, "elective": 1,
         "in_group": 2, "min_credits": 2, "max_credits": 2, "min_count": 2, "max_count": 2, "credits": 2,
         "total_req": 1, "pre": 3, "co": 3, "declared": 1, "major_min": 1, "major_list": 2, "need_before": 2,
         "not_before": 2, "need_upto": 2, "offer": 2, "offer_x": 3, "summer_course": 1, "load_max": 2,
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
        old, ctx = study_input(fx, sc, summer_courses=True)
        new, nctx = prepare(fx, sc)
    legacy = old + BRIDGE.read_text(encoding="utf-8") + (OLD_CORE / "translate.lp").read_text(encoding="utf-8")
    a, b = _facts(legacy, ctx["t"], ctx["n"]), _facts(new, nctx["t"], nctx["n"])
    assert a, "no facts at all"
    assert a == b, (sorted(a - b)[:5], sorted(b - a)[:5])
