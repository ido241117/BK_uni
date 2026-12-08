# Synthetic pipeline: design (open loop)

**Idea:** synthesize students once, call the solver once per evaluated case, then evaluate from stored data. There is no simulation with the solver in the loop.

Steps 0–2, the cut cases (`cases.py`) and the record checks live in `synthetic/`; steps 3–5 (solve, evaluate, sensitivity of the plans) live in `evaluation/plan_quality/` (`EVALUATION.md`). The agent follows no plan (`AGENT-MODEL.md`). The real per-term records are anchors for `anchors.py`, never generator input. Part A lists the steps; Part B records the choices.

---

## Part A. The pipeline

```
Step 0  Inputs        curriculum, official plan, rules, fees, grade scale
Step 1  Population    student traits (and, optionally, per-student model parameters)
Step 2  Records       one run of each student through the program, NO solver -> transcripts
Cases                 records cut after k finished main semesters (cases.py; "step 3" in README.md)
Step 3  Solve once    one full plan per student from enrollment (evaluation/plan_quality)
Step 4  Evaluate      full plans: solver vs agent record vs official plan vs baseline (evaluation/plan_quality)
Step 5  Sensitivity   computed from the stored pool, with no new solves (evaluation/plan_quality, synthetic/sensitivity.py)
Step 6  Checks        legality, determinism, score-model checks, recovery (checks.py, recovery.py)
```

### Step 0. Inputs

| Input | Source |
|---|---|
| Curriculum | `instances/hcmut/curricula/CS-2023-KHMT/curriculum.json` with the planning rules of `instances/hcmut/policy/regulation.json` (through `instances.loader`), offered terms included |
| Official plan | `instances/hcmut/curricula/CS-2023-KHMT/official_plan.json`, transcribed from `instances/hcmut/raw/2023_MT_KHMT.pdf` and checked by `official_plan.py` |
| Attrition rules | QĐ 285, QĐ 1260 (`regulations.py`, `docs/ATTRITION.md`) |
| Fees, grade scale | `instances/hcmut/policy/tuition.json`, `grading.json` |

### Step 1. Population

Traits and their distributions: `AGENT-MODEL.md` §2. Model parameters are the base values for everyone, or drawn per student by Latin hypercube over their ranges (`[population] per_student_params`, used by the global sensitivity analysis).

### Step 2. Records (one run, no solver)

Each student goes through the program once. Each semester the agent picks courses (`AGENT-MODEL.md` §3), the score model grades them, and the attrition rules apply. The run ends at graduation, withdrawal, or the 12-semester limit. The output is a full transcript per student.

### Steps 3–5. Solve, evaluate, sensitivity

`evaluation/plan_quality/EVALUATION.md`. Plans compared per student:

| Plan | What it is |
|---|---|
| Solver | Plan from enrollment |
| Agent record | The student's actual record from step 2 |
| Official | The official plan, adjusted to the student's electives |
| Baseline | The "follow the curriculum" rule (`[baseline]`) |

### Step 6. Checks

Every plan and registration goes through `evaluation.validate`. Plus: reruns give identical output; the prior predictive check and parameter recovery of the score model.

---

## Part B. Choices

| | Choice | Status |
|---|---|---|
| Approach | Open loop: synthesize once, solve once per case, evaluate from stored data | Approved |
| B1 | Official plan from the PDF as a reference plan; the baseline kept | Approved |
| B1 | Internship: ordinary course, usually semester 6; the summer after its term holds no course | Approved |
| B2 | Solver-agnostic (`planner/solvers/registry.py`); default the optimized ASP encoding (`evaluation/plan_quality/asp_opt.py`) | Approved |
| B2 | ASP stopping rule; mapping the preferred load to the solver | Open (defaults in `evaluation/plan_quality/config.toml`) |
| B3 | Cut records | Moved to `evaluation/solver_vs_llm` |
| B4 | First attempts only as the main evaluation; replay after a fail as a separate option | Approved |
| B5 | Agent model: plan-free (`AGENT-MODEL.md`) | Approved |
| – | Interests: 1–3 tags, weighted by the specialization's group-C courses | Approved |
| – | Sensitivity: one pool with per-student Latin-hypercube draws; method `src` | Open (default set) |
| B6 | Choices made during implementation | See B6 |

