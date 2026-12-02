"""CP-SAT on every solve row of the ASP case suite (evaluation/asp_ablation/cases), main and 'without'.

Expected answers are the hand answers in the case files (also checked there against the brute
force). Goals are the study goals S1, S2, S11. Expected graduation "none" means no valid plan.
"""
from __future__ import annotations

import copy

import pytest

from evaluation.asp_ablation.engines import study_goals
from evaluation.asp_ablation.run_cases import CASES, WITHOUT, load, to_input
from evaluation.validate import validate_plan
from planner.model.normalize import normalize
from planner.model.report import objective
from planner.solvers.cpsat import solve_cpsat


def _rows() -> list[tuple[str, dict, dict]]:
    out = []
    for path in sorted(p for p in CASES.rglob("*.toml") if p.parent.name != "bases"):
        case = load(path)
        if "solve" not in case:
            continue
        name = path.relative_to(CASES).with_suffix("").as_posix()
        out.append((name, case["instance"], case["solve"]["expect"]))
        for rule, exp in case["solve"].get("without", {}).items():
            reduced = copy.deepcopy(case["instance"])
            WITHOUT[rule](reduced)
            out.append((f"{name} without {rule}", reduced, exp))
    return out


ROWS = _rows()


@pytest.mark.parametrize("name, inst, expect", ROWS, ids=[r[0] for r in ROWS])
def test_cpsat_matches_case(name: str, inst: dict, expect: dict) -> None:
    fx, sc = to_input(inst)
    with study_goals():
        r = solve_cpsat(fx, sc, None, 30.0)
        if expect["graduation"] == "none":
            assert r["status"] == "UNSAT", r["status"]
            assert r["semesters"] == []
            return
        assert r["status"] == "OPTIMAL", r["status"]
        rows = [{"semester_code": s["semester_code"], "courses": s["courses"]} for s in r["semesters"]]
        assert validate_plan(fx, sc, rows) == []
        plan = {c: row["semester_code"] for row in rows for c in row["courses"]}
        value = objective(normalize(fx), sc, plan)
    assert r["graduation_semester"] == expect["graduation"]
    if "S2" in expect:
        assert value[1] == expect["S2"]
