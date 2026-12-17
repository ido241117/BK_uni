"""Test set of partial student records (evaluation/solver_vs_llm): factors, sampling, state pool, prompt."""

from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.solver_vs_llm.build import graduation_term
from planner.solvers.llm.prompt import render
from evaluation.solver_vs_llm.factors import (LEVELS, combinations, covers_all_pairs, fails_level,
                                        progress_level)


def test_prompt_exposes_free_allocations_and_their_constraints():
    inst = {"terms": ["251", "252", "261"], "current": "252",
            "courses": {"A": 3, "X": 3, "Z": 3}, "required": ["A"], "outside": ["X"],
            "electives": [{"name": "D", "credits": 3, "transferable": False, "members": ["Z"]}],
            "free": {"credits": 0, "per": 3}, "min_load": 0, "max_load": 30}
    fx, sc = to_input(inst)
    text = render(fx, sc)
    assert "- X, 3, terms 1 2 3" in text
    assert "D: 3 credits, from Z" in text
    assert "may count in another group that lists it and still needs credits" in text
    assert "Do not plan a new course that counts in no requirement group" in text
    assert "at most one group" in text
    assert "Free (o trong): 0 credits, from X" in text  # D is not transferable: Z is not listed
    assert "First minimize S11 deviation" in text


def test_builder_reads_graduation_term_without_using_s11_as_an_index():
    result = {"cpsat": {"graduation_semester": "261", "value": [9, 2, 30],
                        "plan": {"261": ["A"], "262": ["B"]}}}
    assert graduation_term({}, result) == "261"
    fx, _ = to_input({"terms": ["251", "252", "261", "262"], "current": "252",
                       "courses": {"A": 3, "B": 3}, "required": ["A", "B"],
                       "min_load": 0, "max_load": 30})
    assert graduation_term(fx, {"cpsat": {"value": [0, 2, 6]}}) == "262"


def _run(status, value=None, invalid=()):
    return {"status": status, "value": value, "invalid": list(invalid), "seconds": 0.1}


@pytest.mark.parametrize("c, o, why, ref, proven", [
    # unproven plans are kept: the better plan is the reference
    (_run("OPTIMAL", [0, 3, 10]), _run("SAT_NOT_PROVEN_OPTIMAL", [0, 3, 10]), "kept", "cpsat", True),
    (_run("OPTIMAL", [0, 3, 10]), _run("TIMEOUT"), "kept", "cpsat", True),
    (_run("SAT_NOT_PROVEN_OPTIMAL", [0, 4, 12]), _run("SAT_NOT_PROVEN_OPTIMAL", [0, 3, 11]), "kept", "opt", False),
    (_run("TIMEOUT"), _run("SAT_NOT_PROVEN_OPTIMAL", [1, 5, 9]), "kept", "opt", False),
    # equal values: the proven plan is the reference
    (_run("SAT_NOT_PROVEN_OPTIMAL", [0, 3, 10]), _run("OPTIMAL", [0, 3, 10]), "kept", "opt", True),
    # still discarded
    (_run("UNSAT"), _run("UNSAT"), "infeasible", None, None),
    (_run("UNSAT"), _run("SAT_NOT_PROVEN_OPTIMAL", [0, 3, 10]), "solvers disagree", None, None),
    (_run("TIMEOUT"), _run("TIMEOUT"), "no plan", None, None),
    (_run("TIMEOUT"), _run("UNSAT"), "no plan", None, None),
    (_run("OPTIMAL", [0, 3, 10], ["H9"]), _run("OPTIMAL", [0, 3, 10]), "plan rejected", None, None),
    (_run("OPTIMAL", [0, 3, 10]), _run("OPTIMAL", [0, 4, 10]), "solvers disagree", None, None),
])
def test_verdict_keeps_unproven_plans(c, o, why, ref, proven):
    from evaluation.solver_vs_llm.build import verdict
    res = {"cpsat": c, "opt": o}
    assert verdict(res).startswith(why)
    assert res.get("reference") == ref and res.get("proven") == proven


def test_graduation_term_reads_the_reference_solver():
    fx, _ = to_input({"terms": ["251", "252", "261", "262"], "current": "252",
                       "courses": {"A": 3, "B": 3}, "required": ["A", "B"],
                       "min_load": 0, "max_load": 30})
    res = {"cpsat": {"value": [0, 2, 6]}, "opt": {"value": [0, 1, 6]}, "reference": "opt"}
    assert graduation_term(fx, res) == "261"


def test_levels_of_natural_factors():
    assert [progress_level(k) for k in range(1, 8)] == ["early"] * 2 + ["middle"] * 2 + ["late"] * 3
    assert [fails_level(n) for n in (0, 1, 2, 5)] == ["0", "1", "2+", "2+"]


def test_combinations_cover_every_pair_reproducibly_without_repeats():
    a = combinations(12, 2026)
    assert covers_all_pairs(a)
    assert a == combinations(12, 2026) and a != combinations(12, 7)
    big = combinations(120, 2026)
    assert len({tuple(sorted(c.items())) for c in big}) == 120
    assert big[:12] == a
    assert all(set(c) == set(LEVELS) and all(c[k] in LEVELS[k] for k in c) for c in big)


def test_too_few_combinations_cannot_cover_every_pair():
    assert not covers_all_pairs(combinations(8, 2026))      # 3 x 3 levels need at least 9


