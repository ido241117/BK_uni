"""CP-SAT on the constraint cases (evaluation/constraint_cases/cases): every solve row, main and
'without', and every check case (a given plan to accept or reject).

Expected answers are the hand answers in the case files (also checked there against the brute
force). Goals are ordered S11, S1, S2. Expected graduation "none" means no valid plan.
How a check case fixes the given plan for CP-SAT: ``evaluation/constraint_cases/solvers.CpSat.check``.
CP-SAT accepts the plan when it then finds a solution, and that solution must be the plan.
"""
from __future__ import annotations

import copy

import pytest

from evaluation.constraint_cases.case_input import WITHOUT, case_name, case_paths, load, to_input, validator_problems
from evaluation.constraint_cases.solvers import CpSat
from evaluation.goals import STUDY_GOALS

CPSAT = CpSat()


def _cases() -> list[tuple[str, dict]]:
    return [(case_name(path), load(path)) for path in case_paths()]


@pytest.mark.parametrize("name, case", _cases(), ids=[c[0] for c in _cases()])
def test_constraint_cases_do_not_use_removed_summer_course_field(name: str, case: dict) -> None:
    assert "summer_courses" not in case["instance"], name


def _rows() -> list[tuple[str, dict, dict]]:
    out = []
    for name, case in _cases():
        if "solve" not in case:
            continue
        out.append((name, case["instance"], case["solve"]["expect"]))
        for rule, exp in case["solve"].get("without", {}).items():
            reduced = copy.deepcopy(case["instance"])
            WITHOUT[rule](reduced)
            out.append((f"{name} without {rule}", reduced, exp))
    return out


ROWS = _rows()
CHECKS = [(name, case["instance"], case["check"]) for name, case in _cases() if "check" in case]


@pytest.mark.parametrize("name, inst, expect", ROWS, ids=[r[0] for r in ROWS])
def test_cpsat_matches_case(name: str, inst: dict, expect: dict) -> None:
    fx, sc = to_input(inst)
    run = CPSAT.solve(inst, fx, sc)
    if expect["graduation"] == "none":
        assert run["status"] == "UNSAT", run["status"]
        assert run["semesters"] == []
        return
    assert run["status"] == "OPTIMAL", run["status"]
    assert validator_problems(run["invalid"], []) == []
    assert run["grad"] == expect["graduation"]
    if "S2" in expect:
        assert dict(zip(STUDY_GOALS, run["value"]))["S2"] == expect["S2"]


@pytest.mark.parametrize("name, inst, chk", CHECKS, ids=[c[0] for c in CHECKS])
def test_cpsat_check_case(name: str, inst: dict, chk: dict) -> None:
    fx, sc = to_input(inst)
    cells = {(c, str(s)) for s, cs in chk["plan"].items() for c in cs}
    r = CPSAT.check(inst, fx, sc, cells)
    assert r["accepted"] == chk["valid"], r["status"]
    if r["accepted"]:
        assert r["plan"] == cells, sorted(r["plan"] ^ cells)
