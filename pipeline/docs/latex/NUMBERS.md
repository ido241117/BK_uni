# Where every number in `main.tex` comes from

Every number and figure in `docs/latex/main.tex`, section by section, with the command that produces it
and the file or output line where it appears. Run every command from `pipeline/`. Generated files under
`results/` and `synthetic/data/` are ignored by git; the commands rebuild them.

Audit of 2026-12-04. Each generated file was rebuilt from the current code (or, for a frozen input,
read), and every number below was checked against it.

Reproduction checks of that audit: pool `main` and pool `sens-free` regenerate byte for byte; the
sensitivity analysis (`seeds.csv`, `oat.csv`, `global.csv`, all 94 runs) reproduces exactly; the anchor,
constraint-case, version-grid, cohort and test-set reports regenerate with the same content. The frozen
test set (`solver_vs_llm/frozen/testset.json`) was built from the current pool `main` (its
stored pool hash matches). Timing figures are the latest run of their command; a rerun moves them by
noise (for example `explain_speed`: 1.1 s and 1.6 s for one explanation in two runs).

**Review correction, 2026-12-08.** The current goals are S11, S1, S2, the thesis threshold is 82.5%
(106 credits), and the constraint suite has 114 cases / 160 rows. Older experiment values below
remain historical evidence, not values from a fresh rerun under the current configuration. A rerun
must use the reviewed code and parameter `year_credit_thresholds = [28,56,84]`.

**Test set rebuilt 2026-12-09.** `evaluation/solver_vs_llm/frozen/testset.json` was rebuilt from pool `main` (built 2026-12-09 09:15); the test-set rows below cite it again.

**Results update 2026-12-10.** Condition A's 6 flagged plans re-solved at 240 s (step 3r), so the cohort table, paired differences and break-even values changed slightly; the exact-solver preflight of the test set; the LLM protocol and an empty LLM table (pending the Colab run); test counts of 2026-12-10; CP-SAT described as solving one goal at a time.

**LLM results replaced 2026-12-13.** The CPU run of 2026-12-11 (thinking off) lost its source: its files in `solver_vs_llm/results/llm/` were replaced by those of the Colab T4 run of 2026-12-12 (thinking on). Its numbers were removed from `main.tex`; the LLM rows below cite the Colab files, which are now committed (`results/llm/` is no longer ignored).

**Elective-surplus rule, state of 2026-12-16.** What follows the new rule and what does not:

| Results in `main.tex` | State |
|---|---|
| Constraint cases, version grid, mutation check, random surplus check | new rule, run 2026-12-16 |
| Test set of partial records (counts, proofs, prompt length) | rebuilt 2026-12-16 05:23 under the new rule |
| Instance set (Appendix "The Benchmark Instances") | rebuilt 2026-12-16 05:54 under the new rule |
| Solver benchmark, ingredients of the optimized encoding, goal agreement, explanation and repair | new rule, run 2026-12-16 |
| Old/patched/new ablation; fixes of the ASP planner | old rule, may be outdated; rerun ON HOLD (user, 2026-12-16) |
| Exact-solver preflight | rebuilt test set, run 2026-12-16 |
| LLM trials, their prompt description and the appendix prompt | prompt `v2` on the old test set; `v2.1` not run |
| Cohort evaluation | old rule, runs of 2026-12-09/10; may be outdated; rerun ON HOLD (user, 2026-12-16). Only condition A is solved and scored again, quoted in the box at the start of the section |

Each old result is marked "Not rerun yet" in `main.tex`, or in the sentence that introduces it.

**Mixed cohort folder: do not run `figures.py` for the cohort yet.** In `evaluation/results/main/solver-asp_opt/` the files `solver_full.json`, `eval_full.csv` and `summary.json` are new (2026-12-16), while `breakeven.json`, `report.md` and `figures/` are old; conditions B and C are old. The complete old runs are in `evaluation/results/before-2026-12-16/`. To finish: `python -m evaluation.plan_quality.run --pool main --steps 5,viz`, then conditions B and C, then `python docs/latex/figures.py`.

The old test set and its prompts are in git (`git show a8d795f:pipeline/evaluation/solver_vs_llm/frozen/testset.json`).

**Partial held-out LLM run scored 2026-12-13.** `results/llm/heldout.jsonl` now holds 29 answers of the Colab run (same header as the pilot: model, build, GPU, sampling; prompt `v2`), scored into `heldout.score.json` and `heldout.score.md`; the held-out rows below cite them. The 10 infeasible cases and the 60 repeat answers have not run.

**Synthetic data moved to Appendix A, 2026-12-10.** The synthetic generator is described in Appendix A (ODD, Sargent); its numbers, and the cohort, break-even, realism and test-set numbers of Sections 7 and 8, are condition A (summers on, no preferred load for the solver) and come from the commands below of 2026-12-09, plus `python docs/latex/figures.py` (figures and `docs/latex/figures/numbers.md`). The one-at-a-time and global analyses, `checks predictive` and `recovery` no longer exist.

**No source since 2026-12-09: the benchmark and the demo student were deleted.** `evaluation/benchmark/` (`realistic.py`, `build.py`, `describe.py`, `synthetic.json`) and `instances/hcmut/{students,requests}/khmt2023-demo.json` no longer exist. Every row below whose command is `evaluation.benchmark.*`, `ablation`, `planner_edits`, `explain_speed`, `explain_edits`, `versus_cpsat` or `all_goals`, or whose file is `benchmark/synthetic.json`, has no source until a new instance set (`evaluation/instance_set.py`) is built and those commands rerun; main.tex marks those sections with "No current source". The example student 97 (`synthetic.show 97`) is unaffected.

**Stale since 2026-12-09: the toy instance was deleted.** `instances/toy` and benchmark instance
R1 no longer exist. Every result file measured with R1 was deleted the same day, without a rerun:
`ablation.md`, `ablation_runs.json`, `planner_edits.md`, `planner_edits_runs.json`,
`planner_edits_s8.md` (`evaluation/asp_speed_study/results/`), `versus_cpsat.md`,
`versus_cpsat_runs.json`, `all_goals.md`, `all_goals_runs.json`, `all_goals_pins.md`
(`evaluation/solver_comparison/results/`), and the old LaTeX build `docs/latex/build/`. The numbers
below that cite those files have no source until the commands rerun: Section 5.4.1 (all), 5.4.2 and
5.4.3 (all from `versus_cpsat.md`, `planner_edits.md`, `planner_edits_s8.md`), Section 7 (Table
"Methods": 7; 47; 21 x 5; benchmark "7 + 40"; core comparison 47; all goals 21 instances), Section 8
(Table "Versus" and its paragraph, Table "All goals" and its bullets, pin check, part 2, speed summary
"46 of 47"; the test counts "730 tests, 608", since the tests that read the toy were deleted). The
tier count "R2--R3 (6 instances)" is already updated (an input count). Rerun: `ablation`,
`versus_cpsat`, `planner_edits`, `planner_edits_s8`, `all_goals` (with `pin`), then this audit.

**Kinds of source**

| Kind | Meaning |
|---|---|
| report | written by the named command; the number is printed there |
| input | a value in a committed input file (curriculum, policy, `config.toml`, a case file); `python -m profiling.facts` prints the instance values |
| code | a constant in the named code file |
| example | a worked example; its arithmetic is recomputed by `python docs/latex/examples.py` |
| text | a count of the items listed in the same sentence, a section or rank number, or document metadata |

**Commands** (time on 4 cores)

