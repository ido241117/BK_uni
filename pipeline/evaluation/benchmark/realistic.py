"""Realistic tier of the study (evaluation/constraint_cases/cases/PLAN.md R1-R3) and the part 2 benchmark: no hand answer.

    R1 toy       instances/toy demo request, scenario base
    R2 khmt      HCMUT CS-2023 demo student (instances/hcmut/requests/khmt2023-demo.json)
    R3-<case>    5 synthetic students, one per k = 2, 4, 5, 6, 7
    B-<case>     40 synthetic students, 5 per k = 0..7 (part 2 benchmark)

The synthetic cases come from the frozen file ``benchmark/synthetic.json`` written by
``build.py``: agent records of the synthetic pipeline (``synthetic/``) cut after k
finished main semesters (k = 0: at enrollment), kept only when CP-SAT and the optimized ASP
encoding prove the same optimum. Each case is the record's own state (passed and failed
courses, transfer credits, terms the student states as skipped) and the student's traits
(specialization, summer opt-in, interests). Case names: ``s<student>-cut<k>``, plus the
record type when it is not clean (``-one_fail``, ``-several_fails``, ``-warned``).
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from planner.model.facts import get_scenario
from planner.model.input import KHMT, TOY, load_fixture

FROZEN = Path(__file__).parent / "synthetic.json"


@lru_cache(maxsize=1)
def _synthetic() -> dict[str, tuple[dict, dict]]:
    from synthetic.cases import split, state_input
    from synthetic.curriculum import Curriculum, load_config
    cur = Curriculum(load_config())
    out = {}
    for name, c in json.loads(FROZEN.read_text(encoding="utf-8"))["cases"].items():
        t = c["student_traits"]
        student = SimpleNamespace(specialization=t["specialization"], summer_opt_in=t["summer_opt_in"],
                                  interests=tuple(t["interests"]), english_met=t["english_met"])
        out[name] = state_input(cur, student, split(c["passed"]), split(c["failed"]), c["current"],
                                split(c["skip"]))
    return out


def benchmark() -> dict[str, tuple[dict, dict]]:
    """Part 2 benchmark (optimized ASP vs CP-SAT): the realistic tier plus the 40 B cases."""
    out = instances()
    out.update({n: copy.deepcopy(v) for n, v in _synthetic().items() if n.startswith("B-")})
    return out


def instances() -> dict[str, tuple[dict, dict]]:
    """name -> (fixture, scenario)."""
    out = {}
    toy = load_fixture(TOY)
    out["R1-toy"] = (toy, get_scenario(toy, "base"))
    khmt = load_fixture(KHMT)
    out["R2-khmt"] = (khmt, get_scenario(khmt, "base"))
    out.update({n: copy.deepcopy(v) for n, v in _synthetic().items() if n.startswith("R3-")})
    return out
