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

**No source since 2026-12-09: the partial-record test set's frozen data was deleted.** `evaluation/partial_record_testset` is now `evaluation/solver_vs_llm` (paths below were renamed); its `frozen/`, `history/`, `pilot/` and `results/` no longer exist, so every row citing `frozen/testset.json`, `review.md` or `solver_vs_llm.report` has no source until `solver_vs_llm.build` reruns; main.tex marks those sections.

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
| `python -m profiling.facts` | `profiling/reports/hcmut/facts.md` | seconds |
| `python docs/latex/examples.py` | stdout | seconds |
| `python -m synthetic.run --pool main --n 200 --seed 1 --workers 4` | `synthetic/data/main/` (pool `main`) | ~1 min |
| `python -m synthetic.summary --pool main` | `synthetic/data/main/summary.md` | seconds |
| `python -m synthetic.anchors --pool main` | `synthetic/data/main/anchors.md` | seconds |
| `python -m synthetic.checks pool --pool main` | stdout | ~10 min |
| `python -m synthetic.checks predictive --n 2000` | stdout | ~1 min |
| `python -m synthetic.recovery --n 500 --seed 1` | stdout | ~2 min |
| `python -m synthetic.show 97` (`--latex` for the table) | stdout | seconds |
| `python -m synthetic.run --pool sens-free --n 1000 --seed 2 --workers 4 --per-student-params`, then `python -m synthetic.sensitivity global --name free --pool sens-free`, `seeds --name free --n 300 --seeds 1-10`, `oat --name free --n 300 --seeds 1-3`, `report --name free` | `synthetic/data/analysis/free/` (`report.md`, `global.csv`, `seeds.csv`, `oat.csv`, `runs.csv`) | ~50 min |
| `python -m evaluation.plan_quality.run --pool main --workers 4` | `evaluation/results/main/solver-asp_opt/report.md` | ~5 min |
| `python -m evaluation.plan_quality.run --pool sens-free --workers 4` | `evaluation/results/sens-free/solver-asp_opt/report.md` | ~10 min |
| `python -m evaluation.benchmark.describe` | stdout | seconds |
| `python -m evaluation.constraint_cases.run_cases` | `evaluation/constraint_cases/results/report.md` | ~5 min |
| `python -m evaluation.constraint_cases.mutation` | `evaluation/constraint_cases/results/mutation.md` | ~20 min |
| `python -m evaluation.asp_speed_study.version_grid` | `evaluation/asp_speed_study/results/version_grid.md` | ~10 min |
| `python -m evaluation.asp_speed_study.ablation run`, `report` | `evaluation/asp_speed_study/results/ablation.md` | ~1 h |
| `python -m evaluation.asp_speed_study.planner_edits run`, `report`; `planner_edits s8` | `results/planner_edits.md`, `results/planner_edits_s8.md` | ~8 min, ~5 min |
| `python -m evaluation.asp_speed_study.explain_speed` | `results/explain_speed.md` | ~2 min |
| `python -m evaluation.asp_speed_study.explain_edits run`, `report` | `results/explain_edits.md` | ~15 min |
| `python -m evaluation.solver_comparison.versus_cpsat run`, `report` | `evaluation/solver_comparison/results/versus_cpsat.md` | ~45 min |
| `python -m evaluation.solver_comparison.all_goals run`, `report`, `pin` | `results/all_goals.md`, `results/all_goals_pins.md` | ~40 min |
| `python -m evaluation.solver_vs_llm.report` | `evaluation/solver_vs_llm/results/report.md` | ~10 s |
| `python -m pytest instances planner evaluation synthetic profiling -q` | stdout | ~2 min |

The timing commands (`ablation`, `versus_cpsat`, `all_goals`, `planner_edits`, `explain_speed`,
`explain_edits`) were run with no other job on the machine, except the parallel processes each sets itself.

---

## Document information, Section 1 (The Pipeline Folder)

