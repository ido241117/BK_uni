"""R1 parity for every ASP engine family used by the speed-study evaluation."""
from __future__ import annotations

import pytest

from evaluation.asp_speed_study import engines
from evaluation.constraint_cases.case_input import to_input
from evaluation.validate import validate_plan
from planner.model.report import objective

VARIANTS = ("old", "patched:carry+once+offer+mile+sums+grad", "new", "opt")


def instance(term: str, student_cap: int | None = None) -> dict:
    credits = {"A": 13, "B": 13} if term == "261" else {"A": 7, "B": 6}
    out = {"terms": ["251", "252", "253", "261", "262"], "current": "252",
           "courses": credits, "required": ["A", "B"], "max_load": 25, "min_load": 11,
           "locked": {"A": term, "B": term}}
    if term == "253":
        out["summer_opt_in"] = ["253"]
    if student_cap is not None:
        out["max_credits"] = student_cap
    return out


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("term, school_max", [("261", 25), ("253", 12)])
def test_all_study_asp_engines_allow_school_overload(variant: str, term: str, school_max: int) -> None:
    fx, sc = to_input(instance(term))
    facts, ctx = engines.study_input(fx, sc)
    run = engines.solve(variant, facts, ctx, time_limit=10.0)

    assert run["status"] == "OPTIMAL", (variant, run["status"])
    assert validate_plan(fx, sc, engines.plan_rows(run, ctx)) == []
    # The shared scorer maps S11 before S1, independently of engine-specific cost-tuple sentinels.
    plan = {c: row["semester_code"] for row in engines.plan_rows(run, ctx) for c in row["courses"]}
    assert objective(ctx["fixture"], sc, plan)[0] == sum(c["credits"] for c in fx["courses"]) - school_max


@pytest.mark.parametrize("variant", VARIANTS)
def test_all_study_asp_engines_keep_student_cap_hard(variant: str) -> None:
    fx, sc = to_input(instance("261", student_cap=25))
    facts, ctx = engines.study_input(fx, sc)
    run = engines.solve(variant, facts, ctx, time_limit=10.0)
    assert run["status"] == "UNSAT"
