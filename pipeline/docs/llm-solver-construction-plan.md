# Plan: constructing a first-class LLM planner solver

Status: **proposed construction plan; no solver or experiment is implemented by this document**.

## 0. Decision and deliverable

Add a direct-planning LLM solver under `planner/solvers/llm/`. It is a third way to
answer the planner's fixture-plus-scenario question, not an evaluation-only wrapper around
prompt text. It must use the existing planner result contract, solver registry, CLI, hard-rule
validator, and objective scorer.

The first study compares CP-SAT, the frozen optimized-ASP reference, and one local
open-weight LLM on the existing partial-record test set. The comparison must preserve:

- the same normalized fixture and scenario for every planner;
- the same hard rules and goal order **S11 -> S1 -> S2**;
- independent legality checking and objective recomputation for every proposed plan;
- the frozen development/test split, reference objective vectors, and infeasible mutations;
- complete prompts, raw responses, settings, timings, and error outcomes for audit;
- honest distinctions between a returned plan, a reference-optimal plan, an infeasibility
  claim, and a proof of optimality or infeasibility.

Do not rebuild or rewrite a frozen benchmark as part of LLM development. A benchmark
revision requires a separately justified protocol and a new version, not an overwrite after
seeing model results.

Related documents:

- `docs/minimal-comparison-plan.md`: research motivation and original model protocol. Its
  200-student/260-run fallback design and scalar percentage-gap rules are superseded here
  by the actual frozen set and its lexicographic vectors.
- `docs/test-case-construction-plan.md`: development/test discipline and case construction.
- `docs/CONSTRAINTS.md`, `docs/USER-INPUT.md`, and `docs/PLANNER-PARITY.md`: rules,
  schemas, and solver capability obligations.
- `docs/GUIDELINES.md`: adapter registration, fingerprints, cache keys, and test policy.
- `evaluation/solver_vs_llm/README.md`: the current frozen build and its known
  limitations.

## 1. Verified starting point

### 1.1 Keep solver and benchmark identities separate

The word "ASP" currently names more than one implementation. The LLM work must not
substitute one for another.

| Name used in this plan | Actual code and role |
|---|---|
| Legacy ASP solver | `planner/solvers/asp/asp_set/`; registry name `asp`, planner CLI name `clingo` |
| CP-SAT solver | `planner/solvers/cp_sat/cpsat/solver.py`; registry and CLI name `cpsat` |
| Production optimized ASP planner | `planner/solvers/asp/asp/`; exposed to cohort evaluation through `evaluation.plan_quality.asp_opt:factory` |
| Frozen reference `opt` | `evaluation/asp_speed_study/versions/optimized.lp`, run through `evaluation.asp_speed_study.engines.study_input`, `solve`, and `plan_rows` |
| Proposed LLM solver | `planner/solvers/llm/`; proposed registry and CLI name `llm` |

The partial-record builder calls `evaluation.solver_vs_llm.build.solve_both(fx, sc, time_limit)` (moved there when `evaluation/benchmark` was deleted, 2026-12-09). The frozen
`opt` reference is the **speed-study optimized encoding**, not the production
`planner/solvers/asp/asp/` planner. Reference verification must use the same entry point.
Internships have no summer placement exception on either path.

The partial-record test set is also distinct from:

- the 47-case realistic speed suite (`R1`, `R2`, five `R3` cases, and 40 `B` cases); and
- cohort evaluation, which plans from enrollment rather than reconstructing the frozen
  mid-program cuts.

Timings and results from those suites are not interchangeable.

### 1.2 Existing contracts to reuse

The implementation must build on, rather than duplicate, these contracts:

- `planner.model.input` constructs planner fixtures from canonical instances. Schema 3
  under `instances/` remains the canonical input; the LLM does not make a second case
  builder.
- `planner.model.normalize.normalize` is the shared, idempotent, rule-free reshaping step.
  The LLM receives the normalized view already seen by the other planners and validator.
- `planner.model.facts.plan_semesters` defines the ordered future horizon.
- `planner.solvers.registry` defines the four adapter calls: `settings`, `fingerprint`,
  `solve`, and `stopped_by`, plus common status/result conversion.
- `planner.model.result.make_result` accepts `(course_code, one_based_term_index)` pairs
  and builds the normal planner result.
- `evaluation.goals.study_goals` fixes the study order to S11, S1, S2 for the planner and
  scorer.
- `evaluation.validate.validate_plan` is the shared legality referee.
- `planner.model.report.objective` recomputes the lexicographic study objective from the
  finished plan, never from model-reported values.

`make_result` is not a tolerant parser: invalid course codes or term indices can fail while
credits and semester labels are being constructed. Validate candidate assignments before
calling it.

The validator is independent of ASP and CP-SAT search/encoding code, but it is **not a
third implementation of every planner helper**. It shares `normalize`,
`graduation_pairs`, and `with_pinned_retakes` with the planner. Describe that limitation
accurately and test the referee with known-good and hand-broken plans.

### 1.3 Frozen dataset and its dependencies

The current `evaluation/solver_vs_llm/frozen/testset.json` contains:

- 60 held-out feasible test cases: 20 low, 20 medium, and 20 high difficulty;
- 10 development cases spread over the tiers;
- 10 held-out infeasible cases: four deadline mutations, three load-cap mutations, and
  three `course_not_offered` mutations;
