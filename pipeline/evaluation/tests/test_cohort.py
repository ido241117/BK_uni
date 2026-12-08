"""Evaluation of synthetic cohorts: plan metrics, solver step (cache, plug-ins), sensitivity."""

from __future__ import annotations

import copy
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.cohort.evaluate import first_attempt_grades, plan_metrics, record_plan  # noqa: E402
from evaluation.cohort.run import CONFIG  # noqa: E402
from evaluation.cohort.sensitivity import src  # noqa: E402
from synthetic import grades as G  # noqa: E402
from synthetic.curriculum import Curriculum, load_config  # noqa: E402
from synthetic.plans import (allpass_plan, baseline_spec, elective_order, load_official,  # noqa: E402
                             official_spec, spec_plan)
from synthetic.run import make_students, run_records  # noqa: E402
from synthetic.simulate import Context  # noqa: E402


@pytest.fixture(scope="module")
def cfg():
    c = load_config()
    with open(CONFIG, "rb") as fh:
        c.update(tomllib.load(fh))
    return c


@pytest.fixture(scope="module")
def cur(cfg):
    return Curriculum(cfg)


@pytest.fixture(scope="module")
def students(cfg, cur):
    return make_students(cfg, 15, 3, cur)


@pytest.fixture(scope="module")
def records(cfg, students):
    return run_records(cfg, students, 3)


def test_official_and_baseline_plans_graduate_in_8(cfg, cur, students):
    ctx = Context(cfg, cur, 3)
    off = load_official(cfg)
    for s in students[:4]:
        order = elective_order(cur, s, 3)
        for plan in (spec_plan(cur, official_spec(cur, off, order)),
                     allpass_plan(cur, s, baseline_spec(cur, s.specialization, order))):
            m = plan_metrics(ctx, s, plan)
            assert m["legal"] and m["complete"], m["errors"]
            assert m["grad_k"] == 8 and m["credits"] == 128 and m["summers"] == 0


def test_first_attempt_grades_of_the_record_plan(cfg, cur, students, records):
    ctx = Context(cfg, cur, 3)
    _, _, tx = records
    s = students[0]
    g = tx[tx["student"] == s.id]
    first = g[g["attempt"] == 1]
    m = first_attempt_grades(ctx, s, record_plan(g))
    assert m["failed_credits"] == first.loc[~first["passed"], "credits"].sum()


def test_first_attempt_grades_supports_an_extra_free_elective(cfg, cur, students):
    ctx = Context(cfg, cur, 3)
    student = students[0]
    result = first_attempt_grades(ctx, student, {"231": ["ELECTIVE_13"]})
    p, _, _ = ctx.params(student)
    expected = cur.free_credits * G.fail_probability(
        p, student.theta, ctx.z_difficulty["ELECTIVE_13"], ctx.year("231"), 1,
        ctx.pass_score("ELECTIVE_13"),
    )
    assert result["exp_failed_credits"] == pytest.approx(expected, abs=0.001)


# --- step 3: solver ------------------------------------------------------------------

def test_solver_is_cached_and_reproducible(cfg, cur, students, tmp_path, monkeypatch):
    import evaluation.cohort.solve as S
    monkeypatch.setattr(S, "CACHE_ROOT", tmp_path)
    c = copy.deepcopy(cfg)
    c["solver"]["name"] = "asp"
    c["solver"]["asp"].update(mode="conflicts", solve_limit=2000, time_limit=120.0)
    cases = {"a": S.solver_input(cur, c, students[0])}
    first = S.solve_all(cases, c, log=None)["a"]
    assert first["plan"] and first["stopped_by"] in ("proven", "solve_limit")
    assert first["solver"] == "asp" and first["status"] in ("OPTIMAL", "FEASIBLE")
    assert len(list((tmp_path / "asp").glob("*.json"))) == 1
    again = S.solve_all(cases, c, log=None)["a"]
    assert again == first
    for f in (tmp_path / "asp").glob("*.json"):
        f.unlink()
    assert S.solve_all(cases, c, log=None)["a"]["plan"] == first["plan"]   # 1 thread + conflict limit


class OfficialPlanSolver:
    """A plugged-in solver for the test: returns the official plan, whatever the input."""

    name = "official-stub"

    def settings(self, s):
        return {}

    def fingerprint(self):
        return "stub-v1"

    def solve(self, fx, sc, st):
        cfg = load_config()
        cur = Curriculum(cfg)
        spec = fx["student"]["target_specialization"]
        order = {cur.elective_group_key(g): list(g["members"]) for g in cur.groups(spec)
                 if cur.elective_group_key(g)}
        from synthetic.plans import to_slots
        plan = to_slots(cur, spec, spec_plan(cur, official_spec(cur, load_official(cfg), order)))
        done = {c["course_code"] for c in fx["student"]["student_courses"] if c["status"] == "completed"}
        plan = {k: [c for c in v if c not in done] for k, v in plan.items()}   # entrance transfers
        return {"status": "OPTIMAL", "semesters": [{"semester_code": k, "courses": v} for k, v in plan.items()],
                "graduation_semester": max(plan), "violations": [], "warnings": []}

    def stopped_by(self, r, st):
        return "proven"


def make_stub():
    return OfficialPlanSolver()


