"""Print the example values used in ENCODING-MAP.md.

Runs each solver on one example input and records the solver's own local variables when its
model-building function returns, so the printed values are what the code computes (no copy of
the solver code here). The example input is the KHMT curriculum (``curriculum_fixture()``) with a
small hand-made record and request; it is an illustration, not real student data.

Usage (from ``pipeline/``):  python docs/core/encoding_examples.py
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from planner.model.input import curriculum_fixture  # noqa: E402

CURRENT = "232"
COMPLETED = ["CO1005", "CO1023", "LA1003", "MT1003", "PH1003"]   # passed in 231
IN_PROGRESS = {"CO1007": "pass", "CO1027": "fail", "MT1005": "pass", "MT1007": "pass"}  # in 232
SCENARIO = {
    "id": "example", "in_progress_results": IN_PROGRESS,
    "retakes": ["MT1003"],
    "locked": [{"course_code": "CO2003", "semester_code": "241"}],
    "max_credits": 22,
    "semester_limits": {"242": {"min": 14, "max": 18}},
    "summer_opt_in": ["233"],
    "preferences": {"wanted_courses": ["CO3005"], "balanced_load": True},
    "assumed_fail": [{"course_code": "LA1005", "semester_code": "242"}],
    "semester_targets": {"251": 16},
    "skip_semesters": ["263"],
    "frozen_semesters": ["273"],
    "graduate_by": "282",
}
TIME_LIMIT = 10.0


def example_input() -> tuple[dict[str, Any], dict[str, Any]]:
    fx = curriculum_fixture()
    fx["student"]["current_semester"] = CURRENT
    fx["student"]["student_courses"] = (
        [{"course_code": c, "status": "completed"} for c in COMPLETED]
        + [{"course_code": c, "status": "in-progress"} for c in IN_PROGRESS])
    sc = copy.deepcopy(SCENARIO)
    fx["scenarios"] = [sc]
    return fx, sc


def capture(fn_code: Any, run: Callable[[], Any]) -> dict[str, Any]:
    """Run ``run`` and return the locals of the frame running ``fn_code`` at its return."""
    seen: dict[str, Any] = {}

    def local(frame, event, arg):
        if event == "return":
            seen.update(frame.f_locals)
            seen["<return>"] = arg
        return local

    def tracer(frame, event, arg):
        return local if event == "call" and frame.f_code is fn_code else None

    sys.settrace(tracer)
    try:
        run()
    finally:
        sys.settrace(None)
    return seen


def short(value: Any, k: int = 6) -> str:
    """Compact text for a set, list, dict or range: size and the first ``k`` items."""
    if isinstance(value, range):
        return repr(value)
    if isinstance(value, dict):
        items = list(value.items())
        body = ", ".join(f"{a!r}: {b!r}" for a, b in items[:k])
        return f"{{{body}{', ...' if len(items) > k else ''}}}  ({len(items)} entries)"
    if isinstance(value, (set, frozenset, list, tuple)):
        items = list(value)
        if isinstance(value, (set, frozenset)):
            try:
                items = sorted(value)
            except TypeError:
                items = sorted(value, key=str)
        # groups as (k, group dict): show the number and the name only
        items = [(v[0], v[1]["name"]) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[1], dict)
                 else v for v in items]
        body = ", ".join(repr(v) for v in items[:k])
        return f"[{body}{', ...' if len(items) > k else ''}]  ({len(items)} items)"
    return repr(value)


WIDTH = 300   # characters per printed line


def show(prefix: str, env: dict[str, Any]) -> None:
    """Every plain local (sets, lists, dicts, numbers, strings) of a solver, one line each."""
    plain = (set, frozenset, list, tuple, dict, range, int, float, str, bool, type(None))
    for name, value in env.items():
        if name.startswith("<") or name in ("fixture", "scenario", "previous_plan") or not isinstance(value, plain):
            continue
        print(f"{prefix} {name} = {short(value)}"[:WIDTH])


def model_vars(prefix: str, model: Any) -> None:
    """The CP-SAT model's variables grouped by name prefix (x_CO2001_3 -> x), with examples."""
    groups: dict[str, list[str]] = {}
    for v in model.proto.variables:
        if not v.name:
            continue
        m = re.match(r"[a-z_]+?(?=_[A-Z0-9]|$)", v.name)
        groups.setdefault(m.group(0) if m else v.name, []).append(v.name)
    for key, names in groups.items():
        print(f"{prefix} var {key}: {', '.join(names[:4])}{' ...' if len(names) > 4 else ''} ({len(names)})"[:WIDTH])
    print(f"{prefix} model size: {len(model.proto.variables)} variables, {len(model.proto.constraints)} constraints")