- scenario data, state data, features, tiers, splits, embedded prompts, and CP-SAT/`opt`
  status, timing, S11/S1/S2 reference values, and validator results;
- build settings including a 30-second reference limit, one solver thread, S11/S1/S2,
  OR-Tools 9.15.6755, clingo 5.8.2, pool seed 1, test-set seed 2026, and the source-pool
  configuration hash.

The frozen references do **not** contain reference plans. Consequently, comparison is by
legality and independently recomputed objective, never by exact course-placement equality.

The frozen JSON also does not embed the full planner fixtures. Reconstruction currently
requires the git-ignored synthetic `main` pool and the reconstruction code. Embedded
prompts alone are insufficient to reconstruct and independently rescore a plan. The LLM
runner must therefore save each reconstructed normalized fixture and scenario with its run
artifacts, keyed by the outer frozen case ID. The repeated generated scenario ID `sim` is
not a case identifier.

### 1.4 Prompt defects are parity defects

**Correction 2026-12-10 (checked against the frozen file).** The `not_offered` defect below no longer holds:
the renderer writes every `scenario.not_offered` pair as a "student not offered" line, and all three
course-not-offered cases of the current frozen set (`s081-k3`, `s038-k6`, `s027-k5`) list every blocking pair.
The case ids below are those of an older build. The other defects stand: `v1` names only the first plannable
term, asks for JSON only, and takes the summer list from generator-side data (it marks no `FREE_`/`ELECTIVE_`
placeholder as summer-capable, although the solvers allow them in summer). `v2` (`planner/solvers/llm/prompt.py`)
fixes these three.

The current renderer in `evaluation/solver_vs_llm/prompt.py` does not render
`scenario.not_offered`. These frozen prompts therefore omit the mutation that makes their
structured scenarios infeasible:

- `s081-k3-course_not_offered`;
- `s019-k3-course_not_offered`;
- `s103-k7-course_not_offered`.

The renderer also names only the first future term rather than listing the complete
`plan_semesters` horizon. Its "JSON only" instruction needs reconciliation with the chosen
protocol of unconstrained thinking followed by a final JSON answer. A first-class solver
must also obtain rule values from planner-visible data rather than renderer constants or
extra generator-side arguments.

These are not reasons to alter students, scenarios, references, or frozen prompts. They are
reasons to require a disclosed corrected prompt version before comparative evaluation.
Failure to infer UNSAT from an under-specified `v1` prompt is not an ordinary LLM reasoning
failure.

### 1.5 Known population and review limitations

The frozen feasible cases were selected partly because both exact solvers proved the same
optimum and both plans validated. This is useful for reference-based scoring but favors the
space the exact solvers handle well.

All 19 discarded proof failures involved students not using summers. Non-summer students
are 51% of cut states but 36% of retained test/development cases. The 22-record manual
plausibility review in `frozen/review.md` remains unfinished. Results must retain these
caveats and be stratified at least by tier and summer use. They describe synthetic cases
from one program/catalog setup, not real-student performance or LLMs generally.

## 2. Core model and experiment scope

The baseline is deliberately narrow and fixed:

| Setting | Core value |
|---|---|
| Model | Qwen3-8B, Q4_K_M GGUF |
| Execution | Local llama.cpp or Ollama; select and freeze one for a reported run |
| Thinking | Enabled; reasoning is not schema-constrained |
| Temperature | 0.6 |
| Top-p | 0.95 |
| Top-k | 20 |
| Min-p | 0 |
| Greedy decoding | Disabled |
| Maximum new tokens | 16,384 |
| Prompting | Zero-shot |
| Corrective loops | None |
| Constrained decoding | None |
| Goals | S11 (load deviation), then S1 (earliest graduation), then S2 (planned credits) |

The core model may reason and then emit one terminal JSON answer. It receives no ASP or
CP-SAT encoding, reference plan, reference objective, validator feedback, or solver-produced
hint.

The following are future, separately labeled ablations, not core features:

- few-shot examples;
- JSON-schema/course-code constrained decoding;
- LLM-Modulo or validator-feedback repair;
- LLM-generated ASP/MiniZinc followed by an exact solver;
- alternative models, quantization, decoding settings, or remote providers;
- broader curricula, supported what-if fields, or additional goals.

External LLM providers are not part of the core. Using one later requires an explicit
student-data handling decision; the tag-classifier's privacy safeguards do not authorize
sending planner fixtures to a third party.

## 3. Target package and data flow

### 3.1 Package layout

Construct the solver with small, separately testable modules:

| Proposed file | Responsibility |
|---|---|
| `planner/solvers/llm/__init__.py` | Package boundary only |
| `planner/solvers/llm/adapter.py` | Input/capability checks, orchestration, result/status construction |
| `planner/solvers/llm/prompt.py` | Versioned deterministic fixture/scenario rendering |
| `planner/solvers/llm/parse.py` | Strict terminal-JSON parsing and structural checks |
| `planner/solvers/llm/transport.py` | Local completion interface, finish reason, usage, and operational errors |
| `planner/solvers/llm/README.md` | Configuration, schema, privacy, artifacts, failure semantics, reproduction |
| `planner/tests/test_llm_*.py` | Offline known-answer and integration tests |
| `evaluation/solver_vs_llm/run_llm.py` | Frozen-case execution and artifact writing |
| `evaluation/solver_vs_llm/score_llm.py` | Independent scoring and result tables |

