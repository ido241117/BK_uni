"""Tests for the synthetic cohort generator (steps 0-2, checks, recovery)."""

from __future__ import annotations

import copy
import dataclasses
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from synthetic import grades as G
from synthetic import regulations as R
from synthetic.agent import (_chains, deviate, drop_probability, free_main, free_summer, main_bundle, ranked,
                             risks, summer_bundle, taste)
from synthetic.anchors import improvement_retakes
from synthetic.anchors import load as load_anchors
from synthetic.anchors import real_rows
from synthetic.checks import crn_problems, predictive_summary, record_problems
from synthetic.curriculum import Curriculum, base_values, load_config
from synthetic.plans import (allpass_plan, canonical, elective_order,
                             internship_allowed, last_free_index, load_official, official_spec,
                             plan_completes, plan_errors, slot_credits, spec_plan)
from synthetic.population import Student, interest_weights, latin_hypercube, sample_students
from synthetic.recovery import fit
from synthetic.run import make_students, param_ranges, run_records
from synthetic.simulate import Context, State
from planner.model.allocation import allocate_groups
from planner.model.normalize import normalize

RULES = R.load_rules(Path(__file__).resolve().parents[2] / "instances" / "hcmut" / "policy" / "regulation.json")


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def cur(cfg):
    return Curriculum(cfg)


@pytest.fixture(scope="module")
def students(cfg, cur):
    return make_students(cfg, 15, 3, cur)


@pytest.fixture(scope="module")
def records(cfg, students):
    return run_records(cfg, students, 3)


def test_extra_free_elective_difficulty_is_stable(cur, cfg, students):
    """A failed free elective may become ELECTIVE_13 or higher without an index error."""
    ctx = Context(cfg, cur, 3)
    a = ctx.score(students[0], "ELECTIVE_13", "271", 1)
    b = ctx.score(students[0], "ELECTIVE_13", "271", 1)
    assert a == b and 0 <= a <= 10
    assert ctx.course_index["ELECTIVE_13"] > 0
    assert "ELECTIVE_13" in ctx.z_difficulty


def reasons(**kw):
    base = dict(registered_credits=16, failed_credits=0, outstanding_credits=0,
                semester_gpa=3.0, first_semester=False, cpa=3.0, accumulated_credits=40)
    base.update(kw)
    return R.warning_reasons(RULES, **base)


# --- Dieu 37.1 thresholds ----------------------------------------------------

def test_failed_share_is_strictly_above_half():
    assert reasons(registered_credits=16, failed_credits=8) == []
    assert reasons(registered_credits=16, failed_credits=9) == ["failed>50%"]


def test_outstanding_strictly_above_24():
    assert reasons(outstanding_credits=24) == []
    assert reasons(outstanding_credits=25) == ["outstanding>24"]


def test_semester_gpa_first_vs_later():
    assert reasons(semester_gpa=0.9, first_semester=True) == []
    assert reasons(semester_gpa=0.9) == ["semester_gpa<1.0"]
    assert reasons(semester_gpa=0.79, first_semester=True) == ["semester_gpa<0.8"]


@pytest.mark.parametrize("credits,limit", [(0, 1.2), (32, 1.2), (33, 1.4), (66, 1.6), (99, 1.8), (200, 1.8)])
def test_cpa_threshold_by_year_level(credits, limit):
    assert reasons(cpa=limit, accumulated_credits=credits) == []
    assert reasons(cpa=limit - 0.01, accumulated_credits=credits) == [f"cpa<{limit}"]


def test_thresholds_and_labels_come_from_the_rules_file():
    loose = dataclasses.replace(RULES, failed_share_above=0.25, outstanding_above=10)
    base = dict(registered_credits=16, failed_credits=5, outstanding_credits=11, semester_gpa=3.0,
                first_semester=False, cpa=3.0, accumulated_credits=40)
    assert R.warning_reasons(RULES, **base) == []
    assert R.warning_reasons(loose, **base) == ["failed>25%", "outstanding>10"]
    s = R.Standing(dataclasses.replace(RULES, max_consecutive_warnings=0))
    assert s.close_main_semester("231", ["x"], False) == "warned>0_consecutive"


# --- Dieu 37.2 / 37.3 / QD1260 -----------------------------------------------

def test_withdrawal_after_third_consecutive_warning():
    s = R.Standing(RULES)
    assert s.close_main_semester("231", ["x"], False) is None
    assert s.close_main_semester("232", ["x"], False) is None
    assert s.close_main_semester("241", ["x"], False) == "warned>2_consecutive"


