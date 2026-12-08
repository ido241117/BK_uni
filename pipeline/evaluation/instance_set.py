"""Realistic instance set for the speed study and the solver comparison: none at present.

The former benchmark (``evaluation/benchmark/``: the HCMUT demo student and 45 frozen synthetic
students) was deleted on 2026-12-09 because it was flawed: frozen under rules that have changed
since. The scripts that ran on
it (``asp_speed_study/ablation.py``, ``planner_edits.py``, ``explain_speed.py``,
``explain_edits.py``, ``solver_comparison/versus_cpsat.py``, ``all_goals.py``) are kept and read
their instances from here; until a new instance set exists they stop with ``NoInstanceSet``.
"""
from __future__ import annotations


class NoInstanceSet(RuntimeError):
    pass


_MESSAGE = ("no realistic instance set: evaluation/benchmark was deleted on 2026-12-09 "
            "(see evaluation/instance_set.py); build a new one before running this script")


def instances() -> dict[str, tuple[dict, dict]]:
    """The small realistic tier: {name: (planner input, request)}."""
    raise NoInstanceSet(_MESSAGE)


def benchmark() -> dict[str, tuple[dict, dict]]:
    """The full realistic set: {name: (planner input, request)}."""
    raise NoInstanceSet(_MESSAGE)
