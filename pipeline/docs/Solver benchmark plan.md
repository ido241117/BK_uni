# Solver Benchmark Plan

Plan for a benchmark that compares the ASP planner, CP-SAT and an LLM on the academic planning problem of the report "Modeling Academic Planning". Budget: about one week on one machine.

**State on 2026-12-10.** P1, P2, P5 done; the generators, the builder and the runner are written (§14) but the instance set is not yet built, so nothing has been run on it. The former benchmark (`evaluation/benchmark/`, 47 instances: R1–R3 and the B tier) was deleted on 2026-12-09 because it was frozen under rules that have changed since; R1 and the toy instance had been deleted before. Until the instance set is built, `evaluation/instance_set.py` raises `NoInstanceSet` and the scripts that ran on the old benchmark (`asp_speed_study`, `solver_comparison/versus_cpsat.py`, `all_goals.py`) stop. The test set of partial records (`evaluation/solver_vs_llm`, frozen in `frozen/testset.json`, built 2026-12-09) exists and is reused in §7.

**Scope decisions 2026-12-10.** Family B has no budget request: CP-SAT does not implement a tuition cap. The second HCMUT program (family E, prerequisite P3) is future work (§11): no second curriculum is in the repo. The LLM is one local 8B model, run by the user on a free Colab GPU through a bundle; the comparison is minimal (§7).

## 1. Purpose

The benchmark answers four questions:

1. **Agreement.** Do the systems return valid plans with the same goal values?
2. **Speed and limits.** How fast is each solver, and where do its proofs stop working?
3. **Modes.** Are check, repair and explain correct on inputs with a known answer?
4. **LLM.** How close does an LLM get to a valid, optimal plan without a solver?

### What changes from the former benchmark (deleted 2026-12-09)

| Weakness of the former benchmark | Fix in this plan |
|---|---|
| Instances kept only if both solvers proved the same optimum | Instances are frozen before any run; an instance nobody proves is reported as open |
| Every instance feasible and proven in under 3 s | Infeasible family (C) and controlled variants (D) |
| Modes tested on 10 tiny cases and 1 infeasible input | Mode family (F) with known answers |
| No frozen terms, assumed failures, requested retakes or deadlines | Requests family (B) |
| One curriculum | Unchanged: a second HCMUT program is future work (§11) |
| CP-SAT run once per instance, with weighted goals that overflow | CP-SAT run with 3 seeds, solving one goal at a time |

## 2. Systems under test

| System | Tasks | Notes |
|---|---|---|
| **ASP planner** (`planner/solvers/asp_opt/planner.lp`; registry name `asp`) | generate, check, repair, explain | the main system |
| **CP-SAT** reference model (`planner/solvers/cpsat.py`) | generate, check (through locks) | solves one goal at a time since 2026-12-10 (§9, P1); optional `seed` |
| **LLM** (`planner/solvers/llm/`, local Qwen3-8B Q4_K_M) | generate, infeasibility claims | frozen test set of partial records only; run on a free Colab T4 through a bundle (§7) |
| Heuristic search | not run | future work; the interface is fixed now (§11) |

The legacy ASP engine (`planner/solvers/asp`) is not part of the comparison; it is used only to compare ASP versions. The independent scorer takes its definitions of goals RT, FEE, LO and TA from it, as in the report (all-goals comparison).

## 3. Instance families

All instances come from real data except family D. Family D changes the real KHMT data in small steps that a reviewer can check.

| Family | Contents | Count | Ground truth |
|---|---|---|---|
| **A. Realistic** | cut states from pool `main`, to be built (the former 47 instances were deleted; 47 kept as the target count) | 47 | best known value |
| **B. Requests** | realistic students with requests added: 0, 1–2 or 3+ of pin, ban, deadline, cap, requested retake, assumed failure, frozen term, closed summer, skipped main semester | 30 | best known value |
| **C. Infeasible** | realistic students made infeasible by one or two known causes (see below) | 20 | explanations and repairs known by construction; brute force on small cases |
| **D. Controlled variants** | KHMT with exactly one documented change per variant (§4) | 20 (5 variants × 4 students; D3 dropped) | best known value |
| **F. Modes** | 10 check drafts with a known set of violations, plus the 20 inputs of C run in repair and explain mode | 10 (+20 shared with C) | known by construction; brute force on small cases |
| **Total** | | **127** | |

