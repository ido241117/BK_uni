"""Evaluation of synthetic cohorts: plan metrics, solver step (cache, plug-ins), break-even scans."""

from __future__ import annotations

import copy
import sys
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.plan_quality.evaluate import first_attempt_grades, plan_metrics, record_plan  # noqa: E402
from evaluation.plan_quality.run import CONFIG  # noqa: E402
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
        p, student.theta, ctx.difficulty("ELECTIVE_13", p), ctx.year("231"), 1,
        ctx.pass_score("ELECTIVE_13"), cur.free_credits,
    )
    assert result["exp_failed_credits"] == pytest.approx(expected, abs=0.001)


# --- step 3: solver ------------------------------------------------------------------

def test_solver_is_cached_and_reproducible(cfg, cur, students, tmp_path, monkeypatch):
    import evaluation.plan_quality.solve as S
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
    import evaluation.plan_quality.solve as S
    from evaluation.plan_quality.evaluate import evaluate_full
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
    from evaluation.plan_quality.solve import cache_key, solver_input
    from planner.solvers.registry import solver_settings
    fx, sc = solver_input(cur, cfg, students[0])
    st = solver_settings(cfg)
    assert cache_key(fx, sc, st, "e") == cache_key(copy.deepcopy(fx), dict(sc), st, "e")
    assert cache_key(fx, {**sc, "interests": ["x"]}, st, "e") != cache_key(fx, sc, st, "e")



# --- step 5: break-even scans ------------------------------------------------------------

def test_first_crossing_known_answers():
    from evaluation.plan_quality.breakeven import first_crossing
    g = np.linspace(0, 1, 11)
    assert first_crossing(g, -0.5 + g) == pytest.approx(0.5)           # linear: exact
    assert first_crossing(g, 0.5 - g) == pytest.approx(0.5)
    assert first_crossing(g, -1 + 0 * g) is None                       # no sign change
    assert first_crossing(-g, -0.3 + g) == pytest.approx(-0.3)         # scanning downward
    assert first_crossing(g, 0 * g) == 0.0


def _official_as_solver(cfg, cur, students):
    """The official plan step 4 compares with (the student's electives, entrance transfers left out)."""
    from synthetic.plans import entrance_passed
    full = {}
    for s in students:
        entry = set(entrance_passed(cur, s))
        plan = spec_plan(cur, official_spec(cur, load_official(cfg), elective_order(cur, s, 3)))
        full[str(s.id)] = {"plan": {t: [c for c in cs if c not in entry] for t, cs in plan.items()}}
    return full


def test_breakeven_rows_match_step_4_expected_failed_credits(cfg, cur, students):
    """At beta = 0 the scan's per-student solver-minus-official difference equals step 4's
    exp_failed_credits difference; with a heavier solver plan it grows with beta_L."""
    from evaluation.plan_quality.breakeven import course_rows, differences
    ctx = Context(cfg, cur, 3)
    off = load_official(cfg)
    s = students[0]
    order = elective_order(cur, s, 3)
    from synthetic.plans import entrance_passed
    entry = set(entrance_passed(cur, s))
    off_plan = {t: [c for c in cs if c not in entry]
                for t, cs in spec_plan(cur, official_spec(cur, off, order)).items()}
    heavy = {k: list(v) for k, v in off_plan.items()}
    heavy["251"] = heavy["251"] + heavy.pop("252")                     # a 30-odd credit term
    rows = course_rows(ctx, [s], off, {str(s.id): {"plan": heavy}})
    _, d = differences(rows, "workload", np.array([0.0, 0.1, 0.2]), ctx.grades["noise_sd"])
    want = (first_attempt_grades(ctx, s, heavy)["exp_failed_credits"]
            - first_attempt_grades(ctx, s, off_plan)["exp_failed_credits"])
    assert d[0, 0] == pytest.approx(want, abs=0.002)                  # step 4 rounds to 3 decimals
    assert d[0, 0] < d[0, 1] < d[0, 2]


def test_breakeven_scan_finds_no_change_when_plans_are_equal(cfg, cur, students):
    from evaluation.plan_quality.breakeven import analyze, markdown
    ctx = Context(cfg, cur, 3)
    res = analyze(ctx, students[:3], load_official(cfg), _official_as_solver(cfg, cur, students[:3]), 50)
    assert res["max_excess"] == 0 and not [s for s in res["scans"] if s["assumption"] == "workload"]
    for s in res["scans"]:
        assert np.allclose(s["curve"]["mean"], 0, atol=1e-9)        # equal plans: no difference anywhere
    assert "beta_y" in markdown(res)


def test_optimized_asp_solves_a_student_with_a_specialization(cfg, cur, students):
    from evaluation.plan_quality.asp_opt import factory
    from evaluation.plan_quality.solve import solver_input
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


