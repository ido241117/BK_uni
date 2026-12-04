# Synthetic pipeline: status report (2026-12-03)

## Changes of 2026-12-03 (afternoon): plan-free agent

| Change | Why |
|---|---|
| Real records no longer feed the generator; `real_records.py` and `combined_spec` removed; `anchors.py` compares a pool with them | They are anchor students (test-case plan A2): a yardstick and few-shot examples, not input (user) |
| Agent follows no plan: ranks the legal courses (failed, internship, required, electives; `chain - level + taste`) | User: no plan needed to build a synthetic student |
| Semester 1 set by the university, English 1 only without the English transfer (14 or 16 credits) | User |
| "Recommended" relations act as prerequisites for the agent; no SP course in main semester 2 | User; the first pilot took the whole SP series in semesters 2-3 |
| Drop chance `min(1, p * risk / 0.15)` by the student's fail risk in the riskiest course | User: difficulty should count; then lower the rate (0.10 -> 0.15) |
| Project courses (integration, multidisciplinary, internship, specialized, capstone) graded with `project_mu` = 8.0 | User: special courses toward graduation |

Pool `main` (200, seed 1): 159 graduate, 61% within 8 semesters (91% of θ ≥ 0), 28% within 7;
drop in 12% of main semesters. Anchor check: 77% of first attempts within the real range.
Results of the cohort evaluation, test set and sensitivity: `README.md` sections 5-6.

## Changes of 2026-12-03 (morning)

| Change | Why |
|---|---|
| Agent replaced: plan follower with random drops and summer users (`AGENT-MODEL.md`) | The utility weights were guesses that set the outcomes; summers filled to the cap (`REDESIGN.md`) |
| Plan combined per course from the official plan and the 4 real records (`real_records.py`, `plans.combined_spec`) | The official plan is a recommendation only (user) |
| Semester 1 fixed; condition courses (PE, military) never registered | University sets semester 1; they are graduation requirements (user) |
| Internship registered before overdue courses when due | It missed its yearly window and delayed project and thesis |
| Improvement retakes tried, then removed | User decision |
| Test set of partial student records (`evaluation/partial_record_testset/`): 60 test, 10 dev, 10 infeasible | Part B of the test-case plan; solvers now, LLM next |
| Sensitivity rerun (`data/analysis/follower/`), written up in `docs/latex/main.tex` | Generator changed |

Pool `main` (200, seed 1): 146 graduate, 46% within 8 semesters (81% of θ ≥ 0), 8 suspended
semesters; 59 synthetic tests pass. Cohort evaluation on `main`: solver plans graduate in semester 6,
official and baseline in 8; solver minus official expected failed credits −0.30 [−0.39, −0.21].
Not rebuilt: the ASP study's frozen benchmark (built with the utility agent on 2026-12-02).

Earlier report (2026-12-02):

What the pipeline does and how to run it: `README.md`. Attrition rules: `../docs/ATTRITION.md`.
Write-up: `../docs/latex/main.tex`, section "The Synthetic Data Pipeline".

## State

Steps 0-3 run end to end: official plan check, population, one agent record per student, and
planning cases cut from the records. The records feed the cohort evaluation
(`evaluation/cohort`, default solver now the optimized ASP encoding) and the frozen benchmark of
the ASP study (`evaluation/benchmark/synthetic.json`). Every result was measured on
2026-12-02: 44 tests here, 460 in the whole suite (`tag_classifier/` excluded), all pass.

## Changes of 2026-12-02

| Change | Why |
|---|---|
| Internship: the summer after its term is empty; no main semester is blocked; a cut before that summer states it as skipped | The solvers dropped the "fills the next term" rule; a real student states the skip (user) |
| Internship graded with its own mean (`internship_mu` = 8.0) | It failed 25% of attempts; real rate under 10% (user). Now 1 of 171 attempts on a 200-student pool |
| English transfer credit (`README.md` section 4) | One realistic transfer credit (user) |
| Attrition rules checked against QD285 and QD1260; a light main semester is a suspension, not a warning; `forced_underload_exempt` off | Ground truth = the text (user); the text has no such exemption |
| `cases.py` (step 3): cut states, stated skips, case selection, `state_input` | The benchmark used hand-built states; it now uses the records |
| Stale files fixed: README, DESIGN, AGENT-MODEL; `checks pool` handles transfers; a test guards the completion check | Audit of 2026-12-02 |

Effect on a 200-student pool (seed 1): 158 graduate, 42 withdraw; 5 suspended semesters (0 before
the exemption was turned off); 21.5% graduate within 8 semesters.

## Downstream results that changed

- **Specialization** is now read by the new and optimized ASP encodings (`student_major/1` through
  `bridge.lp`); 2 new cases, 97 rows on 27 versions pass.
- **Ablation** (`evaluation/asp_speed_study/results/ablation.md`): with the records' own states and
  specializations, old proves S2 on 15/21 runs (before: 3/21); the unproven instances are the two
  with the most open electives (57 and 29). New proves 6/21.
- **Optimized ASP vs CP-SAT** (`results/versus_cpsat.md`): 141/141 proven, all agreeing with
  CP-SAT, at most 0.24 s; faster than CP-SAT on 46 of 47 instances (median ratio 5.8). Without both
  the lower bound and symmetry breaking it now loses only 6 runs (before: all but the toy).

## Sensitivity (added 2026-12-02, `README.md` section 6)

`sensitivity.py`: seed variability (run), global per-student Latin hypercube (run, pool `sens`,
n = 1000), one parameter at a time (not run yet: about 100 min). Findings: graduation moves
0.53-0.80 between seeds at base values, mostly from the random course difficulties (a hard
specialized project in seed 9); the year effect is the most influential parameter and flips
the sign of the solver-minus-official expected failed credits; the agent's weights do not
drive graduation. Fixed on the way: the cohort evaluation flagged 5 agent records as illegal
because English credits transferred after enrollment were not counted toward the internship's
credit milestone (`evaluate.plan_metrics`, test added).

## Against the test-case construction plan (suggestions, `../docs/test-case-construction-plan.md`)

| Plan step | Status |
|---|---|
| B1 scope, B3 seeded sampling | Done (one program, fixed seeds, no repeats) |
| B4 records from the ABM, one structured record per case | Done (`cases.py`; the frozen JSON is the single source of the solver inputs) |
| B5 solve and filter with both solvers, log discards | Done (`evaluation/benchmark/build.py`; 64/64 kept) |
| B7 instance features | Partly: k, record type, failed courses, skips, solver times and optima are stored |
| B12 freeze | Done for the solver benchmark (committed JSON, settings, config hash) |
| B2 factor grid, B6 binding constraints, B8 tiers by remaining courses, B9 infeasible cases, B10 human review, B11 prompt templates, A1/A2 hand cases | Not done |

## Open points

- Not calibrated against real records (agent weights, course difficulties, English rates).
- Prior predictive check fails the course-mean target (5.73 against ≥ 5.8); the targets are guesses.
- QD1260 lowers the thesis threshold to 82.5%; `instances/hcmut/policy/regulation.json` still has
  85 (affects solvers and validator, not changed).
- QD1260 opens the internship only in summer; the model registers it in semester 6.
- Stale pools in `synthetic/data/` (`pilot-*`, `cache/`) could not be deleted from this session.