| Number in the text | Kind | Source |
|---|---|---|
| Report version 3.0, latest update 4 December 2026 | text | document metadata |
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
| KHMT: 96 entries, 84 every type, 6 restricted (CO3129, CO3153: 2; CO3133, CO3135: 2/3; SA4001: 1; CO3335: 1/2), 6 assumed (CO3131, CO3139, CO3151 + 3 of H16); 10 projects never in summer | input | `offerings.md`, "Offering input of CS-2023-KHMT" |

## Section 4 (Planning as a CSP)

| Number in the text | Kind | Source |
|---|---|---|
| 9 of the 91 modules have prerequisites, 1 a corequisite, 1 a prior course | input | `facts.md`: "Modules with a relation of each type" |
| 91 modules, at most 18 semesters | input | `facts.md` |
| at most $91\cdot18$ variables $x$, 101 variables $y$ | input | `facts.md`: "Matrix size", "Elective (course, group) pairs ... 101" |
| $|C_{b_{3,2}}|=1$, $n\le 18$ | input | as in Section 3 |
| $15+9=24$; every course of $b_{3,4}$ has 3 credits; total 128 | input | `facts.md`: elective groups and the sum of the lower bounds |
| objective ranks 1-6; $L_i<11$ | text, input | rank numbers; 11 = `min_main_load` (`facts.md`) |
| expected grade $\ge 4.00$, shortfall below 2.50 | input | `facts.md`: pass mark, graduation GPA |
| Example: two explanations, two repairs (mode case 9) | input, report | `evaluation/mode_cases/cases/09-two-independent-conflicts.toml`; checked for the planner and the reference by `python -m pytest evaluation/tests/test_modes_cases.py` |
| $k$ one to three | text | a design choice, not a measurement |

## Section 5 (Encoding in ASP), up to "Making the Encoding Fast"

| Number in the text | Kind | Source |
|---|---|---|
| tuition in thousandths of a million VND | input | `instances/hcmut/policy/tuition.json`: `"precision": 3` |
| soft credit targets remain requests; they never raise explicit student hard caps | code | `planner/model/facts.py`, `planner/solvers/asp_opt/adapter.py`, `planner/solvers/cpsat.py` |
| priorities `1@20`, `1@21` in the listing | code | `planner/solvers/asp_opt/planner.lp` |

## Section 5.4.1 (Ablation)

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

## Section 5.4.2 (The Optimized Encoding)

| Number in the text | Kind | Source |
|---|---|---|
| Table "Ingredients": every cell; 47 instances, three seeds, 30 s | report | `versus_cpsat.md`, "Summary" (rows `optimized ...`) |
| LB + sym removed: all three runs of KHMT and one run of a student at enrollment | report | `versus_cpsat.md`, "By instance group" (at enrollment 14/15, realistic tier 18/21) and `versus_cpsat_runs.json` |
| without O6: three students (two cut after 3 terms, one after 5) in every seed, 9 runs | report | `versus_cpsat.md`, "By instance group" (early 39/45, late 57/60) |

## Section 5.4.3 (From the Optimized Encoding to the Planner)

