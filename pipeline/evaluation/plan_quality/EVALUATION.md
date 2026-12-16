# Evaluation: techniques and metrics

What step 4 (`evaluate.py`), step 5 (`breakeven.py`) and step 6 (`synthetic/checks.py`) compute, how,
and how to read each number. Figures and tables of a run: `evaluation/results/<pool>/solver-<label>/report.md`
(`visualize.py`). Design background: [DESIGN.md](../../synthetic/DESIGN.md) Part A, B4.

Everything here works for any solver (`solvers.py`): the solver's plan is read in the common
format (`{term: [courses]}` plus a common status), and every metric is computed by the
pipeline itself, not taken from the solver's own report.

**State 2026-12-16:** the rerun under the elective-surplus rule is on hold. Condition A is solved and scored
(`solver_full.json`, `eval_full.csv`, `summary.json`); its `breakeven.json`, `report.md` and figures, and all of B and
C, are older and may be outdated.

## 1. Techniques

### 1.1 Open loop: synthesize once, solve once, evaluate from stored data

Students and their records are generated once (steps 1–2), each case is solved once (step 3,
cached), and all evaluation reads the stored files. Re-evaluating, changing a metric or
drawing figures never calls the solver again. A modified solver gets a new cache fingerprint
and its own output folder, so old and new results can be compared on the same students.

### 1.2 Four plans per student (4.1)

| Plan | What it is | Built by |
|---|---|---|
| **Solver** | The solver's full plan from enrollment (step 3a; plans with S11 > 0 or S2 > 0 re-solved at 240 s in step 3r, the better kept) | the solver |
| **Official** | The PDF plan (`official_plan.json`), electives from the student's own preference order | `plans.spec_plan` |
| **Baseline** | "Follow the curriculum" rule (`[baseline]`), every course assumed passed | `plans.allpass_plan` |
| **Agent record** | The courses the agent actually registered in step 2, at their **first** attempt | `evaluate.record_plan` |

What the solver is told about the student's load is the solver condition (`[solver] load_mapping`,
DESIGN.md B2): A gives no load preference, B and C the agent's own caps (C on a pool without
summers). The solver, official and baseline plans assume every course is passed. The agent record is
what the simulated student did, including the effect of fails (later courses pushed back,
some students withdrawn before finishing).

### 1.3 First attempts only (main evaluation, DESIGN.md B4)

Each course of a plan is scored **once**, at its planned term, as a first attempt. Nothing is
retaken. This measures the plan itself: given this student, how risky is this arrangement of
courses? The scores come from the score model (README §4):
`score = clip(mu + a(θ − b_c) + year_effect·(year−1) + ε)`.

### 1.4 Common random numbers (CRN)

The noise ε for (student, course, attempt) comes from a generator keyed on those ids. The
same course at the same attempt therefore gets the same noise in every plan and in the
agent's record. Differences between plans come from the plans (which courses, which year),
not from luck, which makes the paired differences far more precise than independent draws.
Free electives are named `ELECTIVE_j` (the j-th free elective in term order) in every plan,
so they share draws too. Check: the agent record's first-attempt scores recomputed in step 4
equal the transcript (`checks pool`, `crn_problems`).

### 1.5 Paired differences with bootstrap intervals

Comparisons are made **per student**: solver minus other plan for the same student, then
averaged. The 95% interval is a percentile bootstrap over students (2 000 resamples, seed 0,
`[evaluation] bootstrap`). An interval that excludes 0 means the difference is unlikely to be
sampling noise **for this synthetic population**; it says nothing about real students.
Under a load mapping other than `"none"` the solver has the agent's own load caps, so the load
deviation is not compared with the agent record (`summary.json` `solver.load_mapping`).

### 1.6 Replay after a fail (separate option, `--replay`)

A different question: what does failing cost under each plan? The plan is followed with real
(simulated) grades and the attrition rules, using a fixed repair rule each term: retakes
first, then the plan's overdue courses, then this term's courses, within
max(planned credits, preferred maximum) ≤ 25 in a main semester (summer: the plan's summer
courses and, for opted-in students, retakes, ≤ 12). Courses that do not fit or whose
prerequisites are not met are pushed later. No solver is called. Reported apart from 1.3.

### 1.7 Break-even scans (step 5; restructuring plan Part G)

Only two unverifiable assumptions can change the solver-versus-official comparison: the year
effect β_y and the workload effect β_L (points per credit above 18 in a term). Neither has data
behind it, so no range is chosen; the scan reports the value at which the conclusion flips.

1. Plans are fixed: each student's stored solver plan and official plan.
2. Each plan is re-scored with step 4's expected failed credits (first attempts, analytic: no
   noise draw), while β_L moves upward from 0 with β_y = 0, and β_y moves both ways from 0 with
   β_L = 0. No solver runs.
3. The break-even is the first value where the mean solver-minus-official difference changes
   sign (grid of 4001 points, linear interpolation), with a percentile bootstrap interval over
   students (`[evaluation] bootstrap` resamples).
4. A scan stops where the penalty spans the whole 10-point scale in the most extreme term of
   any plan; no sign change before it is reported as "beyond bound". If no plan has a term above
   18 credits, β_L cannot matter and is not scanned.

With this formula a negative β_y means later years are harder.

## 2. Metrics, 4.1 (per student and plan; `eval_full.csv`, one row each)

### 2.1 Plan structure

