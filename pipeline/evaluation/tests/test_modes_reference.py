"""Known answers for the brute-force mode reference (evaluation/mode_cases/reference.py), worked out by hand."""
from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.mode_cases.reference import (Instance, check, explanations, minimal_hitting_sets, repairs, violations,
                                        soft_cores)

TERMS = ["251", "252", "253", "261", "262"]  # every term listed; summer 253 not opened


def inst(**kw) -> Instance:
    base = {"terms": TERMS, "current": "252", "courses": {"A": 3, "B": 3}, "required": ["A", "B"],
            "max_load": 3, "min_load": 0}
    base.update(kw)
    return Instance(*to_input(base))


# H1: B needs A first; B is locked in 261; 3 credits per term.
#   A in 253 breaks skip(253) only; A in 261 + B in 262 breaks pin only; A in 262 breaks m3 only.
#   So every explanation contains pin, skip(253) and m3, and these three already leave no plan.
H1 = dict(prereq=[["B", "A"]], locked={"B": "261"})
PIN, SKIP, M3 = ("pin", ("B", "261")), ("skip", "253"), ("m3", ("B", "A"))


def test_h1_check() -> None:
    assert check(inst(**H1), {"A": "261", "B": "261"}) == {M3}  # school overload is soft, not wl/cap


def test_h1_repairs_explanations_and_duality() -> None:
    i = inst(**H1)
    assert repairs(i) == [frozenset({PIN}), frozenset({SKIP})]
    assert explanations(i) == [frozenset({PIN, SKIP, M3})]
    assert soft_cores(i) == [frozenset({PIN, SKIP})]
    assert soft_cores(i) == minimal_hitting_sets(repairs(i))  # hitting-set duality


def test_h2_feasible_instance() -> None:
    i = inst()
    assert repairs(i) == [frozenset()]  # nothing to give up
    assert explanations(i) == []
    assert check(i, {"A": "261", "B": "262"}) == frozenset()


def test_h2b_courses_that_count_nowhere_need_a_request() -> None:
    for extra in ({"outside": ["X"], "free": {"credits": 0, "per": 3}}, {}):  # outside course; no group at all
        base = {"courses": {"A": 3, "X": 3}, "required": ["A"], **extra}
        assert check(inst(**base), {"A": "261", "X": "261"}) == {("surplus", "X")}
        assert check(inst(**base, locked={"X": "261"}), {"A": "261", "X": "261"}) == frozenset()


def test_h2c_fractional_excess_cannot_satisfy_origin_and_free_groups() -> None:
    i = inst(courses={"A": 3, "B": 3, "C1": 4, "C2": 4, "C3": 4, "C4": 4},
             required=["A", "B"],
             electives=[{"name": "C", "credits": 15,
                         "members": ["C1", "C2", "C3", "C4"]}],
             free={"credits": 1, "per": 1})
    plan = {c: "261" for c in i.courses if not c.startswith("FREE_")}
    assert check(i, plan) == {("grad", ("cr", "Free (o trong)"))}


def test_h3_school_overload_needs_no_student_cap_relaxation() -> None:
    # A's 6 credits in the only (closed) term break only skip. Its 3-credit school excess is S11,
    # not wl/cap, so opening that one soft term is the sole repair and there is no hard conflict.
    i = Instance(*to_input({"terms": ["251", "252", "253"], "current": "252", "courses": {"A": 6},
                            "required": ["A"], "max_load": 3, "min_load": 0}))
    assert repairs(i) == [frozenset({("skip", "253")})]
    req = [("grad", ("comp", "Required")), ("grad", "total")]
    # With every family forced on, the closed term and each graduation requirement still conflict;
    # school overload itself contributes no explanation family.
    assert set(explanations(i)) == {frozenset({("skip", "253"), r}) for r in req}
    assert soft_cores(i) == [frozenset({("skip", "253")})]


