"""Runs the copied solver of branch ``cp_sat_solver`` on this branch's inputs, for comparison only.

    from planner.solvers.cp_sat.cpsat_branch.adapter import solve_branch
    result = solve_branch(fixture, scenario, time_limit=60.0, seed=1)

The copy (``solver.py``, ``model/``) stays as it is on the branch; every difference in input and goals is
mapped here:

- ``scenario.retakes`` -> ``improve``; every course group gets a ``required_count`` (``None``);
- the goals and their order are this branch's (``planner.model.report.goal_order``, so ``evaluation.goals``
  reaches this solver too). The branch's ``SM`` (load above the school maximum) is added to ``S11``, as here;
  ``R1`` is the branch's ``S3``; goals only the ASP planner has are left out;
- S7 and S10 leave out the internship named in ``graduation_courses``; the branch reads ``rules.summer_courses``,
  which would also open every summer to it;
- ``scenario._requested`` (a caller that fixes a plan through locks names the real requests there);
- ``seed``: the branch sets none, so it is set on its ``CpSolver``.

Not mapped, because the branch has no counterpart: ``surplus_to``, the choice "unused", and free electives by
missing credits (README.md of ``cp_sat``).
"""
from __future__ import annotations

import contextlib
import copy
from typing import Any, Iterator

from planner.model import report as our_report
from planner.model.facts import SOLVER_GOALS, FixtureError, internship_courses

from . import solver as branch
from .model.facts import FixtureError as BranchFixtureError


def to_branch_input(fixture: dict[str, Any], scenario: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    fixture, scenario = copy.deepcopy(fixture), copy.deepcopy(scenario)
    for group in fixture["course_groups"]:
        group.setdefault("required_count", None)
    if scenario.get("retakes"):
        scenario["improve"] = scenario.pop("retakes")
    return fixture, scenario


@contextlib.contextmanager
def _our_goals(order: list[str], internships: set[str], requested: list[str] | None,
               seed: int | None) -> Iterator[None]:
    saved = {name: getattr(branch, name) for name in ("_muc_tieu", "preference_order", "_da_dat_hoac_xin",
                                                      "summer_courses")}
    base_solve = branch.cp_model.CpSolver.solve

    def goals(m, previous_plan):
        branch.summer_courses = lambda fixture: internships
        try:
            terms = saved["_muc_tieu"](m, previous_plan)
        finally:
            branch.summer_courses = saved["summer_courses"]
        (low, low_ub), (high, high_ub) = terms["S11"], terms["SM"]
        return {**terms, "S11": (low + high, low_ub + high_ub), "R1": terms["S3"]}

    def seeded(self, *args, **kwargs):
        self.parameters.random_seed = seed
        return base_solve(self, *args, **kwargs)

    branch._muc_tieu = goals
    branch.preference_order = lambda fixture, scenario: order
    if requested is not None:
        branch._da_dat_hoac_xin = lambda m: m.passed | set(requested)
    if seed is not None:
        branch.cp_model.CpSolver.solve = seeded
    try:
        yield
    finally:
        for name, value in saved.items():
            setattr(branch, name, value)
        branch.cp_model.CpSolver.solve = base_solve


def solve_branch(fixture: dict[str, Any], scenario: dict[str, Any], previous_plan: dict[str, str] | None = None,
                 time_limit: float = 30.0, seed: int | None = None) -> dict[str, Any]:
    """Same call and result as ``cpsat.solver.solve_cpsat`` (no ``timing`` or ``solver_details``)."""
    order = [g for g in our_report.goal_order(fixture, scenario, previous_plan) if g not in SOLVER_GOALS]
    fx, sc = to_branch_input(fixture, scenario)
    with _our_goals(order, internship_courses(fixture), scenario.get("_requested"), seed):
        try:
            return branch.solve_cpsat(fx, sc, previous_plan, time_limit)
        except BranchFixtureError as e:
            raise FixtureError(str(e)) from e