| Number in the text | Kind | Source |
|---|---|---|
| F1: 3 of 47 not proven, 9 to 3 unproven runs, 0.07-0.08 s, ratio 1.00, S1 = 6 | report | `planner_edits.md`, sections "Current planner" and "-F1" |
| F2: the stalling check (no answer in 20 s without F2, UNSAT in 0.01 s with it); two explanations not found in 300 s without F2 and F3, 256 s with F2 alone | report | `explain_edits.md`, "Switches and the stalling check" and rows `-F2-F3 none 2`, `-F3 none 2` |
| F3: 315 to 219 switches; two explanations 122 s instead of 256 s, 439 instead of 631 solves | report | `explain_edits.md`, switches table and rows `-F3 none 2`, `current none 2` |
| F5: 5 s per check, 60 s per call | code | `planner/solvers/asp_opt/driver.py`, `explanations(... check_limit=5.0, time_limit=60.0)` |
| F5: longest check 117 s; three explanations 136 s, 129 s in one check; with the limits 8.2 s and 24.3 s | report | `explain_edits.md`, rows `current none 2`, `current none 3`; with the limits `explain_speed.md` |
| QuickXplain | text | no number; the code is no longer in the planner (`docs/ASP-SPEED-FIXES.md`) |
| Table "Explain": time, solves, timeouts, re-verification for $k=1,2,3,5$; 219 switches; the caption's 122 s, 136 s, 300 s | report | `explain_speed.md`; caption: `explain_edits.md` |
| S6 guard: no proof changes, 0.08 against 0.15 s | report | `planner_edits.md`, section "-S6guard" |
| S8 bound: every realistic run proven with and without it, same values; KHMT 1.02 s to 0.14 s | report | `planner_edits_s8.md` |
| 46 of the 47 instances in every seed, median 0.06 s | report | `planner_edits.md`, "Current planner" |
| Speed with every goal: 57 of 105, median 0.08 s, CP-SAT 83, 35 runs, 28, 1; part 2: 11 of 21 vs 13 | report | `all_goals.md`, "Derived figures (part 1)" and "(part 2)" |
| three attempts at further bounds for S8 | text | the three attempts are listed in the sentence |

## Section 6 (Synthetic Data)

