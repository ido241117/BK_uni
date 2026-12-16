"""Solver adapters for the constraint cases: one object per solver, the same two calls each.

    adapter.solve(inst, fixture, scenario) -> {"status", "grad", "value", "invalid", ["attempts"]}
    adapter.check(inst, fixture, scenario, cells) -> {"accepted", "status", "plan"}
    adapter.unsupported                     -> rules the solver does not implement (cell "n/a")

``solve`` plans the case under the study goals (``evaluation.goals``): ``grad`` is the graduation
term ("none" when there is no valid plan), ``value`` the goal values of the plan rescored with
``planner.model.report.objective``, ``invalid`` the validator's errors on the plan, ``attempts`` the
attempt number of each planned course (left out by a solver that does not report it).
``check`` fixes a given plan, ``cells`` = {(course, term)}, and says whether the solver accepts it;
``plan`` is the solver's plan when it does.

To add a solver, write a class with these members and list it in ``run_cases.SOLVERS``.
"""
from __future__ import annotations

import copy
import json

from evaluation.goals import study_goals
from evaluation.validate import validate_plan
from planner.model.facts import FixtureError, requested_courses, with_pinned_retakes
from planner.model.normalize import normalize
from planner.model.report import objective

# Rules an ASP version does not implement: its cell of a case with such a rule is "n/a", not a
# failure. versions/engine.lp (new) reads none of the request rules below. The optimized encoding
# (2026-12-02) and the legacy encoding (frozen terms and assumed failures added 2026-12-12)
# implement every rule (all hard constraints of docs/CONSTRAINTS.md but H6).
ASP_UNSUPPORTED = {"old": set(),
                   "new": {"term_min", "frozen", "assumed_fail"},
                   "opt": set()}


def asp_family(variant: str) -> str:
    return "opt" if variant.startswith("opt") else "new" if variant.startswith("new") else "old"


def _score(fx: dict, sc: dict, rows: list[dict]) -> tuple[list[str], tuple]:
    """Validator errors and goal values of a plan given as rows."""
    plan = {c: x["semester_code"] for x in rows for c in x["courses"]}
    return validate_plan(fx, sc, rows), objective(fx, sc, plan)


# --- ASP (every version of the speed study; 'opt' is the optimized encoding, 'old' the legacy one) ---

_asp_cache: dict = {}


def _asp_input(inst: dict, fx: dict, sc: dict) -> tuple[str, dict]:
    """Facts and context of the study input; the last one is kept, as every version of a row
    reads the same input."""
    from evaluation.asp_speed_study.engines import study_input
    key = json.dumps([fx, sc], sort_keys=True)
    if key not in _asp_cache:
        _asp_cache.clear()
        _asp_cache[key] = study_input(fx, sc)
    return _asp_cache[key]


class AspVersion:
    """One ASP version of ``evaluation.asp_speed_study.engines`` (old, patched:..., new..., opt...)."""

    def __init__(self, variant: str) -> None:
        self.variant = variant
        self.unsupported = ASP_UNSUPPORTED[asp_family(variant)]

    def solve(self, inst: dict, fx: dict, sc: dict) -> dict:
        from evaluation.asp_speed_study.engines import plan_rows, solve
        facts, ctx = _asp_input(inst, fx, sc)
        r = solve(self.variant, facts, ctx, time_limit=30.0)
        rows = plan_rows(r, ctx)
        with study_goals():
            problems, value = _score(ctx["fixture"], sc, rows) if r["plan"] is not None else ([], None)
        grad = rows[-1]["semester_code"] if rows else ("none" if r["plan"] is None else ctx["calendar"].code(ctx["t"]))
        return {"status": r["status"], "grad": grad, "value": value, "invalid": problems,
                "attempts": r.get("attempts") or {}, "semesters": rows}

    def check(self, inst: dict, fx: dict, sc: dict, cells: set[tuple[str, str]]) -> dict:
        """Every cell of the plan required by a constraint, every other future cell banned (except
        the cells of assumed failures). Not by
        pin/2, which is also the student's lock: a frozen term admits locked courses only."""
        from evaluation.asp_speed_study.engines import solve
        facts, ctx = _asp_input(inst, fx, sc)
        index = ctx["plan_index"]
        known = {(c, index[s]) for c, s in cells if s in index}
        if asp_family(self.variant) == "old":
            fixed = [f':- not placed("{c}", {i}).' for c, i in sorted(known)]
        else:
            fixed = [f':- not take("{c}", {i}).' for c, i in sorted(known)]
        codes = [c["code"] for c in ctx["fixture"]["courses"]]  # free-elective slots included
        # An assumed failure is input, not a plan cell: its term is not banned.
        failed = {(i["course_code"], index[i["semester_code"]]) for i in sc.get("assumed_fail") or []
                  if i["semester_code"] in index}
        bans = [f'ban("{c}", {i}).' for c in codes for i in index.values() if (c, i) not in known | failed]
        r = solve(self.variant, facts + "\n".join(fixed + bans) + "\n", ctx, time_limit=30.0)
        accepted = r["plan"] is not None and all(s in index for _, s in cells)
        return {"accepted": accepted, "status": r["status"], "plan": set(cells) if accepted else None}


# --- ASP planner (planner/solvers/asp/asp/planner.lp, its own adapter) ---------------------------