Names may be consolidated if that keeps the implementation simpler, but prompt rendering,
parsing, transport, and scoring must remain independently testable.

### 3.2 Data flow

```text
canonical instance / frozen state
            |
            v
shared case builder -> fixture + stored scenario
            |
            v
normalize + input and capability checks
            |
            v
versioned deterministic prompt -> local model completion
            |                         |
            |                         +--> raw response, usage, finish reason, timings
            v
strict final-JSON parser -> candidate plan or infeasibility claim
            |
            v
term-code to one-based-index conversion
            |
            v
validate_plan on the candidate
            |
            +--> invalid: retain candidate/errors; no make_result plan
            |
            +--> valid: make_result -> common planner result
                                  |
                                  v
                    independent validation + report.objective
                                  |
                                  v
                    comparison with frozen status/objective
```

Validation is a one-way acceptance and measurement step. It never sends violations back to
the model in the core run.

## 4. Prompt construction and parity

### 4.1 One source of case truth

The renderer accepts only the normalized fixture and scenario plus an explicit protocol
version. It must not read pool CSVs, future synthetic outcomes, generator ability parameters,
reference results, raw tag-classifier candidates, or profiling prose. It must not infer extra
prerequisites from sources outside the enabled planner input.

Condition courses remain unscheduled, transfers already in the cut state remain passed,
and agent-only behavior does not become a hidden constraint. Reviewed interest tags are
planner data only through the existing fixture/scenario path; the LLM does not classify
syllabi at solve time.

### 4.2 Version policy

> **Superseded 2026-12-16.** The test set was rebuilt after the elective-surplus rule changed. There is one
> prompt (`render`, version `v2.1`), and the test set stores it; `v1-frozen` was removed.
> **Update 2026-12-17.** The active prompt is `v2.2`: it adds passed/group credits and allowed term types,
> corrects the failed/surplus wording and omits interests. `v2.1` is retained only to reproduce the frozen
> stored prompts (`render(..., "v2.1")`); the bundle is re-exported with `v2.2`.

Use two explicit versions:

- **`v1-frozen`**: the existing embedded prompt, retained solely for provenance,
  reconstruction tests, and separately labeled diagnostic replay.
- **`v2`**: the corrected solver-owned prompt developed only on development cases and
  frozen before held-out generation.

Keep `frozen/testset.json` byte-for-byte unchanged. Store generated `v2` prompts, prompt
hashes, template version, and normalized case data in the run artifacts. A prompt change is
a cache identity and protocol version change.

If useful, make the existing evaluation renderer a thin compatibility wrapper around the
shared `v1-frozen` implementation. A regression test must show byte-for-byte reproduction
of every embedded frozen prompt before `v2` is used. Do not create two drifting copies of
the legacy template.

### 4.3 Required `v2` parity audit

Audit every active rule and input field against the normalized fixture, `CONSTRAINTS.md`,
and `validate_plan`, not merely against the old template. At minimum, `v2` must include:

1. the full ordered future horizon from `plan_semesters(fixture)`;
2. every `scenario.not_offered` pair, including course and semester;
3. current term, passed/failed/in-progress state as supported, transferred status where
   represented in planner data, specialization, and requirement groups;
4. deadlines, maximum credits, skipped terms, summer opt-ins, summer history/exceptions,
   and course offering restrictions;
5. prerequisite/corequisite relations and the actual soft/hard distinction for recommended
   relations;
6. credits, course levels, graduation-course thresholds, elective/free-slot rules, and all
   rule values from the fixture rather than hardcoded substitutions;
7. the exact S11 -> S1 -> S2 objective, with lower lexicographic values preferred;
8. instructions to use only listed course/term codes, to schedule each course at most once,
   and to emit no objective/status claims;
9. the final answer schema and the rule that infeasibility is a model claim, not a proof.

Interests may appear when present in the frozen scenario, but must be identified as
non-scored metadata in this study. They must not silently activate TA or another goal while
references contain only S11/S1/S2. If an active request asks for TA, the narrow core solver
must reject it rather than changing the study objective.

Use deterministic ordering for courses, relations, groups, tags, and scenario entries, with
stable UTF-8 JSON/text serialization and no timestamps or run-specific values in prompt
content. Hash the exact bytes sent to the server.

### 4.4 Response contract

Ask for reasoning followed by exactly one terminal fenced JSON block, with only whitespace
after it. Use one versioned shape:

```json
{"infeasible": false, "plan": [{"semester_code": "251", "courses": ["CO1001"]}]}
```

or:

```json
{"infeasible": true, "plan": [], "reason": "short explanation"}
```

For a feasible claim, `plan` is an array of rows with exactly `semester_code` and `courses`.
An empty feasible plan is syntactically permitted; the validator decides whether the student
has actually finished all requirements. For an infeasible claim, `plan` must be empty and
`reason` is optional. Unknown keys, contradictory nonempty plans, multiple answers, and
non-string codes are errors.

