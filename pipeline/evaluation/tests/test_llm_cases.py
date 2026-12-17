"""LLM trials on the frozen test set: case restoration, prompt fidelity, trial protocol, scorer labels.
No model is called. The frozen-case tests need the source pool (synthetic/data/main, git-ignored)."""

from __future__ import annotations

import json

import pytest

from evaluation.constraint_cases.case_input import to_input
from evaluation.solver_vs_llm.restore import Case
from evaluation.solver_vs_llm.score_llm import category, markdown, score_trial, summarize, wilson
from planner.solvers.llm.prompt import LEGACY_PROMPT_VERSION, render
from planner.solvers.llm.transport import Completion, prompt_sha256

PLAN = '{"semesters": [{"semester_code": "261", "courses": ["A"]}, {"semester_code": "262", "courses": ["B"]}]}'


@pytest.fixture(scope="module")
def cases():
    from synthetic.run import DATA
    if not (DATA / "main" / "pool.json").exists():
        pytest.skip("source pool synthetic/data/main not present")
    from evaluation.solver_vs_llm.restore import load_cases
    return load_cases()


def test_every_stored_prompt_is_reproduced_byte_for_byte(cases):
    assert len(cases) == 80
    assert [c.id for c in cases if render(c.fixture, c.scenario, LEGACY_PROMPT_VERSION) != c.prompt] == []


def test_v2_lists_the_full_horizon_and_every_not_offered_pair(cases):
    from planner.model.facts import plan_semesters
    from planner.model.normalize import normalize
    for c in cases:
        p = render(c.fixture, c.scenario)
        assert "Terms you may plan, in order (no other term exists): " + " ".join(plan_semesters(normalize(c.fixture))) in p
        for rec in c.scenario.get("not_offered") or []:
            assert f"- {rec['course_code']} in {rec['semester_code']}: student not offered" in p
    assert sum(1 for c in cases if c.scenario.get("not_offered")) == 3


def test_v22_shows_passed_credits_group_coverage_and_allowed_terms(cases):
    prompts = {c.id: render(c.fixture, c.scenario) for c in cases}
    p = prompts["s000-k7"]
    assert "- Passed (code, credits):" in p and "CO1005 (3)" in p
    assert "- Total passed credits: 108" in p
    assert "Tự chọn nhóm C (học kỳ 7 và 8) [XLA]: 15 credits" in p
    assert "passed accepted: CO3059 (3)" in p
    lines = [line for text in prompts.values() for line in text.splitlines()]
    assert any(line.startswith("- CO2001, 3, terms 1 2 3") for line in lines)
    assert any(line.startswith("- CO3129, 3, terms 2") and "terms 2 3" not in line for line in lines)
    assert any(line.startswith("- CO3133, 3, terms 2 3") for line in lines)
    assert any(line.startswith("- CO3135, 3, terms 2 3") for line in lines)


def test_v22_removes_interests_and_corrects_failed_and_surplus_rules(cases):
    for c in cases:
        p = render(c.fixture, c.scenario)
        assert "- Interests:" not in p
        assert "A failed course must be taken again" not in p
        assert "Group C electives must come from" not in p
    p = render(next(c for c in cases if c.id == "s102-k3").fixture,
                next(c for c in cases if c.id == "s102-k3").scenario)
    assert "software design" not in p
    assert "A failed required course must be passed again; a failed elective may be retaken or replaced" in p
    assert "Do not plan a new course that counts in no requirement group" in p


def test_runner_tolerates_truncated_final_record(tmp_path):
    from evaluation.solver_vs_llm.colab.run_bundle import done_trials
    rows = [{"trial_id": "a#r0", "prompt_sha256": "abc"}]
    out = tmp_path / "results.jsonl"
    out.write_text(json.dumps({"trial_id": "a#r0", "prompt_sha256": "abc",
                               "completion": {"error": None}}) + "\n" + '{"trial_id": "b#r0"',
                   encoding="utf-8")
    assert done_trials(out, rows) == {"a#r0"}


def test_scoring_uses_the_stored_prompt_version():
    c = tiny_case(value=[99, 99, 99])
    rec = record(PLAN)
    rec["prompt_version"] = LEGACY_PROMPT_VERSION
    rec["prompt_sha256"] = prompt_sha256(render(c.fixture, c.scenario, LEGACY_PROMPT_VERSION))
    assert "prompt hash differs from the re-rendered prompt" not in score_trial(c, rec)["alarms"]


def test_trials_are_fixed_by_case_id_only(cases):
    from evaluation.solver_vs_llm.llm_trials import pilot_cases, repeat_subset, trials
    ts = trials(cases)
    groups = {g: [t for t in ts if t.group == g] for g in ("dev", "primary", "repeat")}
    assert {g: len(v) for g, v in groups.items()} == {"dev": 10, "primary": 70, "repeat": 60}
    assert len({t.seed for t in ts}) == len(ts) and len({t.trial_id for t in ts}) == len(ts)
    by_id = {c.id: c for c in cases}
    sub = repeat_subset(cases)
    assert sorted(by_id[i].tier for i in sub) == ["high"] * 10 + ["low"] * 10 + ["medium"] * 10
    assert all(by_id[i].split == "test" for i in sub)
    assert all(by_id[i].split == "dev" for i in pilot_cases(cases)) and len(pilot_cases(cases)) == 5
    assert set(trials(list(reversed(cases)))) == set(ts)        # case order changes no seed or subset


