# Synthetic pipeline: design (open loop)

**Idea:** synthesize students once, call the solver once per evaluated case, then evaluate from stored data. There is no simulation with the solver in the loop.

Steps 0–2, the cut cases (`cases.py`) and the record checks live in `synthetic/`; steps 3–5 (solve, evaluate, break-even scans) live in `evaluation/plan_quality/` (`EVALUATION.md`). The agent follows no plan (`AGENT-MODEL.md`). The real per-term records are anchors for `anchors.py`, never generator input. Part A lists the steps; Part B records the choices.

---

## Part A. The pipeline

```
Step 0  Inputs        curriculum, official plan, rules, fees, grade scale
Step 1  Population    student traits (a share declares no major)
Step 2  Records       one run of each student through the program, NO solver -> transcripts
Cases                 records cut after k finished main semesters (cases.py; "step 3" in README.md)
Step 3  Solve once    one full plan per student from enrollment (evaluation/plan_quality)
Step 4  Evaluate      full plans: solver vs agent record vs official plan vs baseline (evaluation/plan_quality)
Step 5  Break-even    workload and year effect scanned on the stored plans, no new solves (evaluation/plan_quality/breakeven.py);
                      seed variability of the records (synthetic/sensitivity.py)
Step 6  Checks        legality, determinism, common random numbers, score-model and extreme-condition tests (checks.py, tests)
```

### Step 0. Inputs

| Input | Source |
|---|---|
| Curriculum | `instances/hcmut/curricula/CS-2023-KHMT/curriculum.json` with the planning rules of `instances/hcmut/policy/regulation.json` (through `instances.loader`), offered terms included |
| Official plan | `instances/hcmut/curricula/CS-2023-KHMT/official_plan.json`, transcribed from `instances/hcmut/raw/2023_MT_KHMT.pdf` and checked by `official_plan.py` |
| Attrition rules | QĐ 285, QĐ 1260 (`regulations.py`, `docs/ATTRITION.md`) |
| Fees, grade scale | `instances/hcmut/policy/tuition.json`, `grading.json` |

### Step 1. Population

Traits and their distributions: `AGENT-MODEL.md` §2. Model parameters are the base values, the same for everyone.

### Step 2. Records (one run, no solver)

Each student goes through the program once. Each semester the agent picks courses (`AGENT-MODEL.md` §3), the score model grades them, and the attrition rules apply. The run ends at graduation, withdrawal, or the 12-semester limit. The output is a full transcript per student, with a studied row in every main semester until it ends (no suspension, no leave: plan A5).

### Steps 3–5. Solve, evaluate, break-even scans

`evaluation/plan_quality/EVALUATION.md`. Plans compared per student:

| Plan | What it is |
|---|---|
| Solver | Plan from enrollment |
| Agent record | The student's actual record from step 2 |
| Official | The official plan, adjusted to the student's electives |
| Baseline | The "follow the curriculum" rule (`[baseline]`) |

### Step 6. Checks

Every plan and registration goes through `evaluation.validate`. Plus: reruns give identical output; score draws follow the formula (unit test); extreme conditions behave sensibly (unit tests); first-attempt scores are described beside the real records' scores (`anchors.py`).

---

## Part B. Choices

| | Choice | Status |
|---|---|---|
| Approach | Open loop: synthesize once, solve once per case, evaluate from stored data | Approved |
| B1 | Official plan from the PDF as a reference plan; the baseline kept | Approved |
| B1 | Internship: ordinary course under the offering input, usually semester 6 | Approved |
| B2 | Solver-agnostic (`planner/solvers/registry.py`); default the optimized ASP encoding (`evaluation/plan_quality/asp_opt.py`) | Approved |
| B2 | Cohort time limit: 60 s, re-solve plans with S11 > 0 or S2 > 0 at 240 s, keep the better; the same for A, B, C | Decided 2026-12-10 (not implemented yet) |
| B2 | Mapping the preferred load to the solver: three solver conditions A, B, C | Decided 2026-12-10 |
| B3 | Cut records | Moved to `evaluation/solver_vs_llm` |
| B4 | First attempts only as the main evaluation; replay after a fail as a separate option | Approved |
| B5 | Agent model: plan-free (`AGENT-MODEL.md`) | Approved |
| – | Interests: 1–3 tags, weighted by the specialization's group-C courses | Approved |
| – | Sensitivity: seed variability and break-even scans of the workload and year effects (plan Part G) | Approved |
| B6 | Choices made during implementation | See B6 |

### B1. Official plan (step 0)

