"""Mode cases (evaluation/mode_cases/cases/*.toml): hand answer == brute-force reference == planner.lp (check, repair, explain modes).

Each case states its hand answer for any of check, repair, explain and draft repair. A family
instance is written as a list: ["family", key] or ["family", key part 1, key part 2], e.g.
["m3", "B", "A"], ["skip", "253"], ["grad", "comp", "Required"], ["grad", "total"].
Repairs and explanations are compared as sets (the order among equal sizes is not defined); the
engine's repairs must also come smallest first.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.mode_cases import reference as ref
from evaluation.mode_cases.engine_modes import EngineModes

CASES = Path(__file__).resolve().parents[1] / "mode_cases" / "cases"
K = 50  # more than any case has


def key(item: list) -> tuple:
    return (item[0], item[1]) if len(item) == 2 else (item[0], tuple(item[1:]))


def keyset(items: list) -> frozenset:
    return frozenset(key(i) for i in items)


def plan_of(draft: dict) -> dict[str, str]:
    return {c: str(s) for s, cs in draft.items() for c in cs}


def load(name: str) -> tuple[dict, ref.Instance, EngineModes]:
    case = tomllib.loads((CASES / f"{name}.toml").read_text(encoding="utf-8"))
    fx, sc = to_input(case["instance"])
    return case, ref.Instance(fx, sc), EngineModes(fx, sc)


NAMES = sorted(p.stem for p in CASES.glob("*.toml"))


@pytest.mark.parametrize("name", NAMES)
def test_mode_case(name: str) -> None:
    case, inst, eng = load(name)
    assert {"check", "repair", "explain", "draft_repair"} & set(case), "a case states at least one mode"
    if "check" in case:
        draft = plan_of(case["check"]["draft"])
        hand = keyset(case["check"]["expect"])
        assert ref.check(inst, draft) == hand, "reference differs from the hand answer"
        assert eng.check(draft) == hand, "engine differs from the hand answer"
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


def test_check_refuses_a_draft_it_cannot_represent() -> None:
    """A string absent from the catalogue is unknown; a group-less known course would be a free elective."""
    fx, sc = to_input({"terms": ["251", "252", "253", "261"], "current": "252", "courses": {"A": 3},
                       "required": ["A"], "max_load": 6, "min_load": 0})
    with pytest.raises(ValueError, match="cannot be checked"):
        EngineModes(fx, sc).check({"A": "261", "UNKNOWN_NOT_IN_CATALOGUE": "261"})