| Command | Output | Time |
|---|---|---|
| `python -m profiling.facts` | `profiling/reports/hcmut/facts.md` | not measured |
| `python -m profiling.constraint_analysis` | `profiling/reports/hcmut/constraint-analysis.md` | not measured |
| `python docs/latex/io_example.py` | stdout; `docs/latex/figures/tab_io_example.tex` | not measured |
| `python docs/latex/examples.py` | stdout | not measured |
| `python docs/latex/cpn.py` | stdout; `docs/latex/figures/cpn.tex` | not measured |
| `python -m synthetic.run --pool main --n 200 --seed 1 --workers 4` | `synthetic/data/main/` (pool `main`) | not measured |
| `python -m synthetic.summary --pool main` | `synthetic/data/main/summary.md` | not measured |
| `python -m synthetic.anchors --pool main` | `synthetic/data/main/anchors.md` | not measured |
| `python -m synthetic.checks pool --pool main` | stdout | not measured |
| `python -m synthetic.show 97` (`--latex` for the table) | stdout | not measured |
| `python -m synthetic.sensitivity seeds --name main --n 300 --seeds 1-10 --workers 4`, then `report --name main` | `synthetic/data/analysis/main/` (`report.md`, `seeds.csv`) | not measured |
| `python -m synthetic.run --pool main-nosummer --n 200 --seed 1 --workers 4 --no-summer`; `summary`, `anchors`, `checks pool` with `--pool main-nosummer` | `synthetic/data/main-nosummer/` (pool `main-nosummer`, condition C) | not measured |
| `python -m synthetic.sensitivity seeds --name main-nosummer --no-summer --n 300 --seeds 1-10 --workers 4`, then `report --name main-nosummer` | `synthetic/data/analysis/main-nosummer/report.md` | not measured |
| `python -m evaluation.plan_quality.run --pool main --workers 4` | `evaluation/results/main/solver-asp_opt/` (`report.md`, `summary.json`, `breakeven.json`, `solver_full.json`) | not measured |
| `python -m evaluation.plan_quality.run --pool main --steps 3r,4,5,viz --workers 4` | the same files: flagged plans re-solved at 240 s (`first_pass`, `resolve` in `solver_full.json`), evaluation and break-even redone | ~9 min (2026-12-10: 6 plans) |
| `python -m evaluation.plan_quality.run --pool main --load-mapping preferred --workers 4` | `evaluation/results/main/solver-asp_opt-preferred/` (condition B) | ~20 min (2026-12-10) |
| `python -m evaluation.plan_quality.run --pool main-nosummer --load-mapping preferred --workers 4` | `evaluation/results/main-nosummer/solver-asp_opt-preferred/` (condition C) | ~20 min (2026-12-10) |
| `python -m evaluation.solver_vs_llm.preflight` | `evaluation/solver_vs_llm/preflight/preflight.json` | 1,404 s |
| `python -m evaluation.solver_vs_llm.score_llm results/llm/pilot.jsonl` (and `results/llm/smoke.jsonl`, `results/llm/heldout.jsonl`) | `results/llm/pilot.score.json`, `.score.md` (aggregate table and per-trial table); same for `smoke` and `heldout` | not measured |
| `python docs/latex/llm_prompt.py` | stdout (run setup from the results headers, prompt sizes, parts of the prompt, hash check); `docs/latex/figures/llm_prompt_s102-k3.txt`, `docs/latex/figures/llm_prompt_s119-k3_student.txt` | 2.7 s (`time`, 2026-12-13) |
| `python -m pytest planner/tests evaluation/tests` | stdout | not measured |
| `python -m evaluation.solver_vs_llm.build --pool main` | `evaluation/solver_vs_llm/frozen/testset.json`, `review.md` | not measured |
| `python docs/latex/figures.py` | `docs/latex/figures/*.pdf`, `docs/latex/figures/numbers.md` | not measured |
| `python -m evaluation.solver_comparison.explain_compare run` + `report` | `evaluation/solver_comparison/results/explain_compare.jsonl`, `explain_compare.md` (report printed to stdout) | `run-branch`: 2 min 13 s (`time`, 2026-12-17, 4 workers). Run of 2026-12-13, 4 workers: family-C pilot of 2 inputs 2 min 7 s (`time`); the 18 remaining family-C inputs not measured |
| `python docs/latex/eval_figures.py` | `docs/latex/figures/tab_constraint_families.tex`, `fig_mutation.pdf`, `tab_instance_families.tex`, `fig_instances.pdf`, `eval_numbers.md` (all printed to stdout) | not measured |
| `python -m evaluation.benchmark.describe` | stdout | not measured |
| `python -m evaluation.constraint_cases.run_cases` | `evaluation/constraint_cases/results/report.md` | not measured |
| `python -m evaluation.mode_cases.run_cases` | `evaluation/mode_cases/results/report.md` | not measured |
| `python -m evaluation.constraint_cases.mutation` | `evaluation/constraint_cases/results/mutation.md` | not measured |
| `python -m evaluation.asp_speed_study.version_grid` | `evaluation/asp_speed_study/results/version_grid.md` | not measured |
| `python -m evaluation.asp_speed_study.ablation run`, `report` | `evaluation/asp_speed_study/results/ablation.md` | not measured |
| `python -m evaluation.asp_speed_study.planner_edits run`, `report`; `planner_edits s8` | `results/planner_edits.md`, `results/planner_edits_s8.md` | not measured |
| `python -m evaluation.asp_speed_study.explain_speed` | `results/explain_speed.md` | not measured |
| `python -m evaluation.asp_speed_study.explain_edits run`, `report` | `results/explain_edits.md` | not measured |
| `python -m evaluation.solver_comparison.versus_cpsat run`, `report` | `evaluation/solver_comparison/results/versus_cpsat.md` | not measured |
| `python -m evaluation.solver_comparison.all_goals run`, `report`, `pin` | `results/all_goals.md`, `results/all_goals_pins.md` | not measured |
| `python -m evaluation.solver_vs_llm.report` | `evaluation/solver_vs_llm/results/report.md` | not measured |
| `python -m pytest instances planner evaluation synthetic profiling -q` | stdout | not measured |

The timing commands (`ablation`, `versus_cpsat`, `all_goals`, `planner_edits`, `explain_speed`,
`explain_edits`) were run with no other job on the machine, except the parallel processes each sets itself.

---

**Section numbers, 2026-12-16.** `main.tex` gained a new first section, "Context and Constraint Analysis".
The section numbers in the headings and rows after this table were written before that and are one lower than in the current PDF.

## Section 1 (Context and Constraint Analysis), added 2026-12-16

| Number in the text | Kind | Source |
|---|---|---|
| 99 of 128 credits compulsory (77 %), 29 elective | input | `python -m profiling.constraint_analysis`: "Compulsory credits" |
| Table "Credit-bearing courses by the constraint": 67/14, 15/3, 11/7, 3/3, 21/17 of 91 and 34 | input | same output, first table |
| Table "Earliest regular semester": all values; six, eight or nine, 12 semesters | input | same output, second table and its last two lines |
| Table "Input and output" (`s069-k7`): 32 courses, 92 + 36 = 128 credits, 17 / 6 / 13 credits, allocation, 34.88 M VND, 6 requirements; seven major courses, five for $b_{3,4}$ and two for $c$ | report | `python docs/latex/io_example.py` -> `figures/tab_io_example.tex` (synthetic student, uncalibrated generator) |
| 81 450 600 selections | input | same output: "product" |
| 11, 25, 15 to 18 credits; 12 semesters; GPA 2.50 | input | `facts.md`, Policy |
| Objective ranks 1-13 (Section "Graduation Semester and Objectives") | code | `planner/model/facts.py`: `DEFAULT_ORDER`, `SOLVER_GOALS`, `goal_order` |

## Document information, Section 1 (The Pipeline Folder)

| Number in the text | Kind | Source |
|---|---|---|
| Report version 4.0, latest update 10 December 2026 | text | document metadata |
| schema 3 | input | `facts.md`: "Schema version 3" |
| 96 courses, 32 relations, 6 groups, 5 majors (CS-2023-KHMT) | input | `facts.md`, first line |
| seven students with hand-computed GPAs | input | `facts.md`: "Oracle students ... 7" |
| 730 tests passed (2026-12-05) | report | `pytest instances planner evaluation synthetic profiling`: "730 passed" |

## Section 2 (Extended Study Regulations)

Definitions. The numbers are examples: grade scales $1.0..5.0$ and $0..10$, the Cognitive Systems
regulation (Example 1 of Hahn et al.: credits 9, 6, 12, 15, 30; bounds 27, 24, 24, 120; $|E|\le 2$; 90
credits before the thesis) and the BAMA-O rules (pass with 4.0, two repeats so at most 3 attempts,
truncation after one decimal).

| Number in the text | Kind | Source |
|---|---|---|
| $30+18+33=81$; 90 credits before the thesis in the completion | example | `python docs/latex/examples.py`, lines 1-2 |
| $r(92.4/48)=r(1.925)=1.9$, six passed modules | example | `examples.py`, line 3 |

## Section 3 (Instance: Computer Science at HCMUT)

All values: `python -m profiling.facts` (`facts.md`), from `instances/hcmut/`.