The example codes are illustrative; tests must use actual fixture codes.

## 5. Parsing, normalization, validation, and statuses

### 5.1 Strict parsing, no silent repair

The parser must:

1. preserve the raw completion and finish reason before parsing;
2. require exactly one terminal answer block and parse it with a standard JSON parser;
3. reject trailing text, extra candidate blocks, malformed JSON, and truncation;
4. validate object keys and value types, including unique semester rows;
5. retain duplicate or unknown course assignments as candidate errors rather than deleting
   them;
6. reject contradictory `infeasible`/plan combinations;
7. produce a stable structured outcome and diagnostics.

Do not repair punctuation, guess truncated JSON, drop unknown courses/terms, or turn parser
or validation failures into a corrective generation request. Those behaviors would hide the
core model's format and planning errors.

### 5.2 Candidate conversion and result construction

For plan candidates:

- Convert term codes using the ordered `plan_semesters(normalized_fixture)` list, with
  indices starting at one.
- Run `validate_plan` on the candidate semester rows before calling `make_result`.
- If validation rejects the candidate, retain the candidate and violation messages in the
  artifacts and return no planner plan. Do not let `make_result` crash on an unknown code
  or silently filter it.
- If validation accepts, call `make_result(..., solver="llm",
  status="SAT_NOT_PROVEN_OPTIMAL", takes=...)`.
- Recompute validation and objective independently in the evaluation driver from the saved
  candidate and normalized case. Do not trust the model's or adapter's reported objective.
- Wrap study rendering/result reporting/scoring in the same S11/S1/S2 context used by the
  reference builders. Any objective-vector length other than three is a protocol error, not
  an ordinary suboptimal answer.

The evaluation driver and adapter may call the same referee for their separate roles, but
this is not evidence of two independent validators. The scorer must recompute rather than
copying the adapter's violations or objective.

### 5.3 Outcome and status vocabulary

Keep the operational outcome, planner status, stop reason, and evaluation verdict separate.
The following is the minimum vocabulary:

| Outcome | Planner raw status | Common status | `stopped_by` | Meaning |
|---|---|---|---|---|
| `valid_plan` | `SAT_NOT_PROVEN_OPTIMAL` | `FEASIBLE` | `completed` | Parsed candidate accepted by the referee |
| `invalid_plan` | `NO_PLAN` | `NO_PLAN` | `completed` | Parsed candidate violates at least one rule |
| `infeasible_claim` | `NO_PLAN` | `NO_PLAN` | `completed` | Model claims no plan; no UNSAT proof |
| `parse_error` | `NO_PLAN` | `NO_PLAN` | `completed` | No valid terminal JSON answer |
| `schema_error` | `NO_PLAN` | `NO_PLAN` | `completed` | JSON parsed but violates the response contract |
| `token_limit` | `NO_PLAN` | `NO_PLAN` | `token_limit` | Output-token budget exhausted; retain partial output |
| `deadline_exceeded` | `TIMEOUT` | `NO_PLAN` | `time_limit` | Request/overall deadline expired; retain partial output if any |
| `transport_error` | `NO_PLAN` | `NO_PLAN` | `transport_error` | Operational failure after the configured attempts |

Invalid input remains an input error through the existing fixture/CLI path; it is not a model
failure. Engine-specific non-model configuration failures must also remain distinguishable
from a completed model answer.

The fine-grained outcome is mandatory in the persisted LLM metadata. Metrics must not infer
parse, transport, truncation, or infeasibility outcomes from the common status alone.

An LLM result never receives planner status `OPTIMAL` because it equals a reference vector,
and never receives proof-level `INFEASIBLE`/`UNSAT` because it says no plan exists. Instead:

- `reference_optimal = valid_plan and objective == frozen_reference_vector`;
- correct infeasibility detection is an evaluation label comparing `infeasible_claim` with
  a solver-proven frozen reference.

If a candidate validates on a case both exact solvers prove infeasible, stop and investigate
the fixture reconstruction or referee/reference disagreement. Do not count it as an LLM
success until resolved. Likewise, an independently recomputed feasible objective better
than the frozen optimum is a reference/protocol alarm, not permission to rewrite the
reference.

## 6. Initial capability envelope

The first solver supports the fixed curriculum/rule semantics exercised by the frozen set,
not every web what-if feature. Declare capabilities explicitly and use strict checks during
comparative evaluation.

| Input/goal | Initial treatment |
|---|---|
| `graduate_by` | Supported |
| `max_credits` | Supported |
| `summer_opt_in` | Supported |
| `skip_semesters` | Supported |
| `not_offered` | Supported; mandatory prompt regression coverage |
| Frozen string-valued `interests` | Accepted as scenario metadata; no TA objective in the study |
| `in_progress_results` | Frozen cases are empty; reject nonempty unsupported semantics rather than guessing |
| S11, S1, S2 | Supported in exactly that order |
| Locks, offered overrides, assumed failures, retakes, frozen terms, per-term limits/targets | Unsupported initially |
| Previous-plan goals, arbitrary preference orders, weighted interests | Unsupported initially |
| ST, OH, TA, and other solver-specific/report-only goals | Unsupported in the core comparison |

