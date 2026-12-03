"""Known answers for the brute-force mode reference (evaluation/mode_cases/reference.py), worked out by hand."""
from __future__ import annotations

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.mode_cases.reference import (Instance, check, explanations, minimal_hitting_sets, repairs,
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
    assert check(inst(**H1), {"A": "261", "B": "261"}) == {M3, ("wl", "261"), ("cap", "261")}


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


def test_h3_conflict_among_school_rules_only() -> None:
    # A has 6 credits, every term holds 3, and 253 is the only term left: no plan, and no
    # student decision to give up. Each explanation picks one of skip/wl/cap for 253 (A placed
    # there) and one of the two requirements A fills (A left out).
    i = Instance(*to_input({"terms": ["251", "252", "253"], "current": "252", "courses": {"A": 6},
                            "required": ["A"], "max_load": 3, "min_load": 0}))
    assert repairs(i) == []
    term = [("skip", "253"), ("wl", "253"), ("cap", "253")]
    req = [("grad", ("comp", "Required")), ("grad", "total")]
    assert set(explanations(i)) == {frozenset({a, b}) for a in term for b in req}
    assert soft_cores(i) == [frozenset()]  # the hard families alone are unsatisfiable


def test_minimal_hitting_sets_small() -> None:
    assert set(minimal_hitting_sets([{1, 2}, {2, 3}])) == {frozenset({2}), frozenset({1, 3})}
    assert minimal_hitting_sets([]) == [frozenset()]
    assert minimal_hitting_sets([set(), {1}]) == []


def test_missing_term_is_refused() -> None:
    with pytest.raises(ValueError, match="253 is missing"):
        Instance(*to_input({"terms": ["251", "252", "261"], "current": "252", "courses": {"A": 3},
                            "required": ["A"], "max_load": 3, "min_load": 0}))


# --- Cross-check with the validator on every case instance of the ASP suite ----------------
# The validator holds the school rules; p2 (nothing after graduation) and surplus are planning
# restrictions of the engine that it does not check. So on every plan: validator accepts <=>
# the reference finds nothing but p2/surplus.
import copy  # noqa: E402
import itertools  # noqa: E402

from evaluation.constraint_cases.case_input import case_name, case_paths, load  # noqa: E402

# Rules outside the reference (evaluation/mode_cases/README.md, "Out of scope"): the request rules
# the reference does not model, the free-elective slots and courses reported as offered.
OUT_OF_REFERENCE = {"term_min", "summer_course", "frozen", "assumed_fail", "free", "offered"}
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
        school = {k for k in check(i, plan) if k[0] not in ("p2", "surplus")}
        assert (validate_plan(fx, sc, rows) == []) == (not school), (plan, school, validate_plan(fx, sc, rows))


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
