# Changelog

One entry per change, newest first. Rules for when to write one: [GUIDELINES.md](GUIDELINES.md), section 0.

Copy this template to the top of the entries:

```markdown
## YYYY-MM-DD HH:MM (+07:00) · <author> · <area>

- **Area:** data | fields | solver | evaluation | docs | other
- **Commit:** `<short hash>`

### What changed
- <file or package>: <what changed, in detail, and why>

### Fields added or removed (fields changes only)
- `<file>`: `<field>` added/removed. Read by: <code that uses it>

### Solver input/output (solver changes only)
- Input format: unchanged / changed: <how>
- Output format: unchanged / changed: <how>

### Tests
- Added or updated: <test files>
- Ran: <command>, result: <passed / failed, and what failed>

### Docs updated
- <doc files, or "none">
```

---

## 2026-12-17 11:40 (+07:00) · Claude · evaluation

- **Area:** evaluation, docs
- **Commit:** 248402a (evaluation)

### What changed
- Reruns under the elective-surplus rule: cohort evaluation (conditions A, B, C), `planner_edits` (47 instances), `ablation` on A01 to A12. The ablation was stopped at 1 420 of 5 640 runs (low memory; user: use the current data); 4 runs corrupted by a laptop sleep were solved again. 35 instances have not run.
- `evaluation/asp_speed_study/ablation.py`: `run N` limits the run to the first N instances; `report` uses complete instances only, counts runs better than CP-SAT's plan and runs without a plan, calls CP-SAT's plan an optimum only where it is proven, and prints the figures the report quotes.
- `docs/latex/main.tex`: cohort numbers, fixes of the ASP planner and the ablation (text, table, limitations) rewritten from these runs. Changed conclusions of the ablation: the mode switches have a cost, new is larger than old, and almost no run ends with a proof.

### Tests
- Added: `evaluation/tests/test_ablation_report.py`
- Ran: `python -m pytest planner/tests evaluation/tests instances -q`, result: 1 237 passed, 21 skipped, 1 failed: `test_solve_asp.py::test_time_limit_is_respected` (grounding alone takes about 8 s, the test allows 10 s in all; the planner is unchanged here)
- Ran: `latexmk -pdf main.tex`, no undefined references

### Docs updated
- `docs/latex/NUMBERS.md`, `evaluation/README.md`, `evaluation/asp_speed_study/README.md`, `evaluation/plan_quality/EVALUATION.md`, `docs/Solver benchmark plan.md`, `docs/ASP-SPEED-FIXES.md`, `docs/core/UNRESOLVED.md`

---

## 2026-12-17 01:20 (+07:00) · Claude · evaluation

- **Area:** evaluation, docs
- **Commit:** 65e39b8 (evaluation)

### What changed
- Tests and reports are grouped by mode: generate and check, then repair and explain, for the ASP planner, CP-SAT and the solver of branch `cp_sat_solver`.
- `evaluation/mode_cases/`: 11 new small cases without a plan (`11`-`21`) and a hand answer `[fixes]` for every case without a plan. `cpsat_repair.py` (new) runs the CLI's CP-SAT routine on either CP-SAT solver and on brute force. `run_cases.py` (new) writes `results/report.md`. All answers equal the brute force; 11 of the 13 reference repairs are covered by a CP-SAT fix.
- `evaluation/solver_comparison/explain_compare.py`: family C only (the small cases moved to `mode_cases`); new `run-branch`. The branch solver gives the same fixes as CP-SAT on all 20 inputs.
- `evaluation/constraint_cases/run_cases.py`: the summary counts generate rows and check rows apart. `case_input.py`: new case field `reported_not_offered`.
- `docs/latex/main.tex`: Q1 holds every correctness test (the goal-agreement check moved there); Q2 has four evaluations; the test set is part of the LLM comparison.

### Tests
- Added: `test_modes_check.py`, `test_modes_repair_explain.py` (replace `test_modes_cases.py`)
- Ran: `python -m pytest planner/tests evaluation/tests instances -q`, result: 1 230 passed, 21 skipped

### Docs updated
- `evaluation/README.md`, `evaluation/mode_cases/README.md`, `evaluation/solver_comparison/README.md`, `evaluation/constraint_cases/cases/PLAN.md`, `docs/latex/NUMBERS.md`

---

## 2026-12-16 22:10 (+07:00) · Claude · evaluation

- **Area:** evaluation, docs
- **Commit:** 5be0aa2 (solver copy), ea4f834 (evaluation)

### What changed
- `planner/solvers/cp_sat/cpsat_branch/`: copy refreshed from `2688f95` to `4f4498f` of branch `cp_sat_solver` (only the imports differ). New `adapter.py` maps this branch's input, goals, goal order and seed to it. Comparison only: not in the registry or the CLI.
- `evaluation/constraint_cases/`: `run_cases branch` plays the cases on it. 184 of 191 rows pass; the 7 others are free electives counted in whole courses (4) and the parts of the surplus rule it does not have (3).
- `evaluation/solver_comparison/benchmark.py`: block `branch` (704 runs, 3143 s with 4 workers) and its section in `benchmark.md`. 0 illegal plans, 0 contradictions, equal goal values on the 564 runs both CP-SAT solvers prove. The results of the ASP planner and CP-SAT did not change.
- `docs/latex/main.tex`: the branch solver in the systems paragraph, the constraint cases, the solver benchmark (new table) and the discussion.

