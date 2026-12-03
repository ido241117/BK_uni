"""Test set of partial student records (evaluation/partial_record_testset): factors, sampling, state pool, prompt."""

from __future__ import annotations

import pytest

from evaluation.partial_record_testset.factors import (LEVELS, combinations, covers_all_pairs, fails_level,
                                        progress_level)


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
    from evaluation.partial_record_testset.build import state_pool
    cfg, cur, students, sems, tx = small_pool
    pool = state_pool(cur, students, sems, tx)
    assert len(pool) and pool["k"].between(1, 7).all()
    for r in pool.itertuples():
        assert r.progress == progress_level(r.k)
        assert r.fails == fails_level(len([c for c in r.failed.split("|") if c]))
        assert (r.transfer == "english") == bool(r.transferred)
        assert not set(r.failed.split("|")) & set(r.passed.split("|")) - {""}


def test_case_settings_reach_the_planner_input(small_pool):
    from evaluation.partial_record_testset.build import scenario_of, state_pool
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
    from evaluation.partial_record_testset.build import scenario_of, state_pool
    from evaluation.partial_record_testset.prompt import render
    cfg, cur, students, sems, tx = small_pool
    row = state_pool(cur, students, sems, tx).iloc[-1].to_dict()
    st = students[row["student"]]
    fx, sc = scenario_of(cur, st, row, {"load": "light", "interests": "stated"}, "272")
    text = render(fx, sc, [], {"CO2001"})
    assert f"Current term (finished): {row['current']}" in text
    assert "at most 14 credits" in text and "finish by 272" in text
    assert "- CO2001, 3, summer" in text or "CO2001" in row["passed"]
    assert "school minimum" not in text and "holds no other course" not in text
    for c in [x for x in row["failed"].split("|") if x]:
        assert c in text.split("Failed, not yet passed:")[1].splitlines()[0]