| Number in the text | Kind | Source |
|---|---|---|
| 91 modules (courses in a group with credits); PE1003, PE1005, MI1003 are not modules | input | `facts.md`: "Courses in some group: 94; with 0 credits ... modules: 91" |
| twelve groups $a_1..a_5, b_{3,1}..b_{3,5}, c, d$ | input | the curriculum PDF's structure; `facts.md` checks the split of G1 ("covers G1 ... True") and lists G2-G6 |
| group bounds 30, 13, 6, 8, 24, 10, 8 | input | `facts.md`: "Split credits" |
| $b_{3,2}$, $b_{3,3}$: 1/1; $b_{3,4}$: 15, 44 courses of 3 credits; $b_{3,5}$: 3/3; $c$: 9 | input | `facts.md`: "Elective groups" |
| 128 credits (sum of the lower bounds) | input | `facts.md`: "Sum of the lower bounds ... 128" |
| five majors, 15 credits each; their course lists | input | `facts.md`: "Majors" and the list lines |
| tuition: 0.45, 0.30, 0.15 discounts, $F=13.75$, 0.805 above 18 credits, $R=1.23$ M VND | input | `facts.md`: "Tuition" |
| grade bands, 4.00 pass mark, half-up rounding to two decimals | input | `facts.md`: "Grade bands" |
| graduation GPA 2.50 | input | `facts.md`: "graduation GPA 2.50" |
| 12 regular semesters, 6 years, 18 semesters | input | `facts.md`: "12 main semesters at most (with one summer per year: 18 terms)" |
| prerequisite clauses of CO2001, CO3041, CO3005, CO3015, CO3135, CO4337, LA1005, LA1007, LA1009 | input | `facts.md`: "Prerequisite clauses" |
| corequisite of CO4029, prior course of CO3031 | input | `facts.md`: "Corequisite ... prior" |
| milestones 65 %, 70 %, **82.5 %** of 128 credits (84, 90, 106 after rounding up) | input | `facts.md`: "graduation course milestones" |
| M = 28 accumulated credits for registration-gated study years: level 2 requires 28 and levels 3–5 require 56 | input | `facts.md`: registration M=28, `year_credit_thresholds = [28,56,84]` (general synthetic standing classification is separate, M=33) |
| loads 11 to 25 (regular), at most 12 (summer) | input | `facts.md`: "main load 11 to 25; summer at most 12" |
| MT1007 before MT2013 (recommended) | input | `facts.md`: "Recommended relations" |
| Available Data: 132 curricula, 1626 course codes, 1188 with a history, 19 semesters 201-261 (7 first, 6 second, 6 summer) | input | `python -m profiling.offerings` -> `profiling/reports/hcmut/offerings.md`, "Coverage" |
| Table offer-history: courses per semester (287 ... 714) and courses by semesters offered (59, 34, 113, 141, 341, 359, 125, 16) | input | `offerings.md`, "Courses offered per term" and "Recorded offerings per course" |
| 1077 courses in all three term types | input | `offerings.md`, "Term types a course ran in" |
| summer 243: 1084 courses, 719 only there; every other summer at most 243 | input | `offerings.md`, "The largest summer" and "Courses offered per term" |
| window 2024-25 and 2025-26 (241-243, 251-253); review of CO3335 to {1,2} (window {1,3}) | input | `instances/importers/hcmut/offerings.py` (`YEARS`), `instances/hcmut/offering-reviews.json` |
| KHMT: 96 entries, 84 every type, 6 restricted (CO3129, CO3153: 2; CO3133, CO3135: 2/3; SA4001: 1; CO3335: 1/2), 6 assumed (CO3131, CO3139, CO3151 + 3 of Reg16); 10 projects never in summer | input | `offerings.md`, "Offering input of CS-2023-KHMT" |
| CPN (Section "Structural Analysis"): 96 courses, 32 relations: 18 recommended, 14 hard (11 prerequisite, 2 prior, 1 corequisite) | report | `python docs/latex/cpn.py`, lines "courses 96; relations 32" and "hard relations 14" |
| 56 of 96 courses (58%) without a relation; 33 of the 44 specialized electives | report | `cpn.py`, line "isolated courses" |
| 40 related courses in 11 weakly connected components; largest has 10 | report | `cpn.py`, lines "related courses" and "largest component" |
| Caltech: largest component 57% of courses, 97% of links | text | cited: Stavrinides and Zuev (2023), Section II (436 of 771 nodes, 747 of 772 links) |
| 5 strata (political-theory chain to SP1037); 4 strata with hard relations only (English 1 to 4); every other hard chain spans at most 2 | report | `cpn.py`, lines "strata (all)", "strata (hard)", "hard components by depth" ({2: 5, 4: 1}) |
| CO1027 out-degree 5 (2 recommended, 3 hard: CO3005, CO3015, CO3135); CO2013 4, all recommended; hard: CO1027 3, CO2003 2 | report | `cpn.py`, lines "out-degree (all, top 3)" and "out-degree (hard, top 3)" |
| on a path between two others: CO2003, CO3001, LA1005, LA1007, SP1033, SP1035, SP1039; hard: LA1005, LA1007 | report | `cpn.py`, lines "courses on a directed path between two others" |
| no relation crosses faculties | report | `cpn.py`, line "relations crossing faculties" (0) |
| only elective-to-elective path CO3061 -> CO3133; hard predecessors of electives all compulsory; electives of $b_{3,4}$ have 3 credits | report | `cpn.py`, lines "directed paths between two specialized electives", "hard predecessors of electives", "credits of G4 courses" |
| (R5) compulsory credits: 53 of level 1, 28 of level 2, 18 of level 3-4; 56 with an IM1xxx course of $b_{3,5}$; 47 with IM3001 | report | `cpn.py`, lines "compulsory (G1) credits", "G5 course levels" |
| (R5) 44 credits of level 3 or 4 = 18 compulsory + 1 ($b_{3,2}$) + 1 ($b_{3,3}$) + 15 ($b_{3,4}$) + 9 ($c$); total 128 | report | `cpn.py`, lines "G2/G3/G4 course levels" (all level 3-4), "G6 (free) min_credits 9", "sum of lower bounds: 128". The text states the condition: the 9 credits of $c$ count at level 3-4 only if taken there, since $c$ has no fixed courses (scope any) |
| (R5) $25<28$, $50<56$; with 8 English credits $28\le 33$, $56\le 58$ | report | `cpn.py`, lines "Reg8 thresholds", "before semester 2", "with transfer" |
| (R8) CO3089 on 4 major lists, CO3049 and CO3051 on 3; 6 of 8 IPCV courses on the AI list; 15 credits = 5 courses; every major course is a 3-credit course of $b_{3,4}$ | report | `cpn.py`, lines "on three or more lists", "IPCV and AI", the per-major lines ("all in G4: True; credits [3]") |
| Figure `fig:hcmut-cpn` (CPN, 11 components side by side, and the 56 courses without a relation by group: 8, 33, 15) | report | `cpn.py` writes `docs/latex/figures/cpn.tex` |

## Section 4 (Planning as a CSP)

| Number in the text | Kind | Source |
|---|---|---|
| 9 of the 91 modules have prerequisites, 1 a corequisite, 1 a prior course | input | `facts.md`: "Modules with a relation of each type" |
| 91 modules, at most 18 semesters | input | `facts.md` |
| at most $91\cdot18$ variables $x$, 101 variables $y$ | input | `facts.md`: "Matrix size", "Elective (course, group) pairs ... 101" |
| $|C_{b_{3,2}}|=1$, $n\le 18$ | input | as in Section 3 |
| $15+9=24$; every course of $b_{3,4}$ has 3 credits; total 128 | input | `facts.md`: elective groups and the sum of the lower bounds |
| graduation GPA 2.50 (report only) | input | `facts.md`: graduation GPA |
| Example: two explanations, two repairs (mode case 9) | input, report | `evaluation/mode_cases/cases/09-two-independent-conflicts.toml`; checked for the planner and the reference by `python -m pytest evaluation/tests/test_modes_repair_explain.py` |
| $k$ one to three | text | a design choice, not a measurement |

## Section 3 (Encoding the Constraints), up to "Making the Encoding Fast"

Rewritten 2026-12-13 as a constraint-by-constraint comparison of the legacy ASP engine, the ASP planner and the CP-SAT model; the listings are abridged from `planner/solvers/asp/asp_set/core/*.lp`, `planner/solvers/asp/asp/planner.lp` and `planner/solvers/cp_sat/cpsat/solver.py`.