### Tests
- Added: `evaluation/tests/test_cpsat_branch.py`
- Ran: `python -m pytest planner/tests evaluation/tests instances synthetic/tests -q`, result: 1 254 passed, 21 skipped

### Docs updated
- `docs/core/ENCODING-MAP.md` (section 8 rewritten), `planner/solvers/cp_sat/README.md`, `evaluation/README.md`, `evaluation/constraint_cases/README.md`, `evaluation/solver_comparison/README.md`, `docs/Solver benchmark plan.md`, `docs/latex/NUMBERS.md`

---

## 2026-12-16 16:59 (+07:00) · Claude · docs

- **Area:** docs
- **Commit:** ba59b7d

### What changed
- `docs/latex/main.tex`: new section "Design Decisions on Electives and Failures" (surplus, which elective is planned, free electives as credits in the web interface, failures, failed corequisite in the same term). Exact-solver preflight updated to the run of 2026-12-16.
- Reruns put on hold by the user: cohort evaluation, `planner_edits`, `ablation`. Their results are marked as possibly outdated in `main.tex`, `NUMBERS.md`, `evaluation/README.md`, `evaluation/asp_speed_study/README.md`, `evaluation/plan_quality/EVALUATION.md` and `Solver benchmark plan.md`.
- `docs/core/CONSTRAINTS.md`, section 7: the same-term failure is handled by a warning only (exists for corequisites, not for milestones).

### Docs updated
- as above; `evaluation/solver_vs_llm/README.md` (test set and preflight dates)

---

## 2026-12-16 16:35 (+07:00) · Claude · evaluation

- **Area:** evaluation
- **Commit:** b25c333

### What changed
- `synthetic/plans.py` (`plan_errors`, new `requested`) and `evaluation/plan_quality/evaluate.py` (`plan_metrics`, new `own_record`): every course of a student's own record counts as requested when its legality is checked. The record holds first attempts only, so it contains both a failed elective and the one taken in its place; the new elective rule reported the extra one as an unrequested surplus course in 38 of the 200 records of pool `main`. Solver, official and baseline plans are checked as before.
- Step 4 of condition A rerun (`python -m evaluation.plan_quality.run --pool main --steps 4`): all 200 records legal; only `legal`, `n_errors` and `errors` of those 38 records changed.

### Tests
- Added or updated: `evaluation/tests/test_plan_quality.py` (`test_record_with_a_replaced_free_elective_is_legal`)
- Ran: `python -m pytest evaluation/tests/test_plan_quality.py synthetic/tests -q`, result: 95 passed

### Docs updated
- `evaluation/plan_quality/EVALUATION.md` (`legal`)

---

## 2026-12-16 05:19 (+07:00) · Claude · docs

- **Area:** docs
- **Commit:** ba59b7d

### What changed
- `docs/latex/main.tex`: new first section "Context and Constraint Analysis" (setting, constraints by what they restrict, which ones bind, objectives, known gaps). It maps the report's regulation rules to the constraint IDs of `core/CONSTRAINTS.md`. The regulation rules are renamed from H1-H17 to Reg1-Reg17, also in `docs/latex/cpn.py`; the constraint IDs are unchanged.
- Ran under the elective-surplus rule (2026-12-16, new instance set): `benchmark`, `versus_cpsat`, `all_goals` (with `pin`) and `explain_compare`; results in `evaluation/solver_comparison/results/`, the old ones in `before-2026-12-16/` there. No invalid plan, no contradicting proofs. Report and `NUMBERS.md` updated.
- Found: the ASP planner's explain mode completes on 5 of the 20 infeasible inputs (12 before). On the not-offered and two-cause inputs 2 to 5 checks get no answer in 5 s; the cause is still named. The committed code finishes C09, C10 and C17 in 1 to 2 s, the new one does not, so the surplus rules in `planner.lp` cause it. Not fixed.
- `evaluation/asp_speed_study/ablation.py`: `run` resumes after an interruption; new `pilot` command.
- `docs/latex/main.tex`: objective table now follows `facts.DEFAULT_ORDER`. It used to list a projected-GPA shortfall and a count of planned retakes, which no solver has. The GPA is described as a report. The claim that the planner reports the smallest feasible horizon is removed: no code does it.
- `profiling/constraint_analysis.py` (new): prints the section's numbers.
- `docs/latex/main.tex`: subsection "Input and Output" with an example generated by `docs/latex/io_example.py` (new); results of the test set rebuilt on 2026-12-16; the random surplus check in Q1; boxes "Not rerun yet" on every result measured under the old elective rule.
- `docs/latex/NUMBERS.md`: table of which results follow the new rule.
- `docs/core/CONSTRAINTS.md`: classification table added; the ASP planner is named as the production engine; the 12-credit summer maximum is described as soft.
- `docs/latex/NUMBERS.md`: rows for the new section; section numbers of older rows are one lower than in the PDF.