Family E (students of a second HCMUT program, 15 instances) is future work (§11).

How the infeasible cases in C are made:
- a deadline one term before the minimum;
- a load cap too low for the deadline;
- a required course removed from the offerings up to the deadline;
- a pin placed before the course's prerequisite;
- two of the causes above that do not depend on each other, so there are two explanations (like mode case 9).

How the check drafts in F are made: take an optimal plan and apply one or more labeled edits:
- move a course before its prerequisite;
- exceed a cap;
- drop a compulsory course;
- add a course after graduation;
- retake a passed course.

The known violations are the labels of the edits.

How the student states are chosen: as for the test set of partial records (report, Section "The Test Set of Partial Student Records", `sec:syn-testset`), use cut states from pool `main` selected by the natural factors read from the record: progress (early, middle, late) and open failed courses (0, 1, 2 or more). Choose them by these factors only, never by solver results, and leave out the states already used by the test set.

## 4. Rules for the controlled variants (family D)

A reviewer must be able to check each variant without trusting the generator:

1. **One change per variant**, stated in one sentence, with everything else equal to the real KHMT data.
2. **The change is stored as a diff** against the real curriculum file and published with the benchmark.
3. **Only changes that could happen in a real curriculum**: no invented rule types, and credits and loads stay within the values the regulation uses.
4. **Every variant passes the validator** on at least one plan.

| Variant | One-sentence change | What it stresses |
|---|---|---|
| D1 | The 44 specialized electives in b3,4 are duplicated under new codes, with the same credits and groups | symmetry between electives (S2 proofs) |
| D2 | Electives run only in alternate regular semesters, following H10 | offering restrictions |
| ~~D3~~ | Dropped (user, 2026-12-10): a compound prerequisite (A∧B)∨(C∧D) cannot be expressed in the input format, either solver or the validator, and HCMUT has none | — |
| D4 | The horizon is shortened to the smallest feasible value plus 0 or 1 semester | tight time |
| D5 | The student's cap is set to 14 credits | tight capacity |
| D6 | The milestones of group d are raised by 5% | the credit-milestone chain |

Report family D separately from the realistic families. Its results show how the systems behave under stress, not what real students would get.

## 5. Goal configurations

| Configuration | Goals | Applied to |
|---|---|---|
| Core | S11, S1, S2 | all generate instances |
| Full | the planner's full order of shared goals | all generate instances |
| Single goal | S2 alone, S8 alone | family A only |

Single-goal runs show which goal makes the full-order proofs slow.

## 6. Metrics

**Solvers, generate mode:**
- valid plan (validator) and agreement (independent scorer);
- three times: first plan, optimal plan, optimality proof;
- proven or open at 60 s, plus PAR-2 (average time, with each unsolved run counted at twice the limit);
- the deepest goal level proven, e.g. "S11 and S1 proven, S2 open";
- model size: ground atoms and rules for ASP; variables and constraints after presolve for CP-SAT;
- time split into input handling, grounding or presolve, search, and proof.

**Solvers, modes:**
- check: the reported violations equal the known set;
- repair and explain: the number found within the limit, equality with the ground truth as sets, and how many were verified minimal;
- infeasible inputs: the solver proves there is no plan.

**LLM:** see §7.

**Plots:**
- cactus plots (instances solved against time), one per family;
- per-variant bars for family D;
- anytime curves of goal values over time, on a sample of instances.

## 7. LLM evaluation (minimal)

A minimal comparison: one local model, one condition, the frozen test set only. It answers question 4 of §1 and nothing more. The protocol is `docs/minimal-comparison-plan.md`; the construction and its acceptance gates are `docs/llm-solver-construction-plan.md` (the spec for everything below).

**Model and hardware.** Qwen3-8B, Q4_K_M GGUF, llama.cpp, thinking on; temperature 0.6, top-p 0.95, top-k 20, min-p 0, at most 16,384 output tokens; zero-shot, no feedback rounds, no constrained decoding. Run by the user on a free Colab T4 through a bundle (notebook, frozen prompts, pinned versions); outputs are saved to Google Drive after every answer and scored locally, never in Colab.

**Where it lives.** `planner/solvers/llm/` (registry name `llm`), next to the other solvers: prompt rendering, strict parser, transport, adapter. Frozen-case runner and scorer in `evaluation/solver_vs_llm/`.

