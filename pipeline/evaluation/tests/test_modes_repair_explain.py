"""Repair and explain on the mode cases.

ASP planner: hand answer == brute-force reference == repair and explain modes, compared as sets (the order among
equal sizes is not defined); the repairs must also come smallest first.
CP-SAT, on our model and on the solver of branch ``cp_sat_solver``: hand answer == brute force == the CLI's
routine (fixes and blocking rules of an input without a plan), also on every constraint case without a plan.
"""
from __future__ import annotations

import copy

import pytest

from evaluation.constraint_cases.case_input import WITHOUT, case_name, case_paths, to_input
from evaluation.constraint_cases.case_input import load as load_constraint_case
from evaluation.goals import study_goals
from evaluation.mode_cases import cpsat_repair
from evaluation.mode_cases import reference as ref
from evaluation.mode_cases.case_file import K, case_file, keyset, names, plan_of
from evaluation.mode_cases.engine_modes import EngineModes


@pytest.mark.parametrize("name", names("repair", "explain", "draft_repair"))
def test_asp_repair_and_explain(name: str) -> None:
    case = case_file(name)
    fx, sc = to_input(case["instance"])
    inst, eng = ref.Instance(fx, sc), EngineModes(fx, sc)
    vsets = ref.all_violation_sets(inst) if {"repair", "explain"} & set(case) else None
    if "repair" in case:
        hand = {keyset(r) for r in case["repair"]["expect"]}
        got = ref.repairs(inst, vsets)
        assert set(got) == hand, "reference differs from the hand answer"
        assert ref.soft_cores(inst, vsets) == ref.minimal_hitting_sets(got)  # hitting-set duality
        found = eng.repairs(K)
        assert set(found) == hand, "engine differs from the hand answer"
        assert [len(r) for r in found] == sorted(len(r) for r in found), "engine repairs not smallest first"
        assert len(found) == len(set(found)), "engine repeats a repair"
    if "explain" in case:
        hand = {keyset(m) for m in case["explain"]["expect"]}
        assert set(ref.explanations(inst, vsets)) == hand, "reference differs from the hand answer"
        assert set(eng.explanations(K)) == hand, "engine differs from the hand answer"
    if "draft_repair" in case:
        draft = plan_of(case["draft_repair"]["draft"])
        hand = {keyset(r) for r in case["draft_repair"]["expect"]}
        assert set(ref.draft_repairs(inst, draft)) == hand, "reference differs from the hand answer"
        found = eng.repairs(K, draft)
        assert set(found) == hand, "engine differs from the hand answer"
        assert [len(r) for r in found] == sorted(len(r) for r in found), "engine repairs not smallest first"
        assert len(found) == len(set(found)), "engine repeats a repair"


def fixes_of(answer: dict) -> set[tuple[str, ...]]:
    return {cpsat_repair.fix_name(f) for f in answer["fixes"]}


@pytest.mark.parametrize("solver", cpsat_repair.SOLVERS)
@pytest.mark.parametrize("name", names("fixes"))
def test_cpsat_fixes(name: str, solver: str) -> None:
    case = case_file(name)
    fx, sc = to_input(case["instance"])
    hand = {tuple(f) for f in case["fixes"]["expect"]}
    with study_goals():
        want, got = cpsat_repair.reference(fx, sc), cpsat_repair.cpsat(fx, sc, cpsat_repair.SOLVERS[solver])
    assert fixes_of(want) == hand, "brute force differs from the hand answer"
    assert fixes_of(got) == hand, "CP-SAT differs from the hand answer"
    assert got["blocking"] == want["blocking"] == case["fixes"]["blocking"]


def _without_a_plan() -> list[tuple[str, dict]]:
    """The constraint cases (and their 'without' re-solves) whose expected answer is: no plan."""
    out = []
    for path in case_paths():
        case = load_constraint_case(path)
        solve = case.get("solve", {"expect": {}})
        if solve["expect"].get("graduation") == "none":
            out.append((case_name(path), case["instance"]))
        for rule, expect in solve.get("without", {}).items():
            if expect["graduation"] == "none":
                reduced = copy.deepcopy(case["instance"])
                WITHOUT[rule](reduced)
                out.append((f"{case_name(path)} without {rule}", reduced))
    return out


@pytest.mark.parametrize("solver", cpsat_repair.SOLVERS)
@pytest.mark.parametrize("name, instance", _without_a_plan(), ids=lambda x: x if isinstance(x, str) else "")
def test_cpsat_fixes_on_constraint_cases(name: str, instance: dict, solver: str) -> None:
    fx, sc = to_input(instance)
    with study_goals():
        want, got = cpsat_repair.reference(fx, sc), cpsat_repair.cpsat(fx, sc, cpsat_repair.SOLVERS[solver])
    assert fixes_of(got) == fixes_of(want)
    assert got["blocking"] == want["blocking"]