### Tests
- Ran: `python -m profiling.constraint_analysis` (term table checked by hand), `latexmk` (no undefined references)

### Docs updated
- as above

## 2026-12-16 03:20 (+07:00) · kqyuu22 · solver

- **Area:** data, fields, solver, evaluation, docs
- **Commit:** 1ca0750

### What changed
- Elective groups have a credit minimum and no maximum (QD 285 Art. 20.1). A surplus course counts in another group that accepts it, or is unused: no accumulated credits, no GPA. An unused elective is planned only if the student requested it. One definition for every solver and the validator: `planner/model/allocation.py`.
- Free electives are counted in credits: a gap of 1 or 2 credits is filled by a remainder slot (`FREE_k_r1`, `FREE_k_r2`), not a 3-credit slot. A free choice assumed failed is no longer forced back.
- New warnings `surplus`, `surplus_ineligible`, `surplus_gpa` (`planner/model/surplus.py`); GPA counts only the courses that count in a group.
- The comparison copies `cpsat_branch` and `cpsat_main` are unchanged.
- LLM prompt: one version (`v2.1`, `render`), with the surplus rule; `v1-frozen` removed. The test set stores the prompt the model receives; `python -m evaluation.solver_vs_llm.restore [case id]` prints it.
- `CONSTRAINTS.md` section 7 records two known gaps (a same-term corequisite or milestone course that fails); not handled on purpose.
- `main.tex`: outdated and unescaped `asp_set` paths fixed; it compiles again.

### Fields added or removed (fields changes only)
- `curriculum.json` groups: `surplus_transferable`, `surplus_to` added, `max_courses` removed. Read by: `planner/model/input.py`, `planner/model/normalize.py`.
- `student.block_overrides`: value `"unused"` added.

### Solver input/output (solver changes only)
- Input format: changed as above
- Output format: new warning kinds; remainder slots in plans

### Tests
- Added or updated: 13 cases `free-elective/17`-`29`, `planner/tests/test_surplus.py` (60 random instances against brute force), five surplus mutants
- Ran: `evaluation.constraint_cases.run_cases`: 191 rows, 0 failures; `mutation`: 23 of 23 caught. The frozen sets are not rebuilt yet, so `test_llm_cases`' prompt test fails and `instance_set.load` refuses the old file

### Docs updated
- CONSTRAINTS, FEATURES, USER-INPUT, ENCODING-MAP, PLANNER-PARITY, cases/PLAN, main.tex, NUMBERS

## 2026-12-09 (+07:00) · OpenCode · solver

- **Area:** solver, evaluation, docs
- **Commit:** `<fill in after commit>`

### What changed
- **ST:** Legacy ASP now accepts `semester_targets`, emits `target(I,W)` and minimizes absolute
  load–target deviation through the shared goal order. CP-SAT and optimized ASP already had ST;
  all three solvers keep student load caps hard and unaffected by targets.
- **S9 retired:** Removed the level-3+ summer objective, its adapter facts, symmetry exemptions,
  independent-scorer values and reports. Recurring/term-specific offering input was already H8 in
  every solver, so no new availability constraint was needed.
- **S3 -> R1:** Previous-plan move minimization is now a revision-only objective, not a normal
  student preference. `goal_order` inserts R1 after S11 only when `previous_plan` is supplied;
  CP-SAT and both ASP solvers implement the same behavior. Mode documentation distinguishes R1
  revision, shared `validate_plan` supplied-plan checking, exact CP-SAT/legacy-ASP evaluation-adapter
  draft re-solves, CP-SAT's heuristic CLI UNSAT explanations/single-choice repair suggestions, and
  optimized-ASP `viol` diagnostics with best elective counting, minimum repair and minimal explanation.
- `evaluation/goals.py`: fixed study-goal patching for the revision-aware function imports.

### Solver input/output
- Input format: unchanged public request shape. Legacy ASP now implements the existing
  `semester_targets` field instead of warning that it is unsupported.
- Output format: R1 replaces S3 in `preferences_report` and shared metrics; S9 metrics/reports were
  removed. Normal preference IDs no longer include S3 or S9.

### Tests
- Updated `planner/tests/test_credit_soft.py` with three-solver known-answer ST and R1 cases;
  updated `planner/tests/test_asp_planner.py` after S9 removal.
- Ran `python -m pytest planner/tests -q`: **217 passed**.
- Ran `python -m pytest evaluation/tests -q`: **766 passed, 11 skipped**.
- Full solver-parity benchmarks were not rerun; archived S3 results remain explicitly labeled.

### Docs updated
- `docs/core/CONSTRAINTS.md` adds the separate revision/check/repair/explanation section;
  `docs/core/USER-INPUT.md`, `FEATURES.md`, `PLANNER-PARITY.md`, `planner/README.md`,
  `planner/solvers/asp/README.md`, and `docs/latex/main.tex` describe current support.

---

## 2026-12-09 (+07:00) · Claude · data

