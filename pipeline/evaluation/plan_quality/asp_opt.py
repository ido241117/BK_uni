"""The ASP planner (``planner/solvers/asp_opt/planner.lp``, generate mode) as a cohort solver.

    [solver] name = "evaluation.plan_quality.asp_opt:factory"      (evaluation/plan_quality/config.toml)

It runs the planner's own adapter (``planner/solvers/asp_opt/adapter.py``). Against the legacy
``asp`` solver:

* goals S11, S1, S2 only (no interests, preferred load, fee or summer goals), run under
  ``evaluation.goals.study_goals``;
* every hard constraint of ``docs/CONSTRAINTS.md`` but H6. Explicit prior (HT) relations remain
  enforced as prerequisites. Internships follow the same offered_terms and summer opt-in rules
  as every other course.

One clasp thread, ``[solver.asp_opt] time_limit`` seconds.
"""

from __future__ import annotations

from planner.solvers.registry import asp_opt_fingerprint


class AspOptSolver:
    name = "asp_opt"

    def settings(self, s: dict) -> dict:
        return {"time_limit": float(s.get("time_limit", 60.0))}

    def fingerprint(self) -> str:
        from evaluation import goals
        return asp_opt_fingerprint((__file__, goals.__file__))

    def solve(self, fx: dict, sc: dict, st: dict) -> dict:
        from evaluation.goals import study_goals
        from planner.solvers.asp_opt.adapter import solve
        with study_goals():
            return solve(fx, sc, time_limit=st["time_limit"], threads=1)

    def stopped_by(self, r: dict, st: dict) -> str:
        return r["engine_report"]["stopped_by"]


def factory() -> AspOptSolver:
    return AspOptSolver()