| Number in the text | Kind | Source |
|---|---|---|
| tuition in thousandths of a million VND | input | `instances/hcmut/policy/tuition.json`: `"precision": 3` |
| soft credit targets remain requests; they never raise explicit student hard caps | code | `planner/model/facts.py`, `planner/solvers/asp/asp/adapter.py`, `planner/solvers/cp_sat/cpsat/solver.py` |
| priorities `1@20`, `1@21` in the listing | code | `planner/solvers/asp/asp/planner.lp` |
| H11: HCMUT uses the thresholds 28, 56 and 84 | input | `instances/hcmut/policy/regulation.json`: `"year_credit_thresholds": [28, 56, 84]` |
| frozen term stated in the legacy core since 2026-12-12; the legacy adapter passes neither frozen terms nor assumed failures | code | `planner/solvers/asp/asp_set/adapter.py`, comment above `CAPABILITIES` |

## Section 4.3.1 (ASP ablation study): old, patched and new encodings

Moved 2026-12-13 from Section 3.4 ("Making the Encoding Fast"), which now holds only the design; the rows are unchanged.

**Unverified (user decision 2026-12-13).** `ablation.md` and its 7 instances (toy R1, demo student R2-khmt, five synthetic R3 students; deleted `evaluation/benchmark/realistic.py`, commit before 4166d7e) were deleted on 2026-12-09, so the rows below have no command that regenerates them; main.tex labels them unverified.

**2026-12-11 (user): ablation not rerun.** The rows below are the old run of 2026-12-04 on the deleted benchmark, labelled "old run" in the text and caption; 5 640 runs = 47 x 20 versions x 2 goal sets x 3 seeds (`ablation.py`, `VARIANTS`, `GOAL_SETS`, `SEEDS`), about 12 h at 30 s / 4 workers worst case.

Source: `evaluation/asp_speed_study/results/ablation.md` (`ablation run`, `report`).

| Number in the text | Kind | Source |
|---|---|---|
| seven instances, one thread, 30 s, three seeds, `--rand-freq=0.01` | report | `ablation.md`, "Settings" |
| 840 ASP runs; CP-SAT proves in at most 0.64 s | report | `ablation.md`, "Derived figures" |
| Table "Ablation": every Proven, Proof, Reached, Atoms, Rules cell | report | `ablation.md`, tables "Goals S1" and "Goals S1-S2-S11" |
| old proves four synthetic students in every seed, the student cut after 5 terms in two | report | `ablation.md`, per-instance table S1-S2-S11, row `old` |
| 18 to 21 of 21 runs reach CP-SAT's optimum | report | `ablation.md`, "Derived figures" |
| KHMT: at least 41 credits, best plan 41; 57 open electives | report | `python -m evaluation.benchmark.describe R2-khmt` (LB 41, 57 candidates); CP-SAT optimum `[3, 41, 0]` in `ablation.md`, "Reference" |
| 14 % of the atoms, 17 % of the rules | report | `ablation.md`, "Derived figures": -14.3 %, -16.7 % |
| S1 proof 0.61 to 0.53 s; carry and once lose one seed of the cut-5 student | report | `ablation.md`, "Goals S1" and its per-instance table |
| sums: rules x2.5 (93k to 228k), grounding 0.40 to 0.65 s, S1 proof 0.61 to 0.92 s, 18/21 | report | `ablation.md`, "Derived figures" (x2.45) and "Goals S1" |
| grad: 18/21, 0.75 instead of 0.61 s | report | `ablation.md`, "Goals S1" |
| noenf: 0.70 against 0.64 s, 18 of 21 | report | `ablation.md`, "Goals S1", rows `new`, `new − enf (D6)` |
| up to three runs of difference in reached | report | `ablation.md`, "Derived figures" (18 to 21) |
| new: 47k atoms, 76k rules against 51k and 93k; S1 0.70 against 0.61 s; 18 against 21; S2 9 against 17; with elective classes 21 and 12 | report | `ablation.md`, both goal tables |

## Section 4.3.1 (ASP ablation study): ingredients of the optimized ASP encoding

Measurements moved 2026-12-13 from Section 3.4.1, which keeps O1-O6, the lower bound and the lemmas.

| Number in the text | Kind | Source |
|---|---|---|
| Table "Ingredients" (2026-12-16): every cell; 47 instances of family A, three seeds, 30 s, four workers | report | `python -m evaluation.solver_comparison.versus_cpsat run` + `report` -> `versus_cpsat.md` "Summary" (columns Runs, Proven optimal, Instances proven in every seed, Median end to end of proven runs, Better than CP-SAT) |
| Every proof agrees; no better plan than a proven CP-SAT plan; better in all 36 runs on the 12 unproven | report | `versus_cpsat.md` Summary "Better than CP-SAT" 36, "Agrees" 105 (sum 141 = all runs; 36 = 12 unproven instances x 3 seeds, 47 - 35) |
| early 11 of 22 vs 12 of 66; late 24 of 25 vs 39 of 75 | report | `versus_cpsat.md` "By instance group" |
| A05, A08, A15, A19, A33 proven by optimized, not by CP-SAT; faster on 22 of 47; ratio 1.24; old 2, new 1 | report | `versus_cpsat.md` "Per instance" (CP-SAT at about 30 s, optimized OPTIMAL), "Derived figures" and Summary |
| 51 to 33, 17 to 11; 42, 41; 12 runs, 4 instances; 48 and 50 | report | `versus_cpsat.md` Summary |
| planner 33 every seed, includes all 17; 6 not CP-SAT, 8 CP-SAT not planner | report | `versus_cpsat.md` "Planner on the same instances"; the planner side is the `planner_edits` run of 2026-12-11 (old rule), so rerun `versus_cpsat report` after the new `planner_edits` run |

## Section 3.4.2 (From the Optimized Encoding to the Planner) and Section 4.3.1 (results: planner fixes)

The F1, S6-guard and "33 of 47" measurements moved 2026-12-13 to Section 4.3.1; the paragraph "Speed with every goal" was removed from the report (its numbers are those of Section 4.3.3, goal-agreement check, since 2026-12-17 Section 4.2.2; its last sentence moved there). The "Speed with every goal" row below no longer appears in the text.

**Speed with every goal (2026-12-11):** 28 of 112, 0.30 s, 67, 41, 40; 3 of 24, legacy 7 from `all_goals.md` "Derived figures (part 1)" and part 2 "Proven".

**Update 2026-12-11.** F1 and S6-guard measurements and "33 of 47, none of the other 14, 0.29 s" now come from `python -m evaluation.asp_speed_study.planner_edits run` + `report` on family A -> `planner_edits.md` ("Current planner", "-F1", "-S6guard"); "9 to 3" and the S8 bound (1.02 s to 0.14 s) are the 2026-12-04 runs on the deleted benchmark, labelled as such.

| Number in the text | Kind | Source |
|---|---|---|
| F1 (2026-12-11, family A): 42 runs (14 instances) unproven with and without, same optima, ratio 1.00 | report | `planner_edits.md`, sections "Current planner" and "-F1" |
| F5: 5 s per check, 60 s per call | code | `planner/solvers/asp/asp/driver.py`, `explanations(... check_limit=5.0, time_limit=60.0)` |
| QuickXplain | text | no number; the code is no longer in the planner (`docs/ASP-SPEED-FIXES.md`) |
| S6 guard: no proof changes, 0.08 against 0.15 s | report | `planner_edits.md`, section "-S6guard" |
| 33 of the 47 instances in every seed, none of the other 14, median 0.29 s (2026-12-11, family A) | report | `planner_edits.md`, "Current planner" |
| Speed with every goal: 57 of 105, median 0.08 s, CP-SAT 83, 35 runs, 28, 1; part 2: 11 of 21 vs 13 | report | `all_goals.md`, "Derived figures (part 1)" and "(part 2)" |
| three attempts at further bounds for S8 | text | the three attempts are listed in the sentence |

## Appendix A (The Synthetic Student Generator)

