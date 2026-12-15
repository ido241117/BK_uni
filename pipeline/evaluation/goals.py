"""The evaluation's goal order: S11, S1, S2 for every solver and for the scorer.

    from evaluation.goals import study_goals
    with study_goals():
        result = solve_cpsat(fixture, scenario, None, 30.0)

School-load deviation precedes earliest graduation so a solver cannot prefer a warned overloaded
plan merely because it finishes sooner. S2 still prevents unnecessary credits when loads tie.
The ordinary order is patched through ``preference_order`` in the shared facts and through
``goal_order`` in its consumers, so every solver and scorer sees the same objective. Revision still
inserts R1 after S11 when a previous plan is supplied.
"""
from __future__ import annotations

import contextlib
from typing import Iterator

from planner.model import facts as model_facts
from planner.model import report as model_report
from planner.solvers.cp_sat.cpsat import solver as cpsat_module
from planner.solvers.asp.asp_set import adapter as old_adapter

STUDY_GOALS = ("S11", "S1", "S2")


@contextlib.contextmanager
def study_goals(goals: tuple[str, ...] = STUDY_GOALS) -> Iterator[None]:
    """Fixed ordinary ``goals`` plus revision-only R1 for every solver and scorer."""
    def order(fixture, scenario, previous_plan=None):
        out = list(goals)
        if previous_plan:
            out.insert(out.index("S11") + 1 if "S11" in out else 0, "R1")
        return out

    saved_facts = model_facts.preference_order
    saved_order = [m.goal_order for m in (model_report, old_adapter, cpsat_module)]
    model_facts.preference_order = lambda fixture, scenario: list(goals)
    for m in (model_report, old_adapter, cpsat_module):
        m.goal_order = order
    try:
        yield
    finally:
        model_facts.preference_order = saved_facts
        for m, f in zip((model_report, old_adapter, cpsat_module), saved_order):
            m.goal_order = f


@contextlib.contextmanager
def shared_goals() -> Iterator[None]:
    """The planner's own goal order without the goals only the ASP planner implements (RT, FEE, LO, TA):
    the "full" configuration of the solver benchmark. ``goal_order`` reads ``preference_order`` from the
    facts module, so patching it reaches every solver and scorer."""
    saved = model_facts.preference_order

    def order(fixture, scenario):
        return [g for g in saved(fixture, scenario) if g not in model_facts.SOLVER_GOALS]

    model_facts.preference_order = order
    try:
        yield
    finally:
        model_facts.preference_order = saved
