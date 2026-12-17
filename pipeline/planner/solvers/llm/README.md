# LLM solver (`planner/solvers/llm`, registry name `llm`)

A local model answers the planner question (fixture + scenario) directly, with no solver behind it.
Spec: `docs/llm-solver-construction-plan.md`; protocol: `docs/minimal-comparison-plan.md`;
benchmark context: `docs/Solver benchmark plan.md` §7.

| File | Role |
|---|---|
| `prompt.py` | `render` fills the active `v2.2` template from the planner input: rules, courses with allowed term types, student passed/failed credits, groups, goal, full horizon; the answer may reason first and ends with one JSON object. `v2.1` is kept only to reproduce the frozen test set's stored prompts. Version: `PROMPT_VERSION` |
| `parse.py` | Strict parser: one terminal JSON object, no repair; outcomes `plan`, `infeasible_claim`, `parse_error`, `schema_error`, `token_limit` |
| `transport.py` | `LlamaServerTransport` (llama.cpp `llama-server`), `ReplayTransport` (stored answers), `FakeTransport` (tests). Standard library only; shipped in the Colab bundle |
| `adapter.py` | Scope check, prompt, transport, parse, validator gate, `make_result`, `solver_details` |

## Model and settings

Qwen3-8B, Q4_K_M GGUF, llama.cpp with `--jinja` (thinking on); temperature 0.6, top-p 0.95, top-k 20,
min-p 0, at most 16,384 output tokens (`transport.SAMPLING`); zero-shot, one answer, no feedback, no
constrained decoding. The model runs on a free Colab T4 through the bundle of
`evaluation/solver_vs_llm/colab/`; this machine only replays and scores the answers.

## Statuses

A valid answer is `SAT_NOT_PROVEN_OPTIMAL` (common status `FEASIBLE`), never `OPTIMAL`; an
infeasibility answer is `NO_PLAN` with outcome `infeasible_claim`, never `UNSAT`. The outcome
(`valid_plan`, `invalid_plan`, `infeasible_claim`, `parse_error`, `schema_error`, `token_limit`,
`transport_error`) is in `result["solver_details"]`, kept by `registry.common_result`.

## Scope

Request fields `graduate_by`, `max_credits`, `summer_opt_in`, `skip_semesters`, `not_offered`,
`interests` (accepted for frozen scenarios but ignored and not rendered); goals S11, S1, S2 in that
order (`evaluation.goals.study_goals`). Anything else, or a non-empty `in_progress_results`, raises
`FixtureError` before the model is called.

## Use

```
# registry, replaying stored answers ([solver.llm] in a config):
transport = "replay", results = "evaluation/solver_vs_llm/results/llm/heldout.jsonl", seed = <trial seed>
# or a running server:
transport = "llama_server", url = "http://127.0.0.1:8080", seed = 1
```

The frozen test-set trials, the Colab bundle and the scorer: `evaluation/solver_vs_llm/README.md`.

## Tests

`planner/tests/test_llm.py` (parser, adapter outcomes, transports; no model) and
`evaluation/tests/test_llm_cases.py` (restoration, prompt fidelity, trials, scorer labels).
