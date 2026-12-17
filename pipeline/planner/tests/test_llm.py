"""LLM solver (planner/solvers/llm): parser, transports, adapter outcomes. No model, no network."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.goals import study_goals
from planner.model.facts import FixtureError
from planner.solvers.llm.adapter import solve
from planner.solvers.llm.parse import parse_answer
from planner.solvers.llm.prompt import render
from planner.solvers.llm.transport import (Completion, FakeTransport, LlamaServerTransport, ReplayTransport,
                                           prompt_sha256)
from planner.solvers.registry import common_result, get_solver

PLAN = '{"semesters": [{"semester_code": "261", "courses": ["A"]}, {"semester_code": "262", "courses": ["B"]}]}'


def tiny():
    """Terms 261, 262 to plan; A then B (B needs A)."""
    return to_input({"terms": ["251", "252", "261", "262"], "current": "252", "courses": {"A": 3, "B": 3},
                     "required": ["A", "B"], "prereq": [["B", "A"]], "min_load": 0, "max_load": 30})


# --- parser -------------------------------------------------------------------------------

def test_plan_after_reasoning_parses():
    p = parse_answer("<think>A first, then B.</think>\nHere is the plan:\n" + PLAN)
    assert p.outcome == "plan" and p.reasoning == "A first, then B."
    assert p.plan == [{"semester_code": "261", "courses": ["A"]}, {"semester_code": "262", "courses": ["B"]}]


def test_fenced_answer_parses_and_unopened_fence_does_not():
    assert parse_answer("```json\n" + PLAN + "\n```").outcome == "plan"
    assert parse_answer(PLAN + "\n```").outcome == "parse_error"


def test_infeasible_claim_with_and_without_reason():
    p = parse_answer('{"infeasible": true, "reason": "deadline too early"}')
    assert (p.outcome, p.reason, p.plan) == ("infeasible_claim", "deadline too early", None)
    assert parse_answer('{"infeasible": true}').outcome == "infeasible_claim"


@pytest.mark.parametrize("text, outcome", [
    ("I cannot decide.", "parse_error"),                                       # prose only
    (PLAN + "\nHope this helps.", "parse_error"),                              # trailing text
    (PLAN + "\n" + PLAN, "parse_error"),                                       # two answers
    (PLAN[:-5], "parse_error"),                                                # truncated JSON, not repaired
    ("<think>still thinking", "parse_error"),                                  # reasoning never closed
    ('{"semesters": [], "infeasible": true}', "schema_error"),                 # contradictory
    ('{"infeasible": false}', "schema_error"),
    ('{"semesters": [{"semester_code": "261", "courses": ["A"], "note": 1}]}', "schema_error"),  # unknown key
    ('{"semesters": [{"semester_code": 261, "courses": ["A"]}]}', "schema_error"),                # wrong type
    ('{"semesters": [{"semester_code": "261", "courses": ["A"]}, {"semester_code": "261", "courses": []}]}',
     "schema_error"),                                                          # repeated term row
])
def test_bad_answers_fail_with_their_outcome(text, outcome):
    assert parse_answer(text).outcome == outcome


def test_output_limit_is_token_limit_even_with_a_plan():
    assert parse_answer(PLAN, finish_reason="length").outcome == "token_limit"


def test_unknown_and_duplicate_codes_are_kept_for_the_validator():
    p = parse_answer('{"semesters": [{"semester_code": "999", "courses": ["A", "A", "ZZ9"]}]}')
    assert p.outcome == "plan" and p.plan[0]["courses"] == ["A", "A", "ZZ9"]


def test_braces_in_reasoning_prose_are_ignored():
    p = parse_answer("Groups {C, D} need care; set {} is empty.\n" + PLAN)
    assert p.outcome == "plan"


# --- adapter ------------------------------------------------------------------------------

def run(answer):
    fx, sc = tiny()
    with study_goals():
        return solve(fx, sc, FakeTransport([answer]), seed=7)


def test_valid_plan_is_feasible_never_optimal():
    r = run(PLAN)
    d = r["solver_details"]
    assert r["status"] == "SAT_NOT_PROVEN_OPTIMAL" and d["outcome"] == "valid_plan" and d["stopped_by"] == "completed"
    assert {s["semester_code"]: s["courses"] for s in r["semesters"]} == {"261": ["A"], "262": ["B"]}
    c = common_result(r, 0.1, d["stopped_by"], "llm")
    assert c["status"] == "FEASIBLE" and c["solver_details"]["outcome"] == "valid_plan"


def test_rule_breaking_plan_is_invalid_and_keeps_violations():
    r = run('{"semesters": [{"semester_code": "261", "courses": ["A", "B"]}]}')
    d = r["solver_details"]
    assert r["status"] == "NO_PLAN" and d["outcome"] == "invalid_plan" and r["semesters"] == []
    assert any("tien quyet A" in v for v in d["violations"])
    assert d["candidate"] == [{"semester_code": "261", "courses": ["A", "B"]}]


def test_unknown_codes_are_invalid_without_crashing_make_result():
    r = run('{"semesters": [{"semester_code": "271", "courses": ["A"]}, {"semester_code": "262", "courses": ["ZZ9"]}]}')
    assert r["solver_details"]["outcome"] == "invalid_plan" and r["status"] == "NO_PLAN"


def test_infeasible_answer_is_a_claim_not_a_proof():
    r = run('{"infeasible": true, "reason": "no"}')
    assert r["status"] == "NO_PLAN" and r["solver_details"]["outcome"] == "infeasible_claim"
    assert get_solver("llm").stopped_by(r, {}) == "completed"


def test_token_limit_and_transport_error_keep_their_stop_reason():
    r = run(Completion(PLAN, "length"))
    assert (r["solver_details"]["outcome"], r["solver_details"]["stopped_by"]) == ("token_limit", "token_limit")
    r = run(Completion("", None, error="refused"))
    assert (r["solver_details"]["outcome"], r["solver_details"]["stopped_by"]) == ("transport_error",
                                                                                  "transport_error")


def test_prompt_and_seed_reach_the_transport():
    fx, sc = tiny()
    t = FakeTransport([PLAN])
    with study_goals():
        r = solve(fx, sc, t, seed=11)
    prompt, seed = t.calls[0]
    assert seed == 11 and prompt == render(fx, sc) and r["solver_details"]["prompt_sha256"] == prompt_sha256(prompt)
    assert "Terms you may plan, in order (no other term exists): 261 262" in prompt


def test_unsupported_input_and_goal_order_are_refused_before_the_model():
    fx, sc = tiny()
    t = FakeTransport([])
    with study_goals(), pytest.raises(FixtureError, match="locked"):
        solve(fx, {**sc, "locked": [{"course_code": "A", "semester_code": "261"}]}, t, 1)
    with pytest.raises(FixtureError, match="S11, S1, S2"):
        solve(fx, sc, t, 1)                                   # default order, not the study's
    assert t.calls == []


# --- transports ---------------------------------------------------------------------------

def test_replay_finds_the_answer_by_prompt_hash_and_seed(tmp_path):
    rec = {"prompt_sha256": prompt_sha256("p"), "seed": 3, "completion": Completion(PLAN, "stop").to_json()}
    f = tmp_path / "results.jsonl"
    f.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    t = ReplayTransport(f)
    assert t.complete("p", 3).text == PLAN
    with pytest.raises(KeyError):
        t.complete("p", 4)


def test_llama_server_transport_joins_reasoning_and_reads_usage():
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"model": "qwen3-8b", "usage": {"prompt_tokens": 50, "completion_tokens": 9},
                               "choices": [{"finish_reason": "stop", "message": {
                                   "reasoning_content": "A then B", "content": PLAN}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        c = LlamaServerTransport(f"http://127.0.0.1:{server.server_port}").complete("hello", 5)
    finally:
        server.shutdown()
    assert c.text == "<think>A then B</think>\n" + PLAN and c.finish_reason == "stop"
    assert (c.prompt_tokens, c.completion_tokens, c.model) == (50, 9, "qwen3-8b")
    assert seen["seed"] == 5 and seen["temperature"] == 0.6 and seen["top_k"] == 20 and seen["max_tokens"] == 16384
    assert parse_answer(c.text).outcome == "plan"


def test_v2_states_skipped_terms_deadline_and_cap():
    fx, sc = tiny()
    p = render(fx, {**sc, "skip_semesters": ["261"], "graduate_by": "262", "max_credits": 14})
    assert "- Skipped terms: 261" in p and "- Deadline: finish by 262" in p and "at most 14 credits every term" in p


def test_prompt_v22_omits_interests_and_keeps_v21_for_frozen_provenance():
    fx, sc = tiny()
    p = render(fx, {**sc, "interests": ["AI", "data"]})
    assert "- Interests:" not in p and "AI" not in p and "data" not in p
    old = render(fx, {**sc, "interests": ["AI", "data"]}, "v2.1")
    assert "- Interests: AI, data" in old
    with pytest.raises(ValueError, match="unsupported prompt version"):
        render(fx, sc, "v9")


def test_llama_server_transport_turns_bad_response_shape_into_transport_error():
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = b'{"error": "no choices"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        c = LlamaServerTransport(f"http://127.0.0.1:{server.server_port}", retries=0).complete("hello", 5)
    finally:
        server.shutdown()
    assert c.error and c.text == ""
