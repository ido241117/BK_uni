# Synthetic pipeline: design (open loop)

**Status (2026-12-03, revised):** the agent follows no plan. It ranks the legal courses each term (`AGENT-MODEL.md`). The real per-term records are anchor students, used for the check in `anchors.py` and as few-shot examples, never as generator input. The morning's plan follower used a plan combined from the official plan and the records, and was withdrawn for that reason. the test set of partial student records for all solvers (and an LLM next) follows Part B of `docs/test-case-construction-plan.md` and lives in `evaluation/partial_record_testset/` (`REDESIGN.md` compares the two pipelines). Earlier status (2026-12-02): steps 0–2 and the checks live here; steps 3–5 (solve, evaluate, sensitivity) moved to `evaluation/cohort/` (`README.md` lists the users). A new step 3 here cuts planning cases from the records (`cases.py`). Changes of 2026-12-02: the internship no longer blocks the next term (B1), the attrition rules follow `docs/ATTRITION.md` (B6), the English transfer credit (`README.md` section 4). The closed-loop prototype was removed earlier. Part B records the approved choices, the choices made during implementation (B6), and what is still open. Open items are config options with a stated default (`config.toml`).

**Idea:** synthesize students once, call the solver once per evaluated case, then evaluate from stored data. There is no simulation with the solver in the loop.

Part A lists the steps and what has to be chosen in each. Part B records the choices: approved ones, and open ones still to decide.

---

## Part A. The pipeline

```
Step 0  Inputs        curriculum, official plan, rules, fees, grade scale
Step 1  Population    student traits (and, optionally, per-student model parameters)
Step 2  Records       one run of each student through the program, NO solver -> transcripts
Step 3  Solve once    3a: one full plan per student from enrollment
                      results cached on disk by input
Step 4  Evaluate      4.1 full plans: solver vs agent record vs official plan vs baseline
Step 5  Sensitivity   computed afterwards from the stored pool, with no new solves
Step 6  Checks        legality, determinism, score-model checks, recovery
```

Steps 1–2 cost about as much as the current baseline arm (200 students in about 24 s). Steps 4–6 only read stored data. Step 3 is the only expensive one, and it runs once.

### Step 0. Inputs

| Input | Source | To choose |
|---|---|---|
| Curriculum | `instances/hcmut/curricula/CS-2023-KHMT/curriculum.json` with the planning rules of `instances/hcmut/policy/regulation.json` (through `instances.loader`) | – |
| Official plan | `synthetic/2023_MT_KHMT.pdf` (12/06/2025), transcribed to a JSON file and checked against the fixture by a script | How to place courses the PDF leaves open: free electives, group C split, internship |
| Attrition rules | QĐ 285, QĐ 1260 (`regulations.py`, README section 3) | – (already extracted) |
| Fees, grade scale | `instances/hcmut/policy/tuition.json`, `grading.json` | – |

### Step 1. Population

| Item | To choose |
|---|---|
| Traits | Which traits, and the distribution of each: ability, specialization, interests (tags), preferred load, early-finish preference, budget, summer willingness |
| Interests | How many tags per student; whether they depend on the specialization |
| Model parameters | Fixed at base values for everyone, or drawn per student from the stated ranges (needed for step 5) |
| Size | Number of students |

### Step 2. Records (one run, no solver)

Each student goes through the program once. Each semester the agent picks courses, the score model grades them, and the attrition rules apply. The run ends at graduation, withdrawal, or the 12-semester limit. The output is a full transcript per student.

| Item | To choose |
|---|---|
| Agent | Plan-free: ranks the legal courses each term, drop chance by fail risk (`AGENT-MODEL.md`, 2026-12-03) |
| Reference plan the agent starts from | None. Semester 1 is set by the university; `mode = "official"` follows the official plan |
| Score model | As now, plus possibly a load effect |
| Summer | Summer users (trait) register failed and ranked courses within their summer load, under the ordinary rules (2026-12-03) |

### Step 3. Solve once

| Item | To choose |
|---|---|
| Solver | ASP and/or CP-SAT |
| Stopping rule | Time limit, or a reproducible limit; threads |
| Traits → scenario | Which traits the solver sees (load, summer opt-in, interests) |
| 3a cases | One per student, or one per distinct scenario |
| Cache | Key by solver input; reuse across reruns |

### Step 4. Evaluate

**4.1 Full plans, per student.** Compare up to four plans:

| Plan | What it is |
|---|---|
| Solver | Step 3a plan from enrollment |
| Agent record | The student's actual record from step 2 |
| Official | The PDF plan, adjusted to the student's electives |
| Baseline | The current "follow the curriculum" rule |

| Item | To choose |
|---|---|
| Plan metrics | For example: graduation semester, total credits, cost, summer use, load fit, interest match, legality |
| Grade comparison | Score every course appearing in any of the plans, for this student, and compare the plans' grade results |
| Failures in a plan | Main evaluation: first attempts only. Separate option: replay after a fail (measures the cost of failing) |

**4.2 Solver on cut records, per cut.**