class Asp:
    """The ASP planner: generate mode for solve rows, check mode for check rows."""

    unsupported: set[str] = set()

    def solve(self, inst: dict, fx: dict, sc: dict) -> dict:
        from planner.solvers.asp.asp.adapter import plan_rows, prepare, run_generate
        with study_goals():
            facts, ctx = prepare(fx, sc)
            r = run_generate(facts, ctx, 30.0)
            rows = plan_rows(r, ctx)
            problems, value = _score(ctx["fixture"], ctx["scenario"], rows) if r["plan"] is not None else ([], None)
        grad = rows[-1]["semester_code"] if rows else ("none" if r["plan"] is None else ctx["calendar"].code(ctx["t"]))
        return {"status": r["status"], "grad": grad, "value": value, "invalid": problems,
                "attempts": r["attempts"], "semesters": rows}

    def check(self, inst: dict, fx: dict, sc: dict, cells: set[tuple[str, str]]) -> dict:
        """Check mode on the given plan: accepted when it breaks no rule instance."""
        from planner.solvers.asp.asp.adapter import prepare
        from planner.solvers.asp.asp.driver import Planner
        facts, ctx = prepare(fx, sc)
        index = ctx["plan_index"]
        if any(s not in index for _, s in cells):
            return {"accepted": False, "status": "unrepresentable", "plan": None}
        draft = " ".join(f'draft("{c}",{index[s]}).' for c, s in sorted(cells))
        try:
            broken = Planner(facts, ctx).check(draft)
        except ValueError:
            return {"accepted": False, "status": "unrepresentable", "plan": None}
        return {"accepted": not broken, "status": "; ".join(broken) or "no violation",
                "plan": set(cells) if not broken else None}


# --- CP-SAT ----------------------------------------------------------------------------------

class CpSat:
    """``planner.solvers.cp_sat.cpsat.solver``, one worker."""

    unsupported: set[str] = set()

    def run(self, fx: dict, sc: dict) -> dict:
        from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
        return solve_cpsat(fx, sc, None, 30.0)

    def solve(self, inst: dict, fx: dict, sc: dict) -> dict:
        with study_goals():
            r = self.run(fx, sc)
            if r["status"] not in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"):
                return {"status": r["status"], "grad": "none", "value": None, "invalid": [],
                        "semesters": r["semesters"]}
            rows = [{"semester_code": s["semester_code"], "courses": s["courses"]} for s in r["semesters"]]
            problems = validate_plan(fx, sc, rows)
            value = objective(normalize(fx), sc, {c: x["semester_code"] for x in rows for c in x["courses"]})
        return {"status": r["status"], "grad": r["graduation_semester"], "value": value,
                "invalid": problems, "semesters": r["semesters"]}

    def check(self, inst: dict, fx: dict, sc: dict, cells: set[tuple[str, str]]) -> dict:
        """The given plan through the input: every other future cell is not offered (except the
        cells of assumed failures, which keep the instance's offering), and ordinary
        planned cells are locked. Cells in skipped/frozen terms and unrequested improvement retakes
        are only offered. CP-SAT must still place every course legally: skipped terms stay empty,
        frozen terms admit only pins, and an unopened summer stays closed. It accepts the plan only
        when a solution satisfying these rules exists."""
        future = [s for s in fx["semesters"] if s > fx["student"]["current_semester"]]
        sc = copy.deepcopy(sc)
        own = {(i["course_code"], i["semester_code"]) for i in sc.get("locked", [])}
        closed = set(sc.get("skip_semesters", [])) | set(sc.get("frozen_semesters", []))
        # A lock of a passed course is a retake request (facts.with_pinned_retakes), which the given
        # plan does not make: such a cell is only offered, so CP-SAT plans the course there only if asked.
        asked = set(with_pinned_retakes(normalize(fx), sc).get("retakes") or [])
        all_locked = {**sc, "locked": [{"course_code": c, "semester_code": s} for c, s in cells]}
        would_ask = set(with_pinned_retakes(normalize(fx), all_locked).get("retakes") or []) - asked
        unasked = {(c, s) for c, s in cells if c in would_ask}
        # The locks of the given plan are not requests of the student: an unused course stays rejected.
        sc["_requested"] = sorted(requested_courses(normalize(fx, sc), with_pinned_retakes(normalize(fx, sc), sc)))
        sc["locked"] = sc.get("locked", []) + [{"course_code": c, "semester_code": s}
                                               for c, s in sorted(cells - own - unasked) if s not in closed]
        codes = [c["code"] for c in normalize(fx)["courses"]]
        # An assumed failure is input, not a plan cell: its term keeps the instance's offering.
        failed = {(i["course_code"], i["semester_code"]) for i in sc.get("assumed_fail") or []}
        sc["not_offered"] = sc.get("not_offered", []) + [{"course_code": c, "semester_code": s}
                                                         for c in codes for s in future
                                                         if (c, s) not in cells | failed]
        with study_goals():
            try:
                r = self.run(fx, sc)
            except FixtureError:          # e.g. a cell in a term that is not a future term
                return {"accepted": False, "status": "input error", "plan": None}
        got = {(c, s["semester_code"]) for s in r["semesters"] for c in s["courses"]}
        # CP-SAT never plans an unasked retake, so a plan with one is rejected
        accepted = r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL") and got >= unasked
        return {"accepted": accepted, "status": r["status"], "plan": got if accepted else None}


class CpSatBranch(CpSat):
    """The CP-SAT solver of branch ``cp_sat_solver`` (copy in ``cp_sat/cpsat_branch``, comparison only)."""

    def run(self, fx: dict, sc: dict) -> dict:
        from planner.solvers.cp_sat.cpsat_branch.adapter import solve_branch
        return solve_branch(fx, sc, None, 30.0)