def test_clean_semester_resets_warning_streak():
    s = R.Standing(RULES)
    for sem, w in [("231", ["x"]), ("232", ["x"]), ("241", []), ("242", ["x"]), ("251", ["x"])]:
        assert s.close_main_semester(sem, w, False) is None


def test_underload_does_not_force_suspension():
    s = R.Standing(RULES)
    assert s.close_main_semester("231", [], True) is None
    assert not s.suspended_next
    # Actual academic-warning criteria still follow their original counters.
    assert s.close_main_semester("232", ["x"], True) is None
    assert s.consecutive_warnings == 1 and not s.suspended_next


# --- grades -------------------------------------------------------------------

def test_noise_is_keyed_and_reproducible():
    assert G.noise(1, 2, 3, 1) == G.noise(1, 2, 3, 1)
    assert G.noise(1, 2, 3, 1) != G.noise(1, 2, 3, 2)


def test_scores_are_clipped_and_rounded(cfg):
    p = base_values(cfg["grades"])
    assert G.draw_score(p, 5.0, -3.0, 1, 1, 3.0) == 10.0
    assert G.draw_score(p, -5.0, 3.0, 1, 1, -3.0) == 0.0
    s = G.draw_score(p, 0.1, 0.2, 1, 1, 0.37)
    assert abs(s * 10 - round(s * 10)) < 1e-9


def test_fail_probability_matches_simulation(cfg):
    p = base_values(cfg["grades"])
    z = np.random.default_rng(0).standard_normal(200_000)
    exp = G.expected_score(p, -0.5, 0.3, 1, 1)
    emp = float(((exp + p["noise_sd"] * z) < G.PASS_SCORE).mean())
    assert abs(emp - G.fail_probability(p, -0.5, 0.3, 1, 1)) < 0.005


def test_predictive_summary_matches_analytic(cfg):
    s = predictive_summary(cfg, 3000, 1)
    p = base_values(cfg["grades"])
    sd = np.sqrt(p["discrimination"] ** 2 * (1 + p["difficulty_sd"] ** 2) + p["noise_sd"] ** 2)
    cur = Curriculum(cfg)
    codes = [c for c in cur.all_codes() if cur.credits(cur.specializations[0]).get(c, 0) > 0]
    share = np.mean([c in cur.projects for c in codes])      # project courses expect project_mu
    assert abs(s["score_mean"] - ((1 - share) * p["mu"] + share * p["project_mu"])) < 0.15
    assert abs(s["score_sd"] - sd) < 0.15   # clipping shrinks it slightly


def test_internship_fails_under_10_percent_of_students(cfg, cur):
    # Over theta ~ N(0, 1), first attempt, at the graduation pass mark 5.5.
    ctx = Context(cfg, cur, 1)
    p, _, diff = ctx.params(Student(0, 0.0, "TTNT", (15, 18), 0.0, 0.0, False))
    (intern,) = cur.internships
    theta = np.random.default_rng(0).standard_normal(20_000)
    rate = np.mean([G.fail_probability(p, t, diff[intern], 3, 1, ctx.pass_score(intern)) for t in theta])
    assert 0.05 < rate < 0.10          # analytic: Phi((5.5 - 8.0) / 1.70) = 0.071
    assert G.expected_score(p, 0.0, diff[intern], 1, 1) == pytest.approx(p["project_mu"])


def test_project_courses_are_graded_like_the_internship(cfg, cur):
    ctx = Context(cfg, cur, 1)
    p, _, diff = ctx.params(Student(0, 0.0, "TTNT", (15, 18), 0.0, 0.0, False))
    assert {"CO3101", "CO3107", "CO3335", "CO4029", "CO4337"} <= cur.projects
    for c in cur.projects:
        assert G.expected_score(p, 0.0, diff[c], 1, 1) == pytest.approx(p["project_mu"]), c
    assert diff["CO1005"] != pytest.approx(G.project_difficulty(p))


def test_fees_follow_policy(cur):
    assert cur.fee(0, False) == 0.0
    assert cur.fee(16, False) == pytest.approx(13.75)
    assert cur.fee(20, False) == pytest.approx(13.75 + 2 * 0.805)
    assert cur.fee(4, True) == pytest.approx(4 * 1.23)


# --- step 0: official plan ------------------------------------------------------

def test_official_plan_matches_fixture_and_is_legal():
    from synthetic.official_plan import check
    assert check() == []