- **Area:** data, evaluation, docs
- **Commit:** `<fill in after commit>`

### What changed
- `instances/toy` deleted (user decision: obsolete), with `profiling/reports/toy/`.
- `planner/model/input.py`: constant `TOY` removed; `evaluation/run_scenarios.py` and
  `evaluation/solver_comparison/compare.py` now default to the KHMT demo request.
- `evaluation/benchmark/realistic.py`: benchmark instance R1 (toy) removed; R2 and R3 keep their names.
- `profiling/facts.py`: the toy line removed (also from `profiling/reports/hcmut/facts.md`).
- Deleted, without a rerun, every result measured with R1: `ablation*`, `planner_edits*`
  (`evaluation/asp_speed_study/results/`), `versus_cpsat*`, `all_goals*` (`evaluation/solver_comparison/results/`);
  the old LaTeX build `docs/latex/build/`; caches of the deleted tests. `planner/README.md`: the output
  example (toy output) replaced by a template.

### Tests
- Deleted every test that read the toy: `planner/tests/test_cases_k.py`, `test_normalize.py`,
  `test_whatif12.py` (whole files); toy tests in `test_planner.py`, `test_sprint11.py`, `test_cli.py`,
  `test_parity.py`, `test_real_khmt.py`, `instances/tests/test_instances.py`,
  `profiling/tests/test_profiling.py` (renamed `test_profile_of_committed_instances`).
- Ran: none yet (user: complete code consistency first). Static check only: pyflakes on the changed files.

### Docs updated
- `docs/latex/main.tex` (toy sentences removed; numbers measured with R1 still stale, listed in
  `docs/latex/NUMBERS.md`), `README.md`, `planner/README.md`, `docs/GUIDELINES.md`,
  `docs/core/FEATURES.md` (hand-checked K cases section removed), `docs/core/PLANNER-PARITY.md`,
  `evaluation/README.md`, `evaluation/benchmark/README.md`, `evaluation/solver_comparison/README.md`,
  `evaluation/constraint_cases/cases/PLAN.md`, `planner/solvers/asp/README.md`, `ADAPTER.md`.

---

## 2026-12-08 16:46 (+07:00) · OpenCode · solver

- **Area:** solver, data, evaluation, docs
- **Commit:** `<fill in after commit>`

### What changed
- **R1:** School regular/summer load references are soft in every engine. Actual underload and
  overload produce `low_credits` / `high_credits`; explicit student limits remain hard and targets
  never override them. S11 counts regular deficit plus regular/summer overload and precedes S1,
  so a slower load-respecting plan is preferred to an overloaded earlier one. The independent
  validator and synthetic standing use the same policy; synthetic underload no longer forces
  suspension solely for load.
- **R2:** HCMUT enables `year_credit_thresholds = [28,56,84]`; study year uses registration M=28,
  with first-digit level 2 from year 2 and levels 3--5 from year 3 as H11 hard constraints. The
  continued use after QĐ 1260 is the reviewer's documented QĐ 285 decision. Adapter inputs,
  assumptions, evaluation prompts and profiling reflect those values.
- **R4:** HT/prior-study is the reviewer-approved hard prerequisite; SHT/song-hành is a
  corequisite. All engines and the validator normalize both consistently, and profiling counts
  prior in hard relations and prerequisite analysis. Evaluation prompts show named offerings.
- **R5:** Added whole-course allocation. Origin surplus and catalogue-known outside courses can
  fill free electives, including a zero-credit free pool; each course belongs to at most one
  group and `max_count` limits only origin allocation. CP-SAT and an independent backtracking
  validator reject fractional/double allocation. All legacy/optimized/study ASP variants expose
  the same free candidates and agree. Refined-parent/deselected-specialization membership does
  not leak back into free candidates. Allocation is covered by solver cache fingerprints.
- **HS:** CP-SAT now rejects a locked course in a skipped term, matching both ASP engines and
  the independent validator. Frozen terms retain their separate locked-course-only exception.
- **R9:** Recent two-year offering inference keeps named canonical/student overrides, missing-history
  assume-open, persistent human reviews and `offering_soft`. Summer 243 remains an availability
  assumption, not a claim that all listed classes were verified. Prompt and profiling text agree.
- **Follow-up conflict resolution:** Completed free history is no longer deducted before its whole
  courses also compete in allocation. Completed known outside credits count once toward level and
  graduation milestones, including assumed-pass histories and multiple free pools. Direct solvers,
  mode references, CLI and validator share scenario history normalization. Frozen summer pins need
  summer opt-in; generation and validation reject assumed failures in skipped, frozen-without-pin
  or unopened-summer terms, while repair retains its soft-request semantics. S7/S9/S10 exclude
  internships consistently in every engine and the shared scorer.
- **Synthetic evaluation:** Scoring uses a newly registered extra elective's actual difficulty
  after `Context.score`; the underload warning test has a deterministic low-load control instead
  of relying on a particular pool producing a suspended empty term.
- Updated the report and core references to describe current behavior; historical measurements
  remain separated from the current S11/S1/S2 review configuration and were not rerun.