| Item | To choose |
|---|---|
| Metrics | For example: legality, status and optimality, solve time, remaining semesters and cost against the official plan and baseline from the same state, retakes scheduled, graduation within 12 semesters |
| Breakdown | By record type: clean, one fail, several fails, warned; and by k |

### Step 5. Sensitivity

| Item | To choose |
|---|---|
| Design | Per-student parameter draws (one pool, solved once) or separate runs per setting |
| Method | A method that works on a given sample, e.g. SALib `delta` or `rbd_fast` with Latin hypercube draws, or a regression on the parameters |

### Step 6. Checks

Every plan and registration goes through `planner.validate`. Plus: reruns give identical output (for step 3 this depends on the ASP stopping rule, B2); the prior predictive check and parameter recovery for the score model (already built).

---

## Part B. Choices

| | Choice | Status |
|---|---|---|
| Approach | Open loop: synthesize once, solve once per case, evaluate from stored data; two evaluations (4.1 full plans, 4.2 solver on cut records) | Approved |
| B1 | Official plan from the PDF as a reference plan; the current baseline kept | Approved |
| B1 | Internship: ordinary course, usually semester 6; the summer after its term is empty (2026-12-02; was `fills_next`) | Approved |
| B2 | Solver-agnostic (`planner/solvers/registry.py`); default since 2026-12-02 the optimized ASP encoding (`evaluation/cohort/asp_opt.py`) | Approved |
| B2 | ASP stopping rule; mapping the preferred load to ASP | Open (pilot first) |
| B3 | Cut-point mix | Approved |
| B4 | First attempts only as the main evaluation; replay after a fail as a separate option | Approved |
| B5 | Agent model | Plan-free agent (2026-12-03, `AGENT-MODEL.md`) |
| B2 | Stopping rule default: 1 thread, 20 000 conflicts (`[solver]`); preferred load not passed (`load_mapping = "none"`). Pilot in `README.md` §6 | Open (default set) |
| – | Interests: 1–3 tags, weighted by the specialization's group-C courses (23/11/2026) | Approved |
| – | Population traits as in the prototype (`AGENT-MODEL.md` §2) | Kept |
| – | Sensitivity: one pool with per-student Latin-hypercube draws; method `src` (default) or SALib `delta` | Open (default set) |
| B6 | Choices made during implementation | See B6 |

### B1. Official plan (step 0)

- **Required courses:** the semesters in the PDF. They match the fixture's recommended semesters; five codes were spot-checked, a full check comes with the transcription script.
- **Free electives:** semesters 4, 6, 7 (PDF). The current baseline uses 6, 7, 8 and is kept as a separate plan.
- **Group C:** 2 courses in semester 7, 3 in semester 8 (PDF: 6 + 9 credits).
- **Groups A, B, D:** semesters 5, 6, 7.
- **Internship CO3335:** may go in any semester once its prerequisites and the accumulated-credit threshold are met. Semester 6 is the usual place (soft, not a rule); the official plan puts it there, with the internship carried out in the summer after.
  - **Credit threshold (65%, decided 23/11/2026):** counted as credits before the internship's term plus the other courses of that term, the internship excluded, since it is carried out after that term. The official plan as written has 82 credits before semester 6 (< 84) and 95 counting semester 6. The same counting applies to the specialized project and thesis thresholds. Implemented in the ASP engine (`milestone`) and `planner.validate`; CP-SAT is unchanged (stricter).
  - **ASP:** the adapter marks it `fills_next` (22/11/2026). Its credits and fee count in the term where it is placed, and the following term is kept empty. No placement restriction. Side effect: proving optimality got much slower on the fixture scenario (measured then; the rule was removed on 2026-11-28, see docs/PLANNER-PARITY.md section 6).
  - **This pipeline (2026-12-02, user):** credits and fee count in the term where it is registered; the internship is carried out in the summer after that term, which holds no other course. No main semester is blocked. A cut right before that summer gives the solver the summer as `skip_semesters` (the student states it). Before 2026-12-02 the next term was always kept empty, as the solvers' old `fills_next`.

### B2. Solver (step 3): ASP only, for now

- **Engine:** `planner.solve_asp` (the product engine; supports interests). CP-SAT is not used and not changed.
- **What ASP sees from a student:**
  - specialization;
  - summer opt-in (`extra_sem`);
  - interests;
  - the state (passed, failed, current semester) for cuts.
- **What ASP does not see:** resolved on 2026-11-28. ASP has the preferred load band (goal S8, as CP-SAT) and the input's load bounds (11–25 credits per main semester, `policy/regulation.json`); before, its loads came from a hand-kept `policy.lp` (14–21).
- **Stopping rule (open):** measured 22/11/2026 with 4 threads on a fresh KHMT student with summer opt-in: not proven optimal within 30 s with the adapter before `fills_next`, nor within 120 s with an earlier internship rule (since removed). Not yet measured with the current adapter; the pilot will do that. A wall-clock limit with several threads gives run-to-run differences. Candidate: 1 thread with a conflict limit (clasp `--solve-limit`), which is reproducible, and parallelism across cases instead of inside a solve. To be measured in a pilot before choosing.