def test_minimal_hitting_sets_small() -> None:
    assert set(minimal_hitting_sets([{1, 2}, {2, 3}])) == {frozenset({2}), frozenset({1, 3})}
    assert minimal_hitting_sets([]) == [frozenset()]
    assert minimal_hitting_sets([set(), {1}]) == []


def test_missing_term_is_refused() -> None:
    with pytest.raises(ValueError, match="253 is missing"):
        Instance(*to_input({"terms": ["251", "252", "261"], "current": "252", "courses": {"A": 3},
                            "required": ["A"], "max_load": 3, "min_load": 0}))


# --- Cross-check with the validator on every case instance of the ASP suite ----------------
# p2 (nothing after graduation) is a planning restriction of the engine that the validator does not
# check. So on every plan: validator accepts <=> some allocation of the electives breaks nothing
# but p2.
import copy  # noqa: E402
import itertools  # noqa: E402

from evaluation.constraint_cases.case_input import case_name, case_paths, load  # noqa: E402

# Rules outside the reference: request switches it does not model and courses reported as offered.
# Free allocation, including slots and raw outside candidates, is in scope.
OUT_OF_REFERENCE = {"term_min", "frozen", "assumed_fail", "offered"}
from evaluation.mode_cases.reference import _calendar_after  # noqa: E402
from evaluation.validate import validate_plan  # noqa: E402


def _complete_terms(instance: dict) -> dict:
    """List the calendar terms a case leaves out (closed summers), as the reference requires."""
    out, code = [instance["terms"][0]], instance["terms"][0]
    while code != instance["terms"][-1]:
        code = _calendar_after(code)
        out.append(code)
    return dict(copy.deepcopy(instance), terms=out)


def _case_instances():
    for path in case_paths():
        case = load(path)
        if OUT_OF_REFERENCE & set(case.get("rules", [])):
            continue
        yield case_name(path), _complete_terms(case["instance"])


@pytest.mark.parametrize("name, instance", list(_case_instances()), ids=lambda x: x if isinstance(x, str) else "")
def test_reference_agrees_with_validator(name: str, instance: dict) -> None:
    fx, sc = to_input(instance)
    i = Instance(fx, sc)
    if (len(i.terms) + 1) ** len(i.courses) > 20_000:
        pytest.skip("too many plans for this cross-check")
    for choice in itertools.product([None, *i.terms], repeat=len(i.courses)):
        plan = {c: s for c, s in zip(i.courses, choice) if s is not None}
        rows = [{"semester_code": s, "courses": [c for c, u in plan.items() if u == s]} for s in set(plan.values())]
        broken = [{k for k in v if k[0] != "p2"} for v in violations(i, plan)]
        assert (validate_plan(fx, sc, rows) == []) == (set() in broken), (plan, broken, validate_plan(fx, sc, rows))


# --- planner.lp modes against the reference (hand instances H1-H3) ---------------------------
from evaluation.mode_cases.engine_modes import EngineModes  # noqa: E402
from evaluation.mode_cases.reference import repairs as ref_repairs  # noqa: E402

HAND = {
    "H1": dict(prereq=[["B", "A"]], locked={"B": "261"}),
    "H2": {},
    "H3": dict(terms=["251", "252", "253"], courses={"A": 6}, required=["A"]),
}


@pytest.mark.parametrize("name", HAND)
def test_engine_modes_match_reference(name: str) -> None:
    base = {"terms": TERMS, "current": "252", "courses": {"A": 3, "B": 3}, "required": ["A", "B"],
            "max_load": 3, "min_load": 0}
    base.update(HAND[name])
    fx, sc = to_input(base)
    ref, eng = Instance(fx, sc), EngineModes(fx, sc)
    assert set(eng.repairs(20)) == set(ref_repairs(ref))
    assert set(eng.explanations(20)) == set(explanations(ref))
    draft = {"A": "261", "B": "261"} if "B" in base["courses"] else {"A": base["terms"][-1]}
    assert eng.check(draft) == check(ref, draft)