def test_official_plan_check_catches_a_misplaced_course(monkeypatch):
    import synthetic.plans as P
    from synthetic.official_plan import check
    orig = P.load_official

    def moved(cfg):
        o = copy.deepcopy(orig(cfg))
        o["semesters"][5]["required"].remove("CO3005")
        o["semesters"][4]["required"].append("CO3005")
        return o
    monkeypatch.setattr(P, "load_official", moved)
    problems = check()
    assert "CO3005: semester 5 in the PDF, 6 in the fixture" in problems
    assert "semester 5: 20 credits, PDF 16" in problems


def test_graduation_needs_every_requirement(cfg, cur):
    # Guards the validator-message matching in Curriculum.graduated (curriculum._COMPLETENESS).
    order = {cur.elective_group_key(g): list(g["members"]) for g in cur.groups("TTNT")
             if cur.elective_group_key(g)}
    plan = spec_plan(cur, official_spec(cur, load_official(cfg), order))
    every = {c for cs in plan.values() for c in cs}
    assert cur.graduated("TTNT", every)
    assert not cur.graduated("TTNT", set())
    assert not cur.graduated("TTNT", every - {"CO4337"})          # the thesis
    # One surplus origin credit can replace one native free credit. The other six
    # still require whole free/outside courses, so removing all three is incomplete.
    without_free = {c for c in every if not c.startswith("ELECTIVE_")}
    assert not cur.graduated("TTNT", without_free)


def test_internship_threshold_counts_its_own_term(cfg, cur):
    # Official plan: 82 credits before semester 6, 82 + 13 with semester 6 (CO3335 excluded).
    stu = Student(0, 0.0, "TTNT", (15, 18), 0.0, 0.0, False)
    order = {cur.elective_group_key(g): list(g["members"]) for g in cur.groups("TTNT")
             if cur.elective_group_key(g)}
    plan = spec_plan(cur, official_spec(cur, load_official(cfg), order))
    assert plan_errors(cur, stu, plan) == []
    plan["252"] = ["CO3335"]          # semester 6 holds only the internship: 82 < 84
    assert any(e.startswith("CO3335: can 84") for e in plan_errors(cur, stu, plan))


# --- step 1: population ---------------------------------------------------------

def test_interests_follow_the_specialization(cfg, cur, students):
    for s in students:
        w = interest_weights(cur, s.specialization)
        assert 1 <= len(s.interests) <= 3
        assert all(w.get(t, 0) > 0 for t in s.interests)


def test_latin_hypercube_has_one_draw_per_stratum():
    x = latin_hypercube(50, [(0.0, 1.0), (2.0, 4.0)], seed=1)
    assert sorted(np.floor(x[:, 0] * 50).astype(int)) == list(range(50))
    assert sorted(np.floor((x[:, 1] - 2) / 2 * 50).astype(int)) == list(range(50))


def test_per_student_params_leave_the_draws_unchanged(cfg, cur):
    pop = base_values(cfg["population"])
    a = sample_students(30, pop, 5, cur)
    b = sample_students(30, pop, 5, cur, param_ranges(cfg))
    assert [s.theta for s in a] == [s.theta for s in b]
    assert [s.summer_load for s in a] == [s.summer_load for s in b]
    assert [s.interests for s in a] == [s.interests for s in b]
    for s in b:
        for k, (lo, hi) in param_ranges(cfg).items():
            assert lo <= s.params[k] <= hi


# --- step 2: agent and records ---------------------------------------------------

def _official_ps(cfg, cur, st):
    return official_spec(cur, load_official(cfg), elective_order(cur, st, 3))


def test_semester_one_and_main_bundles_are_legal_and_not_empty(cfg, cur, students):
    ctx = Context(cfg, cur, 3)
    for st in students[:5]:
        ps = _official_ps(cfg, cur, st)
        b, src = main_bundle(ctx, ps, State(current="223"), st, "231", 1)
        assert b and src == "plan"
        assert not cur.registration_errors(st.specialization, set(), set(), "223", "231", b)


