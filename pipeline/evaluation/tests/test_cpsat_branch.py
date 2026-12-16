"""The CP-SAT solver of branch ``cp_sat_solver`` (copy in planner/solvers/cp_sat/cpsat_branch) through its
adapter: the rows of the constraint cases it is known to miss, and no others.

The seven rows come from two gaps of the branch, kept on purpose (planner/solvers/cp_sat/README.md): free
electives are counted in whole slots, and a surplus goes only to the free electives and always accumulates.
"""
from __future__ import annotations

from evaluation.constraint_cases.run_cases import BRANCH, run_all
from planner.solvers.cp_sat.cpsat_branch import adapter
from planner.solvers.cp_sat.cpsat_branch import solver as branch

BY_SLOT = {"10-four-credit-and-slots-accepted", "13-locked-four-credit-plus-slot-and-remainder",
           "24-one-credit-left-is-one-credit", "25-failed-free-choice-leaves-one-credit"}
SURPLUS = {"19-surplus-to-named-group-accepted", "21-unused-surplus-not-accumulated-rejected",
           "26-choice-unused-needs-another-course"}


def test_branch_misses_only_the_known_rows():
    failed = {r["case"] for r in run_all(BRANCH) if any(e["problems"] for e in r["engines"].values())}
    assert failed == {f"free-elective/{name}" for name in BY_SLOT | SURPLUS}


def test_adapter_restores_the_copy():
    before = (branch._muc_tieu, branch.preference_order, branch._da_dat_hoac_xin, branch.summer_courses,
              branch.cp_model.CpSolver.solve)
    with adapter._our_goals(["S11"], set(), ["X"], 1):
        assert branch._muc_tieu is not before[0]
    assert (branch._muc_tieu, branch.preference_order, branch._da_dat_hoac_xin, branch.summer_courses,
            branch.cp_model.CpSolver.solve) == before