def test_a_plugged_in_solver_runs_through_steps_3_and_4(cfg, cur, students, records, tmp_path, monkeypatch):
    import evaluation.cohort.solve as S
    from evaluation.cohort.evaluate import evaluate_full
    from planner.solvers.registry import get_solver, solver_label
    monkeypatch.setattr(S, "CACHE_ROOT", tmp_path)
    c = copy.deepcopy(cfg)
    c["solver"].update(name=f"{__name__}:make_stub", label="")
    assert get_solver(c["solver"]["name"]).name == "official-stub"
    assert solver_label(c) == f"{__name__}-make_stub"
    res = S.solve_all({str(s.id): S.solver_input(cur, c, s) for s in students[:3]}, c, log=None)
    assert all(r["status"] == "OPTIMAL" and r["solver"] == "official-stub" for r in res.values())
    assert len(list((tmp_path / "official-stub").glob("*.json"))) == 3
    o, _, tx = records
    ev = evaluate_full(Context(cfg, cur, 3), students[:3], load_official(cfg), res, tx, o)
    s, off = ev[ev["plan"] == "solver"], ev[ev["plan"] == "official"]
    # The stub returns the official plan (default elective order), so legality and timing match.
    assert s["legal"].all() and s["complete"].all()
    assert list(s["grad_k"]) == list(off["grad_k"]) == [8, 8, 8]
    assert list(s["credits"]) == list(off["credits"])   # 128, minus 8 for an entrance English transfer


def test_statuses_are_mapped_to_the_common_set():
    from planner.solvers.registry import STATUS, upgrade
    assert {STATUS[k] for k in ("SAT_NOT_PROVEN_OPTIMAL", "UNSAT", "TIMEOUT", "OPTIMAL")} ==         {"FEASIBLE", "INFEASIBLE", "NO_PLAN", "OPTIMAL"}
    old = {"status": "SAT_NOT_PROVEN_OPTIMAL", "plan": {}}
    assert upgrade(old, "asp") == {"status": "FEASIBLE", "raw_status": "SAT_NOT_PROVEN_OPTIMAL",
                                   "solver": "asp", "plan": {}}


def test_cache_key_depends_on_the_scenario(cfg, cur, students):
    from evaluation.cohort.solve import cache_key, solver_input
    from planner.solvers.registry import solver_settings
    fx, sc = solver_input(cur, cfg, students[0])
    st = solver_settings(cfg)
    assert cache_key(fx, sc, st, "e") == cache_key(copy.deepcopy(fx), dict(sc), st, "e")
    assert cache_key(fx, {**sc, "interests": ["x"]}, st, "e") != cache_key(fx, sc, st, "e")



def test_src_recovers_a_linear_effect():
    rng = np.random.default_rng(0)
    X = rng.uniform(size=(2000, 3))
    y = 2 * X[:, 0] + 0.0 * X[:, 1] + rng.normal(0, 0.01, 2000)
    coef, r2 = src(X, y)
    assert coef[0] == pytest.approx(1.0, abs=0.01) and abs(coef[1]) < 0.02 and r2 > 0.99


def test_optimized_asp_solves_a_student_with_a_specialization(cfg, cur, students):
    from evaluation.cohort.asp_opt import factory
    from evaluation.cohort.solve import solver_input
    from evaluation.validate import validate_plan
    a = factory()
    s = students[0]
    fx, sc = solver_input(cur, cfg, s)
    # S11-first plus legitimate free alternatives makes an optimality proof expensive; this unit
    # checks the found plan, not the former <1 s S1-first proof expectation.
    r = a.solve(fx, sc, a.settings({"time_limit": 10.0}))
    assert r["status"] in ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL")
    assert a.stopped_by(r, {}) in ("proven", "time_limit")
    plan = [{"semester_code": t["semester_code"], "courses": t["courses"]} for t in r["semesters"]]
    assert validate_plan(fx, sc, plan) == []
    # Group C courses all come from the student's own specialization list.
    own = set(cur.major_group_members(s.specialization))
    group_c = {c for g in cur.groups(s.specialization) if cur.elective_group_key(g) == cur.major_group
               for c in g["members"]} | {c for sp in cur.specializations for c in cur.major_group_members(sp)}
    taken = {c for t in plan for c in t["courses"]}
    assert taken & group_c and taken & group_c <= own


def test_frozen_benchmark_rebuilds_its_inputs():
    import json
    from evaluation.benchmark.realistic import FROZEN, benchmark, instances
    data = json.loads(FROZEN.read_text(encoding="utf-8"))
    names = set(data["cases"])
    assert len([n for n in names if n.startswith("B-")]) == 40 and len([n for n in names if n.startswith("R3-")]) == 5
    b = benchmark()
    assert names - set(instances()) - set(b) == set()
    for name, c in data["cases"].items():
        assert c["result"]["cpsat"]["value"] == c["result"]["opt"]["value"]
        fx, sc = (instances() if name.startswith("R3-") else b)[name]
        done = {x["course_code"] for x in fx["student"]["student_courses"] if x["status"] == "completed"}
        assert done == {x for x in c["passed"].split("|") if x}
        assert fx["student"]["target_specialization"] == c["student_traits"]["specialization"]


def test_record_legality_counts_later_transfers(cfg, cur, students):
    """English 1-4 transferred after semester 1 (not planned) still count toward the internship's
    credit milestone; without them the same plan is flagged."""
    ctx = Context(cfg, cur, 3)
    s = students[0]
    plan = spec_plan(cur, official_spec(cur, load_official(cfg), elective_order(cur, s, 3)))
    plan["242"].remove("MT2013")                      # now 84 credits by 251 only with English
    plan["261"].append("MT2013")
    assert plan_metrics(ctx, s, plan)["legal"]
    english = set(cfg["run"]["english_courses"])
    first = min(plan)
    assert english <= {c for cs in plan.values() for c in cs}
    without = {t: [c for c in cs if c not in english] for t, cs in plan.items()}
    assert not plan_metrics(ctx, s, without)["legal"]
    m = plan_metrics(ctx, s, without, dated={first: sorted(english)})
    assert m["legal"], m["errors"]
    assert m["credits"] == 128 - 8                     # transfers are not planned credits