def test_failed_course_comes_first_and_light_semesters_are_filled(cfg, cur, students):
    off = load_official(cfg)
    st = dataclasses.replace(students[0], preferred_load=(15, 18), english_met=0)
    ps = _official_ps(cfg, cur, st)
    sem1 = {c for c in off["semesters"][0]["required"]} - cur.conditions
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in sem1 - {"MT1003"}}, "231")
    state.failed_open = {"MT1003"}
    b, _ = main_bundle(ctx, ps, state, st, "232", 2)
    assert "MT1003" in b
    assert sum(slot_credits(cur, st.specialization, b).values()) <= 18
    # a cap far above the plan, a plan semester under 11 credits: later courses are pulled in
    thin = dataclasses.replace(ps, semester={c: (k if k != 2 or c in ("MT1005",) else 3)
                                              for c, k in ps.semester.items()})
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in sem1}, "231")
    b, src = main_bundle(ctx, thin, state, st, "232", 2)
    assert src == "fill" and sum(slot_credits(cur, st.specialization, b).values()) >= 11


def test_internship_is_not_crowded_out_by_the_backlog(cfg, cur, students):
    """Seed-1 student 44 of the 2026-12-03 pilot: overdue courses filled the cap in 252 and the
    internship slipped to semester 8, delaying the project and the thesis."""
    off = load_official(cfg)
    st = dataclasses.replace(students[0], preferred_load=(14, 17), english_met=0)
    ps = _official_ps(cfg, cur, st)
    done = {c for s in off["semesters"][:5] for c in s["required"]} - cur.conditions
    overdue = sorted(c for s in off["semesters"][3:5] for c in s["required"] if c.startswith("SP"))[:2]
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in done - set(overdue)}, "251")
    b, _ = main_bundle(ctx, ps, state, st, "252", 6)
    assert "CO3335" in b


def test_drop_probability_grows_with_the_fail_risk(cfg, cur, students):
    a = {"p_drop": 0.05, "p_drop_shock": 0.25, "drop_risk_ref": 0.10}
    assert drop_probability(a, False, 0.10) == pytest.approx(0.05)
    assert drop_probability(a, True, 0.10) == pytest.approx(0.25)
    assert drop_probability(a, False, 0.0) == 0.0
    assert drop_probability(a, False, 0.30) == pytest.approx(0.15)
    assert drop_probability(a, True, 0.80) == 1.0
    # the riskiest course goes; the rate 0 keeps the bundle
    off = load_official(cfg)
    st = dataclasses.replace(students[0], preferred_load=(19, 22), english_met=0)
    sem1 = {c for c in off["semesters"][0]["required"]} - cur.conditions
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in sem1}, "231")
    ps = _official_ps(cfg, cur, st)
    plan, _ = main_bundle(ctx, ps, state, st, "232", 2)
    risk = risks(ctx, st, state, "232", plan)
    assert all(0 <= r <= 1 for r in risk.values()) and len(set(risk.values())) > 1
    ctx.agent.update(p_drop=0.0, p_drop_shock=0.0)
    assert deviate(ctx, st, state, "232", 2, 2, plan, "plan") == (plan, "plan")
    ctx.agent.update(p_drop=1e9)
    b, src = deviate(ctx, st, state, "232", 2, 2, plan, "plan")
    assert src == "drop_hardest" and set(plan) - set(b) == {max(plan, key=lambda c: (risk[c], c))}
    assert sum(slot_credits(cur, st.specialization, b).values()) >= 11
    assert deviate(ctx, st, State(current="223"), "231", 1, 1, plan, "semester1")[1] == "semester1"


def test_summer_only_for_summer_users_within_their_load(cfg, cur, students):
    off = load_official(cfg)
    passed = {c for s in off["semesters"][:2] for c in s["required"]} - cur.conditions
    for load in (2, 6):
        st = dataclasses.replace(students[0], summer_opt_in=True, summer_load=load, english_met=0)
        ps = _official_ps(cfg, cur, st)
        ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in passed}, "232")
        b = summer_bundle(ctx, ps, state, st, "233", 3)
        assert b and not set(b) & passed
        assert sum(slot_credits(cur, st.specialization, b).values()) <= load
        assert not cur.registration_errors(st.specialization, state.passed, set(), "232", "233", b,
                                           cur.summers_from(cur.start))
    st = dataclasses.replace(students[0], summer_opt_in=False)
    assert summer_bundle(ctx, ps, state, st, "233", 3) == []


def test_records_summers_within_the_summer_load(cur, students, records):
    _, sems, _ = records
    load = {s.id: (s.summer_opt_in, s.summer_load) for s in students}
    summer = sems[(sems["event"] == "studied") & sems["semester"].map(cur.is_summer)]
    for r in summer.itertuples():
        user, cap = load[r.student]
        assert user and r.credits <= cap, (r.student, r.semester)
    assert set(sems["source"].dropna()) <= {"semester1", "ranked", "drop_hardest", "all_left", "summer"}