| Number in the text | Kind | Source |
|---|---|---|
| five real per-term records; "five records cannot estimate a rate" | input | `docs/REAL-STUDENT-RECORD.md`; `anchors.md` header "against 5 real records" |
| improvement retakes in three real records | report | `anchors.md`, "Improvement retakes": "3 of 5" |
| Table "Steps": step numbers | text | |
| Table "Traits": N(0,1); five specializations; max ~ N(18, 1.5) clipped to [14, 22], band of 3; p_summer 0.5; summer load 2..6; 1-3 interests; sigma_rank 1; English 0.5 / 0.5, after semester 1..8 | input | `synthetic/config.toml`, `[population]` and `[agent]` |
| score model: mu 6.3, alpha 1.2, sigma_b 0.5, sigma 1.2, beta_y 0, beta_r 0.5, rounding 0.1 | input | `config.toml`, `[grades]` |
| pass marks 4.0 and 5.5 | code | `synthetic/grades.py`: `PASS_SCORE`, `GRADUATION_PASS_SCORE` |
| mu_proj 8.0 | input | `config.toml`, `project_mu` |
| internship fails about 7 % of all students | report | `summary.md`: "Model: a first attempt at the internship fails for 7.0%" |
| 2.3 % of the 899 first attempts at project courses fail | report | `summary.md`: "Project courses" |
| semester 1: CO1005, CO1023, MT1003, PH1003 (14 credits), with LA1003 16 | input | `facts.md`: "Required courses of semester 1" (PE1003 has 0 credits) |
| SP1031 -> SP1033 -> SP1035 -> SP1039 -> SP1037 | input | `facts.md`: "Recommended relations" |
| p_drop 0.05, p_shock 0.25, reference risk 0.15, 11 credits | input | `config.toml` `[agent]`; 11 = `min_main_load` (`facts.md`) |
| drops 32.6 %, 4.7 %, 0.2 % by ability tercile | report | `summary.md`: "All studied main semesters with a dropped course" |
| attrition: 50 %, 24 credits, 0.8 / 1.0, 1.2 / 1.4 / 1.6 / 1.8, 33 credits per year, 11 credits, more than 2, 12 main semesters | input | `facts.md`: "Regulation", "Warning" |
| internship in semester 6 at the earliest; semester 8 | input | `facts.md`: "Graduation courses ... CO3335 internship 6" (typical term in `curriculum.json`); semester 8 is the official plan's length (`synthetic/AGENT-MODEL.md`, agent rule) |
| English 1 to 4, 2 credits each | input | `facts.md`: group $a_4$ (4 courses, 8 credits) |
| Table "Example student" and the paragraph on student 97 (theta -0.64, ASE, 15-18, 5 credits, interest, transfers, 4 failed attempts, 8 main semesters, 2 summers, 128 credits, CPA 2.08, 116.1 M VND) | report | `python -m synthetic.show 97` (table: `--latex`) |
| R3-s097-cut2: 14 courses passed up to term 232 | report | `evaluation/benchmark/synthetic.json`, case `R3-s097-cut2`; checked by `synthetic/tests/test_show.py` |
| 71 tests in `synthetic/tests` | report | `python -m pytest synthetic/tests --collect-only -q` |
| pool checks on 200 students, seed 1 | report | `python -m synthetic.checks pool --pool main`: no record or CRN problems, reproducible |
| prior predictive check: 2 000 students, 10th percentile 5.72 against 5.8 | report | `python -m synthetic.checks predictive --n 2000` (`course_mean_p10`); target `config.toml` `[targets] course_mean` |
| recovery: 500 students, 21 747 attempts, 1.20, 1.17, 0.53, 0.036, 0.57 against 0.60, 6.38, 3.0 % | report | `python -m synthetic.recovery --n 500 --seed 1` (`estimate`, `realized`) |
| pool paragraph: 159 / 41 (40, 1), 10 suspensions, 7-12 semesters (55, 67, 18, 11, 5, 3), 61 %, 28 %, 91 %, 32 %, 39 / 100 / 100 %, 7.2 %, 30.5 %, 14.1 %, 101 users, 2.16 summers, 1-6 credits, 6 of 185, 104 credits, 119 / 96 | report | `summary.md` |
| anchors: 30 courses, 78 %, gaps SP1007 1.8 and CO2013 1.4, CO2001 / CO2017 earlier, CO2007 / CO2011 later; loads 15-18 against 13-22; 14 credits in four records, 16 in the fifth (with LA1007); 104 of 200 with 16 credits; real records end after 8 main semesters (four) and 7 (one); 91 % and 28 % | report | `anchors.md` (first attempts, "Credits registered per main semester", "Duration"); semester-1 courses of record 5 in `docs/REAL-STUDENT-RECORD.md`, term 231; 104 = 200 - 96, 91 % (theta >= 0) and 28 % from `summary.md` |
| Sensitivity: 14 parameters and their ranges (Table "Parameters") | input | `config.toml` (`base`, `low`, `high`) |
| 10 seeds x 300; 84 runs + 3; 1 000 students, seed 2; 500 bootstrap resamples | input, code | the commands above; `--boot` default 500 in `synthetic/sensitivity.py` |
| seed variability 0.82-0.88, 0.57-0.67; Table "Seeds" | report | `free/report.md`, "Seed variability" |
| binomial sd 0.021 at 0.84 with 300 students | text | $\sqrt{0.84\cdot0.16/300}=0.0212$ |
| Table "OAT", bold cells, the sign remark | report | `free/report.md`, "One parameter at a time" (`high_minus_low`, `hl_over_2sd` > 1, `hl_min`/`hl_max`) |
| Table "Global", R^2, n = 790; SRC 0.59, -0.72, 0.19, -0.31, -0.30, 0.09, 0.23, -0.63, 0.28; the left-out parameters below 0.06; the rank regression and its exception | report | `free/global.csv` (full precision; `report.md` shows 3 decimals) |
| solver part: semester 6; SRC 0.65, R^2 0.45, others below 0.09; Table "Solver part" | report | `sens-free/solver-asp_opt/report.md`, "Step 5" and its year-effect table |
| findings: 0.06, +0.33, -1.2, -10.9, 0.06, -2.3, +0.7 | report | the same tables |

## Section 7 (Evaluation)