def cpsat(fx: dict[str, Any], sc: dict[str, Any]) -> None:
    from planner.solvers.cp_sat.cpsat import solver as s
    env = capture(s._solve.__code__,
                  lambda: s.solve_cpsat(copy.deepcopy(fx), copy.deepcopy(sc), time_limit=TIME_LIMIT))
    print("== cpsat (planner/solvers/cp_sat/cpsat/solver.py, _solve) ==")
    show("cpsat", env)
    model_vars("cpsat", env["model"])
    res = env["<return>"]
    print("cpsat result status =", res["status"], " stage goals =", res["solver_details"]["stage_goals"])


def with_course_counts(fx: dict[str, Any]) -> dict[str, Any]:
    """The older solvers read ``required_count`` on every group (ENCODING-MAP section 7)."""
    fx = copy.deepcopy(fx)
    for g in fx["course_groups"]:
        g.setdefault("required_count", None)
    return fx


def cpsat_main(fx: dict[str, Any], sc: dict[str, Any]) -> None:
    from planner.solvers.cp_sat.cpsat_main import solver as s
    print("== cpsat_main (planner/solvers/cp_sat/cpsat_main/solver.py, solve_cpsat) ==")
    env = capture(s.solve_cpsat.__code__,
                  lambda: s.solve_cpsat(with_course_counts(fx), copy.deepcopy(sc), time_limit=TIME_LIMIT))
    show("cpsat_main", env)
    model_vars("cpsat_main", env["model"])
    print("cpsat_main result status =", env["<return>"]["status"])


def cpsat_branch(fx: dict[str, Any], sc: dict[str, Any]) -> None:
    from planner.solvers.cp_sat.cpsat_branch import solver as s
    print("== cpsat_branch (planner/solvers/cp_sat/cpsat_branch/solver.py, _MoHinh) ==")
    fx, sc = with_course_counts(fx), copy.deepcopy(sc)
    sc["improve"] = sc.pop("retakes")                     # the branch's field name (ENCODING-MAP section 7)
    env = capture(s._tap_hop_va_bien.__code__, lambda: s.solve_cpsat(fx, sc, time_limit=TIME_LIMIT))
    m = env["<return>"]   # the model object; its fields are filled by the later layers
    show("cpsat_branch", vars(m))
    model_vars("cpsat_branch", m.model)


def asp(fx: dict[str, Any], sc: dict[str, Any]) -> None:
    from planner.solvers.asp.asp.adapter import ground, prepare
    facts, ctx = prepare(copy.deepcopy(fx), copy.deepcopy(sc))
    print("== asp (planner/solvers/asp/asp/adapter.py build_facts; planner.lp grounded in generate mode) ==")
    print("asp ctx t =", ctx["t"], " n =", ctx["n"], " plan_index =", short(ctx["plan_index"], 4))
    ctl = ground(facts, ctx, "generate")
    atoms: dict[str, list[Any]] = {}
    for sa in ctl.symbolic_atoms:
        sym = sa.symbol
        atoms.setdefault(f"{sym.name}/{len(sym.arguments)}", []).append((sym, sa.is_fact))
    for key in sorted(atoms):
        items = [("" if fact else "?") + str(sym) for sym, fact in sorted(atoms[key])]
        print(f"asp {key}: {' '.join(items[:4])}{' ...' if len(items) > 4 else ''} ({len(items)})"[:WIDTH])
    families: dict[str, list[str]] = {}
    for sym, _ in sorted(atoms.get("viol/3", [])):
        families.setdefault(str(sym.arguments[0]), []).append(str(sym))
    for fam, items in families.items():
        print(f"asp viol family {fam}: {' '.join(items[:2])} ({len(items)})"[:WIDTH])
    print("asp note: '?' marks an atom that is not a fact (its truth is decided by the search)")


if __name__ == "__main__":
    fixture, scenario = example_input()
    print("input: current_semester =", CURRENT, " completed =", COMPLETED, " in_progress =", IN_PROGRESS)
    print("input: scenario =", SCENARIO)
    for part in (cpsat, cpsat_main, cpsat_branch, asp):
        part(fixture, scenario)
