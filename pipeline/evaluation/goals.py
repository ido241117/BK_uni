"""The evaluation's goal order: S11, S1, S2 for every solver and for the scorer.

    from evaluation.goals import study_goals
    with study_goals():
        result = solve_cpsat(fixture, scenario, None, 30.0)

School-load deviation precedes earliest graduation so a solver cannot prefer a warned overloaded
plan merely because it finishes sooner. S2 still prevents unnecessary credits when loads tie.
Each module that reads ``preference_order`` (the input facts, the scorer, the legacy ASP adapter,
CP-SAT) gets the same goal order inside the block, so every solver optimizes the same objective.
"""
from __future__ import annotations

import contextlib
from typing import Iterator

from planner.model import facts as model_facts
from planner.model import report as model_report
from planner.solvers import cpsat as cpsat_module
from planner.solvers.asp import adapter as old_adapter

STUDY_GOALS = ("S11", "S1", "S2")


@contextlib.contextmanager
def study_goals(goals: tuple[str, ...] = STUDY_GOALS) -> Iterator[None]:
    """Goal order ``goals`` (default S11, S1, S2) for every module that reads ``preference_order``."""
    modules = (model_facts, model_report, old_adapter, cpsat_module)
    saved = [m.preference_order for m in modules]
    for m in modules:
        m.preference_order = lambda fixture, scenario: list(goals)
    try:
        yield
    finally:
        for m, f in zip(modules, saved):
            m.preference_order = f
