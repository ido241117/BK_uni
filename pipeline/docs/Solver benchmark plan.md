# Solver Benchmark Plan

Plan for a benchmark that compares the ASP planner, CP-SAT and an LLM on the academic planning problem of the report "Modeling Academic Planning". Budget: about one week on one machine.

**State on 2026-12-10.** Nothing of this plan has been built or run. The former benchmark (`evaluation/benchmark/`, 47 instances: R1–R3 and the B tier) was deleted on 2026-12-09 because it was frozen under rules that have changed since; R1 and the toy instance had been deleted before. `evaluation/instance_set.py` is a stub: the scripts that ran on the old benchmark (`asp_speed_study`, `solver_comparison/versus_cpsat.py`, `all_goals.py`) stop with `NoInstanceSet` until the instance set of this plan exists. The test set of partial records (`evaluation/solver_vs_llm`, frozen in `frozen/testset.json`, built 2026-12-09) exists and is reused in §7.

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
| No frozen terms, assumed failures, requested retakes, budgets or deadlines | Requests family (B) |
| One curriculum | A second HCMUT program (E) |
| CP-SAT run once per instance, with weighted goals that overflow | CP-SAT run with 3 seeds, solving one goal at a time |

## 2. Systems under test

| System | Tasks | Notes |
|---|---|---|
| **ASP planner** (`planner/solvers/asp_opt/planner.lp`; registry name `asp`) | generate, check, repair, explain | the main system |
| **CP-SAT** reference model (`planner/solvers/cpsat.py`) | generate, check (through locks) | still one weighted sum of the goals; to be changed to solve one goal at a time (§9, prerequisite P1) |
| **LLM** | generate, check | prompt built from the same input as the solvers (§7) |
| Heuristic search | not run | future work; the interface is fixed now (§11) |

The legacy ASP engine (`planner/solvers/asp`) is not part of the comparison; it is used only to compare ASP versions. The independent scorer takes its definitions of goals RT, FEE, LO and TA from it, as in the report (all-goals comparison).

## 3. Instance families

All instances come from real data except family D. Family D changes the real KHMT data in small steps that a reviewer can check.

| Family | Contents | Count | Ground truth |
|---|---|---|---|
| **A. Realistic** | cut states from pool `main`, to be built (the former 47 instances were deleted; 47 kept as the target count) | 47 | best known value |
| **B. Requests** | realistic students with requests added: 0, 1–2 or 3+ of pin, ban, deadline, cap, budget, requested retake, assumed failure, frozen term, closed summer | 30 | best known value |
| **C. Infeasible** | realistic students made infeasible by one or two known causes (see below) | 20 | explanations and repairs known by construction; brute force on small cases |
| **D. Controlled variants** | KHMT with exactly one documented change per variant (§4) | 24 (6 variants × 4 students) | best known value |
| **E. Second program** | students of the second HCMUT program, cut after 0–7 semesters | 15 | best known value |
| **F. Modes** | 10 check drafts with a known set of violations, plus the 20 inputs of C run in repair and explain mode | 10 (+20 shared with C) | known by construction; brute force on small cases |
| **Total** | | **146** | |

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
| D3 | Two existing electives get a compound prerequisite (A∧B)∨(C∧D) built from real compulsory courses | nested requirements, which HCMUT lacks |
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

## 7. LLM evaluation

**Input.** Use the fixed prompt template of the partial-record test set (`evaluation/solver_vs_llm/prompt.py`), filled from the same structured input as the solvers, so the prompt cannot disagree with the solver input.

**Output.** A plan in a fixed JSON format with a semester-to-courses map. The validator and the independent scorer judge it; the LLM's own claims are not trusted.

**Conditions:**

| Condition | Description |
|---|---|
| L0, plain | one answer, no feedback |
| L1, with validator feedback | up to 3 rounds, each returning the validator's violation list (optional, if time allows) |

**Tasks and instances:**

| Task | Instances |
|---|---|
| Generate | the 60 test cases of the partial-record set (`frozen/testset.json`; its 10 dev cases are for prompt tuning only), plus families B and E |
| Check | the 10 drafts of family F |
| Infeasibility | the 10 infeasible cases of the test set (mutations: deadline before the minimum 4, load cap too low 3, course not offered 3): does it recognize that no plan exists? |

**Settings.** 1–2 models, with fixed temperature and fixed model versions. Take 3 samples per instance to measure consistency.