Check both requested scenario fields and the **active preference order**. The existing
capability helper alone does not make an experimental runner strict, and registry
registration alone does not enforce capabilities. Unsupported hard constraints and active
unsupported goals must fail clearly before generation, never be silently omitted from the
prompt.

A later expansion needs its own capability declaration, prompt/scoring tests, parity-table
update, and cache fingerprint change.

## 7. Local transport, reproducibility, and artifacts

### 7.1 Transport boundary

Define a small completion interface returning, where the engine exposes them:

- exact generated text, including any thinking channel or wrapper markers;
- finish reason and truncation information;
- prompt, completion, and reasoning-token usage;
- server/model/engine identity;
- request and queue timing information;
- operational error details.

Implement llama.cpp/Ollama local HTTP support behind that interface or choose one for the
core and keep the other as a separately configured alternative. Tests inject a fake
transport; unit and CI tests never require a GGUF file, local server, GPU, or network.

Use a persistent server for a batch. Record model loading/warm-up separately from per-case
generation and warm up only on development or synthetic smoke input, never on held-out
answers.

### 7.2 Normalized settings and run manifest

`LlmSolver.settings()` must validate and normalize every behavior-affecting setting:

- transport and local endpoint;
- exact model file/identifier, quantization, and SHA256;
- engine name/version and relevant client library versions;
- context-window setting and 16,384-token output limit;
- temperature, top-p, top-k, min-p, and seed policy;
- prompt version, output-schema version, and parser version;
- request/overall deadlines and transport retry policy;
- any option that changes reasoning, chat-template, or grammar behavior.

Verify, where possible, that the connected server identity agrees with the manifest rather
than merely recording configured values. Do not claim bit-for-bit reproducibility across
hardware or engines with nonzero-temperature sampling. Claim a reproducible **protocol and
artifact set** instead.

Use a documented deterministic seed schedule derived from protocol version, outer case ID,
and replicate index, if the selected engine supports seeds. Precompute seeds before any
held-out response is inspected so execution order cannot change them. Store the actual seed
for every trial.

The run manifest also records UTC start/end time, host CPU/GPU, memory, driver, operating
system, concurrency, frozen-file hashes, source-pool hash, reconstructed case hashes, and
command/configuration used.

### 7.3 Cache identity and retries

The source fingerprint must cover LLM adapter/prompt/parser/transport sources and the
shared planner model files. The cache identity additionally covers model/deployment
identity and all behavior-affecting settings. A source fingerprint alone is insufficient for
a changing local model or remote deployment.

Cache a completed model response as a response artifact, including its raw text and metadata,
not merely a reduced common result. Use atomic writes and a versioned artifact schema.
Preserve cache-hit flags and original latency; a cache hit is not a fresh timing measurement.

Transport retries differ from model repair:

- configure and freeze a small operational retry budget for connection/server failures;
- log every attempt, delay, error, and response;
- never retry merely because JSON is malformed, a plan is invalid, or the model claims
  infeasibility;
- do not silently cache a transient transport failure as a permanent model answer;
- abort a batch on systemic server/configuration failure rather than manufacturing a table
  of transport zeros.

One case trial may contain logged transport attempts. Replicate trials are separate model
samples with predetermined seeds.

### 7.4 Artifact set

For every case trial, save an atomically written record containing or referencing:

- outer case ID, replicate index, and seed;
- normalized fixture and exact scenario, with hashes;
- exact prompt bytes and hash;
- raw completion text and hash, including malformed/partial responses;
- parsed candidate, parse/schema errors, and referee violations;
- model/engine identity and complete effective settings;
- token usage, finish reason, truncation, and attempts;
- prompt-build, request/queue/generation, parse/validation, and total wall timings where
  available;
- cache-hit status, planner result, common result, and final evaluation labels.

Large raw responses can be separate files referenced by relative path and hash, but the
common result must retain enough metadata to locate and authenticate them. Do not put
unrelated raw student records or credentials into an artifact bundle.

### 7.5 Timing claims

Existing timings measure different boundaries:

- cohort `seconds` wraps the registry adapter call;
- partial CP-SAT timing wraps its solve call;
- partial `opt` timing starts before study-input preparation and ends after ASP solving;
- separate solver-comparison utilities distinguish end-to-end and engine-only time.

Therefore frozen reference seconds and LLM latency are descriptive, not an automatic speed
ranking. Define the LLM end-to-end boundary explicitly and report queue/network/generation,
parsing, retries, and common validation separately.

If a controlled speed comparison is later required, run every planner on the same host with
a shared outer timing boundary, fixed concurrency, measured warm-up, and fresh uncached
runs. Do not relabel the existing frozen timings as such a benchmark.

## 8. Registry, CLI, and evaluation integration

### 8.1 Registry

Add `LlmSolver` to `BUILTIN` with name `llm` and the four required methods. Its `solve`
returns a normal planner result plus JSON-safe LLM metadata. `stopped_by` reports the actual
completion/limit reason; a valid LLM answer is `completed`, not `proven`.

`common_result()` currently discards arbitrary solver metadata and forwards `violations`
without independently validating them. Extend it with a small optional, versioned
solver-details/artifact-reference field so model identity, token counts, latency breakdown,
outcome, retries, and reproducibility data survive common-result conversion. Existing
solvers' records remain unchanged when the optional field is absent.

