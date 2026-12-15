"""CP-SAT solving one goal at a time (benchmark prerequisite P1) and solver timings (P2).

Known answers: the frozen test set's references, proven optimal by the weighted CP-SAT model and
cross-checked by the optimized ASP when it was built; its infeasible cases are proven by both.
"""

import pytest

from evaluation.solver_vs_llm.restore import FROZEN

pytestmark = pytest.mark.skipif(not FROZEN.exists(), reason="frozen test set missing")


@pytest.fixture(scope="module")
def cases():
    from evaluation.solver_vs_llm.restore import RestoreError, load_cases
    try:
        return load_cases()
    except RestoreError as e:
        pytest.skip(str(e))


def fast(cases, split, n):
    """The first ``n`` cases of a split that the weighted model proved within 1 s."""
    out = [c for c in cases if c.split == split and c.reference["cpsat"]["status"] in ("OPTIMAL", "UNSAT")
           and c.reference["cpsat"]["seconds"] < 1.0]
    return out[:n]


def solve(case, **kw):
    from evaluation.goals import study_goals
    from planner.model.report import objective
    from planner.model.result import plan_map
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    with study_goals():
        r = solve_cpsat(case.fixture, case.scenario, time_limit=kw.pop("time_limit", 30.0), **kw)
        value = list(objective(case.fixture, case.scenario, plan_map(r))) if r["semesters"] else None
    return r, value


def test_one_goal_at_a_time_reproduces_proven_optima(cases):
    picked = fast(cases, "test", 6) + fast(cases, "dev", 2)
    assert len(picked) == 8
    for c in picked:
        r, value = solve(c)
        assert r["status"] == "OPTIMAL", c.id
        assert value == c.reference["cpsat"]["value"], c.id
        t = r["timing"]
        assert 0 < t["first_plan_s"] <= t["best_plan_s"] <= t["proof_s"], (c.id, t)


def test_infeasible_cases_stay_proven_infeasible(cases):
    picked = fast(cases, "infeasible", 3)
    assert len(picked) == 3
    for c in picked:
        r, value = solve(c)
        assert r["status"] == "UNSAT" and value is None, c.id
        assert r["timing"]["first_plan_s"] is None and r["timing"]["proof_s"] > 0


def test_a_time_limit_stop_is_never_proven(cases):
    slow = [c for c in cases if c.split == "test" and c.reference["cpsat"]["seconds"] > 1.0][0]
    r, value = solve(slow, time_limit=0.05)
    assert r["status"] in ("SAT_NOT_PROVEN_OPTIMAL", "TIMEOUT")
    assert r["timing"]["proof_s"] is None
    if value is not None:   # an unproven plan is never better than the proven optimum
        assert value >= slow.reference["cpsat"]["value"]


def test_seed_is_accepted_and_keeps_the_optimum(cases):
    c = fast(cases, "test", 1)[0]
    values = {tuple(solve(c, seed=s)[1]) for s in (1, 2, 3)}
    assert values == {tuple(c.reference["cpsat"]["value"])}


def test_asp_opt_and_common_result_carry_the_timing(cases):
    from planner.solvers.asp.asp.adapter import solve as solve_asp
    from planner.solvers.registry import common_result
    c = fast(cases, "test", 1)[0]
    r = solve_asp(c.fixture, c.scenario, time_limit=30.0)
    t = r["timing"]
    assert set(t) == {"first_plan_s", "best_plan_s", "proof_s"}
    assert 0 < t["first_plan_s"] <= t["best_plan_s"]
    assert t["proof_s"] is None or t["best_plan_s"] <= t["proof_s"]
    assert common_result(r, 1.0, "proven", "asp_opt")["timing"].keys() == t.keys()