**Metrics:**
- rate of answers that parse;
- rate of valid plans;
- violations per rule family, e.g. prerequisite, milestone, group credits;
- for valid plans, the gap to the optimum per goal level;
- agreement across the 3 samples;
- tokens, cost and time per answer.

## 8. Protocol

1. **Freeze first.** Generate all instances, store them with hashes in one frozen file that `evaluation/instance_set.py` reads (the path is set when the builder is written; `evaluation/benchmark/` no longer exists), and only then run any system. Never drop an instance because of a result.
2. **Seeds.** 3 seeds for ASP (`--rand-freq=0.01`, as now) and 3 for CP-SAT (`random_seed`).
3. **Threads.** 1 thread per run. Run 4 runs at the same time throughout, and record this, since it adds timing noise.
4. **Time limits.**
   - 60 s per generate run;
   - one rerun at 300 s for every instance still open, so that slow runs can be told apart from runs that never finish;
   - modes: 5 s per check and 60 s per call, as in the report.
5. **Versions.** Record the clingo, OR-Tools, Python and LLM model versions, the git commit and the machine in the frozen file.
6. **Reference values.** The best known value is the best valid plan found by any run. An instance is closed when some solver proves it, open otherwise.

## 9. Prerequisites (before day 3)

| ID | Task | Why |
|---|---|---|
| P1 | CP-SAT solves one goal at a time: optimize, fix the result as an upper bound, warm-start the next goal with a hint | removes overflow and wrong proofs |
| P2 | Record first-plan, optimal-plan and proof times in both solvers | needed for the three times in §6 |
| P3 | Adapter, validator data and scorer data for the second program | family E |
| P4 | Generators for families B, C, D and F, each with labels of what was injected; start from what exists: the test set's infeasible mutations (`solver_vs_llm/build.py`, three of the five causes of C) and the constraint-case mutations (`constraint_cases/mutation.py`) | ground truth |
| P5 | LLM output parser for the JSON plan format | §7 |

## 10. Compute and schedule

**Solver runs (single thread, 4 at a time):**

| Block | Runs | Worst case |
|---|---|---|
| Generate, core and full goals: 116 instances (A, B, D, E) × 2 configurations × 2 solvers × 3 seeds | 1,392 runs at 60 s | 23.2 h → about 6 h |
| Single goal: 47 × 2 goals × 2 solvers × 1 seed | 188 runs at 60 s | 3.1 h → under 1 h |
| 300 s reruns, estimated at 10% of generate runs | about 140 runs | 11.7 h → about 3 h |
| Modes: ASP on families C and F | 30 inputs × 2 modes at 60 s | about 1 h |

The worst case is about 11 h of wall time, which fits overnight runs.

**LLM runs:** about 115 instances × 3 samples × 1–2 models, at most about 700 calls. They run through the API in parallel with the solver runs.

| Day | Work |
|---|---|
| 1 | P1, P2; set up the freezing script |
| 2 | P4 generators; P3 second program (fallback below) |
| 3 | Ground truth for the small cases; freeze; pilot on 10 instances; P5 |
| 4 | Main solver runs overnight; start LLM runs |
| 5 | 300 s reruns and mode runs; LLM runs continue |
| 6 | Optional L1 runs; consistency checks; fix and rerun failures only by re-freezing as v2.1 |
| 7 | Analysis, tables, plots, write-up |

**Fallback if time runs out:**
- If the second program's adapter isn't ready by day 3, run family E at enrollment cuts only.
- If time is still short after that, drop L1, then D6, then the single-goal block.

## 11. Future work: heuristic search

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
- Two programs from one university limit generality.
- Student states come from the generator, not real records. The anchor comparison in the report is the only check against real students.
- Four runs share the machine, which adds timing noise. Report the spread across seeds, and treat differences under 0.05 s as noise, as the report does.
- LLM results depend on the model version and the prompt, so both are frozen and published.
- Best known values on open instances may not be optimal, so gaps to them are upper bounds.

## 13. Report outputs

1. Table: instances valid, agreeing, proven and open, per system and family.
2. Cactus plots per family, and bars per variant for family D.
3. Table: deepest goal level proven at 60 s and 300 s, per configuration.
4. Mode table: correct, found and verified-minimal counts, against the ground truth.
5. LLM table: parse rate, valid rate, violations per rule family, gap per goal level, consistency, cost.
6. Updated paragraph "Threats to validity of the core comparison" of the report (Section "Solver Comparison", `sec:res-compare`).