Keep raw prompts/responses in the artifact store rather than inflating every generic common
result. Independent validation remains an explicit evaluation obligation; registration does
not perform it.

### 8.2 Planner CLI

Add `llm` to the actual CLI solver mapping, which is currently separate from the registry
and contains `cpsat` and `clingo`. Supply a documented local LLM configuration mechanism,
for example a required `--llm-config` TOML/JSON file for this solver, rather than hidden
ambient defaults.

Preserve existing JSON-stdin/JSON-stdout behavior and input-error handling. No stack trace
or raw reasoning dump belongs on stdout. Test the CLI using a fake transport and inspect
both the parsed JSON result and artifact metadata.

Do not claim support in the web UI until its configuration, failure display, privacy, and
capability behavior have been reviewed separately from registry/CLI availability.

### 8.3 Frozen-case runner

Build a dedicated runner under `evaluation/solver_vs_llm`; cohort `solve_all` does
not automate partial-record reconstruction, model artifacts, repeated samples, or strict
outcome scoring.

The runner must:

1. read the frozen JSON and source pool without invoking either frozen benchmark builder;
2. verify the frozen-file hash and the source-pool configuration hash recorded by the build;
3. reconstruct each fixture from its stored state and use the stored scenario verbatim;
4. retain the outer case ID throughout transport, artifacts, and scoring;
5. reproduce all embedded `v1-frozen` prompts byte-for-byte as a case-reconstruction test;
6. save normalized fixture/scenario bundles before generation;
7. render the frozen protocol prompt and call the solver through its adapter;
8. write raw and common artifacts atomically and resumably;
9. recompute legality/objective from saved candidates without another model call.

A changed pool, fixture reconstruction, scenario, prompt, or frozen reference is a hard
preflight failure, not an automatic rebuild instruction.

## 9. Reference verification and experiment protocol

### 9.1 Exact-solver preflight

Before held-out LLM generation, verify every reconstructed reference case with the original
study path:

- CP-SAT: `solve_cpsat` under `study_goals`, one worker, 30 seconds;
- optimized study ASP: `evaluation.solver_vs_llm.build.solve_both(fx, sc, time_limit)`, which uses the study
  `optimized.lp` with the same internship placement rules as CP-SAT;
- the same S11/S1/S2 scorer and `validate_plan` referee.

Feasible cases must reproduce proven optimum status and the frozen three-component vector;
infeasible cases must reproduce both proofs of infeasibility. Validation must accept any
exact-solver plan used for verification. A disagreement blocks the comparison and is
investigated as reconstruction/encoding/referee drift.

These fresh verification results and timings are stored separately. They never overwrite
frozen references.

### 9.2 Development and pilot gate

Use only the 10 development cases to correct rendering, parsing, transport, and prompting.
Track prompt-development effort and all protocol changes.

Then run a pilot of five development cases, one generation each. Before scaling:

- inspect actual raw and parsed outputs, including failure cases;
- verify model identity, thinking behavior, chat template, and final-answer parsing;
- measure input/output tokens, truncation, latency, and retries;
- check prompt tokens plus the 16K output allowance against the configured context;
- run valid/invalid candidate artifacts through independent scoring;
- estimate the full batch time from measured pilot latency, not guessed tokens/second.

Do not shrink the held-out denominator or select easier cases based on results. If resources
are insufficient, report an unfinished/pilot study or revise the protocol prospectively with
a new version and full disclosure.

### 9.3 Freeze and held-out runs

Freeze a manifest containing the prompt, parser, schema, model, engine, settings, seed list,
retry/deadline policy, case list, repeat subset, and scorer version **before reading held-out
model responses**.

The core execution is:

| Trial group | Count |
|---|---:|
| 60 feasible held-out cases, one generation each | 60 |
| 10 infeasible held-out cases, one generation each | 10 |
| Two additional generations on a fixed 30-case feasible subset | 60 |
| **Total held-out model trials** | **130** |

The 30-case repeat subset is selected deterministically before generation, stratified as 10
cases per tier. Its first generation is the primary trial; the additional two produce three
samples per selected case. Development and pilot calls are not included in held-out metrics.

Development responses may guide `v2`. Held-out feasible responses, held-out infeasible
responses, and the repeat subset's outputs may not guide prompt or setting changes. An
infrastructure defect discovered after freeze requires a new protocol version, explicit
disclosure, and rerunning every affected comparison trial; do not patch only unfavorable
cases.

### 9.4 Metrics and denominators

Compute every metric from saved trial artifacts and the normalized case:

| Metric | Definition |
|---|---|
| Completion rate | Trials whose generation reached a final answer rather than token/deadline/transport failure |
| Parse rate | Trials with one parseable terminal JSON answer |
| Schema-success rate | Parsed answers satisfying the response contract |
| Valid-plan rate | `valid_plan` trials divided by all applicable model trials; no partial credit |
| Reference-optimal rate | Valid plans whose recomputed `(S11,S1,S2)` exactly equals the frozen vector, divided by all feasible-case trials |
| Objective difference | Component-wise differences and first differing component for valid nonmatching plans |
| Correct infeasibility-claim rate | `infeasible_claim` on solver-proven infeasible cases divided by those trials |
| False infeasibility-claim rate | `infeasible_claim` on feasible cases divided by feasible-case trials |
| Per-constraint failures | Categorized validator failures on parsed candidates, with raw messages retained |
| Truncation/transport rates | Explicit operational outcomes, not hidden inside parse rate |
| Cost | Prompt/output/reasoning tokens and measured wall latency; no dollar claim for local execution |