- **Required courses:** the semesters in the PDF.
- **Free electives:** semesters 4, 6, 7 (PDF). The baseline uses 6, 7, 8 and is kept as a separate plan.
- **Group C:** 2 courses in semester 7, 3 in semester 8 (PDF: 6 + 9 credits).
- **Groups A, B, D:** semesters 5, 6, 7.
- **Elective slots** take the student's most preferred elective offered in that term (`plans._spec_from_slots`, the planner's offering rule); a slot with no offered member left is an error.
- **Internship CO3335:** may go in any semester once its prerequisites and the accumulated-credit threshold are met. Semester 6 is the usual place (soft, not a rule); the official plan puts it there.
  - **Credit threshold (65%):** counted as credits before the internship's term plus the other courses of that term, the internship excluded. The same counting applies to the specialized project and thesis thresholds.
  - **In this pipeline:** a normal course in the term where it is registered (offered terms 1 and 2); nothing is reserved after it.

### B2. Solver (step 3)

- **Engine:** any solver of `planner/solvers/registry.py`; default the optimized ASP encoding (`[solver]` in `evaluation/plan_quality/config.toml`).
- **What the solver sees from a student:** specialization, summer opt-in, interests, and the state (passed, failed, current semester) for cuts. The preferred load depends on the solver condition (decided 2026-12-10):
  - **A** (`load_mapping = "none"`, the default; pool `main`): not passed. The solver may fill each main semester up to the school's soft 25 and each opted-in summer up to 12.
  - **B** (`--load-mapping preferred`; pool `main`): what the agent registers under: main semester 1 is the agent's own (set by the university; frozen, its courses pinned), every later main semester capped at the preferred maximum, every opted-in summer at the summer load (hard `semester_limits`).
  - **C** (`--load-mapping preferred`; pool `main-nosummer`, made with `synthetic.run --no-summer`): as B with no summer user, the fair comparison with the official plan, which has no summers.
  - In B and C the load metrics are not compared with the agent record (they would agree by construction).
  - A mapping other than the configured one writes to `solver-<label>-<mapping>/`, so condition A's outputs stay.
- **Stopping rule (decided 2026-12-10, not implemented yet):** 60 s per student (1 thread, 4 at a time, as A was run); then every plan with S11 > 0 or S2 > 0 is re-solved at 240 s and the better of the two plans by the goal order (S11, S1, S2) is kept, so a re-solve never makes a plan worse; the same for conditions A, B and C. Defaults in `[solver.asp]` and `[solver.asp_opt]` of the same file.

### B3. Cut records

The cohort does not solve cut records. Plans from partial records are the job of the test set (`evaluation/solver_vs_llm`), which selects cuts by factor combinations; `cases.py` provides the cut states.

### B4. Grade comparison across plans (step 4)

For each student, every course that appears in any of the four plans gets a score from the score model. The noise is keyed on (seed, student, course, attempt), so the same course and attempt get the same noise in every plan (common random numbers). The deterministic parts still differ: a course taken in a later year gets the year effect, and a course in a heavier term the workload term (both 0 at base). So differences between plans come from the plans, not from luck. The agent record's first attempts use the same draws, which serves as a consistency check.

**Main evaluation: first attempts only.** Each plan's courses are scored once, at their planned semester, and the plans are compared on those results: expected and drawn failed credits, GPA, warnings the results would trigger, credits passed by semester.

**Separate option: replay after a fail.** The cost of failing under each plan. The plan is replayed with a fixed repair rule: retake first, then the plan's next courses whose prerequisites are met, and push the rest later. It reports the extra semesters, extra cost and attrition caused by failures. It calls no solver and is reported apart from the main evaluation.

### B5. Agent model

The agent is only used in step 2, to produce the records. It follows no plan and ranks the legal courses each term (`AGENT-MODEL.md`); `mode = "official"` follows the official plan instead.

### B6. Choices made during implementation

| Choice | Where |
|---|---|
| Step 2 reference plan: none (plan-free agent; `mode = "official"` follows the official plan). The baseline rule is one of the four plans in step 4 | `agent.py`, `plans.py` |
| Minimum load: the plan-free agent registers every legal course up to its cap, so a semester under 11 credits means nothing more was legal; a drop never goes under 11 | `agent.py` |
| Underload: a main semester under 11 credits gets `load_warning = "below_minimum"`, except a term that completes the degree. It is not an academic warning and does not suspend the student (the soft-load policy of the solvers) | `simulate.py` |
| Internship: an ordinary course for the agent, the baseline and the replay; the offering input decides its terms | `agent.py`, `plans.py` |
| Cuts carry no request: no skipped terms (requests come from the input builder) | `cases.py` |
| Free electives owed: the agent counts its passed placeholders against the program's free slots (the planner input lists the slot codes as options, not as what is owed) | `agent.needed` |
| Free electives in plans are named `ELECTIVE_j` (j-th in term order), the name of the j-th free-elective attempt in a record, so they share score draws | `plans.canonical` |