def test_internship_only_before_a_summer_within_the_plan(cur):
    assert internship_allowed(cur, "252", ["CO3335", "CO4029"], 6)        # next is summer 253
    assert not internship_allowed(cur, "261", ["CO3335", "CO4029"], 7)    # next is 262
    assert internship_allowed(cur, "271", ["CO3335", "CO4029"], 9)        # past semester 8
    assert internship_allowed(cur, "261", ["CO3335"], 7)                  # last course left


def test_records_are_deterministic(cfg, students, records):
    again = run_records(cfg, students, 3)
    assert records[0].equals(again[0])
    assert records[2].equals(again[2])


def test_every_registration_is_legal(cur, students, records):
    o, _, tx = records
    assert record_problems(cur, students, o, tx) == []


def test_legality_check_catches_an_illegal_registration(cur, students, records):
    o, _, tx = records
    sid = int(tx["student"].iloc[0])
    bad = pd.concat([tx, pd.DataFrame([{"student": sid, "semester": "231", "course": "CO4337",
                                        "credits": 4, "attempt": 1, "score": 9.0, "passed": True,
                                        "year": 1, "transfer": False}])], ignore_index=True)
    assert any(p.startswith(f"student {sid} 231: CO4337") for p in record_problems(cur, students, o, bad))


def test_condition_courses_are_never_registered(cur, records):
    _, _, tx = records
    assert {"PE1003", "PE1005", "MI1003"} <= cur.conditions
    assert not set(tx["course"]) & cur.conditions


def test_school_underload_is_a_separate_warning_not_academic_warning(cfg, cur, students):
    # A high-performing student with a hard personal cap of 3 must produce real low-load terms.
    # This is deterministic; it does not rely on the old forced-suspension path making a 0-credit row.
    from synthetic.agent import record
    student = dataclasses.replace(students[0], preferred_load=(3, 3), english_met=0, theta=4.0)
    _, sems, _ = record(Context(cfg, cur, 3), student, load_official(cfg))
    under = [r for r in sems if r.get("event") == "studied" and not cur.is_summer(r["semester"])
             and r["credits"] < RULES.min_main_load]
    assert under
    assert all(r["load_warning"] == "below_minimum" for r in under)
    assert all(not r["suspended_next"] for r in under)
    assert all(not r.get("warning", "") for r in under)


def test_first_semester_is_the_official_plan(cfg, cur, students, records):
    _, _, tx = records
    off = load_official(cfg)
    first = {c for c in off["semesters"][0]["required"] if c not in cur.conditions}
    taken = tx[(tx["semester"] == cur.semesters[1]) & ~tx["transfer"].astype(bool)]
    for st in students:
        expected = first - (set(cur.english_courses) if st.english_met == 0 else set())
        assert set(taken.loc[taken["student"] == st.id, "course"]) == expected, st.id


def test_only_the_summer_after_the_internship_is_kept_empty(cur, records):
    _, sems, tx = records
    terms = tx[tx["course"].isin(cur.internships)]
    assert len(terms)
    for r in terms.itertuples():
        nxt = cur.next_term(r.semester)
        events = set(sems.loc[(sems["student"] == r.student) & (sems["semester"] == nxt), "event"])
        if cur.is_summer(nxt):
            assert events <= {"internship"}, (r.student, nxt)
            assert nxt not in set(tx.loc[tx["student"] == r.student, "semester"])
        else:
            assert "internship" not in events, (r.student, nxt)
    assert not sems[(sems["event"] == "internship") & ~sems["semester"].map(cur.is_summer)].any(axis=None)


def test_english_requirement_draws(cfg, cur):
    s = sample_students(2000, base_values(cfg["population"]), 1, cur)
    met = [x.english_met for x in s]
    lo, hi = cfg["population"]["english_later_after"]
    assert all(m is None or m == 0 or lo <= m <= hi for m in met)
    # base: P(entrance) = 0.5, P(later) = 0.5 * 0.5, P(never) = 0.25
    assert abs(np.mean([m == 0 for m in met]) - 0.5) < 0.04
    assert abs(np.mean([m is None for m in met]) - 0.25) < 0.04


