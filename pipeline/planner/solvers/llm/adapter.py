"""LLM solver: prompt -> local model -> strict parse -> validator gate -> planner result.

    from planner.solvers.llm.adapter import solve
    with study_goals():                                   # evaluation.goals: S11, S1, S2
        result = solve(fixture, scenario, transport, seed)
    result["status"]              "SAT_NOT_PROVEN_OPTIMAL" (valid plan) or "NO_PLAN"
    result["solver_details"]      outcome, candidate, violations, completion record, prompt hash

An LLM answer is never ``OPTIMAL`` (equal goal values are an evaluation label) and never
``UNSAT`` (an infeasibility answer is a claim, not a proof). Outcomes
(``docs/llm-solver-construction-plan.md`` 5.3):

| Outcome | Status | stopped_by |
|---|---|---|
| valid_plan | SAT_NOT_PROVEN_OPTIMAL | completed |
| invalid_plan, infeasible_claim, parse_error, schema_error | NO_PLAN | completed |
| token_limit | NO_PLAN | token_limit |
| transport_error | NO_PLAN | transport_error |

Scope (construction plan 6): the request fields of the frozen test set and goals S11, S1, S2 only.
Any other request field, a non-empty ``in_progress_results`` or another active goal raises
``FixtureError`` before the model is called, so nothing is silently left out of the prompt.

The validator (``evaluation.validate.validate_plan``) is the gate before ``make_result``, which is
not a tolerant parser. The evaluation scorer re-validates and rescores from the stored candidate.
"""

from __future__ import annotations

import time
from typing import Any

from planner.model.facts import FixtureError, check_capabilities, goal_order, plan_semesters, validate_input
from planner.model.normalize import normalize
from planner.model.result import make_result
from planner.solvers.llm.parse import PARSER_VERSION, parse_answer
from planner.solvers.llm.prompt import PROMPT_VERSION, render
from planner.solvers.llm.transport import prompt_sha256

# interests is accepted for frozen scenarios but no solver scores it and the prompt omits it.
FIELDS = frozenset({"not_offered", "graduate_by", "max_credits", "summer_opt_in", "skip_semesters", "interests"})
GOALS = ("S11", "S1", "S2")
SOLVER = "llm"


def check_scope(fixture: dict[str, Any], scenario: dict[str, Any]) -> None:
    if scenario.get("in_progress_results"):
        raise FixtureError("llm does not support: in_progress_results")
    check_capabilities(fixture, scenario, SOLVER, FIELDS, frozenset(GOALS), None, strict=True)
    order = goal_order(fixture, scenario)
    if tuple(order) != GOALS:
        raise FixtureError(f"llm needs the goal order S11, S1, S2 (evaluation.goals.study_goals); got {order}")


def candidate_takes(fx: dict[str, Any], plan: list[dict]) -> tuple[list[tuple[str, int]] | None, list[str]]:
    """(course, 1-based term index) pairs, or None with the reasons when a code is unknown."""
    index = {t: i + 1 for i, t in enumerate(plan_semesters(fx))}
    known = {c["code"] for c in fx["courses"]}
    errors = [f"unknown term {r['semester_code']}" for r in plan if r["semester_code"] not in index]
    errors += [f"unknown course {c}" for r in plan for c in r["courses"] if c not in known]
    if errors:
        return None, errors
    return [(c, index[r["semester_code"]]) for r in plan for c in r["courses"]], []


def solve(fixture: dict[str, Any], scenario: dict[str, Any], transport, seed: int) -> dict[str, Any]:
    from evaluation.validate import validate_plan
    fx = normalize(fixture, scenario)
    validate_input(fx, scenario)
    check_scope(fx, scenario)
    t0 = time.perf_counter()
    prompt = render(fixture, scenario)
    completion = transport.complete(prompt, seed)
    details: dict[str, Any] = {"prompt_version": PROMPT_VERSION, "parser_version": PARSER_VERSION,
                               "prompt_sha256": prompt_sha256(prompt), "seed": int(seed),
                               "completion": completion.to_json(), "candidate": None, "violations": []}
    if completion.error:
        outcome, stopped = "transport_error", "transport_error"
        parsed = None
    else:
        parsed = parse_answer(completion.text, completion.finish_reason)
        details.update(parse_errors=parsed.errors, reason=parsed.reason, candidate=parsed.plan)
        outcome = {"plan": "plan"}.get(parsed.outcome, parsed.outcome)
        stopped = "token_limit" if parsed.outcome == "token_limit" else "completed"
    takes = None
    if parsed is not None and parsed.outcome == "plan":
        violations = validate_plan(fixture, scenario, parsed.plan)
        takes, unknown = candidate_takes(fx, parsed.plan)
        details["violations"] = violations or unknown
        if violations or takes is None:
            outcome, takes = "invalid_plan", None
        else:
            outcome = "valid_plan"
    status = "SAT_NOT_PROVEN_OPTIMAL" if takes is not None else "NO_PLAN"
    result = make_result(fx, scenario, SOLVER, status, takes)
    details.update(outcome=outcome, stopped_by=stopped, seconds=round(time.perf_counter() - t0, 3))
    result["solver_details"] = details
    return result