### Fields added or removed
- Public planner input/output and constraint-case schema: unchanged.
- Internal normalization: `_free_candidates` on normalized elective allocation groups supplies
  native slots plus eligible surplus/outside courses. Current HCMUT activates the existing
  `year_credit_thresholds` policy field.

### Solver input/output
- Input format: unchanged (student caps are hard, school bounds are reference values).
- Output format: unchanged schema. Added structured `high_credits`; S11 now includes overload,
  and free-surplus/outside allocation labels correctly identify the requirement being filled.

### Tests
- Added `planner/tests/test_credit_soft.py`, `evaluation/tests/test_credit_soft_study.py`,
  `planner/tests/test_free_electives.py` and constraint cases `free-elective/04`--`07` for soft
  loads, C/D surplus, origin `max_count`, outside courses and mixed-credit double-allocation.
- Earlier broad migration: **1144 passed, 3 existing plan-size skips**. Final no-artifact
  verification: **1171 passed, 5 skipped**, with the three stale frozen-record comparisons explicitly
  deselected while generation is paused. No current constraint test was excluded.
- In-memory `run_all(SOLVERS)` without writing a report: **149 rows, 3 solvers, 0 failures**.
  The added free-elective cases have the intended accept/reject verdicts on all engines and
  independent validation. Constraint rows also check required/forbidden warning kinds.
- Additional focused R1 checks: **37 passed**. Profiling prompt/testset checks: 9 passed;
  profiling checks: 14 passed; relation-import checks: 5 passed. Earlier instance/importer
  checks were 48 and 34 passed respectively.
- Direct `pdflatex` + `bibtex` + two `pdflatex` passes: **45-page PDF**, no undefined citations or
  references in the final log. `latexmk` is unavailable because its Perl engine is missing.
- Scoped Ruff E9/F checks for new allocation, credit/free-elective tests and profiling facts:
  passed. A broader F scan leaves six pre-existing findings in unrelated files (speed-study
  `planner_edits.py`, partial-record `build.py`, planner `conftest.py`, and synthetic
  `curriculum.py` / `summary.py`); this change did not refactor those files. `git diff --check`:
  passed (line-ending warnings only).

### Docs updated
- `docs/core/UNRESOLVED.md`, core planner references, `docs/ATTRITION.md`, this changelog,
  report/source bibliography, evaluation and ASP documentation, instance policy source notes,
  profiling reports, offering and test-case indexes. Only V1--V5 remain unresolved.

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- Reviewed all three distinct PDFs in `docs/pdf/` (the QĐ 285 consolidated regulation, QĐ 1260
  amendment and KHMT 2023 curriculum; both the original and OCR copies of QĐ 285 were extracted).
  Used their article/page evidence to resolve or narrow `docs/core/UNRESOLVED.md`. It now retains
  R1 (targets above caps), R2 (the repealed legacy course-level gate), R4 (HT/SHT meaning and the
  missing historical export), R5 (elective allocation), R9 (summer-243 verification) and V1--V5.
- `docs/core/*.md`, `instances/SCHEMA.md`, `instances/hcmut/policy/regulation.json`,
  `planner/solvers/asp/README.md` and the root `README.md`: distinguish current regulation,
  team policy and frozen research configuration. Notable corrections: ordinary full-time limits
  are 11--25 under QĐ 1260; underload means forced suspension, not academic warning; summer 12 is
  a team policy; QĐ 1260 repeals the study-year/course-level gate; retake and highest-grade rules
  cite QĐ 285 Đ22; the current relation set has 32 entries; major group C uses the declared list;
  and final-term underload and project-summer exclusions remain explicit team assumptions.
- `docs/latex/main.tex`, `references.bib`: added the KHMT curriculum citation and aligned the
  natural-language rules and formal model with the reviewed evidence. Corrected declared-major
  constraints, removed relations absent from the current 32-entry set, represented the frozen
  cohort-year level gate, and documented load/retake sources and historical configuration limits.
  No experimental values were recomputed or rerun.

### Tests
- Added or updated: none (documentation and source-note changes only).
- `python -m instances.loader instances/hcmut`: passed; 96 courses, 32 relations, 6 groups, 5 majors.
- `python -m pytest instances -q`: **48 passed**.
- Direct `pdflatex` + `bibtex` + two `pdflatex` passes: passed, 44-page report; final log has no
  undefined citations/references. `latexmk` could not run because its Perl engine is unavailable.
- Markdown relative-link, whitespace, JSON and unresolved-ID checks: edited regions passed. The
  full-file scan also identified six pre-existing broken `docs/CONSTRAINTS.md`-style root README
  links (the files are under `docs/core/`) and pre-existing trailing whitespace at `main.tex:35`.
- `git diff --check`: passed; only line-ending warnings were printed.

### Docs updated
- `docs/core/UNRESOLVED.md`, `docs/core/README.md`, `docs/core/CONSTRAINTS.md`,
  `docs/core/FEATURES.md`, `docs/core/PLANNER-PARITY.md`, `docs/core/USER-INPUT.md`,
  `docs/latex/main.tex`, `docs/latex/references.bib`, `docs/CHANGELOG.md`, `README.md`,
  `instances/SCHEMA.md`, `instances/hcmut/policy/regulation.json`,
  `planner/solvers/asp/README.md`.