@pytest.mark.parametrize("met", [0, 2, None])
def test_english_transfer_credit(cfg, cur, students, met):
    from synthetic.agent import record
    ctx = Context(cfg, cur, 3)
    s = dataclasses.replace(students[1], english_met=met)
    o, sems, rows = record(ctx, s, load_official(cfg))
    tx = pd.DataFrame(rows)
    moved = tx[tx["transfer"]]
    english = set(cur.english_courses)
    if met is None:
        assert moved.empty
        return
    assert set(moved["course"]) <= english and moved["score"].isna().all() and (moved["attempt"] == 0).all()
    graded = tx[~tx["transfer"] & tx["course"].isin(english)]
    assert set(moved["course"]) | set(graded.loc[graded["passed"], "course"]) == english
    when = moved["semester"].iloc[0]
    assert (graded["semester"] <= when).all()               # no English attempt after the transfer
    if met == 0:
        assert when == cur.start and graded.empty and moved["credits"].sum() == 8
    else:
        studied = [r["semester"] for r in sems if r.get("event") == "studied" and not cur.is_summer(r["semester"])]
        assert when >= studied[met - 1]
    if o["status"] == "graduated":
        assert cur.graduated(s.specialization, set(tx.loc[tx["passed"], "course"]))


def test_withdrawals_have_a_rule_reason(cur, students, records):
    o, _, tx = records
    w = o[o["status"] == "withdrawn"]
    assert set(w["reason"]) <= {"warned>2_consecutive", "suspended>2_consecutive",
                                "max_duration", "no_registration"}
    for s in students:
        if o.loc[o["student"] == s.id, "status"].iloc[0] != "graduated":
            continue
        passed = set(tx.loc[(tx["student"] == s.id) & tx["passed"], "course"])
        assert cur.graduated(s.specialization, passed)
        # Outside/surplus courses need not raise raw passed credits to the nominal 128.
        # Completeness is instead witnessed by all required groups plus whole free allocations.
        fx = normalize(cur.state_fixture(s.specialization, passed, (), cur.start))
        assert allocate_groups(fx, passed) is not None


def test_first_attempt_scores_reuse_the_record_draws(cfg, cur, students, records):
    ctx = Context(cfg, cur, 3)
    _, _, tx = records
    assert crn_problems(ctx, students, tx) == []
    bad = tx.copy()
    bad.loc[bad.index[0], "score"] += 0.1
    assert crn_problems(ctx, students, bad)


# --- plans and evaluation ---------------------------------------------------------

def test_canonical_names_free_electives_in_term_order():
    plan = {"242": ["FREE_6_2", "CO1"], "231": ["FREE_6_1"], "243": []}
    assert canonical(plan) == {"231": ["ELECTIVE_1"], "242": ["CO1", "ELECTIVE_2"]}
    assert canonical(plan, last_free_index({"ELECTIVE_2", "X"})) == \
        {"231": ["ELECTIVE_3"], "242": ["CO1", "ELECTIVE_4"]}


def test_allpass_plan_from_a_cut_state_completes(cfg, cur, students, records):
    _, _, tx = records
    s = students[1]
    g = tx[(tx["student"] == s.id) & (tx["semester"] <= "241")]
    passed = set(g.loc[g["passed"], "course"])
    failed = set(g.loc[~g["passed"] & ~g["course"].str.startswith("ELECTIVE_"), "course"]) - passed
    order = elective_order(cur, s, 3)
    plan = allpass_plan(cur, s, official_spec(cur, load_official(cfg), order), passed, failed, "241", 3)
    assert plan_completes(cur, s, plan, passed)
    assert plan_errors(cur, s, plan, passed, failed, "241") == []


# --- step 5 and recovery --------------------------------------------------------------

def test_recovery_on_noise_free_structure():
    rng = np.random.default_rng(0)
    rows = []
    u, v = rng.normal(0, 1.2, 400), rng.normal(0, 0.6, 40)
    for s in range(400):
        for c in range(40):
            rows.append((s, f"C{c}", 3, 1, 1, 6.0 + u[s] - v[c] + rng.normal(0, 1.0)))
    tx = pd.DataFrame(rows, columns=["student", "course", "credits", "attempt", "year", "score"])
    est = fit(tx)
    assert abs(est["noise_sd"] - 1.0) < 0.03
    assert abs(est["discrimination"] - u.std()) < 0.05
    assert abs(est["difficulty_sd"] - v.std() / est["discrimination"]) < 0.05



# --- step 3: cases -----------------------------------------------------------------------