| Number in the text | Kind | Source |
|---|---|---|
| five real per-term records; three records with 10-point scores | input | `docs/REAL-STUDENT-RECORD.md`; `anchors.md` header and "First-attempt scores" |
| patterns P1-P5; about 13 to 22 credits | text, report | plan Part A; `anchors.md` "Credits registered per main semester" (main semesters 1-7) |
| horizon 12 main semesters; 11 credits; more than 2 warnings | input | `facts.md`: "Regulation", "Warning" |
| Table "Traits": N(0,1); five specializations; p_no_major 1/6; max ~ N(18, 1.5) clipped to [14, 22], band 3; p_summer 0.5; summer load 2..6; 1-3 interests; sigma_rank 1; English 0.5 / 0.5, after semester 1..8 | input | `synthetic/config.toml` `[population]`, `[agent]` |
| score model: mu 6.3, alpha 1.2, sigma_b 0.5, sigma 1.2, beta_y 0, beta_r 0.5, beta_L 0, threshold 18, rounding 0.1; mu_proj 8.0 | input | `config.toml` `[grades]` |
| pass marks 4.0 and 5.5 | code | `synthetic/grades.py`: `PASS_SCORE`, `GRADUATION_PASS_SCORE` |
| semester 1: CO1005, CO1023, MT1003, PH1003 (14 credits), with LA1003 16 | input | `facts.md`: "Required courses of semester 1" |
| SP1031 -> SP1033 -> SP1035 -> SP1039 -> SP1037 | input | `facts.md`: "Recommended relations" |
| load cap at most 25 | code | `synthetic/agent.py` `MAX_MAIN_CREDITS` |
| p_drop 0.05, p_shock 0.25, reference risk 0.15, 11 credits | input | `config.toml` `[agent]`; 11 = `min_main_load` |
| attrition: 50 %, 24 credits, 0.8 / 1.0, 1.2 / 1.4 / 1.6 / 1.8, 33 credits per year level, 11 credits, more than 2, 12 main semesters | input | `facts.md`: "Regulation", "Warning" |
| internship offered in main semesters 1 and 2 | input | `curriculum.json` `offered_terms` of CO3335 |
| English 1 to 4, 2 credits each | input | `facts.md`: group $a_4$ |
| Table "Register" A1-A19 | text | `docs/Synthetic student generator restructuring plan.md` Part C |
| Table "Parameters" | input | `config.toml` |
| 75 unit tests | report | `python -m pytest synthetic/tests --collect-only -q` (2026-12-10) |
| extreme-condition tests (low ability, high ability 7 or 8, load cap 11, no summer user) | code | `synthetic/tests/test_synthetic.py`, `test_extreme_*` |
| pool checks: every registration valid, CRN, reproducible | report | `python -m synthetic.checks pool --pool main` (run of 2026-12-09, `synthetic/README.md` section 5) |
| comparison: 30 courses, 73 %, SP1007 (median 3, real 3 to 7); summers of the real records 5 + 2, 6, 9 + 4; 50 % summer users; real records end after 7 or 8; 61 %, 30 % | report | `anchors.md` ("Main semester of the first attempt", summer line, "Duration") |
| Table "Coverage": 70 cases; factor counts; specializations CNDL 15, CNPM 10, MMANM 6, TTNT 10, XLA 15, no major 14; 10 infeasible | report | `figures/numbers.md`, "Test set (frozen)" |
| pool paragraph: 160 / 40 (39, 1); 41 no major; 7-12 (59, 63, 23, 10, 4, 1); 61 %, 30 %, 90 %, 33 %; 40 / 100 / 100 %; 7.3 % of 8 038; 2.2 % of 893; 29.5 %; 13.4 %; 30.5 / 4.4 / 0.2 %; 101 users, 2.82 summers | report | `synthetic/data/main/summary.md` |
| Table "Seeds" (10 seeds x 300): columns "With summers" | report | `synthetic/data/analysis/main/report.md` |
| Table "Seeds": columns "No summers" (mean, sd) | report | `synthetic/data/analysis/main-nosummer/report.md` (run 2026-12-10) |
| no summers: 0.61 -> 0.50 (2.9 sd), +0.35 main semesters (3.4 sd), tuition 2.2 M VND lower (2.0 sd), others below 1 sd | text | from the two reports: $(0.610-0.500)/0.038$, $(8.461-8.116)/0.102$, $(115.081-112.887)/1.120$; the others at most $0.42$ |
| pool `main-nosummer`: 156 / 44 (42, 2); 7-11 (21, 87, 32, 11, 5); 54 %, 10 % (main 61 %, 30 %); 7.2 % of 8 049; 30.0 % | report | `synthetic/data/main-nosummer/summary.md` |
| pool checks of `main-nosummer` clean | report | `python -m synthetic.checks pool --pool main-nosummer` (run 2026-12-10, stdout: no record or CRN problem, reproducible) |
| binomial sd 0.021 at 0.85 with 300 students; pool 0.80 about 2 sd below | text | $\sqrt{0.85\cdot0.15/300}=0.0206$; $(0.852-0.80)/0.024=2.2$ |
| example student 97 (theta -0.64, CNPM, 15-18, 5 credits, interest, transfers, the table, 8 main semesters and 4 summers, 128 credits, CPA 2.02, no warning, 123.5 M VND) | report | `python -m synthetic.show 97` (table: `--latex`), run 2026-12-10 |

## Section 4 (Evaluation and Results): introduction, shared tools and methods

Restructured 2026-12-13: the former Sections "Evaluation" and "Evaluation Results" are one section with three methods (4.2 correctness cases, 4.3 solver comparison, 4.4 cohort evaluation), each with its method and results; the Explain speed row of Table "Methods" was dropped (its measurements were removed 2026-12-11).

| Number in the text | Kind | Source |
|---|---|---|
| Table "Methods": 136 cases, 191 rows (2026-12-16 02:58: cases and rows from `constraint_cases/results/report.md` header); 21 mode cases; 7; 127; 24 x 5; 70 + 10 cases; 200 students; 130 held-out (29 run), 5 development (2026-12-13) | report | `constraint_cases/results/report.md` header; `evaluation/mode_cases/cases/` (21 files; `mode_cases/results/report.md`, last lines); `ablation.md`; `versus_cpsat.md`; `all_goals.md`; `solver_vs_llm/results/report.md` (60 + 10 + 10) |
| at most five courses, eight terms per case | input | `evaluation/constraint_cases/cases/*/*.toml` |
| Paragraph "Data" and Table "Data" (2026-12-13): example two compulsory courses A and B, B needs A earlier, four open terms; 136 cases, 191 rows; 21 mode cases, 15 without a plan, 4 check, 18 repair and explain; five real records; pool `main` 200 students, 1 267 cut states; 127 = A 47, B 30, C 20, D 20, F 10; 60, 10, 10; 200 students per pool | input / report | `cat evaluation/constraint_cases/cases/bases/two-chain.toml` (`courses`, `required`; open terms 261, 262, 271, 272 after `current = "252"`) and `cases/prerequisite/02-delays-graduation.toml`; `constraint_cases/results/report.md` header; `evaluation/mode_cases/cases/` (10 files; 05, 07, 08, 09 in `explain_compare.md`); `anchors.md`; `solver_vs_llm/frozen/testset.json` `summary` (`states` 1267, `split`); `evaluation/frozen/instance_set.json` `summary`; cohort row below |
| Validator paragraph (2026-12-13): three functions of `facts.py` (`is_offered`, `graduation_pairs`, `with_pinned_retakes`) | code | `grep -n "^from planner.model.facts" evaluation/validate.py` |
| Paragraph "The scorers" (2026-12-13): two scorers and their users | code | `grep -rn "report import objective\|def score" evaluation` (`constraint_cases/bruteforce.py`, `solvers.py`, `solver_comparison/benchmark.py`, `versus_cpsat.py`, `solver_vs_llm/build.py`, `preflight.py`, `score_llm.py`; `all_goals.py` `score`) |
| Table "Metrics" (2026-12-13): three seeds; twice the limit (PAR-2); 95 % intervals; Q3 metric definitions | code / input | `benchmark.py` (`SEEDS`, PAR-2 in `report`); `score_llm.py` (`wilson`); `evaluation/plan_quality/config.toml` `bootstrap`; `evaluation/plan_quality/EVALUATION.md` sections 2.1-2.2 (`grad_k`, `cost`, `credits`, `summers`, `load_dev`, `interest_match`, `exp_failed_credits`, `warned_semesters`) |
| Paragraph "Counting runs" (2026-12-13): 3 seeds; 47 -> 141 runs, 47 runs once per instance; 97 generate instances, 2 configurations, 3 seeds, 582 runs per solver; 24 instances, 5 variants, 22, 118 runs; 130 = 60 + 10 + 30 x 2 | report / code | `versus_cpsat.md` header (seeds 1, 2, 3 for the optimized versions, seed 1 for old and new) and Summary (Runs 141, 47); `python -c "import json,collections as C; print(C.Counter(json.loads(l).get('solver') for l in open('evaluation/solver_comparison/results/benchmark_generate.jsonl')))"` -> asp 582, cpsat 582; `benchmark.md` generate table (Runs 141, 90, 60 per configuration); `all_goals.md` "Runs: 112" and Table 1 (previous plan 16); `llm_trials.py` (`trials`) |
| instance set (2026-12-16): 127 = A 47, B 30 (10 per request count), C 20 (5 causes x 4), D 20 (5 variants x 4 students; 44 electives, 14 credits, 5 %), F 10 (5, 3, 2 edits); 1 835 s; 39 log entries; clingo 5.8.2, OR-Tools 9.15, Python 3.12 | report | `evaluation/frozen/instance_set.json` `settings` (counts, variants, versions, seconds) and `log`; `python docs/latex/eval_figures.py` (composition) |
| benchmark protocol: 97 generate instances, core/full, 3 seeds, 60 s, 300 s rerun, S2/S8 alone, modes 3 sets, 5 s, 60 s, 4 at a time | code | `evaluation/solver_comparison/benchmark.py` (`LIMIT`, `RERUN_LIMIT`, `SEEDS`, `WORKERS`, `SINGLE`, `MODE_LIMIT`, `CHECK_LIMIT`, `K`) |
| all goals: 24 instances (every second of family A), five variants, 10 s, 20 s | report | `all_goals.md` header; `all_goals.instances()` |
| synthetic students: five records; pool `main` 200, seed 1; scores 6.56 against 8.33 | report | `anchors.md` "First-attempt scores"; `pool.json` |
| test set: six factors, 14 and 25 credits, 120 combinations, tiers 0-9 / 10-20 / 21-30, 20 + 10, 10 infeasible, 30 s, goals S11, S1, S2 | report | `testset.json` `settings`; `figures/numbers.md`; `factors.py` (`LOAD_CREDITS`) |
| cohort: goals S11, S1, S2, 60 s, re-solve S11 > 0 or S2 > 0 at 240 s; conditions A, B, C; 25 and 12 credits; 14 to 22, 2 to 6 | input | `evaluation/goals.py`; `plan_quality/config.toml` `[solver.asp_opt]`, `load_mapping`; `docs/core/CONSTRAINTS.md` S11; `synthetic/config.toml` |
| cohort and break-even: 2 000 resamples, 95 % | input | `evaluation/plan_quality/config.toml` `bootstrap` |
| re-solve 240 s | input | `evaluation/plan_quality/config.toml` `[solver] resolve_time_limit` |
| Table "Methods": LLM trials, 130 held-out trials | code | `evaluation/solver_vs_llm/llm_trials.py` (`trials`) |
| LLM trials (2026-12-13): Qwen3-8B Q4_K_M, llama.cpp b12977 CUDA, Tesla T4, every layer on the GPU (`-ngl 99`), two requests at once; temperature 0.6, top-p 0.95, top-k 20, min-p 0, 16 384 tokens; 10 development cases; 60 + 10 + 30 x 2 = 130; 10 per tier; 95 % Wilson | code / report | header line (`run`: `sampling`, `manifest`: `model_file`, `llama_cpp_commit`, `gpu`, `parallel`, `server_flags`) of `evaluation/solver_vs_llm/results/llm/pilot.jsonl`; `planner/solvers/llm/transport.py` (`SAMPLING`); `llm_trials.py`; `score_llm.py` (`wilson`) |
| CP-SAT one goal at a time since 2026-12-10 | code | `planner/solvers/cp_sat/cpsat/solver.py` (`solve_cpsat` docstring, stage loop) |
| Systems, the branch solver: commit `4f4498f`, one weighted sum, new stage above 2^50 | code | `planner/solvers/cp_sat/cpsat_branch/__init__.py`; `solver.py` (`_chang_muc_tieu`, `OBJECTIVE_LIMIT`); goals and order: `adapter.py` |