@pytest.fixture(scope="module")
def small_pool():
    from synthetic.curriculum import Curriculum, load_config
    from synthetic.run import make_students, run_records
    cfg = load_config()
    cur = Curriculum(cfg)
    students = make_students(cfg, 12, 3, cur)
    _, sems, tx = run_records(cfg, students, 3)
    return cfg, cur, students, sems, tx


def test_state_pool_labels_follow_the_records(small_pool):
    from evaluation.solver_vs_llm.build import state_pool
    cfg, cur, students, sems, tx = small_pool
    pool = state_pool(cur, students, sems, tx)
    assert len(pool) and pool["k"].between(1, 7).all()
    for r in pool.itertuples():
        assert r.progress == progress_level(r.k)
        assert r.fails == fails_level(len([c for c in r.failed.split("|") if c]))
        assert (r.transfer == "english") == bool(r.transferred)
        assert not set(r.failed.split("|")) & set(r.passed.split("|")) - {""}


def test_case_settings_reach_the_planner_input(small_pool):
    from evaluation.solver_vs_llm.build import scenario_of, state_pool
    cfg, cur, students, sems, tx = small_pool
    row = state_pool(cur, students, sems, tx).iloc[0].to_dict()
    st = students[row["student"]]
    _, sc = scenario_of(cur, st, row, {"load": "light", "interests": "none"}, "271", None,
                        [("CO2001", "262")])
    assert sc["max_credits"] == 14 and sc["graduate_by"] == "271" and "interests" not in sc
    assert sc["not_offered"] == [{"course_code": "CO2001", "semester_code": "262"}]
    _, sc = scenario_of(cur, st, row, {"load": "preferred", "interests": "stated"})
    assert sc["max_credits"] == st.preferred_load[1] and "graduate_by" not in sc
    assert sc.get("interests") == list(st.interests)


def test_prompt_states_the_case_and_no_rule_the_solvers_lack(small_pool):
    from evaluation.solver_vs_llm.build import scenario_of, state_pool
    from planner.solvers.llm.prompt import render
    cfg, cur, students, sems, tx = small_pool
    row = state_pool(cur, students, sems, tx).iloc[-1].to_dict()
    st = students[row["student"]]
    fx, sc = scenario_of(cur, st, row, {"load": "light", "interests": "stated"}, "272")
    text = render(fx, sc)
    assert f"Current term (finished): {row['current']}" in text
    assert "at most 14 credits" in text and "finish by 272" in text
    assert "- CO2001, 3, terms" in text or "CO2001" in row["passed"]
    assert "Interests" not in text
    assert "school minimum" not in text and "holds no other course" not in text
    for c in [x for x in row["failed"].split("|") if x]:
        assert c in text.split("Failed, not yet passed:")[1].splitlines()[0]


def test_prompt_uses_accumulated_credit_gate_when_thresholds_are_active():
    from planner.solvers.llm.prompt import render
    from planner.model.input import curriculum_fixture

    text = render(curriculum_fixture(), {"in_progress_results": {}})
    assert "level 2 requires at least 28 accumulated counted credits passed before its term" in text
    assert "levels 3 and above require at least 56. Study year follows these accumulated-credit thresholds" in text
    assert "not the cohort year" in text and "Term YYS is study year" not in text


def test_prompt_falls_back_to_cohort_year_without_credit_thresholds():
    from planner.solvers.llm.prompt import render
    from planner.model.input import curriculum_fixture

    fx = curriculum_fixture()
    fx["rules"].pop("year_by_credits")
    text = render(fx, {"in_progress_results": {}})
    assert "Term YYS is study year YY - 23 + 1" in text
    assert "level 2 from study year 2, level 3 and above from study year 3" in text
    assert "Study year follows these accumulated-credit thresholds" not in text


def test_prompt_renders_named_offering_precedence_and_summer_overrides():
    from planner.solvers.llm.prompt import render
    from planner.model.input import curriculum_fixture

    fx = curriculum_fixture()
    fx["offering_history"].update({"CO2001": ["1", "2"], "CO2011": ["1", "2"]})
    fx["offerings"]["records"] = [
        {"course_code": "CO2003", "semester_code": "262", "status": "confirmed"},
        {"course_code": "CO2001", "semester_code": "253", "status": "not-offered"},
        {"course_code": "CO2011", "semester_code": "253", "status": "confirmed"},
        {"course_code": "CO2007", "semester_code": "271", "status": "not-offered"},
    ]
    scenario = {
        "in_progress_results": {},
        "offered": [{"course_code": "CO2001", "semester_code": "253"}],
        "not_offered": [{"course_code": "CO2003", "semester_code": "262"}],
    }
    text = render(fx, scenario)
    assert "student not offered takes precedence over student offered" in text
    assert "- CO2003 in 262: student not offered (forbidden; highest named-record precedence)." in text
    assert "- CO2003 in 262: curriculum confirmed" in text
    # Both kinds of named positive record can reopen a summer excluded by offering history.
    assert "- CO2001 in 253: student offered" in text
    assert "- CO2001 in 253: curriculum not-offered" in text
    assert "- CO2011 in 253: curriculum confirmed" in text
    assert "- CO2007 in 271: curriculum not-offered (forbidden unless student offered overrides it)." in text