---

## 2026-12-07 01:01 (+07:00) · OpenCode · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `docs/core/README.md`: added a reference separating a rule's source (school regulation, planner
  strategy, or assumption) from its treatment in the planner (hard constraint, soft goal, warning,
  or report). A summary table and detailed sections record the agreed classifications of regular
  load limits, preferred load, summer maximum load, recommended relations, offering history,
  course retakes, and pending courses. The retake entry distinguishes the school's eligibility and
  highest-grade rule from failed-only/request-only scheduling as planner strategy. Reviewer
  statements are identified explicitly where an exact regulation citation is not yet available.
- `docs/core/CONSTRAINTS.md`: linked the new source/treatment reference and clarified that hard,
  soft, and warning are treatments rather than sources.

### Tests
- Added or updated: none (documentation only).
- Ran: relative-link and trailing-whitespace checks for the changed Markdown files; scoped
  `git diff --check`. Result: passed for all three files.

### Docs updated
- `docs/core/README.md`, `docs/core/CONSTRAINTS.md`, `docs/CHANGELOG.md`

---

## 2026-12-02 06:17 (+07:00) · kqyuu22 · solver

- **Area:** solver
- **Commit:** `<fill in after commit>`

### What changed
- `planner/solvers/asp/core/*.lp`, `planner/solvers/asp/adapter.py`: the domain predicates of the
  production ASP engine use the names of the new engine (`planner/solvers/asp_opt/engine.lp`), so
  both encodings share one vocabulary. Only names change, no rule. Names now used: `pre/3`, `co/3`,
  `need_before/2`, `need_upto/2`, `elective/1`, `load_cap/2`, `allow_summer/1`, `type/2`,
  `offer/2`, `pre_ok/3`, `co_ok/3`, `eta/2`, `hist_cr/1`, `singled/1`, `must_retake/1`,
  `budget_total/1`, and the horizon constant `horizon` (`-c horizon=`).
- Unchanged: the set layer (`in/2`, `map/3`, `card`, `equal`, `subseteq`, `sum`, `sum_dom`,
  `empty`, `int`, ...) and names without a counterpart in the new engine, or with another shape
  there (`t`, `placed/2`, `load_bound/3`, `formal_load/3`, `sem_min/2`, `offered_slot/2`,
  `extra_term/1`, `recommended/2` and `kn_broken/2` (arguments in the other order in the new
  engine), `hist/2`).

### Solver input/output (solver changes only)
- Input format: unchanged (planner input JSON). The ASP facts the adapter emits use these names.
- Output format: unchanged (result JSON). The clingo `#show` output lists `type/2`; nothing reads it.

### Tests
- Updated: `planner/tests/test_solve_asp.py` (fact strings).
- Ran: `python -m pytest -q`, result: 356 passed (356 before the change).
- Ran: 67 instances (the 47 of `evaluation/asp_ablation/realistic.benchmark()`, scenario variants on
  the demo inputs with summer opt-in, pins, skips, load limits, not-offered terms, a deadline
  and study years by credits) through `solve_asp` with 1 thread and a conflict limit, before and
  after: facts equal up to the renaming, ground atoms and the full results identical.
- Ran: `python -m evaluation.asp_ablation.run_cases`, result: 55 rows, 27 versions, 0 failures; the
  ground size of old and every patched version equals the size recorded in the ablation runs.

### Docs updated
- `planner/solvers/asp/README.md`, `docs/ASP_CHANGES.md`, and the older entries of this changelog
  (current names throughout).

## 2026-11-30 23:00 (+07:00) · kqyuu22 · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `docs/GUIDELINES.md`, section 0: the two rules "add or update tests for every data change /
  field change" replaced by: add a test only when a change creates a new way to fail (a new
  field, or a removed or renamed field that might be read silently); otherwise make no test
  edits and the existing tests must still pass. A change that alters results on purpose updates
  the known-answer tests with answers worked out by hand. Field changes are still documented.

### Tests
- None (docs only).

### Docs updated
- `docs/GUIDELINES.md`, `docs/CHANGELOG.md`

---

## 2026-11-30 22:45 (+07:00) · kqyuu22 · fields

- **Area:** fields
- **Commit:** `<fill in after commit>`

### What changed
- `instances/hcmut/policy/tuition.json`: the 13–18 credit tier's `percentage: 0.0` renamed
  `discount: 0.0`, so every tier uses `discount`; description text updated. Fees unchanged
  (13–18 credits: 13.75).
- `instances/policy.py` (`fee_tiers`): reads `discount` only; a tier with the former
  `percentage` raises `ValueError` instead of being read as no discount.

### Fields added or removed (fields changes only)
- `tuition.json` tiers: `percentage` removed (renamed `discount`). Read by: `instances.policy.fee_tiers`
  (ASP tuition facts, synthetic fees, evaluation cost).

### Tests
- Updated: `instances/tests/test_instances.py::test_fee_tiers_round_half_up_and_match_programs`
  (the former key is rejected).