## Section 4 (Evaluation and Results): results of each method

| Number in the text | Kind | Source |
|---|---|---|
| 191 rows pass on three solvers; thirteen cases `free-elective/17`-`29`; 0 n/a (legacy included); four cases `assumed_fail/04`-`07`, two `assumed_fail/08`-`09`, two `retake/09`-`10` | report | `constraint_cases/results/report.md`: "Rows with a failure on any solver: 0", "Every solver" table: 191/191, n/a 0 for each (2026-12-16 02:58) |
| branch solver 184 of 191 rows; the 7 others: 4 (free electives in whole courses: `free-elective/10`, `13`, `24`, `25`), 3 (surplus: `19`, `21`, `26`) | report / code | `python -m evaluation.constraint_cases.run_cases branch` -> `constraint_cases/results/report-cpsat-branch.md`, "Every solver" table (columns "Generate rows passed" 120/123 and "Check rows passed" 64/68; our solvers 123/123 and 68/68 in `report.md`); the split 4 + 3: `BY_SLOT`, `SURPLUS` in `evaluation/tests/test_cpsat_branch.py` |
| 27 versions, no row fails; 17 + 7 versions 191/191, 3 new versions 166 + 25 n/a (2026-12-16) | report | `asp_speed_study/results/version_grid.md`, header and "Every solver" table |
| mutation check (run of 2026-12-16, 191 rows): 23 mutants, 16, 20, 3, 1, 1-14, one case, five elective cases, four differences, three and one free-elective cases, five surplus rules, 1-3 rows, six request rules, 1-7 rows | report | `constraint_cases/results/mutation.md` |
| validator gaps (frozen terms, assumed failures, condition courses, summer offering) | text | listed in the sentence |
| four mode cases about a draft (check); three errors found by the mode tests | report / text | `mode_cases/results/report.md`, "Check"; the errors are listed in the text |
| Table "Constraint cases by rule family" (19 families; per family cases, check, solve, rows, brute-force rows, passed rows; totals 136, 68, 68, 191, 123, 191); sentence: 68 check rows, 123 solved rows all confirmed by brute force | report | `python docs/latex/eval_figures.py` (stdout and `figures/eval_numbers.md`, "Constraint cases by rule family"; read from `constraint_cases/results/report.md`, run 2026-12-16 02:58) |
| Figure "Mutation" and sentence: 23 mutants, 16 or 20 rows for the core rules, 1 to 14 for the other 21 | report | `python docs/latex/eval_figures.py` ("Mutation check": per-mutant rows failed; from `mutation.md`, run 2026-12-16) |
| Table "Q2 parts": 7 instances (old run, unverified), family A 47, 127, 24 x 5, 70 + 10 | report | as the rows of the ablation (`ablation.md`), the instance set, `all_goals.md` and the test set below |
| Appendix B: Table "Benchmark instances" (per family: instances, k = 1..7, construction counts) and Figure "Instances"; 5 or 6 per cell of A; four students in D; 127 | report | `python docs/latex/eval_figures.py` ("Benchmark instances"; from `evaluation/frozen/instance_set.json`) |
| Appendix B text: 1 835 s, 39 log entries, versions | report | as the instance-set row of Section 4 (methods) above |
| tests 2026-12-17: 1 230 passed, 21 skipped (`planner/tests evaluation/tests instances`, idle machine: two timing tests of the legacy engine can fail under load); 95 passed (`synthetic/tests`, `test_plan_quality.py`) | report | `python -m pytest planner/tests evaluation/tests instances -q`; `python -m pytest synthetic/tests evaluation/tests/test_plan_quality.py -q` (stdout) |
| benchmark results (2026-12-16): Table "Bench"; every run returns a plan, 582 = 2 x 3 x 97; 0 contradictions; 0.21-0.34 vs 1.2-6.4 s; 46 and 47 of 47, 30 of 30; best known missed on 2 (ASP) and 1 (CP-SAT) of 194 pairs; 39 vs 45 seeds; D 6/12, 3/12, 6-12, D2/D4/D6 12; 2 open pairs; depth 2, 1, 6, 96, 95; single goal 47, 47, 0.23, 0.28 / 47, 34, 1.39, 16.84; modes: check 7 of 7 correct, 3 not checkable; explain 4+4+4 name the cause, deadline 2, cap 1, 5 complete, 2-5 unanswered checks and 12-31 s on the 8 not-offered and two-cause inputs; repair 9 of 12 no-set proven, 3 cut, 1 of 8 found, 7 cut | report | `python -m evaluation.solver_comparison.benchmark report` -> `benchmark.md` ("generate", "single", "modes" tables with `unknown_checks` and `unverified`, Table 1, "Open in both solvers", Table 3, Table 4, figures `fig_cactus.pdf`, `fig_variants.pdf`); D per variant and the three missed pairs: `benchmark_generate.jsonl`, `benchmark_rerun.jsonl`; "complete under the former rule": `before-2026-12-16/benchmark.md` Table 4 |
| The branch solver (2026-12-16): Table "Bench branch"; 704 runs; family C 20 of 20, median 0.63 s; 0 illegal, 0 contradictions; 564 equal; 276 vs 270 and 230 vs 260 of 291; 46 of 61 vs 18 of 31 unproven full runs worse on S11 or S1; 300 s: 6 of 8 each, open pairs; S2 47, S8 32 vs 34 | report | `python -m evaluation.solver_comparison.benchmark run branch` (704: console line `branch: 704 runs`), then `report` -> `benchmark.md`, section "branch: CP-SAT of branch `cp_sat_solver`" (run table, pooled table and the lines below it) |
| LLM results (Colab run 2026-12-12, scored 2026-12-13): Table "LLM" (per case: summers, tokens, seconds, outcome, violations 9 and 6); 5 pilot answers, all stopped and parsed, 3 infeasibility claims, 2 invalid plans, 0 valid, 0 alarms; tokens 2 489-14 026, median 11 436; seconds 117-954, median 734, total 3 266; smoke on s066-k5: 14 797 tokens, 4 violations, same seed 174441949 as the pilot trial; the three claim reasons quoted; s093-k5 summer, 12 credits | report | `python -m evaluation.solver_vs_llm.score_llm results/llm/pilot.jsonl` (stdout: `Trials scored`, `Alarms`, `Median completion tokens`, `total seconds`, per-trial table with `Summer`, `Outcome`, `Tokens`, `Seconds`, `Violations`, `Claim reason`); same with `results/llm/smoke.jsonl`; seed: `seed` field of the trial lines of `smoke.jsonl` and `pilot.jsonl`; summer mark wording: `planner/solvers/llm/prompt.py` (`render_v2`) |
| LLM setup and prompt (2026-12-13): Table "LLM setup" (model repo and file, SHA256 d98cdcbd...5785; llama.cpp b12977, commit 1579b025, CUDA 12.8 prebuilt; --jinja, -ngl 99, --parallel 2, 20 480 context tokens per request; Tesla T4, driver 580.82.07; temperature 0.6, top-p 0.95, top-k 20, min-p 0, 16 384 tokens; prompt 5 500-7 418 characters, median 6 011, 70 held-out cases; 1 835-3 069 input tokens, median 2 092, 35 answered trials; smoke 18:38, 1 answer, 709 s; pilot 18:50, 5, 3 266 s; held-out 19:28, 29, 13 046 s); one user message, no system message, seed hash, 3 600 s, two retries; Table "LLM prompt" (seven parts; lines 13, 1, 52, 6, 9, 2, 1); 41 of 52 courses marked summer; s102-k3 line `- SP1007, 2, summer`, failed SP1007, no summer, deadline 252; s119-k3 student part, terms 242-283, five summers; Appendix C prompt; course-count wording of the first rule | report / code | `python docs/latex/llm_prompt.py` (stdout: "Run setup" lines incl. `prompt hash mismatches 0`, "Prompt sizes", "Parts of the prompt", `course lines 52, of which marked summer 41`; Student part of s119-k3); `figures/llm_prompt_s102-k3.txt` (lines 69, 83-93) and `figures/llm_prompt_s119-k3_student.txt`; request form: `planner/solvers/llm/transport.py` (`LlamaServerTransport.complete`, `SAMPLING` comment: model card); seed: `evaluation/solver_vs_llm/llm_trials.py` (`seed_of`); context: `evaluation/solver_vs_llm/colab/export.py` (`CTX_PER_SLOT`, server cell `-c PARALLEL * CTX_PER_SLOT`); prompt wording: `planner/solvers/llm/prompt.py` (`TEMPLATE`, `V2_CHANGES`); answer quote of s102-k3: `heldout.score.md` claim reason |
| LLM held-out results (Colab run 2026-12-12, partial, scored 2026-12-13): 29 of 130 trials; 9 low, 11 medium, 9 high; 12 summer, 17 no summer; 0 infeasible cases, 0 repeats; Table "LLM held-out" (per group: trials, stopped, valid with Wilson interval, false claims with Wilson interval); 0 of 29 valid [0.00, 0.12], 0 reference-optimal; 15 of 29 false claims [0.34, 0.69]; 12 invalid plans with 1-23 messages; 1 schema error (s180-k3); 1 token limit (s057-k1, 16 384); 28 of 29 stopped; violation categories: offering 9, milestone 7, degree 5, elective 5, free 5, group_max 4 of 12 plans; 0 alarms; 15 of 15 claim reasons cite summers, s102-k3 quoted; 3 summer-student claims on summer credit capacity; by summer 12 of 17 [0.47, 0.87] vs 3 of 12 [0.09, 0.53]; by tier 5/9, 6/11, 4/9; tokens 1 554-16 384, median 10 120; seconds 78-816, median 465, total 13 046 | report | `python -m evaluation.solver_vs_llm.score_llm results/llm/heldout.jsonl` -> `results/llm/heldout.score.md` (stdout): aggregate table rows `feasible, primary`, `tier low/medium/high`, `summer user True/False` (`completed`, `valid`, `reference_optimal`, `false_claim` with `[95% Wilson]`); `infeasible` row 0/0 and `Repeats: samples_per_case 1, cases 0`; `Trials scored: 29. Alarms: 0.`; `Violation categories (primary)`; `Median completion tokens 10120, median seconds 464.863, total seconds 13045.8`; per-trial table (`Tier`, `Summer`, `Outcome`, `Tokens`, `Seconds`, `Violations`, `Claim reason`) for ranges, outcome counts and claim reasons; trial order: `colab/bundle/run_bundle.py` (prompts in file order) |
| Section 5.2, limitations of the benchmark (2026-12-16): 127 instances; 2 pairs open after 300 s; four runs, 4 cores; seed spread median 0.03 s (ASP), 1.51 s (CP-SAT), max 6.92 and 51.94 s; CP-SAT unproven runs end -0.5 to +5.9 s around the limit; ASP within +0.2 s; 0 contradictions; 3 of 10 F drafts not checkable | report | `benchmark.md`: "Timing noise", "Open in both solvers after 300 s", "Contradictions", Table 4 (check) and the error messages of F04, F08, F10 in the modes table |
| Table "All goals" and the bullets (2026-12-16): per-variant counts; 22 previous-plan instances; 24 both proven, all equal; 45, 45; 0 gaps, 0 mismatches; 6 runs on 2 instances (A05, A07) without a plan; 43 planner better, 33 first on S11; 30 of 118, 0.23 s, 19; 69 | report | `python -m evaluation.solver_comparison.all_goals run` then `report` -> `all_goals.md` (variant table, instance table, "Derived figures (part 1)") |
| pin check: no run to check (2026-12-16) | report | `python -m evaluation.solver_comparison.all_goals pin` -> `all_goals_pins.md` |
| part 2 (2026-12-16): 10 or 12 goals; 3 of 24 both proven, equal; legacy proves 6 of the other 21, planner 0; better 15, equal 5, worse 1 (A27-s169-k3, LO 109 vs 106) | report | `all_goals.md`, "Derived figures (part 2)" and its instance table |
| test set: rebuilt 2026-12-16; 1 267 states; 120, 118, 2; 60 (20 per tier), 10, 10 (4, 3, 3), all UNSAT; 70 cases: CP-SAT proves 69 (median 0.87 s), ASP 32; 31 both, agree; 1 differs (s180-k3: last term 10 against 6); no invalid plan; median 6 135 characters; 22 records | report | `python docs/latex/figures.py` -> `figures/numbers.md`, "Test set (frozen)"; `frozen/review.md` |
| random surplus check: 60 instances, five engines, all equal to brute force | report | `python -m pytest planner/tests/test_surplus.py -q` (`test_engines_match_brute_force`, seeds 0-59) |
| preflight (2026-12-16): 80 cases, none failed, 10 infeasible proven again by both; one difference, s180-k3: CP-SAT (0, 10, 97) -> (0, 12, 97), unproven | report | `python -m evaluation.solver_vs_llm.preflight` -> `preflight/preflight.json` `summary` ("failed": 0, "with_notes": 1) and stdout |
| Section "Design Decisions on Electives and Failures" (2026-12-16): planner side from `planner/model/allocation.py`, `surplus.py`, `normalize.py` (placeholders), `report.py` (`corequisite` warning; none for milestones), `planner.lp` O5; web side from `Frontend/src/pages/recommendations/{SemesterBoard,FreeCoursePicker}.tsx` of branch `feature/asp-planner`, commit 477c0dd | code | read, no command |
| box at the start of the cohort section, condition A under the new rule (2026-12-16): solver minus official -2.985 main semesters, -8.684585 M VND, -0.180855 expected failed credits, first-attempt GPA +0.00875 [-0.00074, 0.01824] | report | `python -m evaluation.plan_quality.run --pool main --steps 4` -> `results/main/solver-asp_opt/summary.json`, `full.paired.solver_minus_official` |
| cohort (condition A): 200 plans legal, complete, every first solve stopped at 60 s; 6 flagged, (1, 8, 0) -> (0, 8, 0) at 240 s, kept, 194 unchanged; Table "Cohort"; paired differences (-2.98, -7.26, -0.36, -0.26, +5.23, -0.32, 2.60, 3.39) | report | `results/main/solver-asp_opt/report.md` (tables, "Plans the validator accepts", "Solver status"); `figures/numbers.md`, "re-solve (step 3r)" |
| first-attempt GPA +0.018 [0.009, 0.027] | report | `figures/numbers.md`, "Paired differences" |
| graduation semesters 4 (46), 5 (105), 6 (49); records 7-12; loads median 24, 78 %, no term above 25 after the re-solve; 101 opted-in plans with 2 summers of 9 to 12, 99 with none | report | `figures/numbers.md`, "Graduation semester", "Solver plan loads" |
| break-even: 0.360; 0.0058 [0.0044, 0.0072]; 0.038 [0.028, 0.047]; bound 3.33, every resample | report | `figures/numbers.md`, "Break-even scans" (from `breakeven.json`) |
| 25-credit term costs about 0.04 points | text | $7\times0.0058=0.041$ |
| realism: 37 of 39 loads within the band (22 in semester 6, 19 in 7); 115 scores, mean 8.33, no failure; 8 038, 6.56, 7.3 % | report | `figures/numbers.md` "Realism"; `anchors.md` |
| speed summary: 46 of 47 | report | `planner_edits.md` |
| conditions paragraph: same time rule for A, B, C; C on pool `main-nosummer`; S2 in the planner's own objective | text, code | `evaluation/plan_quality/solve.py` (`resolve_pass`, `RESOLVE_GOALS`), `config.toml` `resolve_time_limit = 240` |
| Section "Conditions B and C": 200 valid, complete, proven in B and C; first pass proven 194 (B), 193 (C); 6 and 7 re-solved, S2 6 or 9 -> 0, same S1, proven | report | `figures/numbers.md`, "Conditions A, B and C" (first pass stopped by, final statuses, re-solve) |
| Table "Conditions" (means, CIs, paired differences, break-even) | report | `figures/numbers.md`, "Conditions A, B and C"; B and C break-even also in each `report.md`, "Step 5" |
| C graduation 7: 105, 8: 85, 9: 10 | report | `figures/numbers.md`, "solver graduation semester" of condition C |
| about 15 times (0.083/0.0058 = 14.3, 0.093/0.0058 = 16.0); A median main semester 24 credits | text, report | ratio; `figures/numbers.md`, "Solver plan loads (condition A)" |
| Figure "Conditions" | report | `figures/cohort_conditions.pdf`, `figures/cohort_conditions_paired.pdf` (`python docs/latex/figures.py`) |
| Section 5.3, what the results show (former discussion item 4): 0.78, 0.47, 4 to 7 M VND, about 0.4, below about 0.09 (B, C), 0.006 (A) | report | Table "Conditions" |