Use the same denominator rules for every tier and subgroup. Parse/schema failures are not
silently removed from valid-plan or reference-optimal denominators. Report infrastructure
failures separately as well as in the prespecified trial accounting.

Do **not** use the old "within 0.1%" scalar optimality rule. S11/S1/S2 is lexicographic,
its components have different units, and zero components make percentage gaps undefined.
If required for descriptive analysis, report component-specific absolute differences without
combining them into a weighted scalar. Never accept an LLM-reported objective.

Use a tested message-to-constraint categorizer for the failure table. If a message does not
match a known category, retain it as `uncategorized` and fix the categorizer before final
reporting rather than dropping it.

### 9.5 Analysis and plots

Primary analysis uses one run per held-out case. Report counts and 95% Wilson intervals for
binary rates overall, by 20-case tier, and by summer use. Lead with effect sizes and
intervals, not p-values.

If paired significance tests are used, compare outcomes on the same cases with an exact
paired method such as McNemar and disclose the solver-selection filter. Do not treat
repeated samples as independent cases.

On the 30-case repeat subset, additionally report:

- mean valid/reference-optimal outcome over three samples;
- successful in at least one of three and in all three;
- run-to-run variation in objective and infeasibility claims;
- token/latency variability.

Do not pool those extra trials into the primary 60-case estimate. Keep infeasible results
separate from feasible reference-optimal rates.

Runtime figures must label hardware, engine, cache state, concurrency, warm-up, and timing
boundary. Avoid speedup claims from the frozen reference timings.

## 10. Test strategy and acceptance gates

### 10.1 Offline unit and integration tests

All core tests run without live inference. Use small fixtures, known plans, and a scripted
fake transport.

**Prompt and case fidelity**

- rendering is deterministic across repeated calls and process runs;
- `v1-frozen` reproduces every embedded frozen prompt byte-for-byte;
- every restored fixture/scenario hashes consistently with the saved case bundle;
- `v2` lists every future term in known small and long horizons;
- all three `course_not_offered` cases include every blocking pair;
- skipped terms, deadline, max credits, summer data, and scenario interests propagate;
- no reference plan/objective, hidden generator field, or future record enters the prompt;
- relevant rule values change when a small fixture value changes.

**Parser and candidate conversion**

- valid final JSON after reasoning parses;
- malformed/multiple/trailing/truncated answers fail the intended outcome;
- contradictory infeasibility and nonempty plan fails;
- unknown keys, wrong types, and duplicate semester rows fail;
- duplicate courses and unknown course/term codes remain observable violations;
- an empty feasible candidate is passed to the referee rather than rejected arbitrarily;
- one-based indices map to `plan_semesters` correctly, including first/last terms and an
  out-of-range code;
- no parser path repairs a bad answer.

**Planner result and status**

- a known valid response becomes `SAT_NOT_PROVEN_OPTIMAL` -> `FEASIBLE`;
- an exact-reference response still does not become `OPTIMAL`;
- invalid candidates become `invalid_plan`, retain violations, and do not reach unsafe
  `make_result` conversion;
- an infeasibility response becomes `infeasible_claim`, never `UNSAT`/`INFEASIBLE`;
- token, deadline, and transport results retain their distinct stop reasons and partial/raw
  output;
- unsupported hard fields and active goals fail before fake transport is called.

**Objective and referee known answers**

- a known plan's S11/S1/S2 vector is checked against a hand-computed value;
- each hand-broken plan triggers its intended constraint;
- an objective unequal to the frozen vector is not called reference-optimal;
- a better-than-reference or valid-on-proven-infeasible result triggers a protocol alarm.

**Configuration, cache, registry, and CLI**

- required settings and malformed settings produce clear errors;
- changing prompt/parser/model/sampling settings changes cache identity as appropriate;
- common-result conversion preserves the LLM details and artifact references;
- cache hits retain original timing and are marked;
- `get_solver("llm")` resolves without loading a real model;
- mocked `--solver llm` CLI execution returns valid stdout JSON and no traceback/raw
  reasoning dump;
- artifacts survive malformed/truncated responses and interrupted-attempt accounting.

### 10.2 Live but non-CI checks

After offline tests pass:

1. smoke-test the chosen local server/model identity;
2. run the five development-case pilot and inspect actual outputs;
3. verify one known-valid model response end-to-end through registry/common result/scoring;
4. execute exact-solver preflight on the reconstructed benchmark;
5. record pilot measurements and freeze the held-out manifest.

Live checks are explicitly labeled as such; their absence from CI is not evidence that they
ran.

### 10.3 Regression suites and done criteria

Run the tests of every touched package, at minimum planner and evaluation, plus instance
validation when shared input code is touched and synthetic tests if reconstruction code is
touched. Follow `docs/GUIDELINES.md`; do not report success from an exit code without
inspecting test/output counts and pilot artifacts.