| Column | Definition | Notes |
|---|---|---|
| `legal` | No error from `planner.validate` (completeness ignored) and the term after an internship is empty (`fills_next`) | Summer opt-in as the student's. Agent record: every course counts as requested, because its first attempts hold both a failed elective and the one that replaced it |
| `n_errors`, `errors` | Number and text of those errors | |
| `complete` | Passed-in-plan courses satisfy every graduation requirement | Agent record: false for students who withdrew |
| `grad_term` | Last term holding a course | |
| `grad_k` | Main semesters from enrollment up to `grad_term`; a summer counts as the main semester before it | Record: the last first-attempt term, not the graduation semester (that is `record_main_semesters`) |
| `credits` | Total credits in the plan | > 128 means surplus courses |
| `cost` | Tuition: `policy/tuition.json` fee per term (regular: flat for 13–18 credits, per credit outside; summer: per credit), summed, million VND | Computed by the pipeline for every plan |
| `summers` | Summer terms holding a course | |
| `load_dev` | Mean over main semesters with courses of \|credits − middle of the preferred band\| | Lower = closer to the load the student wants |
| `in_band` | Share of those main semesters with credits inside the preferred band | |
| `electives` | Number of planned courses from elective groups A–D | |
| `interest_match` | Share of those electives carrying at least one of the student's interest tags | Free electives excluded |

### 2.2 First-attempt grades (technique 1.3)

| Column | Definition |
|---|---|
| `exp_failed_credits` | Σ credits × P(score < pass mark) at the planned year, attempt 1 (analytic, no noise). Pass mark 4.0, 5.5 for graduation courses |
| `failed_credits` | Credits whose drawn first-attempt score is below the pass mark (CRN draws) |
| `gpa_first` | Credit-weighted grade points (4-point scale, `policy/grading.json`) over all first attempts |
| `warned_semesters` | Main semesters in which those results would trigger an academic warning (QD285 Điều 37.1: failed share, outstanding failed credits, semester GPA, CPA by year level), with no retakes |
| `passed_by_k4`, `passed_by_k8` | Credits passed at the first attempt by the end of main semester 4 and 8 |

Totals depend on how many courses a plan holds: the agent record of a student who withdrew
has fewer courses, so its failed credits are lower without being "safer". Compare the agent
record on these columns with care; solver, official and baseline cover the full program.

### 2.3 Replay (technique 1.6; only with `--replay`)

| Column | Definition |
|---|---|
| `replay_status`, `replay_reason` | graduated / withdrawn (and the rule: warned > 2 consecutive, max duration, no registration) |
| `replay_main_semesters` | Main semesters used |
| `replay_cost` | Tuition paid in the replay |

### 2.4 Solver and record columns

| Column | Row | Definition |
|---|---|---|
| `status` | solver | Common status: OPTIMAL (proven), FEASIBLE (plan, not proven), INFEASIBLE (proven none), NO_PLAN (stopped before any plan) |
| `stopped_by` | solver | proven / time_limit / solve_limit (what ended the search) |
| `seconds` | solver | Wall time of the solve (cached results keep the original time) |
| `solver_violations` | solver | Violations the solver's own result reported (its built-in validator) |
| `record_status`, `record_main_semesters`, `record_cost` | record | The agent record's outcome (step 2) |

### 2.5 Summary (`summary.json` → `full`)

| Key | Definition |
|---|---|
| `by_plan.<plan>.<column>` | Mean of the column over students with that plan |
| `by_plan.<plan>.on_time_share` | Share of plans that are complete with `grad_k` ≤ 8 (`[evaluation] on_time_main_semesters`) |
| `replay_graduated`, `replay_withdrawn` | Share of replays ending in graduation / withdrawal |
| `replay_extra_semesters_graduates` | Among replays that graduate: replay main semesters − the plan's `grad_k` |
| `replay_extra_cost_graduates` | Among replays that graduate: replay cost − the plan's cost |
| `records` | Agent records: graduated and withdrawn shares, mean main semesters of graduates |
| `paired.solver_minus_<plan>.<column>` | Mean of the per-student difference, 95% bootstrap interval, n (technique 1.5) |

## 3. Step 5 outputs (`breakeven.json`)

| Key | Definition |
|---|---|
| `scans[].assumption`, `direction` | `workload` (β_L, +) or `year` (β_y, + and −) |
| `difference_at_0` | Mean solver minus official expected failed credits at 0 (= step 4's paired mean) |
| `break_even` | First value where that mean changes sign; null = none before `bound` |
| `ci95` | Percentile bootstrap interval of the break-even over students; null end = beyond the bound |
| `boot_no_crossing` | Share of bootstrap resamples with no sign change before the bound |
| `curve` | The mean difference along the scan (201 points), for the figure |
| `max_excess`, `max_years`, `threshold` | Most credits above the threshold in any plan term; most years since enrollment; the threshold |

## 4. Step 6 checks (`checks.py`)

| Check | Passes when |
|---|---|
| Record legality | Every registration of every record passes `evaluation.validate` from the record's own state (offering input included); graduation status agrees with the validator |
| CRN consistency | First-attempt scores recomputed with the record's term load equal the transcript |
| Record reproducibility | Re-running step 2 for the first students gives identical outcomes and transcripts |
| Solver reproducibility (`--resolve m`) | m cases re-solved without the cache give the same plan (expected only for a reproducible setting, e.g. ASP "conflicts") |

## 5. Reading the results: caveats

- All numbers describe synthetic students under stated assumptions (README §3–4); none is
  evidence about real HCMUT students.
- A solver plan can be shorter partly because it is allowed heavier loads (up to 25 credits,
  `policy/regulation.json`; 21 in runs made before 2026-11-28) and summers; read `grad_k` together with `load_dev`, `summers` and `credits`.
- Illegal solver plans (`legal = False`) are still evaluated on every other metric; filter on
  `legal` when the comparison should count only plans a student could register.
- The agent record's `grad_k` and grade totals cover fewer courses for students who withdrew
  (§2.2).