**Prompt.** Two versions (construction plan §4): `v1-frozen` is the prompt stored in `frozen/testset.json`, kept for provenance and reproduced byte-for-byte; `v2` (`planner/solvers/llm/prompt.py`) lists every plannable term, takes every value from the planner input, and asks for reasoning followed by one terminal JSON object. It is developed on the 10 dev cases only and frozen before any held-out generation. Measured `v1` size: 4,990–7,010 characters (median 5,620) over the 80 stored prompts. Both versions list every `not_offered` pair (checked 2026-12-10 on the 3 course-not-offered cases).

**Output.** A plan in a fixed JSON format with a semester-to-courses map, or an infeasibility claim. The validator and the independent scorer judge it; the LLM's own claims are not trusted. An LLM answer is never `OPTIMAL` or `INFEASIBLE`: reference-optimal and correct infeasibility claims are evaluation labels.

**Trials (construction plan §9.3):**

| Trial group | Count |
|---|---:|
| 60 feasible test cases, one generation each | 60 |
| 10 infeasible test cases, one generation each | 10 |
| Two more generations on a fixed 30-case feasible subset (10 per tier), chosen before generation | 60 |
| **Total held-out trials** | **130** |

Development and pilot calls (dev cases only) are not counted. Families A-D and F are not given to the LLM, and the check task is left out. The LLM work therefore does not wait for the instance set of §3.

**Metrics** (construction plan §9.4): completion, parse and schema rates; valid-plan rate; reference-optimal rate (recomputed S11, S1, S2 equal to the frozen vector); per-component objective differences for valid non-matching plans; correct and false infeasibility claims; per-constraint failures; truncation; tokens and wall time on the free T4. 95% Wilson intervals, by tier and summer use; the repeats reported separately.

## 8. Protocol

1. **Freeze first.** Generate all instances, store them with hashes in one frozen file that `evaluation/instance_set.py` reads (the path is set when the builder is written; `evaluation/benchmark/` no longer exists), and only then run any system. Never drop an instance because of a result.
2. **Seeds.** 3 seeds for ASP (`--rand-freq=0.01`, as now) and 3 for CP-SAT (`random_seed`).
3. **Threads.** 1 thread per run. Run 4 runs at the same time throughout, and record this, since it adds timing noise.
4. **Time limits.**
   - 60 s per generate run;
   - one rerun at 300 s for every instance still open, so that slow runs can be told apart from runs that never finish;
   - modes: 5 s per check and 60 s per call, as in the report.
5. **Versions.** Record the clingo, OR-Tools, Python versions, the git commit and the machine in the frozen file; the LLM run manifest records the model file and SHA256, quantization, llama.cpp version, settings and GPU.
6. **Reference values.** The best known value is the best valid plan found by any run. An instance is closed when some solver proves it, open otherwise.

## 9. Prerequisites (before day 3)

| ID | Task | Why |
|---|---|---|
| P1 | CP-SAT solves one goal at a time: optimize, fix the result as an upper bound, warm-start the next goal with a hint | removes overflow and wrong proofs |
| P2 | Record first-plan, optimal-plan and proof times in both solvers | needed for the three times in §6 |
| P4 | Generators for families A, B, C, D and F, each with labels of what was injected; start from what exists: the test set's infeasible mutations (`solver_vs_llm/build.py`, three of the five causes of C) and the constraint-case mutations (`constraint_cases/mutation.py`) | ground truth |
| P5 | LLM solver (`planner/solvers/llm/`) with the output parser for the JSON plan format, and the Colab bundle | §7 |