def test_record_with_a_replaced_free_elective_is_legal(cfg, cur, students):
    """A failed free elective is replaced by a new one. First attempts then hold one more free elective
    than the program needs: legal for the record, whose courses the student chose, and still an
    unrequested surplus course in a solver plan. A real violation is reported in both."""
    ctx = Context(cfg, cur, 3)
    s = students[0]
    plan = spec_plan(cur, official_spec(cur, load_official(cfg), elective_order(cur, s, 3)))
    n_free = sum(c.startswith("ELECTIVE_") for cs in plan.values() for c in cs)
    rows = [{"semester": t, "course": c, "attempt": 1, "passed": c != "ELECTIVE_1"}
            for t, cs in plan.items() for c in cs]
    rows.append({"semester": max(plan), "course": f"ELECTIVE_{n_free + 1}", "attempt": 1, "passed": True})
    record = record_plan(pd.DataFrame(rows))
    m = plan_metrics(ctx, s, record, own_record=True)
    assert m["legal"], m["errors"]
    as_solver_plan = plan_metrics(ctx, s, record)
    assert "counts toward no group and was not requested" in as_solver_plan["errors"]
    early = {t: [c for c in cs if c != "CO4337"] for t, cs in record.items()}
    early["242"] = early["242"] + ["CO4337"]          # graduation project far below its 106 credits
    assert "CO4337: can 106" in plan_metrics(ctx, s, early, own_record=True)["errors"]


# --- solver conditions B and C: the preferred load, no summers ---------------------------

def test_preferred_load_mapping_gives_the_agents_caps(cfg, cur, students):
    from evaluation.plan_quality.solve import solver_input
    from planner.model.facts import credit_limits
    c = copy.deepcopy(cfg)
    c["solver"]["load_mapping"] = "none"
    fx, sc = solver_input(cur, c, students[0])
    assert "semester_limits" not in sc and sc.get("max_credits") is None
    c["solver"]["load_mapping"] = "preferred"
    users = [s for s in students if s.summer_opt_in]
    assert users and len(users) < len(students)        # both kinds are checked
    for s in students:
        fx, sc = solver_input(cur, c, s)
        limits = credit_limits(fx, sc)                   # the planner accepts the scenario
        for sem in cur.semesters[1:]:
            lo, hi = limits[sem]
            if cur.is_summer(sem):
                assert hi == (s.summer_load if s.summer_opt_in else None)
            elif sem == cur.main_code(1):
                assert hi is None                        # set by the university, under the school's 25
            else:
                assert hi == s.preferred_load[1]
            assert lo == 0
        assert bool(sc.get("summer_opt_in")) == s.summer_opt_in


def test_preferred_load_mapping_fixes_the_agents_semester_1(cfg, cur, students, records):
    from evaluation.plan_quality.solve import solver_input
    c = copy.deepcopy(cfg)
    c["solver"]["load_mapping"] = "preferred"
    first = cur.main_code(1)
    _, _, tx = records
    studied = tx[(tx["semester"].astype(str) == first) & ~tx["transfer"].astype(str).eq("True")]
    for s in students:
        _, sc = solver_input(cur, c, s)
        assert sc["frozen_semesters"] == [first]
        pinned = {i["course_code"] for i in sc["locked"] if i["semester_code"] == first}
        assert len(pinned) == len(sc["locked"])                              # nothing pinned elsewhere
        assert pinned == set(studied[studied["student"] == s.id]["course"])   # the record's semester 1


def test_unknown_load_mapping_is_refused(cfg, cur, students):
    from evaluation.plan_quality.solve import solver_input
    c = copy.deepcopy(cfg)
    c["solver"]["load_mapping"] = "preferred_max"
    with pytest.raises(ValueError):
        solver_input(cur, c, students[0])


def test_a_load_mapping_gets_its_own_output_label(tmp_path):
    import json
    from evaluation.plan_quality.run import load_eval_config
    from planner.solvers.registry import solver_label
    (tmp_path / "pool.json").write_text(json.dumps({"n": 5, "seed": 1, "config": load_config()}), encoding="utf-8")
    base, _, _ = load_eval_config(tmp_path)
    assert base["solver"]["load_mapping"] == "none"
    cfg_b, _, _ = load_eval_config(tmp_path, load_mapping="preferred")
    assert cfg_b["solver"]["load_mapping"] == "preferred"
    assert solver_label(cfg_b) == f"{solver_label(base)}-preferred"   # condition A's outputs stay
    cfg_named, _, _ = load_eval_config(tmp_path, label="b", load_mapping="preferred")
    assert solver_label(cfg_named) == "b"
    with pytest.raises(SystemExit):
        load_eval_config(tmp_path, load_mapping="bogus")


