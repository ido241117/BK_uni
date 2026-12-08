# Synthetic pipeline: status report (2026-12-03)

## Changes of 2026-12-03 (afternoon): plan-free agent

| Change | Why |
|---|---|
| Real records never feed the generator; `anchors.py` compares a pool with them | They are anchor students (test-case plan A2): a yardstick and few-shot examples, not input (user) |
| Agent follows no plan: ranks the legal courses (failed, internship, required, electives; `chain - level + taste`) | User: no plan needed to build a synthetic student |
| Semester 1 set by the university, English 1 only without the English transfer (14 or 16 credits) | User |
| "Recommended" relations act as prerequisites for the agent; no SP course in main semester 2 | User; the first pilot took the whole SP series in semesters 2-3 |
| Drop chance `min(1, p * risk / 0.15)` by the student's fail risk in the riskiest course | User: difficulty should count; then lower the rate (0.10 -> 0.15) |
| Project courses (integration, multidisciplinary, internship, specialized, capstone) graded with `project_mu` = 8.0 | User: special courses toward graduation |

Pool `main` (200, seed 1): 159 graduate, 61% within 8 semesters (91% of θ ≥ 0), 28% within 7;
drop in 12% of main semesters. Anchor check: 77% of first attempts within the real range.
Results of the cohort evaluation, test set and sensitivity: `README.md` sections 5-6.

## Changes of 2026-12-03 (morning), still in force

| Change | Why |
|---|---|
| Semester 1 fixed; condition courses (PE, military) never registered | University sets semester 1; they are graduation requirements (user) |
| Internship ranked right after the failed courses when its window is open | Its window comes once a year; missing it delays project and thesis |
| Improvement retakes tried, then removed | User decision |
| Test set of partial student records (`evaluation/partial_record_testset/`): 60 test, 10 dev, 10 infeasible | Part B of the test-case plan; solvers now, LLM next |

## Benchmark rebuilt (2026-12-04)

The ASP study's frozen benchmark (`evaluation/benchmark/synthetic.json`) was rebuilt with the
plan-free agent (user): 64 candidates, all kept (both solvers proved the same optimum), 45 chosen.
The ablation, `versus_cpsat` and `all_goals` were rerun on it (`docs/latex/main.tex`).

Earlier report (2026-12-02):

What the pipeline does and how to run it: `README.md`. Attrition rules: `../docs/ATTRITION.md`.
Write-up: `../docs/latex/main.tex`, section "The Synthetic Data Pipeline".

## State

Steps 0-3 run end to end: official plan check, population, one agent record per student, and
planning cases cut from the records. The records feed the cohort evaluation
(`evaluation/cohort`, default solver now the optimized ASP encoding) and the frozen benchmark of
the ASP study (`evaluation/benchmark/synthetic.json`).

## Changes of 2026-12-02

| Change | Why |
|---|---|
| Internship: the summer after its term is empty; no main semester is blocked; a cut before that summer states it as skipped | The solvers dropped the "fills the next term" rule; a real student states the skip (user) |
| Internship graded with its own mean (`internship_mu` = 8.0) | It failed 25% of attempts; real rate under 10% (user) |
| English transfer credit (`README.md` section 4) | One realistic transfer credit (user) |
| Attrition rules checked against QD285 and QD1260. Current model: a light main semester gives a load warning, not an automatic suspension; the unused forced-suspension exemption is removed | School underload can be reported for reasons; aligns with all solver engines |
| `cases.py` (step 3): cut states, stated skips, case selection, `state_input` | The benchmark used hand-built states; it now uses the records |
| Stale files fixed: README, DESIGN, AGENT-MODEL; `checks pool` handles transfers; a test guards the completion check | Audit of 2026-12-02 |
| English credits transferred after enrollment count toward the internship's credit milestone (`evaluate.plan_metrics`, test added) | The cohort evaluation flagged 5 legal agent records as illegal |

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

- Not calibrated against real records (agent rates, course difficulties, English rates).
- Prior predictive check fails the course-mean target (5.73 against ≥ 5.8); the targets are guesses.
- Thesis threshold now follows QD1260 (82.5%; 106 credits at KHMT) in policy, both engines and validator.
- QD1260 opens the internship on the summer schedule; the reviewer confirmed that its registration
  credits and fee still count in the main semester. All engines treat CO3335 as a normal course,
  with no bypass into a closed summer. The synthetic record includes the practical-work summer separately.
- Stale pools in `synthetic/data/` (`pilot-*`, `cache/`) could not be deleted from this session.