P3 (the second program's adapter) is future work (§11).

## 10. Compute and schedule

**Solver runs (single thread, 4 at a time):**

| Block | Runs | Worst case |
|---|---|---|
| Generate, core and full goals: 97 instances (A, B, D) × 2 configurations × 2 solvers × 3 seeds | 1,164 runs at 60 s | 19.4 h → about 5 h |
| Single goal: 47 × 2 goals × 2 solvers × 1 seed | 188 runs at 60 s | 3.1 h → under 1 h |
| 300 s reruns, estimated at 10% of generate runs | about 120 runs | 10 h → about 2.5 h |
| Modes: ASP on families C and F | 30 inputs × 2 modes at 60 s | about 1 h |

The worst case is about 9.5 h of wall time, which fits overnight runs.

**LLM runs:** 130 held-out trials of one model on a free Colab T4, run by the user in sessions of a few hours; the notebook resumes after a disconnect. With thinking on and up to 16,384 output tokens an answer can take minutes; the time per answer is measured in the dev-case pilot, and the full run time is estimated from it before the held-out run.

| Day | Work |
|---|---|
| 1 | P1, P2; set up the freezing script; P5 LLM solver code |
| 2 | P4 generators; Colab bundle; dev-case pilot on Colab |
| 3 | Ground truth for the small cases; freeze; pilot on 10 instances |
| 4 | Main solver runs overnight; LLM run on Colab |
| 5 | 300 s reruns and mode runs |
| 6 | Consistency checks; fix and rerun failures only by re-freezing as v2.1 |
| 7 | Analysis, tables, plots, write-up |

**Fallback if time runs out:** drop D6, then the single-goal block.

## 11. Future work

**Second program.** Family E (students of a second HCMUT program, cut after 0–7 semesters, 15 instances) and prerequisite P3 (its adapter, validator data and scorer data) wait until a second curriculum is imported.

**LLM extensions.** Validator feedback rounds (L1), the check task on family F, larger models.

### Heuristic search

Any heuristic method (genetic algorithm, local search, greedy) can join later through the same interface:
- **input:** the frozen planner input;
- **output:** a plan in the JSON format;
- **judged by:** the validator and the independent scorer.

Reported with the LLM metrics, without proofs:
- valid-plan rate;
- gap to the best known value;
- time to the first valid plan;
- quality over time.

## 12. Threats to validity

- Family D is synthetic. It is kept credible by changing one thing at a time, and it is reported separately.
- One program from one university limits generality.
- Student states come from the generator, not real records. The anchor comparison in the report is the only check against real students.
- Four runs share the machine, which adds timing noise. Report the spread across seeds, and treat differences under 0.05 s as noise, as the report does.
- LLM results depend on the model version, the quantization and the prompt, so all three are frozen and published. One 8B model in 4-bit says little about larger LLMs.
- Best known values on open instances may not be optimal, so gaps to them are upper bounds.

## 13. Report outputs

1. Table: instances valid, agreeing, proven and open, per system and family.
2. Cactus plots per family, and bars per variant for family D.
3. Table: deepest goal level proven at 60 s and 300 s, per configuration.
4. Mode table: correct, found and verified-minimal counts, against the ground truth.
5. LLM table: completion, parse and valid rates, reference-optimal rate, objective differences, infeasibility claims, failures per rule family, consistency on the repeat subset, tokens and time.
6. Updated paragraph "Threats to validity of the core comparison" of the report (Section "Solver Comparison", `sec:res-compare`).

## 14. Checklist

State on 2026-12-10. Every run needs a yes; each pilot is inspected and reported before the next step.

**Already in place**
- [x] Test set of partial records frozen (`evaluation/solver_vs_llm/frozen/testset.json`, 2026-12-09): 60 test, 10 dev, 10 infeasible cases, reused in §7
- [x] Prompt template from the same structured input (`evaluation/solver_vs_llm/prompt.py`)
- [x] Validator (`evaluation/validate.py`) and brute force for small cases (`evaluation/constraint_cases/bruteforce.py`)

**Prerequisites (§9)**
- [x] P1: CP-SAT solves one goal at a time (2026-12-10, `planner/solvers/cpsat.py`): minimize, fix the optimum as an upper bound, hint the next stage with the whole solution; one shared time limit; `OPTIMAL` only if every stage is proven; optional `seed`. Tests (`evaluation/tests/test_cpsat_lex.py`, 5 pass): 8 frozen cases proven by the former weighted model reproduce their optimum, 3 infeasible cases stay UNSAT, a 0.05 s limit is never proven, seeds 1-3 keep the optimum. On all 80 frozen cases (2026-12-10, `preflight --cpsat-only`, 5 min): no failure; 70 of 70 feasible proven (former model 68), the 2 it left open now proven and equal to the ASP values; 10 UNSAT; median 0.67 s (former 0.47 s), max 20.9 s (former 30.6 s)
- [x] P2: `result["timing"]` = first-plan, best-plan and proof seconds in CP-SAT (solution callback, per stage) and the ASP planner (`on_model`); kept by `registry.common_result` (2026-12-10, tested)
- [x] P4: generators with labels of what was injected, in `evaluation/instance_set.py` (code 2026-12-10; unit tests `evaluation/tests/test_instance_set.py`, 7 pass; each generator tried on one state, not yet built as a whole):
  - [x] family A: cut states from pool `main` by progress and open failed courses (9 cells, 5-6 each), excluding the test set's 80 states (47); 1,187 states remain
  - [x] family B: requests (pin, ban, deadline, cap, requested retake, assumed failure, frozen term, closed summer, skipped main semester) at 0, 1-2 and 3+ (10 each, 30); each request derived from a CP-SAT base plan; a ban is the request's `not_offered` pairs (one term, or every later term for a non-required course); requests only on real courses (not elective slots); a draw CP-SAT proves infeasible or the input check refuses is redrawn and logged; no budget (user, 2026-12-10: CP-SAT does not implement a tuition cap)
  - [x] family C: five causes, 4 each (20): deadline one term before CP-SAT's proven minimum, cap below a counting bound (capacity up to the deadline < credits still needed), a required course not offered up to the deadline, a pin in a term before any term that offers its unpassed prerequisite (checked with `pin_rule_breaks`: the prerequisite is the only broken rule), not-offered + pin together. Confirmed when CP-SAT proves no plan and the ASP planner returns none; ASP's status is recorded but never selects, because on one state (2026-12-10) ASP timed out at 60 s on the deadline and cap causes that CP-SAT proved in 0.8-1.1 s (both proved the other two in under 1.2 s)
  - [x] family D: D1, D2, D4, D5, D6 on 4 students (20); each stored as a diff against the unchanged planner input (D1: 44 courses, curriculum entries and offering histories added, 4 own prerequisites copied, 6 groups extended; D2: 168 `not-offered` records on the tried state; D6: thresholds 0.6825, 0.735, 0.86625); a CP-SAT plan checked by the validator at construction. **D3 dropped** (user, 2026-12-10): a compound prerequisite (A and B) or (C and D) cannot be expressed in `course_relations`, either solver or the validator
  - [x] family F: 10 drafts (5 single edits, 3 double, 2 triple) from a CP-SAT optimal plan: course before its prerequisite, cap exceeded, compulsory course dropped, course after the deadline, passed course retaken; the known violations are the validator's messages, each traced to an edit (a candidate edit with an untraced message is skipped)
- [x] Builder in `evaluation/instance_set.py` (2026-12-10): `python -m evaluation.instance_set build` writes `evaluation/frozen/instance_set.json` (states, scenarios, labels, construction results, fixture sha256, versions, machine); `load()`, `family()`, `instances()` (A), `benchmark()` (A, B, D) rebuild the fixtures from pool `main` and stop on a hash mismatch; it refuses to overwrite a frozen file
- [ ] Build and freeze the instance set (run by the user 2026-12-10; the first attempt stopped in family B on an assumed failure drawn on an elective slot, fixed)
- [x] Runner `evaluation/solver_comparison/benchmark.py` (code 2026-12-10, not run): blocks `pilot`, `generate`, `single`, `rerun`, `modes`, `report`; configurations `core` (S11, S1, S2), `full` (`evaluation.goals.shared_goals`: the planner's order without RT, FEE, LO, TA), `S2`, `S8`; ASP seeds through the new `seed` option of `asp_opt.adapter.solve`/`run_generate` (`--seed`, `--rand-freq=0.01`); CP-SAT records its model size and the stages it proved (`solver_details`)

**P5: LLM solver and Colab bundle (§7; spec and gates in `docs/llm-solver-construction-plan.md` §3-§11)**

Code (local, no GPU, no model):
- [x] Case restoration (`evaluation/solver_vs_llm/restore.py`, 2026-12-10): rebuild each frozen case's fixture from its stored state (pool `main`), keyed by the case id; the pool hash checked against the frozen settings; `frozen/testset.json` unchanged
- [x] `planner/solvers/llm/prompt.py`: the one template moved from `evaluation/solver_vs_llm/prompt.py`; `v1-frozen` reproduces all 80 stored prompts byte-for-byte (test)
- [x] `v2` prompt: full horizon from `plan_semesters`, every `not_offered` pair, rule values from the fixture, reasoning then one terminal JSON block; tests on the 3 course-not-offered cases and a skipped term
- [x] Strict parser (`parse.py`): one terminal JSON answer, no repair; outcomes `valid_plan`, `invalid_plan`, `infeasible_claim`, `parse_error`, `schema_error`, `token_limit`; unknown and duplicate codes kept as violations
- [x] Adapter: candidate validated before `make_result`; a valid plan is `SAT_NOT_PROVEN_OPTIMAL`, never `OPTIMAL`; an infeasibility claim is never `UNSAT`; unsupported inputs (locks, retakes, frozen terms, per-term limits, goals other than S11, S1, S2) refused before generation
- [x] Transport interface with a fake transport (tests) and a replay transport (reads Colab answers); registered as `llm` in `planner/solvers/registry.py`
- [x] Unit tests on fixed answer strings: valid plan after reasoning, malformed, two answers, trailing text, truncated, contradictory infeasible-with-plan, unknown keys, unknown course and term, duplicate course
- [x] Scorer (`evaluation/solver_vs_llm/score_llm.py`): recomputes validity and (S11, S1, S2) from the saved answers, the metrics of §7 with Wilson intervals; tested on hand-made answers with known verdicts

Colab bundle (free T4):
- [x] Export (`evaluation/solver_vs_llm/colab/export.py`): writes the bundle folder with the notebook, the prompts as JSONL (case id, trial, seed, prompt, prompt hash), the predetermined seeds and the repeat subset, and a README with the steps
- [x] Notebook (written, not yet run on Colab): build or install llama.cpp with CUDA, download Qwen3-8B Q4_K_M GGUF (SHA256 recorded), llama-server with the settings of §7; one answer per request
- [x] Resume (checked locally against a fake server: a second start runs nothing): every answer appended to a JSONL on Google Drive; on restart, trials already done are skipped
- [x] Record per answer: case id, trial, seed, raw text, finish reason, prompt and completion tokens, seconds; run header with model file and SHA256, llama.cpp version, GPU, settings
- [x] Local check before handing it over (2026-12-10: 130 fake answers with known verdicts, all 130 outcomes as expected, no uncategorized violation): the export runs; the JSONL prompts equal the renderer's output; the scorer reads a fake results file in the bundle's format

Local runs (each needs a yes):
- [x] Exact-solver preflight (construction plan §9.1; `python -m evaluation.solver_vs_llm.preflight`, 2026-12-10, 24 min, former weighted CP-SAT): all 80 cases reproduce the frozen statuses and vectors exactly (no failure, no difference even on unproven plans); 10 infeasible cases UNSAT in both solvers; results in `solver_vs_llm/preflight/preflight.json`, frozen file untouched

Colab runs (by the user):
- [ ] Smoke test: model identity and one dev case
- [ ] Dev pilot: 5 dev cases × 1 answer; inspect raw outputs, tokens, truncation, seconds per answer; estimate the held-out run time; freeze `v2` and the manifest
- [ ] Held-out run: 130 trials (§7)
- [ ] Results brought back and scored locally

**Freeze and pilot (§8)**
- [ ] Ground truth for the small cases (brute force)
- [ ] Freeze all 127 instances with hashes and versions (clingo, OR-Tools, Python, git commit, machine); the frozen file's path set
- [ ] Pilot on 10 instances: valid plans, agreement, times; reported before the main runs

**Runs (§10)**
- [ ] Generate, core and full goals: 97 instances × 2 configurations × 2 solvers × 3 seeds, 60 s
- [ ] Single goal (S2, S8) on family A
- [ ] 300 s reruns of every instance still open
- [ ] Modes: ASP check, repair and explain on families C and F
- [ ] Rerun the scripts that read `instance_set` (`asp_speed_study` ablation and planner edits, `solver_comparison/versus_cpsat.py`, `all_goals.py`), whose numbers in the report are stale since the old benchmark was deleted

**Report (§13)**
- [ ] Tables and plots 1-5 of §13
- [ ] Report sections on the benchmark, speed and solver comparison updated from the new runs (today marked without a current source); every number mapped in `docs/latex/NUMBERS.md`
- [ ] Paragraph "Threats to validity of the core comparison" updated (§12)
