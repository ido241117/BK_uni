"""Check mode on the mode cases: hand answer == brute-force reference == the ASP planner.

Check as a verdict on a given plan (ASP planner, CP-SAT, branch solver) is tested by the check rows of the
constraint cases (test_cases_cpsat.py, test_cpsat_branch.py, constraint_cases/run_cases.py).
"""
from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.mode_cases import reference as ref
from evaluation.mode_cases.case_file import case_file, keyset, names, plan_of
from evaluation.mode_cases.engine_modes import EngineModes


@pytest.mark.parametrize("name", names("check"))
def test_check_case(name: str) -> None:
    case = case_file(name)
    fx, sc = to_input(case["instance"])
    draft, hand = plan_of(case["check"]["draft"]), keyset(case["check"]["expect"])
    assert ref.check(ref.Instance(fx, sc), draft) == hand, "reference differs from the hand answer"
    assert EngineModes(fx, sc).check(draft) == hand, "engine differs from the hand answer"


def test_check_refuses_a_draft_it_cannot_represent() -> None:
    """A string absent from the catalogue is unknown; a group-less known course would be a free elective."""
    fx, sc = to_input({"terms": ["251", "252", "253", "261"], "current": "252", "courses": {"A": 3},
                       "required": ["A"], "max_load": 6, "min_load": 0})
    with pytest.raises(ValueError, match="cannot be checked"):
        EngineModes(fx, sc).check({"A": "261", "UNKNOWN_NOT_IN_CATALOGUE": "261"})