def test_cases_are_reproducible_distinct_and_follow_the_records(cfg, cur, students, records):
    from synthetic.cases import select_cases, split
    o, sems, tx = records
    per_k = {0: 2, 1: 2, 3: 2}
    a = select_cases(cur, students, sems, tx, per_k, 7)
    b = select_cases(cur, students, sems, tx, per_k, 7)
    assert a.equals(b)
    assert a["student"].is_unique
    assert set(a["k"]) <= set(per_k) and (a.groupby("k").size() <= pd.Series(per_k)).all()
    for r in a.itertuples():
        g = tx[(tx["student"] == r.student) & (tx["semester"] <= r.current)]
        if r.k == 0:
            assert r.current == cur.start and r.record_type == "enrollment"
        else:
            assert set(split(r.passed)) == set(g.loc[g["passed"], "course"])


def test_skip_after_states_the_internship_summer_and_a_suspension(cur):
    from synthetic.cases import skip_after
    rows = pd.DataFrame({"semester": ["252", "253", "261", "262"],
                         "event": ["studied", "internship", "suspended", "studied"]})
    assert skip_after(cur, rows, "252") == ["253", "261"]
    assert skip_after(cur, rows, "261") == []


# --- plan-free agent and anchors (2026-12-03) -------------------------------------
def test_anchor_records_parse(cfg, cur):
    terms, first = real_rows(cur, load_anchors(cfg))
    assert terms["record"].nunique() == 5
    f = first.set_index(["record", "course"])["k"]
    assert f[(3, "SP1031")] == 3 and f[(3, "SP1037")] == 5     # summers 233, 243 count as the next main
    assert f[(4, "MT1003")] == 1                                # first attempt (failed), not the retake
    assert f[(4, "SP1007")] == 7                                # 242 entry removed (user, 2026-12-03)
    assert not set(first["course"]) & cur.conditions
    t4 = terms[(terms["record"] == 4) & (terms["term"] == "242")]
    assert t4["credits"].item() == 15


def test_anchor_records_are_consistent(cfg, cur):
    """Typing errors in docs/REAL-STUDENT-RECORD.md: a term code given twice or out of order shifts every
    later main semester; a course row whose credits differ from the curriculum changes the term loads."""
    credits = {c["code"]: c["credits"] for c in cur.raw["courses"]}
    for r, rec in enumerate(load_anchors(cfg), start=1):
        codes = [code for code, _ in rec]
        assert codes == sorted(set(codes)), f"record {r}: term codes not unique and increasing: {codes}"
        wrong = [(code, row[0], row[1], credits[row[0]]) for code, rows in rec for row in rows
                 if row[0] in credits and row[1] != credits[row[0]]]
        assert not wrong, f"record {r}: (term, course, credits in the record, in the curriculum): {wrong}"


def test_anchor_improvement_retakes():
    """A retake counts only after a passed attempt: 'Pass' or a score >= 4.0 (grade D included)."""
    rec = [("231", [("A", 3, "3.9 - F - 0.0", ""), ("B", 3, "4.6 - D  - 1.0", ""), ("C", 3, "Pass", "")]),
           ("232", [("A", 3, "6.0 - C - 2.0", ""), ("B", 3, "8.0 - B+ - 3.5", ""), ("D", 3, "Fail", "")]),
           ("241", [("C", 3, "Pass", "Improvement retake"), ("D", 3, "Pass", ""), ("D", 3, "Pass", "")])]
    assert improvement_retakes(rec) == [("232", "B"), ("241", "C")]


def test_free_semester_one_is_set_with_english_one_only_when_needed(cfg, cur, students):
    ctx, off = Context(cfg, cur, 3), load_official(cfg)
    for met, n in ((0, 14), (None, 16)):
        st = dataclasses.replace(students[0], english_met=met)
        state = State(current="223", passed=set(cur.english_courses) if met == 0 else set())
        b, src = free_main(ctx, st, state, "231", 1, off, elective_order(cur, st, 3), taste(ctx, st))
        assert src == "semester1" and sum(slot_credits(cur, st.specialization, b).values()) == n
        assert ("LA1003" in b) == (met is None)


def test_chains_head_the_blocking_courses(cur):
    ch = _chains(cur, cur.specializations[0])
    assert ch["SP1031"] == 4 and ch["LA1003"] == 3 and ch["CO3335"] == 2 and ch["CO4337"] == 0