## Section 5 (Discussion, Limitations and Future Work)

Section 5.2, what the results show ("Speed is about proofs", 2026-12-11):

| Number in the text | Kind | Source |
|---|---|---|
| CP-SAT 35, optimized 17; 36 of 36 runs | report | `versus_cpsat.md` Summary; 36 = 12 instances CP-SAT does not prove x 3 seeds |
| Section 5.1 limitations: at most five courses and eight terms; 23 errors | input, report | `evaluation/constraint_cases/cases/*/*.toml`; `constraint_cases/results/mutation.md` (23 mutants) |
| Section 5.2 limitations of the ablation study: old run 2026-12-04, 7 instances, 5 640 runs, about 12 h | report | as Section 4.3.1 (`ablation.md`; 5 640 = 47 x 20 x 2 x 3, estimate of 12 h from the ablation header note above) |
| Section 5.1: all 191 rows pass on all three solvers (run of 2026-12-16) | report | `constraint_cases/results/report.md`: "Rows with a failure on any solver: 0", "Every solver" table 191/191 (as the Section 4 results row); replaced the historical 160-row sentence 2026-12-13 |
| Section 5.2 limitations of the LLM trials: five development answers, 29 of 130 held-out trials, infeasible cases and repeats not run; 15 of 15 held-out claims cite summers, 12 of them from 17 no-summer students; 15 of 29 | report | `python -m evaluation.solver_vs_llm.score_llm results/llm/pilot.jsonl` (`Trials scored: 5`); `score_llm results/llm/heldout.jsonl` (as the held-out results row) |
| Section 5.2, what the results show: LLM 0 of 29 valid, interval up to 0.12; 15 false claims; 12 plans, none valid | report | `heldout.score.md` (as the held-out results row) |
| Section 5.3 limitations: five real records | report | `anchors.md` (as in Appendix A) |
| Section 5.4 future work: complete the held-out run; 10 infeasible cases, 60 repeat answers | code | `evaluation/solver_vs_llm/llm_trials.py` (`trials`, `REPEATS_PER_TIER`) |
| Section 5.2, what the results show: benchmark 0.21-0.34 s vs 1.2-6.4 s; 46 to 47 of 47; no further ASP proof in the rerun; no contradiction | report | `solver_comparison/results/benchmark.md` (as the benchmark results row of Section 4) |
| Section 5, the branch solver: 184 rows; 564 equal runs; 276 vs 270, 230 vs 260; proves the 2 pairs open in both other solvers | report | as the branch-solver rows of Section 4 |