- Ran: `python -m pytest instances/tests planner/tests/test_solve_asp.py planner/tests/test_parity.py
  synthetic/tests evaluation/tests`, result: 128 passed.

### Docs updated
- `instances/FIELDS-V1.md` (tier example), `docs/ASP_CHANGES.md` (status row).

---

## 2026-11-30 22:30 (+07:00) · kqyuu22 · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `planner/solvers/asp/README.md`: rewritten from the current code. Covers the files and load
  order, policy and adapter facts, what `extension.lp` derives (with the formulation's names),
  goals, output and `engine_report`, and a table of where the encoding departs from
  `knowledge_representation.pdf` and why. It replaces the description of the deleted
  `policy.lp`, standalone command and grade cap.
- `planner/solvers/asp/ADAPTER.md`: rewritten (Vietnamese) for the current paths: flow, files,
  how to call, output (points to the README), timing, how to change. The 20/11 measurements and
  the old "differences from CP-SAT" table are dropped (they describe the deleted encoding;
  current measurements are in PLANNER-PARITY 5).
- `planner/README.md`: section 1 (diagram, file table) for the `model/` and `solvers/` layout;
  3.2, 4.3, 5, 6 pointers. Sections 2–6 otherwise keep their old content (noted at the top).
- `instances/FIELDS-V1.md`: `retake.counted_attempt` replaces `gpa_attempt_selection` and
  `grade_cap`; `gpa.graduation_min`; `effective_grades`; the oracle notes. The curriculum and
  graduation sections are marked superseded.
- `docs/ASP_CHANGES.md`: status header, with what was implemented differently from the
  suggestion.
- `docs/FEATURES.md` (F-12), `docs/CONSTRAINTS.md` (GPA, majors), `docs/USER-INPUT.md`
  (`policy`): counted attempt without cap, majors by credits, no `graduation` document.
- `README.md` (known issues: hand-merged curriculum fields, stale docs), `synthetic/README.md`,
  `synthetic/DESIGN.md`, `synthetic/AGENT-MODEL.md`, `evaluation/cohort/EVALUATION.md`,
  `tag_classifier/README.md`: `policy.lp`, `engine/asp`, `solve_asp.py`, `solvers.py`,
  `planner/fixtures` and broken links replaced by the current files.
- Comments: `planner/solvers/asp/adapter.py` (THREADS pointer), `core/optimize.lp`
  (PLANNER-PARITY instead of SOLVER-PARITY).

### Tests
- Ran: the full suite (276 passed); every relative link in the edited docs resolves.

### Docs updated
- As above.

---

## 2026-11-30 21:30 (+07:00) · kqyuu22 · data

- **Area:** data, fields
- **Commit:** `<fill in after commit>`

### What changed
Every value is stored once. Database data stays as extracted. Rules the database does not hold
are written by hand in `policy/`. The loader derives everything else (instances/SCHEMA.md,
"One copy of every value").
- `instances/hcmut/catalog.json`: deleted. It was generated from `raw/relations-snapshot.json`,
  and profiling now builds it in memory (`relations.to_catalog`). The snapshot is the only
  copy; the `relations catalog` command is removed.
- `instances/hcmut/curricula/CS-2023-KHMT/graduation.json`: deleted. "All groups" and 128
  credits repeated the groups of `curriculum.json` (their sum is 128). The minimum GPA 2.50
  moved to `policy/grading.json` as `gpa.graduation_min`.
- `policy/standing.json` renamed to `policy/regulation.json`. It now also holds the planning
  rules that were inside `curriculum.json` (`planning`, milestone percentages), each with its
  source: `max_main_load` 25, `summer_terms`, `summer_max_load` 12, `preferred_load`
  `summer_preferred_load`, `level_min_year`, `graduation_course_min_credit_percent`,
  `summer_always_allowed_kinds`. `min_main_load` (11) and `max_main_terms` (12, giving the
  horizon of 18 terms) were stored twice before; now only here.
- `curricula/*/curriculum.json` (every curriculum): `planning` removed (`duration_years`, a
  database field, moved to the top level), `milestones[].min_credit_percent` removed. Milestones
  keep course and kind (database course categories).
- `curricula/CS-2023-KHMT/official_plan.json`: `required` lists removed. All 37 equalled the
  database recommended terms; the loader adds them (`with_required_courses`). Elective slots
  and the printed credits stay (only the PDF has them).
- `instances/loader.py`: `curriculum_view` (the curriculum plus the regulation's planning
  rules, the in-memory shape every consumer read before), `validate_regulation`,
  `with_required_courses`. It rejects `planning`, milestone percentages and official-plan
  `required` in the files. The catalog is gone from the loader.
- Consumers: `planner/model/input.py` (`university_policy(uni)` without `graduation`),
  `planner/solvers/asp/policy.py` (graduation GPA from grading), `synthetic/curriculum.py`
  and `plans.py` (through the loader), `profiling` (no graduation document; catalog from the
  snapshot), `importers/hcmut/convert.py` and `fetch_curriculum.py` (no rules written into
  the curriculum; the hard-coded rules of `build()` removed).

### Fields added or removed (fields changes only)
- `policy/regulation.json`: the fields above added. Read by: `instances.loader.curriculum_view`,
  `synthetic.regulations.load_rules`.
- `policy/grading.json`: `gpa.graduation_min` added. Read by: `planner/solvers/asp/policy.py`.
- `curriculum.json`: `planning` and `milestones[].min_credit_percent` removed, `duration_years`
  added at the top level. `official_plan.json`: `semesters[].required` removed.

### Solver input/output (solver changes only)
- Input format: unchanged. The planner inputs built from every committed request and oracle
  student, and the compiled ASP policy facts, are identical before and after (compared by
  script); `fixture["policy"]` no longer has a `graduation` document.
- Output format: unchanged. Profiling metrics identical; one report heading renamed.

### Tests
- Added: `test_validator_rejects_broken_regulation`,
  `test_curriculum_view_takes_the_planning_rules_from_the_regulation`,
  `test_official_plan_required_courses_come_from_the_recommended_terms`, two rejection cases.
  Removed with their features: the catalog-file validation, the graduation credits override.
- Ran: `python -m pytest planner/tests instances/tests evaluation/tests synthetic/tests
  profiling/tests instances/importers/hcmut/tests`, result: 276 passed.
  `python -m instances.loader` (both instances) and `python -m synthetic.official_plan`: ok.

### Docs updated
- `instances/SCHEMA.md`, `docs/GUIDELINES.md` (1.1), `README.md`, `docs/CONSTRAINTS.md`,
  `profiling/reports/hcmut/report.md` (regenerated).

---

## 2026-11-30 19:20 (+07:00) · kqyuu22 · solver

- **Area:** solver, data
- **Commit:** `<fill in after commit>`

### What changed
- `planner/solvers/asp/core/*.lp`: ASP encoding derived from `docs/knowledge_representation.pdf`,
  using the suggestions in `docs/ASP_CHANGES.md` and the team decisions of 29–30/11. Attempts
  and one counted attempt (`att/3`, `cnt/2`, `cnt_status/2`; best passed, else latest pending,
  else best failed; no grade cap). The record GPA uses `rec_cnt/2`. Requisites are clauses
  (`pre/3`, `co/3`; "prior" is a prerequisite). `l`/`u` are partial. Majors
  are groups earned by credits (`major_group/1`, `major_credits/2`). The offering function is
  `offered_slot/2`, with authority overrides `offer_x/3` in the new `exogenous.lp`. Student
  constraints are in the new `student.lp` (opt-in summers replace `closed/2`). Allowed load
  `load_bound/3` (hard) vs regulation load `formal_load/3` (soft, S11). Course level is
  `not_before/2` / `need_before/2`. Kept as reports, not constraints: graduation GPA and
  external requirements. No math deadline. The `m(w)`, `m(s)`, `before/1` leftovers are
  removed from `encoding.lp`.
- `planner/solvers/asp/adapter.py`, `policy.py`: emit the new vocabulary. Groups follow the data,
  including `max_count` -> `map(max_courses, G, M)` (ASP only, decided 30/11).
- `instances/hcmut/policy/grading.json`: `retake.counted_attempt: best_passed_else_latest_pending`
  replaces `gpa_attempt_selection: latest` and `grade_cap` (HCMUT has no cap).
- `instances/hcmut/students/khmt2023-oracle.json`: expectations of S001, S003 and S004 re-derived
  for the new retake rule (cgpa 3.27 -> 3.82, 3.00 -> 4.00, 3.00 -> 3.50; `effective_grades`
  empty; notes reworded). They were recomputed in plain Python, independently of the engine,
  and that script reproduces the old values of the four students without a capped retake.

### Solver input/output (solver changes only)
- Input format: unchanged (planner input); ASP facts changed as above.
- Output format: `engine_report.majors[].count` -> `credits`.

### Tests
- Updated: `planner/tests/test_parity.py`, `planner/tests/test_solve_asp.py` (new fact names, best
  passed attempt, majors by credits).
- Ran: `python -m pytest planner/tests instances/tests evaluation/tests`, result: 210 passed.
- Parity on real size measured by hand: `docs/PLANNER-PARITY.md` section 5 (30/11).

### Docs updated
- `docs/PLANNER-PARITY.md` (2.3, P2, P3, 5), `docs/CHANGELOG.md`.
- Still describe the old retake rule (cap, latest attempt): `planner/solvers/asp/README.md`,
  `planner/solvers/asp/ADAPTER.md`, `instances/FIELDS-V1.md`.

---

## 2026-11-28 19:15 (+07:00) · kqyuu22 · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `docs/GUIDELINES.md`, section 0: replaced "one branch per change, off `research-pipeline`"
  with direct commits to `research-pipeline`, plus test and documentation rules for
  data changes, field changes and solver changes, and this changelog.
- `docs/CHANGELOG.md`: created, with the entry template above.

### Tests
- None (docs only).

### Docs updated
- `docs/GUIDELINES.md`, `docs/CHANGELOG.md`