def test_free_ranking_is_legal_failed_first_required_before_electives(cfg, cur, students):
    off = load_official(cfg)
    st = dataclasses.replace(students[0], english_met=0, preferred_load=(19, 22))
    done = {c for s in off["semesters"][:4] for c in s["required"]} - cur.conditions - {"MT1005"}
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in done}, "242")
    state.failed_open = {"MT1005"}
    ctx.agent.update(rank_noise=0.0)
    order = elective_order(cur, st, 3)
    r = ranked(ctx, st, state, "251", 5, order, taste(ctx, st))
    assert r[0] == "MT1005"
    assert cur.individually_legal(st.specialization, state.passed, state.failed_open, "242", "251", r) == r
    req = next(g for g in cur.groups(st.specialization) if g["kind"] == "required" and not g.get("_free_slots"))
    kinds = [c in req["members"] for c in r[1:]]
    assert kinds == sorted(kinds, reverse=True)                     # required, then electives
    cr = cur.credits(st.specialization)
    for g in cur.groups(st.specialization):                          # never more than a group needs
        if g["kind"] == "elective" and cur.elective_group_key(g):
            assert sum(cr[c] for c in r if c in g["members"]) <= g["required_credits"]
    b, src = free_main(ctx, st, state, "251", 5, off, order, taste(ctx, st))
    assert src == "ranked" and "MT1005" in b
    assert sum(slot_credits(cur, st.specialization, b).values()) <= 22
    assert not cur.registration_errors(st.specialization, state.passed, state.failed_open, "242", "251", b)


def test_free_ranking_keeps_the_advised_order(cfg, cur, students):
    off = load_official(cfg)
    st = dataclasses.replace(students[0], english_met=0)
    done = {c for s in off["semesters"][:2] for c in s["required"]} - cur.conditions
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in done}, "232")
    r = ranked(ctx, st, state, "241", 3, elective_order(cur, st, 3), taste(ctx, st))
    assert "SP1031" in r and "SP1033" not in r                      # SP1031 advised before SP1033
    state.passed.add("SP1031")
    assert "SP1033" in ranked(ctx, st, state, "241", 3, elective_order(cur, st, 3), taste(ctx, st))


def test_free_semester_two_holds_no_sp_course(cfg, cur, students):
    off = load_official(cfg)
    st = dataclasses.replace(students[0], english_met=0, preferred_load=(19, 22))
    sem1 = {c for c in off["semesters"][0]["required"]} - cur.conditions
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in sem1}, "231")
    order = elective_order(cur, st, 3)
    assert not [c for c in ranked(ctx, st, state, "232", 2, order, taste(ctx, st)) if c.startswith("SP")]
    state.passed |= {c for c in off["semesters"][1]["required"]} - cur.conditions
    state.current = "232"
    assert [c for c in ranked(ctx, st, state, "241", 3, order, taste(ctx, st)) if c.startswith("SP")]


def test_free_internship_first_when_its_window_is_open(cfg, cur, students):
    off = load_official(cfg)
    st = dataclasses.replace(students[0], preferred_load=(14, 17), english_met=0)
    done = {c for s in off["semesters"][:5] for c in s["required"]} - cur.conditions
    ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in done}, "251")
    order = elective_order(cur, st, 3)
    r = ranked(ctx, st, state, "252", 6, order, taste(ctx, st))
    assert r[0] == "CO3335"
    assert "CO3335" not in ranked(ctx, st, state, "261", 7, order, taste(ctx, st))   # 262 follows, not a summer


def test_free_summer_only_for_summer_users_within_their_load(cfg, cur, students):
    off = load_official(cfg)
    passed = {c for s in off["semesters"][:2] for c in s["required"]} - cur.conditions
    for load in (2, 6):
        st = dataclasses.replace(students[0], summer_opt_in=True, summer_load=load, english_met=0)
        ctx, state = _ctx_state(cfg, cur, {c: 8.0 for c in passed}, "232")
        b = free_summer(ctx, st, state, "233", 3, elective_order(cur, st, 3), taste(ctx, st))
        assert b and not set(b) & passed and not set(b) & cur.internships
        assert sum(slot_credits(cur, st.specialization, b).values()) <= load
        assert not cur.registration_errors(st.specialization, state.passed, set(), "232", "233", b,
                                           cur.summers_from(cur.start))
    st = dataclasses.replace(students[0], summer_opt_in=False)
    assert free_summer(ctx, st, state, "233", 3, elective_order(cur, st, 3), taste(ctx, st)) == []


def _ctx_state(cfg, cur, passed_scores, current):
    ctx = Context(cfg, cur, 3)
    st = State(current=current, passed=set(passed_scores), best=dict(passed_scores),
               attempts={c: 1 for c in passed_scores})
    return ctx, st