def test_bundle_prompts_are_the_solvers_prompts(cases):
    from evaluation.solver_vs_llm.colab.export import prompt_rows
    dev, held = prompt_rows(cases)
    by_id = {c.id: c for c in cases}
    assert (len(dev), len(held)) == (10, 130)
    for r in dev + held:
        c = by_id[r["case_id"]]
        assert r["prompt"] == render(c.fixture, c.scenario) and r["prompt_sha256"] == prompt_sha256(r["prompt"])


# --- scorer labels on a tiny instance ----------------------------------------------------------

def tiny_case(split="test", value=None, proven=True):
    fx, sc = to_input({"terms": ["251", "252", "261", "262"], "current": "252", "courses": {"A": 3, "B": 3},
                       "required": ["A", "B"], "prereq": [["B", "A"]], "min_load": 0, "max_load": 30})
    ref = {"cpsat": {"value": value}, "reference": "cpsat", "proven": proven}
    return Case("tiny", split, "low", fx, sc, "", ref)


def record(text, finish="stop"):
    c = tiny_case()
    return {"trial_id": "tiny#r0", "case_id": "tiny", "replicate": 0, "seed": 1,
            "prompt_sha256": prompt_sha256(render(c.fixture, c.scenario)),
            "completion": Completion(text, finish).to_json()}


def own_value():
    """(S11, S1, S2) of PLAN, from the scorer itself with a reference it cannot match."""
    return score_trial(tiny_case(value=[99, 99, 99]), record(PLAN))["value"]


def test_valid_plan_equal_to_the_reference_is_reference_optimal():
    v = own_value()
    assert len(v) == 3 and v[2] == 6                   # S2 = planned credits = 3 + 3
    row = score_trial(tiny_case(value=v), record(PLAN))
    assert row["valid"] and row["reference_optimal"] and row["diff"] == [0, 0, 0] and row["alarms"] == []


def test_worse_plan_reports_the_first_goal_that_differs():
    v = own_value()
    row = score_trial(tiny_case(value=[v[0], v[1], v[2] - 3], proven=False), record(PLAN))
    assert row["valid"] and not row["reference_optimal"] and row["first_diff"] == "S2" and row["diff"] == [0, 0, 3]


def test_better_than_a_proven_reference_is_an_alarm():
    v = own_value()
    row = score_trial(tiny_case(value=[v[0], v[1], v[2] + 3], proven=True), record(PLAN))
    assert row["alarms"] == ["better than a proven reference"]


def test_infeasible_case_labels():
    claim = score_trial(tiny_case("infeasible"), record('{"infeasible": true}'))
    assert claim["correct_claim"] and not claim["valid"]
    plan = score_trial(tiny_case("infeasible"), record(PLAN))
    assert not plan["correct_claim"] and "valid plan on a case both solvers proved infeasible" in plan["alarms"]


def test_invalid_plan_violations_are_recomputed_and_categorized():
    row = score_trial(tiny_case(value=[0, 0, 0]), record('{"semesters": [{"semester_code": "261", "courses": ["A", "B"]}]}'))
    assert row["outcome"] == "invalid_plan" and row["categories"] == ["prerequisite"] and not row["false_claim"]


def test_markdown_lists_every_trial_with_its_claim_reason(monkeypatch):
    monkeypatch.setattr("evaluation.solver_vs_llm.score_llm.repeat_subset", lambda cases: [])
    claim = score_trial(tiny_case(value=[0, 0, 0]), record('{"infeasible": true, "reason": "A is summer | only"}'))
    bad = score_trial(tiny_case(value=[0, 0, 0]), record('{"semesters": [{"semester_code": "261", "courses": ["A", "B"]}]}'))
    bad["trial_id"] = "tiny#r1"
    lines = markdown(summarize([claim, bad], []), [claim, bad]).splitlines()
    assert "| tiny#r0 | test | low | False | infeasible_claim | None | None | 0 |  | A is summer / only |" in lines
    row = next(x for x in lines if x.startswith("| tiny#r1 |"))
    assert "| invalid_plan |" in row and f"| {len(bad['violations'])} | prerequisite |" in row and len(bad["violations"]) >= 1


def test_prompt_hash_mismatch_is_an_alarm():
    rec = record(PLAN)
    rec["prompt_sha256"] = "0" * 64
    assert "prompt hash differs from the re-rendered prompt" in score_trial(tiny_case(value=[0, 0, 0]), rec)["alarms"]


def test_wilson_interval_known_values():
    lo, hi = wilson(0, 10)
    assert lo == 0.0 and abs(hi - 0.2775) < 1e-3
    lo, hi = wilson(5, 10)
    assert abs(lo - 0.2366) < 1e-3 and abs(hi - 0.7634) < 1e-3


def test_unknown_messages_are_uncategorized():
    assert category("B: chua dat tien quyet A") == "prerequisite"
    assert category("something new") == "uncategorized"
