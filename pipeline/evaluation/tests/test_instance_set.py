"""Instance-set builder pieces that need no solver (evaluation/instance_set.py) and the benchmark goal set."""
from __future__ import annotations

import pytest

from evaluation import instance_set as I


@pytest.fixture(scope="module")
def case():
    from evaluation.solver_vs_llm.restore import load_cases
    return next(c for c in load_cases() if c.split == "test")


def test_json_diff_lists_dicts_and_values():
    a = {"x": [1, 2], "y": {"z": 1}, "gone": 0}
    b = {"x": [2, 3], "y": {"z": 2}, "new": 1}
    d = I.json_diff(a, b)
    assert {"path": "/x", "added": [3]} in d and {"path": "/x", "removed": [1]} in d
    assert {"path": "/y/z", "from": 1, "to": 2} in d
    assert {"path": "/gone", "removed": 0} in d and {"path": "/new", "added": 1} in d
    assert I.json_diff(a, a) == []


def test_d1_duplicates_group_c_with_same_credits_groups_and_level(case):
    from planner.model.facts import course_level
    fx = case.fixture
    new = I.variant_d1(fx)
    members = I._group_c(fx)["members"]
    dup = {I._dup_code(c) for c in members}
    assert len(dup) == len(members) == 44
    assert not dup & {c["code"] for c in fx["courses"]}
    credits = {c["code"]: c["credits"] for c in new["courses"]}
    assert all(credits[I._dup_code(c)] == credits[c] and course_level(I._dup_code(c)) == course_level(c)
               for c in members)
    for g_old, g_new in zip(fx["course_groups"], new["course_groups"]):
        assert set(g_new["members"]) == set(g_old["members"]) | {I._dup_code(c) for c in g_old["members"] if c in members}
    assert fx["courses"] != new["courses"]               # the input is not modified in place
    assert len(I.variant_d1(fx)["courses"]) == len(new["courses"])


def test_d2_marks_every_second_open_regular_term(case):
    fx = case.fixture
    new = I.variant_d2(fx)
    added = new["offerings"]["records"][len(fx["offerings"]["records"]):]
    assert added and all(r["status"] == "not-offered" and not r["semester_code"].endswith("3") for r in added)
    terms = [t for t in I._terms(fx) if I._main(t)]
    for i, c in enumerate(sorted(I._group_c(fx)["members"])):
        types = set(fx["offering_history"].get(c) or ["1", "2", "3"])
        open_terms = [t for t in terms if t[-1] in types]
        closed = {r["semester_code"] for r in added if r["course_code"] == c}
        assert closed == {t for j, t in enumerate(open_terms) if j % 2 == i % 2}


def test_d6_raises_the_milestones_by_five_percent(case):
    new = I.variant_d6(case.fixture)["rules"]["graduation_thresholds"]
    assert new == {"internship": 0.6825, "specialized_project": 0.735, "thesis": 0.86625}


def test_draft_messages_must_be_traced_to_every_edit():
    msg = ["CO2003: chua dat tien quyet CO1027", "ky 251: 20 TC vuot toi da 17"]
    assert I._attributed(msg, ("before_prerequisite", "exceed_cap"))
    assert not I._attributed(msg, ("before_prerequisite",))                 # a message without an edit
    assert not I._attributed(msg[:1], ("before_prerequisite", "exceed_cap"))  # an edit without a message


def test_merge_appends_lists_and_replaces_values():
    sc = {"locked": [{"course_code": "A", "semester_code": "1"}], "max_credits": 18}
    out = I._merge(sc, {"locked": [{"course_code": "B", "semester_code": "2"}], "max_credits": 16})
    assert [x["course_code"] for x in out["locked"]] == ["A", "B"] and out["max_credits"] == 16
    assert len(sc["locked"]) == 1


def test_shared_goals_drop_the_asp_only_goals_and_restore(case):
    from evaluation.goals import shared_goals
    from planner.model import facts
    before = facts.goal_order(case.fixture, case.scenario)
    with shared_goals():
        inside = facts.goal_order(case.fixture, case.scenario)
    assert inside == [g for g in before if g not in facts.SOLVER_GOALS]
    assert facts.goal_order(case.fixture, case.scenario) == before