The solver is construction-complete only when:

- registry and mocked CLI integration work;
- prompt parity tests include the full horizon and all `not_offered` mutations;
- every response/failure type has defined persisted metadata and honest status;
- valid results use `make_result`, and every plan is independently validated/scored;
- frozen inputs/references remain unchanged and exact-solver preflight agrees;
- the development pilot is inspected and the held-out protocol is frozen;
- no core execution path invokes constrained decoding, corrective generation, or hidden
  exact-solver advice.

The comparative study is complete only when all 130 held-out trials (or an explicitly
disclosed incomplete execution) and their artifacts are accounted for, primary/repeat
analyses use the correct denominators, and the limitations below appear with the results.

## 11. Implementation sequence

Use dependency order and stop at each gate rather than building the experiment around an
untested model call.

| Step | Work | Gate before continuing |
|---|---|---|
| 1 | Frozen case restoration, hashes, `v1-frozen` compatibility, normalized case artifacts | Every case restores and every legacy prompt reproduces byte-for-byte; frozen files unchanged |
| 2 | `v2` renderer and field-by-field parity tests on development fixtures | Full horizon, mutations, rule values, and active S11/S1/S2 verified; no hidden inputs |
| 3 | Strict parser, candidate conversion, referee gate, `make_result`, outcomes | Hand-known valid/invalid/infeasible/parser/token cases pass without live inference |
| 4 | Fake transport, settings, capability checks, registry/common metadata | All offline adapter, cache, status, and capability tests pass |
| 5 | Local transport and CLI configuration | Server/model identity smoke test and mocked CLI pass; raw stdout remains contract JSON |
| 6 | Frozen runner and independent scorer/report tables | Replay of scripted artifacts reproduces scores without model calls; exact-solver preflight agrees |
| 7 | Development-only prompt work and five-case live pilot | Raw outputs inspected; token/time budget measured; no held-out tuning |
| 8 | Freeze manifest and run held-out core | Case/seeds/subset fixed before responses; 130 trials and errors auditable |
| 9 | Analysis and documentation | Correct strata/denominators, no invalid optimality/proof claims, limitations included |
| 10 | Optional ablations | New labels/configs/artifacts; no rewrite of core results |

Do not implement optional ablations merely because the core extension points make them
possible.

## 12. Documentation updates with implementation

Update documentation when behavior actually exists, not when this plan is merely added.
Keep historical experiment reports historical.

Required implementation-time updates:

- `planner/solvers/llm/README.md`: setup, exact input boundary, schema, configuration,
  privacy, local model identity, failures, artifacts, cache, and reproduction.
- `pipeline/README.md` and `planner/README.md`: solver architecture, registry and actual
  CLI choices, input/output flow, local LLM installation boundary, and reproducibility.
- `docs/FEATURES.md` and `docs/PLANNER-PARITY.md`: the narrow LLM capability matrix and
  supported status semantics; do not just replace "two" with "three" while conflating
  production solvers and evaluation-only ASP variants.
- `docs/GUIDELINES.md`: LLM adapter settings/fingerprint/artifact testing instructions if
  they extend the generic adapter contract.
- `evaluation/solver_vs_llm/README.md`: prompt defect disclosure, `v1-frozen`
  versus `v2`, source-pool reconstruction dependency, artifact-based rescoring, run/score
  commands, and no-overwrite rule.
- `evaluation/validate.py` and relevant overview text: accurate description of shared
  planner helpers instead of claiming complete independence.
- `docs/TEST-CASES-STATUS.md`, `evaluation/README.md`, and `synthetic/README.md`: replace
  stale "LLM next" language and reconcile current 99-kept/21-discarded counts and bias
  figures while preserving dated history.
- `docs/CHANGELOG.md`: dated implementation and protocol changes, per project policy.

Add warnings near rebuild instructions that currently overwrite committed frozen outputs;
those commands are not routine LLM evaluation commands. Do not rewrite generated profiling
reports, old speed results, or historical design sections unless their underlying assets
actually change.

If interests are expanded beyond the frozen scope, also reconcile the active tag-classifier
path (`instances/hcmut/course-tags.json`) and solver-neutral interest documentation. Raw
candidate/classifier reports never become solver ground truth.

## 13. Required framing and limitations

Every report using this solver must state:

- results are for **Qwen3-8B Q4_K_M under this exact local protocol**, not "LLMs" in
  general;
- cases are synthetic partial records for one program/catalog context, not real-student
  outcomes;
- feasible references were selected by CP-SAT and study-optimized-ASP proof agreement;
- non-summer students are underrepresented and the manual record review remains pending
  until completed and recorded;
- reference-optimal rate means exact agreement with independently stored/recomputed
  S11/S1/S2 references, not that the LLM proved optimality;
- an LLM infeasibility response is a claim scored against exact-solver proofs, not an UNSAT
  certificate;
- S11/S1/S2 scoring does not establish performance on ST/OH, TA, or other goals omitted by
  `report.objective`;
- validator independence is from solver search/encoding, not from every shared planner
  helper;
- timings are meaningful only with their stated engine, hardware, cache, concurrency, and
  instrumentation boundary.

The aim is a sound comparison and an auditable solver implementation, not a predetermined
strong LLM result.