**Removed 2026-12-11 (user):** every measurement from runs before the new instance set: F1's 9 to 3, the explain-mode timings of F2, F3, F5 and Table "Explain" (KHMT student), the S8-bound timing, "all 141 runs", and the Explain Speed evaluation subsection. The ablation stays, labelled old run.

## Repair and explanation (Section 3.4 method; Q1: Section 4.2.3; Q2: Section 4.3.3; Section 5)

Added 2026-12-13, rerun 2026-12-16. Source: `python -m evaluation.solver_comparison.explain_compare report` -> `explain_compare.md`.

**Split 2026-12-17.** The small cases are in Q1 (`python -m evaluation.mode_cases.run_cases` -> `mode_cases/results/report.md`), family C in Q2. The goal-agreement check moved to Q1 (Section 4.2.2); check mode on family F is in the solver benchmark (4.3.2); the test set is in the LLM comparison (4.3.4).

| Number in the text | Kind | Source |
|---|---|---|
| 30 s per CP-SAT call; first three unopened summers; three groups of school constraints | code | `planner/cli.py`: `--time-limit` default 30.0, `summers[:3]` in `_knobs`, `_blocking_rules` |
| 3 answers per mode, 60 s per mode, 5 s per explain check; 4 inputs at a time | code | `explain_compare.py`: `K`, `MODE_LIMIT`, `CHECK_LIMIT`, `WORKERS` |
| 20 inputs of family C | report | `explain_compare.md`, table "Family C" |
| Q1, small cases (2026-12-17): 21 cases, 18 repair and explain, 15 without a plan; Table "Q1 modes" 15 of 15 each; 18 fixes; rule named in 3; neither in 2; 11 of 13 repairs covered; misses 07 and 09 | report | `mode_cases/results/report.md`, "Repair and explain" table and the lines below it |
| 6 rows of the constraint cases without a plan, both CP-SAT solvers | test | `python -m pytest evaluation/tests/test_modes_repair_explain.py -k constraint_cases -q` (12 passed = 6 rows x 2 solvers) |
| heuristic on the branch solver, family C (2026-12-17): same fixes on 20 of 20; 16 of 24; no rule group; 2 to 16 calls; median 9.5 s, max 107.8 s | report | `python -m evaluation.solver_comparison.explain_compare run-branch`, then `report` -> `explain_compare.md`, last section |
| Table "explain-c": 4/4/8/8 causes; heuristic 4/4/4/4 = 16 of 24; ASP 0 (no family)/1/8/8 = 17 of 20 | report | `explain_compare.md`, "Causes named, by cause" and Totals line |
| ASP repair on 1 input; complete on 10, 9 with no repair; 10 at the limit; 7 of the 8 pin and load inputs at the limit | report | `explain_compare.md`, Totals line; per-input column "ASP complete" (C05, C07, C08, C13-C16 False) |
| heuristic: fix on 16; 2 to 16 calls; median 6.7 s, max 127.0 s; ASP median 61.4 s, max 81.9 s; fallback named no group on any input | report | `explain_compare.md`, Totals and Median lines; column "CP-SAT blocking" all 0 |