### B1. Official plan (step 0)

- **Required courses:** the semesters in the PDF.
- **Free electives:** semesters 4, 6, 7 (PDF). The baseline uses 6, 7, 8 and is kept as a separate plan.
- **Group C:** 2 courses in semester 7, 3 in semester 8 (PDF: 6 + 9 credits).
- **Groups A, B, D:** semesters 5, 6, 7.
- **Elective slots** take the student's most preferred elective offered in that term (`plans._spec_from_slots`, the planner's offering rule).
- **Internship CO3335:** may go in any semester once its prerequisites and the accumulated-credit threshold are met. Semester 6 is the usual place (soft, not a rule); the official plan puts it there.
  - **Credit threshold (65%):** counted as credits before the internship's term plus the other courses of that term, the internship excluded, since it is carried out after that term. The same counting applies to the specialized project and thesis thresholds.
  - **In this pipeline:** credits and fee count in the term where it is registered; the internship is carried out in the summer after that term, which holds no other course. No main semester is blocked. A cut right before that summer gives the solver the summer as `skip_semesters` (the student states it).

### B2. Solver (step 3)

- **Engine:** any solver of `planner/solvers/registry.py`; default the optimized ASP encoding (`[solver]` in `evaluation/plan_quality/config.toml`).
- **What the solver sees from a student:** specialization, summer opt-in, interests, and the state (passed, failed, current semester) for cuts. The preferred load is not passed (`load_mapping = "none"`).
- **Stopping rule (open):** defaults in `[solver.asp]` and `[solver.asp_opt]` of the same file.

### B3. Cut records

The cohort does not solve cut records. Plans from partial records are the job of the test set (`evaluation/solver_vs_llm`), which selects cuts by factor combinations; `cases.py` provides the cut states.

### B4. Grade comparison across plans (step 4)

For each student, every course that appears in any of the four plans gets a score from the score model. The noise is keyed on (seed, student, course, attempt), so the same course and attempt get the same noise in every plan (common random numbers). The deterministic parts still differ: a course taken in a later year gets the year effect. So differences between plans come from the plans, not from luck. The agent record's first attempts use the same draws, which serves as a consistency check.

**Main evaluation: first attempts only.** Each plan's courses are scored once, at their planned semester, and the plans are compared on those results: expected and drawn failed credits, GPA, warnings the results would trigger, credits passed by semester.

**Separate option: replay after a fail.** The cost of failing under each plan. The plan is replayed with a fixed repair rule: retake first, then the plan's next courses whose prerequisites are met, and push the rest later. It reports the extra semesters, extra cost and attrition caused by failures. It calls no solver and is reported apart from the main evaluation.

### B5. Agent model

The agent is only used in step 2, to produce the records. It follows no plan and ranks the legal courses each term (`AGENT-MODEL.md`); `mode = "official"` follows the official plan instead.

### B6. Choices made during implementation

| Choice | Where |
|---|---|
| Step 2 reference plan: none (plan-free agent; `mode = "official"` follows the official plan). The baseline rule is one of the four plans in step 4 | `agent.py`, `plans.py` |
| Minimum load: the plan-free agent registers every legal course up to its cap, so a semester under 11 credits means nothing more was legal; a drop never goes under 11 | `agent.py` |
| Underload: a main semester under 11 credits gets `load_warning = "below_minimum"`. It is not an academic warning and does not suspend the student (the soft-load policy of the solvers) | `simulate.py` |
| Internship placement (agent, baseline, replay): within semesters 1–8 only in a term followed by a summer; past semester 8, or as the last course, in any term; also when nothing else can be registered | `plans.internship_allowed` |
| Cuts: the record's next main semester when it is a suspension, and the summer right after the cut when the record spends it on the internship, go to the solver as `skip_semesters` | `cases.skip_after` |
| Free electives in plans are named `ELECTIVE_j` (j-th in term order), the name of the j-th free-elective attempt in a record, so they share score draws | `plans.canonical` |
