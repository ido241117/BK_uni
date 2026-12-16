"""Repair and explanation with CP-SAT, for our model and for the solver of branch ``cp_sat_solver`` (``SOLVERS``).

Neither solver has a mode for it. When an input has no plan, the CLI runs a routine on top of the solver
(``planner.cli._explain_unsat``). It drops the student's decisions one at a time and keeps each one whose removal
gives a plan (a *fix*). If none does, it relaxes three groups of school rules one at a time and names each group
whose removal gives a plan. The CLI of the branch drops the same decisions and relaxes the same groups; only its
message about a pin differs, so the routine here runs with either solver.

``reference`` runs the same routine with every solver call replaced by a brute force over all plans
(``constraint_cases/bruteforce.py``, judged by the independent validator).
"""
from __future__ import annotations

import copy
from typing import Any, Callable

from evaluation.constraint_cases.bruteforce import optimum
from planner import cli
from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
from planner.solvers.cp_sat.cpsat_branch.adapter import solve_branch

SOLVERS = {"CP-SAT": solve_cpsat, "CP-SAT branch": solve_branch}
CLI_LIMIT = 30.0    # planner/cli.py --time-limit default
# The label of a rule group in planner.cli._blocking_rules starts with one of these.
BLOCKING = {"cấp độ môn": "level", "ngưỡng tín chỉ": "milestone", "tiên quyết, song hành": "prerequisite"}


def _run(fx: dict[str, Any], sc: dict[str, Any], solve: Callable, feasible: Callable) -> dict[str, Any]:
    real = cli.solve_cpsat, cli._feasible, cli._blocking_rules
    labels: list[str] = []

    def recorded(*args):        # the CLI returns the groups only inside its message
        labels.extend(real[2](*args))
        return labels

    cli.solve_cpsat, cli._feasible, cli._blocking_rules = solve, feasible, recorded
    try:
        _, fixes = cli._explain_unsat(copy.deepcopy(fx), copy.deepcopy(sc), CLI_LIMIT)
    finally:
        cli.solve_cpsat, cli._feasible, cli._blocking_rules = real
    return {"fixes": fixes, "blocking": [next(v for k, v in BLOCKING.items() if lab.startswith(k)) for lab in labels]}


def cpsat(fx: dict[str, Any], sc: dict[str, Any], solve: Callable = solve_cpsat) -> dict[str, Any]:
    return _run(fx, sc, solve, cli._feasible)


def reference(fx: dict[str, Any], sc: dict[str, Any]) -> dict[str, Any]:
    return _run(fx, sc, solve_cpsat, lambda fixture, scenario, limit: optimum(fixture, scenario)[2] > 0)


def fix_name(fix: dict[str, Any]) -> tuple[str, ...]:
    """{"kind": "unpin", "course": "B", "semester": "261", ...} -> ("unpin", "B", "261")."""
    return (fix["kind"], *(fix[k] for k in ("course", "semester") if k in fix))


def gives_up(fix: dict[str, Any]) -> set[tuple[str, Any]]:
    """The decisions of ``reference.py`` that a fix gives up; None as a key: every instance of the family."""
    kind = fix["kind"]
    if kind == "unpin":
        return {("pin", (fix["course"], fix["semester"]))}
    if kind in ("unskip", "enable_summer"):
        return {("skip", fix["semester"])}
    if kind in ("remove_max_credits", "remove_semester_limits"):
        return {("cap", None)}
    return set()        # no family in the reference (deadline, frozen terms, failures, ...)


def covers(fix: dict[str, Any], repair: frozenset) -> bool:
    given = gives_up(fix)
    return all(k in given or (k[0], None) in given for k in repair)