| Number in the text | Kind | Source |
|---|---|---|
| Table "Methods": 114 cases, 160 rows; 10 mode cases; 7; 47; 21 x 5; 80 cases; 200 students | report | `constraint_cases/results/report.md` header; `evaluation/mode_cases/cases/` (10 files); `ablation.md`; `versus_cpsat.md`; `all_goals.md`; `solver_vs_llm/results/report.md` (60 + 10 + 10) |
| at most five courses, eight terms per case | input | `evaluation/constraint_cases/cases/*/*.toml` |
| benchmark: 7 + 40 instances, 5 per k, 57 candidates, 200 students seed 2026, 8 per k, 64 kept, 45 cases (5, 14, 13, 6, 7; 17, 6, 22) | report | `python -m evaluation.benchmark.describe` (frozen summary) |
| core comparison: 47, 30 s, three seeds | report | `versus_cpsat.md` header |
| all goals: 21 instances, five variants, 10 s, 20 s | report | `all_goals.md` header |
| explain speed: k = 1, 2, 3, 5; 5 s and 60 s; 60 s checks | code | `explain_speed.py` (`KS`, `VERIFY_LIMIT`), `driver.py` defaults |
| test set: six factors, 14 and 25 credits, 120 combinations, 12 greedy, tiers 0-7 / 8-15 / 16-29, 20 + 10, 10 infeasible, 30 s | report | `solver_vs_llm/results/report.md`; `build.py` (`LOAD_CREDITS`) |
| cohort: 2 000 resamples, 95 % | input | `evaluation/plan_quality/config.toml` |

## Section 8 (Evaluation Results)

| Number in the text | Kind | Source |
|---|---|---|
| 160 rows pass on three solvers | report | `constraint_cases/results/report.md`: "Rows with a failure on any solver: 0" (2026-12-08) |
| 27 versions, one row fails, on the 7 versions with `grad` | report | `version_grid.md`, "Every solver" |
| mutation check (run on the 149 rows of the suite then): 20 mutants, 16, 14, 30, 29, 1-30, one case, five elective cases, four differences, eight request rules, one or two rows | report | `constraint_cases/results/mutation.md` |
| validator gaps (frozen terms, assumed failures, condition courses, summer offering) | text | listed in the sentence |
| ten mode cases; three errors found by the mode tests | text | the ten cases and the three errors are listed in Sections 7.3 and 8.1 |
| 730 tests (2026-12-05), 608 in `planner/tests` and `evaluation/tests` | report | `pytest ... --collect-only -q` for both sets |
| Table "Versus" and the paragraph after it (46 of 47, 0.03 against 0.02 s, 0.5-27.5, median 5.8, 0.9-2.9 s, 0.10-0.14 s, 2.9 s, 9.2k atoms, 36, 12, 38, 2.8 s, 11 instances) | report | `versus_cpsat.md`, "Summary" and "Derived figures" |
| threats: 64 candidates, none dropped; four runs; seed spread 0.05 s, median 0.01 s | report | `describe` (frozen summary); `versus_cpsat.md` header and "Derived figures" |
| Table "All goals" and the bullets (48, 37, 11, 10, 1, 22, 15, 7, 9 of 21, 7 of 21, 12 runs within 0.12 s, 4 at 10 s, 2 runs, S10) | report | `all_goals.md`, variant table and "Derived figures (part 1)" |
| pin check of the 2 runs | report | `all_goals_pins.md` |
| part 2: 11 of 21, 10 to 14 goals, 10, 2, 8, 2 | report | `all_goals.md`, "Derived figures (part 2)"; the goal counts are the lengths of the orders in its part-2 table |
| test set: built 2026-12-03; 1 261 states; 120, 99, 21, 19, 2; 60 (20 per tier), 10, 10; every pair covered; 7.0 s; 0.06-0.12 s; 4.7 s; about 3 500 characters; 51 % and 36 % of 70; 22 records | report | `python -m evaluation.solver_vs_llm.report` |
| cohort: 200 plans proven and accepted; Table "Cohort"; paired differences; 124 credits, 6 semesters, 0.43 summers | report | `results/main/solver-asp_opt/report.md` (tables, "Plans the validator accepts", "Solver status") |
| speed summary: 46 of 47 | report | `planner_edits.md` |