def test_record_load_metrics_are_left_out_under_the_agents_caps(cfg, cur, students, records, tmp_path, monkeypatch):
    import evaluation.plan_quality.solve as S
    from evaluation.plan_quality.evaluate import evaluate_full, summarize_full
    monkeypatch.setattr(S, "CACHE_ROOT", tmp_path)
    c = copy.deepcopy(cfg)
    c["solver"].update(name=f"{__name__}:make_stub", label="")
    res = S.solve_all({str(s.id): S.solver_input(cur, c, s) for s in students[:4]}, c, log=None)
    o, _, tx = records
    ev = evaluate_full(Context(cfg, cur, 3), students[:4], load_official(cfg), res, tx, o)
    with_load = summarize_full(ev, 50, 8)["paired"]
    without = summarize_full(ev, 50, 8, load_vs_record=False)["paired"]
    assert "load_dev" in with_load["solver_minus_record"]
    assert "load_dev" not in without["solver_minus_record"]
    assert "load_dev" in without["solver_minus_official"]
    assert without["solver_minus_record"]["grad_k"] == with_load["solver_minus_record"]["grad_k"]


def test_no_summer_pool_changes_only_summer_use(cfg, cur, students):
    from synthetic.run import no_summer
    c = no_summer(cfg)
    assert cfg["population"]["p_summer"] != 0.0         # the input config is not changed
    off = make_students(c, len(students), 3, cur)
    assert not any(s.summer_opt_in for s in off)
    for a, b in zip(students, off):
        assert (a.theta, a.specialization, a.preferred_load, a.interests, a.english_met) == \
               (b.theta, b.specialization, b.preferred_load, b.interests, b.english_met)
    _, _, tx = run_records(c, off, 3)
    studied = tx[~tx["transfer"].astype(str).eq("True")]
    assert not any(cur.is_summer(str(t)) for t in studied["semester"])


class TimedStub:
    """Re-solve test solver: the answer depends on the case id (scenario ``id``) and the time limit.

    case "better": 60 s -> S11 1, 240 s -> S11 0;  "tie": the same at both limits;
    "worse": 240 s -> S1 one higher;  "lost": 240 s -> no plan;  "fine": S11 = S2 = 0 (not flagged)."""

    name = "timed-stub"

    def settings(self, s):
        return {"time_limit": float(s.get("time_limit", 60.0))}

    def fingerprint(self):
        return "timed-v1"

    def solve(self, fx, sc, st):
        case, long = sc["id"], st["time_limit"] > 60
        vec = {"better": (0, 8, 0) if long else (1, 8, 0), "tie": (1, 8, 0), "worse": (1, 9, 0) if long else (1, 8, 0),
               "lost": None if long else (0, 8, 3), "fine": (0, 7, 0)}[case]
        if vec is None:
            return {"status": "NO_PLAN", "semesters": [], "violations": [], "warnings": []}
        obj = [{"level": g, "value": v} for g, v in zip(("S11", "S1", "S2"), vec)]
        return {"status": "SAT_NOT_PROVEN_OPTIMAL", "semesters": [{"semester_code": "231", "courses": [case]}],
                "engine_report": {"objective": obj}, "violations": [], "warnings": []}

    def stopped_by(self, r, st):
        return "time_limit"


def make_timed_stub():
    return TimedStub()


def test_resolve_pass_keeps_the_better_plan_and_records_both(tmp_path, monkeypatch):
    import evaluation.plan_quality.solve as S
    monkeypatch.setattr(S, "CACHE_ROOT", tmp_path)
    c = {"solver": {"name": f"{__name__}:make_timed_stub", "timed-stub": {"time_limit": 60.0}}}
    ids = ("better", "tie", "worse", "lost", "fine")
    cases = {i: ({"x": i}, {"id": i}) for i in ids}
    first = S.solve_all(cases, c, log=None)
    assert [i for i in ids if S.flagged(first[i])] == ["better", "tie", "worse", "lost"]
    out = S.resolve_pass(first, cases, c, 240.0, log=lambda m: None)
    assert S.goal_vector(out["better"]) == (0, 8, 0) and out["better"]["resolve"]["kept"] == "resolve"
    assert out["better"]["first_pass"]["objective"][0]["value"] == 1
    for i in ("tie", "worse", "lost"):
        assert out[i]["resolve"]["kept"] == "first" and out[i]["plan"] == first[i]["plan"]
        assert S.goal_vector(out[i]) == S.goal_vector(first[i])
    assert out["lost"]["resolve"]["status"] == "NO_PLAN" and out["worse"]["resolve"]["time_limit"] == 240.0
    assert "resolve" not in out["fine"] and out["fine"] == first["fine"]
    assert c["solver"]["timed-stub"]["time_limit"] == 60.0          # the config is not changed
    assert S.resolve_pass(out, cases, c, 240.0, log=lambda m: None) == out   # rerun: nothing to do
