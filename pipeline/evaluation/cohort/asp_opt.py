"""The ASP planner (``planner/solvers/asp_opt/planner.lp``, generate mode) as a cohort solver.

    [solver] name = "evaluation.cohort.asp_opt:factory"      (evaluation/cohort/config.toml)

It runs the planner's own adapter (``planner/solvers/asp_opt/adapter.py``). Against the legacy
``asp`` solver:

* goals S1, S2, S11 only (no interests, preferred load, fee or summer goals), run under
  ``evaluation.goals.study_goals``;
* every hard constraint of ``docs/CONSTRAINTS.md`` but H6, including the internship's summer
  exception (``summer_course/1``), as CP-SAT. (Until 2026-12-03 this plug-in ran the study's
  ``optimized.lp`` without that exception, so cached results of the earlier version differ.)

One clasp thread, ``[solver.asp_opt] time_limit`` seconds.
"""

from __future__ import annotations

from planner.solvers.registry import hash_files, shared_model_files


class AspOptSolver:
    name = "asp_opt"

    def settings(self, s: dict) -> dict:
        return {"time_limit": float(s.get("time_limit", 60.0))}

    def fingerprint(self) -> str:
        from planner.model import calendar
        from planner.solvers.asp_opt import adapter
        return hash_files((adapter.ENCODING, adapter.__file__, calendar.__file__, *shared_model_files()))

    def solve(self, fx: dict, sc: dict, st: dict) -> dict:
        from evaluation.goals import study_goals
        from planner.solvers.asp_opt.adapter import solve
        with study_goals():
            return solve(fx, sc, time_limit=st["time_limit"], threads=1)

    def stopped_by(self, r: dict, st: dict) -> str:
        return r["engine_report"]["stopped_by"]


def factory() -> AspOptSolver:
    return AspOptSolver()