### B3. Cut points (former step 3b)

**Removed 2026-12-03:** the cohort no longer solves cut records; plans from partial records
are the job of the test set (`evaluation/partial_record_testset`), which selects cuts by factor
combinations instead of this mix. Kept as a record of the earlier design.

A cut after k finished main semesters (k counts semesters of study, not credits). Mix of cuts, from the proposal of 22/11/2026:

| k | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Share of cuts | 25% | 20% | 20% | 15% | 10% | 10% |

Year 1 is 45%, year 2 is 35%, year 3 is 20%.

The reason for the mix: students need the most support early, and years 1–2 are most of the active enrolment. The rationale cites about 72–76% first-year retention and 60–64% six-year graduation. The source of those figures is not recorded here, and they may not describe HCMUT, so they justify the shape of the mix, not exact values.

How a cut is drawn: sample (student, k) pairs among students still enrolled after k semesters, so the realized mix equals the table. Results are reported by k and by record type, so small groups (for example warned students) stay visible.

### B4. Grade comparison across plans (step 4.1)

For each student, every course that appears in any of the four plans gets a score from the score model. The noise is keyed on (seed, student, course, attempt), so the same course and attempt get the same noise in every plan (common random numbers). The deterministic parts still differ: a course taken in a later year gets the year effect, and a heavier semester would get the load effect if adopted. So differences between plans come from the plans, not from luck. The agent record's first attempts use the same draws, which serves as a consistency check.

**Main evaluation: first attempts only.** The goal is the quality of the plan itself, measured on synthetic students (there is no real data). Each plan's courses are scored once, at their planned semester, and the plans are compared on those results: expected and drawn failed credits, GPA, warnings the results would trigger, credits passed by semester.

**Separate option: replay after a fail.** This answers a different question, the cost of failing under each plan. The plan is replayed with a fixed repair rule: retake first, then the plan's next courses whose prerequisites are met, and push the rest later. It reports the extra semesters, extra cost and attrition caused by failures. It calls no solver and is reported apart from the main evaluation.

### B5. Agent model

The agent is only used in step 2, to produce the records. Since 2026-12-03 it follows no plan and ranks the legal courses each term (`AGENT-MODEL.md`). The utility agent of 23/11/2026 and the plan follower of the morning of 2026-12-03 are described there as history. The real records are anchors (`anchors.py`), not inputs.

---

### B6. Choices made during implementation (23/11/2026)

| Choice | Where |
|---|---|
| Step 2 reference plan: the official plan until 2026-12-03; none since (plan-free agent; `mode = "official"` keeps the official plan). The baseline rule is one of the four plans in step 4 | `agent.py`, `plans.py` |
| Agent (until 2026-12-03): option set `plan`, `drop_hardest`, `plus_one`, `catch_up`, `all_left`; summer `nothing` / `retakes`. Now: plan-free ranking (`AGENT-MODEL.md` §3) | `agent.py` |
| Minimum load: the plan-free agent registers every legal course up to its cap, so a semester under 11 credits means nothing more was legal; a drop never goes under 11 | `agent.py` |
| Suspension exemption: only a semester that completes the degree (team decision 28/11). `[rules] forced_underload_exempt` (a sub-11 semester holding every still-needed registrable course) is off since 2026-12-02: not in the text (`docs/ATTRITION.md` section 2) | `simulate.py` |
| Internship placement (agent, baseline, replay): within semesters 1–8 only in a term followed by a summer; past semester 8, or as the last course, in any term; also when nothing else can be registered | `plans.internship_allowed` |
| Cuts: the record's next main semester when it is a suspension, and the summer right after the cut when the record spends it on the internship, go to the solver as `skip_semesters` | `cases.skip_after` |
| Free electives in plans are named `ELECTIVE_j` (j-th in term order), the name of the j-th free-elective attempt in a record, so they share score draws | `plans.canonical` |

## Changes made to the existing code

| Kept | Replaced or removed |
|---|---|
| `regulations.py`, `curriculum.py`, `grades.py`, `population.py`, `checks.py`, `recovery.py`, legality via `planner.validate` | Closed-loop planner arm (`PlannerPolicy`, plan reuse), `policies.py`, `outputs.py`, OAT/Morris drivers |
| Baseline rule (as one of the four plans) | Baseline internship: registered at semester 6, carried out in the summer after it |

## Test set of partial student records (2026-12-03)

Part B of `docs/test-case-construction-plan.md`, implemented in `evaluation/partial_record_testset/` (`README.md`
there): state pool of every cut, factor combinations with pairwise coverage, the set factors
(`graduate_by`, `max_credits`, `interests`), both solvers with the same optimum, binding deadlines,
features, tiers by remaining required courses, dev/test split, infeasible mutations, review sheet,
prompt template, freeze. Natural factors (progress, open failed courses, English transfer) are
selected from the records, not injected: every progress × fails cell of a 200-student pool has at
least 35 cut states.
