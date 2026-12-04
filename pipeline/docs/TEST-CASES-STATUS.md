# Test cases and synthetic analysis: status and to-do (2026-12-02, updated 2026-12-03)

Where the project stands against `test-case-construction-plan.md` (a suggestion, not an
instruction), which commands are still to run, and a checklist. Nothing here has been started
beyond what is marked done.

## 1. Against the test-case construction plan

### Part A: hand-made cases

**A1. Constraint unit cases: done (2026-12-02).** The case suite `evaluation/constraint_cases/cases/`
has 100 hand-made cases (144 rows with the re-solves): every hard constraint of
`docs/CONSTRAINTS.md` has a plan that breaks only it (rejected) and a plan that satisfies it
(accepted), and most have a solve case whose answer depends on it (`cases/PLAN.md`, table "Coverage
by constraint"). H6 (prior relation) has no case on purpose: `normalize` turns it into a
prerequisite, so the prerequisite cases cover it, and later cohorts no longer use it.

- **Checker:** a rejected case names the rule it breaks (`violates`); the validator must report
  that rule and no other (`constraint_cases/case_input.RULE_PATTERNS`).
- **Solvers:** every case runs on CP-SAT (`evaluation/tests/test_cases_cpsat.py`, 144 tests) and on
  the 27 ASP versions (`python -m evaluation.asp_speed_study.version_grid`). A version that lacks a rule is
  `n/a` on its cases: old 136 of 144 rows apply, new 128, optimized 144. All pass except
  `pins/02-pin-of-passed-course-is-retake` on the 7 patched versions with the `grad` patch: it ends
  the plan at the term the degree is complete, so a retake requested after it has no place (the
  same bug engine.lp had and fixed; open, 2026-12-02).
- **The optimized encoding covers every constraint** (all but H6): added the student's minimum for a
  term, the internship's summer exception, frozen terms, assumed failures and courses
  reported as offered (then `planner/solvers/asp_opt/optimized.lp`, now
  `evaluation/asp_speed_study/versions/optimized.lp`; request facts from `engines.study_facts`).
  Since 2026-12-03 the production encoding is `planner/solvers/asp_opt/planner.lp` (all modes,
  own adapter); it passes every case row, the check rows in check mode. Each new rule was broken on purpose (8 mutants kept; the 3 absolute-pin mutants went with the
  rule on 2026-12-02): each fails a case.
  The 47 benchmark instances still solve to CP-SAT's optimum (at most 0.08 s engine time).
- **Validator gaps found and fixed:** frozen terms, assumed failures, condition courses,
  courses reported as offered in a summer. (The `allow_conditions` flag for synthetic records is
  gone since 2026-12-03: the generator no longer registers PE and military classes.)
- **Not changed (decision for you):** CP-SAT lets a student's locked course into a skipped term
  (`cpsat.py`); the validator and the ASP engines keep a skipped term empty, as `docs/CONSTRAINTS.md`
  HS says. The CP-SAT check test fixes plans without locks in skipped and frozen terms, so it does
  not exercise this.

**A2. Anchor students: used as the anchor check, never as generator input (2026-12-03).** The
generator does not read them (user, 2026-12-03; a morning version did, which made the check
circular). `synthetic/anchors.py` compares a pool with them, writing `data/<pool>/anchors.md`. On pool
`main`, 77% of first attempts fall within the records' range (30 courses), loads are 15-18 against
13-19, and 61% graduate within 8 semesters, 28% within 7. They are also the worked examples for the
few-shot ablation, never a scored case. `docs/REAL-STUDENT-RECORD.md`
has 4 per-term records of real HCMUT CS K23 students (the author and peers, with permission):
1 "normal" (graduates in semester 8), 2 "high GPA with improvement retakes", 3 "graduates one
semester early via summers", 4 "failed courses". Students 1-2 have grades; 3-4 pass/fail only.
`docs/DB-STUDENT-RECORDS.md` adds 4 real myBK exports (by curriculum block, no terms): 106-118 of
128 credits and GPA 3.0-3.6 at semester 261. Not yet done: encoding the 4 records as student
instances and running them through the validator.

What the records show against the generator (read 2026-12-03, checked against `curriculum.json`;
4 students from one circle of peers, all on track, so they test behaviours, not rates):

Table updated 2026-12-03 (afternoon) for the plan-free agent:

| Observation in the records | Generator now | Gap |
|---|---|---|
| Semester 1 identical for all 4 (CO1005, CO1023, PH1003, MT1003): the university sets it | Fixed set; English 1 added when the English requirement is not met at entrance (14 or 16 credits) | Closed |
| Summers used for new courses: student 3 takes SP1031+SP1007 (233), SP1037 (243) | Summer users (50%) take failed and ranked courses within 2-6 credits | Implemented |
| Improvement retakes of passed courses: student 2 (CO1027, CO2017, CO3117), student 4 (MT1007 in summer, CO2003) | Not generated (user, 2026-12-03: dropped after a pilot gave ~7 per student); highest grade counts | Out of scope |
| Consistent departures from the recommended term: SP1007 (rec. 8) in semester 4 for all 4; CH1003 (rec. 5) in semester 2-4 for all 4; MT2013 (rec. 4) in 3 for 3 of 4; CO2001, CO2013, CO3001 earlier | No plan: the agent ranks the legal courses; "recommended" relations act as prerequisites; no SP course in semester 2 | Emerges: SP1007 median semester 3, CH1003 3; 77% of first attempts in range |
| Free electives are real courses: GE1013 (4 cr, 3 students), CH4079, GE2035, IM1019, IM1021; none is in `curriculum.json` | Placeholders `ELECTIVE_j` | Accepted (user, 2026-12-03) |
| English 1-4 transferred at entrance for all 4 | `english_at_entry` = 0.5 | Biased sample; no estimate |
| Condition items recorded as exempted (ENG_GC, ENG_GE_2, CCGDTC, SA4001), PE/military not listed by term | Never registered: graduation requirements, not courses to plan (fixed 2026-12-03) | Closed |
| Internship registered in semester 6, done in summer 253 (3 of 4); student 3 does it within 252 | Semester 6, summer after it empty | Fits |
| All graduate in 8 main semesters, student 3 in 7; final semester 10-13 credits | 61% within 8 (91% of θ ≥ 0), 28% within 7 (pool `main`); light final semester exempt | Fits for θ ≥ 0 (sample is selective) |
| Main-semester loads 13-19 credits, per-student maximum 18-19 | Preferred max ~ N(18, 1.5) | Fits |
| Failed course retaken next main semester (MT1003) or in summer (CO1027) | Failed courses ranked first, in main semesters and summers | Fits |

Record errors fixed 2026-12-03: student 4 MT1003 in 232 is 4 credits (user); student 4 SP1007
removed from 242 (user), credits recounted (242: 15; cumulative 69, 85, 100, 112, 128 from 242 to
262; every term and cumulative total of the 4 records now matches a recount); student 2 MT1003 is
an A (user).

`docs/DB-STUDENT-RECORDS.md` is real too (user, 2026-12-03) but per curriculum block, not per term:
usable as a check on credits and GPA at semester 261, not on term placement.

The official plan (`instances/hcmut/curricula/CS-2023-KHMT/official_plan.json`)
is the all-pass reference plan, not an anchor student. The 7 hand-made students in
`instances/hcmut/students/khmt2023-oracle.json` are a test oracle for the GPA computation, not
anchors.

### Part B: synthetic pipeline (test set built 2026-12-03, `evaluation/partial_record_testset/`)

Goal (user, 2026-12-03): partial student records that every solver gets as the same input, the
ASP versions and CP-SAT now, an LLM next. Design: `synthetic/REDESIGN.md`; results:
`evaluation/partial_record_testset/README.md`.

| Step | Status |
|---|---|
| B1 scope | Done: one program (CS-2023-KHMT), one cohort |
| B2 factors | Done: progress, open fails, English transfer (natural, selected from the records); horizon, load limit, interests (set in the planner input) |
| B3 seeded sampling | Done: 120 combinations, seeded, no repeats; the first 12 cover every pair of levels |
| B4 ABM records + factor settings | Done: records from the plan-free agent; natural factors selected (every progress × fails cell has ≥ 28 cut states), so no injection |
| B5 solve and filter with both solvers | Done: 92 of 120 kept; 28 "not proven" (27 by the optimized ASP), no disagreement |
| B6 binding constraints | Done: deadline = solver minimum or one main semester more |
| B7 instance features | Done: remaining required courses and credits, minimum terms, graduation term, solve times. Not: number of valid plans (optional) |
| B8 tiers, dev/test split | Done: tertiles of remaining required courses (low 2-8, medium 9-17, high 18-31); 60 test, 10 dev |
| B9 infeasible cases | Done: 10 (deadline before minimum 4, load cap too low 3, course not offered 3), UNSAT for both solvers |
| B10 human review | Sheet ready (`evaluation/partial_record_testset/frozen/review.md`, 22 records); the check itself is manual |
| B11 prompt templates | Done: fixed template filled from the planner input (`evaluation/partial_record_testset/prompt.py`) |
| B12 freeze | Done: `evaluation/partial_record_testset/frozen/testset.json` (seeds, solver versions, cases, discards) |

**Known bias:** non-summer students are 51% of the cut states but 34% of the kept cases, because
the optimized ASP cannot prove optimality when the internship's summer exception is the only summer
option (27 of 28 discards). Fix in the ASP encoding (a graduation-term bound that accounts for the
exception), then rebuild.

**Part C (dataset description):** `docs/latex/main.tex`, section "The Synthetic Data Pipeline" and its
test-set subsection.

## 2. Sensitivity analysis (rerun 2026-12-03 with the plan-free agent)

Code: `synthetic/sensitivity.py`, step 5 of `evaluation/cohort`. Results:
`synthetic/data/analysis/free/` (git-ignored) and `evaluation/results/sens-free/`;
write-up: `docs/latex/main.tex`, section "Sensitivity Analysis of the Synthetic Records"; summary:
`synthetic/README.md` section 6.

**Caveat.** The analysis shows how the generator's outputs depend on its own assumptions within the
stated ranges. It does not show anything about real students: no parameter is calibrated, course
difficulties are random per seed, the agent's rates are placeholders, free electives are
placeholders, and several rules are not modelled. Rerun it after any change to the generator.

| Analysis | Status |
|---|---|
| Seed variability (10 seeds x 300 students) | Run |
| One parameter at a time (14 parameters x low/high x 3 seeds x 300 students) | Run |
| Global, per-student Latin hypercube (pool `sens-free`, 1000 students) | Run |
| Solver part (step 5 of `evaluation/cohort` on pool `sens-free`, optimized ASP) | Run |

Commands (from `pipeline/`):

```
python -m synthetic.run --pool sens-free --n 1000 --seed 2 --workers 4 --per-student-params
python -m synthetic.sensitivity global --name free --pool sens-free
python -m synthetic.sensitivity seeds  --name free --n 300 --seeds 1-10 --workers 4
python -m synthetic.sensitivity oat    --name free --n 300 --seeds 1-3  --workers 4
python -m synthetic.sensitivity report --name free
python -m evaluation.cohort.run --pool sens-free --workers 4
```

**Findings:** graduation varies 0.82-0.88 between seeds at base values; the score model (year
effect, intercept, discrimination, noise, difficulty spread) decides graduation; the mean preferred
load decides timing and tuition; the agent's own parameters hardly matter; the year effect alone
flips the sign of the solver-minus-official expected failed credits (-1.98 to +0.68).

## 3. Checklist

### Run
- [x] Sensitivity analyses rerun and written up (2026-12-03; `docs/latex/main.tex`)
- [x] Stale pools, analyses and results deleted (2026-12-04): `synthetic/data/` keeps `main`, `sens-free`, `analysis/free`; `evaluation/results/` keeps `main`, `sens-free`

### Decide or supply (needs you)
- [ ] CP-SAT allows a locked course in a skipped term; the validator and ASP do not (HS). Align CP-SAT, or change HS
- [ ] Optional: rerun `python -m evaluation.solver_comparison.versus_cpsat run` then `... report` (~45 min) so the published timings come from the extended optimized encoding (a single re-solve gave the same answers, faster)
- [x] A2: real student records supplied (`docs/REAL-STUDENT-RECORD.md`, 4 students, 2026-12-03)
- [x] Record errors under A2 confirmed and fixed (2026-12-03)
- [x] Official plan is a recommendation only (2026-12-03): the agent follows no plan (afternoon; the morning's combined plan is withdrawn)
- [x] Retakes: the highest grade counts (2026-12-03; the generator's GPA already does this)
- [x] Free electives: keep placeholders (2026-12-03)
- [x] PE/military: graduation requirements, never registered (2026-12-03, implemented)
- [x] Combine per course; summer new courses under the registration rules (user, 2026-12-03; implemented). Improvement retakes: implemented, then dropped (user, 2026-12-03)
- [x] Summer intensity: solved by the new agent (summer users register within their own 2-6 credit summer load)
- [x] Redesign against Part B approved and implemented (2026-12-03): plan follower with rates; LLM-ready test set; load 14 / preferred / 25; horizon none / exact / minimum + 1
- [ ] Agent rates `p_drop`, `p_drop_shock`, `p_summer`, summer load are placeholders: confirm or give targets
- [ ] Rebuild the ASP study's frozen benchmark (`evaluation/benchmark/synthetic.json`) with the new agent? It changes the inputs, and so the published results, of `ablation.py` and `versus_cpsat.py`; not done
- [ ] Fix the optimized ASP's proof with the internship's summer exception (biases the test set against non-summer students), then rebuild the test set
- [ ] Range of the year effect (`[grades] year_effect`, now −0.3 to 0.3 per year): narrow it or give a source; it decides more than any other parameter
- [ ] Course difficulties: keep random per seed, or fix them (difficulty tiers from the faculty, or pass rates); random draws are the largest source of variation
- [ ] How to report pool outcomes: as a range over seeds (recommended) or one fixed seed
- [ ] Thesis threshold: QD1260 says 82.5%, `instances/hcmut/policy/regulation.json` says 85 (affects solvers and validator)
- [ ] Internship term: QD1260 opens it only in summer; the model registers it in semester 6 (3 of 4 real records: registered in semester 6, done in summer 253, as modelled)
- [x] LLM comparison in scope: the LLM comes next (user, 2026-12-03)

### Implement (when asked)
- [x] A1: CP-SAT on the check cases; accepted partners; validator names the broken rule; cases for every constraint but H6; optimized ASP covers every constraint (2026-12-02)
- [x] A2: compare the ABM records with the 4 real records (`synthetic/anchors.py`, 2026-12-03)
- [ ] A2: encode the 4 real records as student instances and run them through `evaluation.validate`
- [x] Real records removed from the generator; plan-free agent (2026-12-03, afternoon; 65 synthetic tests pass)
- [x] Generator: semester 1 fixed to the official plan; condition courses never registered (2026-12-03; 52 synthetic tests, 453 evaluation/planner tests pass; 200-student pilot: 157 graduate, 22% within 8 semesters, was 158 and 21.5%)
- [x] Generator: combined plan, summer `ahead` (2026-12-03; 56 synthetic tests pass after removing improvement retakes)
- [ ] Use `docs/DB-STUDENT-RECORDS.md` as a check: credits (106-118) and GPA (3.0-3.6) at semester 261 against synthetic students of similar ability
- [x] Rerun the sensitivity analyses with the plan-free agent (2026-12-03, `synthetic/data/analysis/free/`)
- [x] Generator (morning, superseded by the plan-free agent): plan-following agent, internship priority (2026-12-03; 59 synthetic tests pass; pool `main`: 146 of 200 graduate, 46% within 8 semesters)
- [x] Cohort evaluation on pool `main` and solver part on pool `sens-free` (2026-12-03, plan-free agent, `evaluation/results/`)
- [ ] Calibration of the generator against real records, if any become available
- [x] B2-B12: test set of 60 test, 10 dev, 10 infeasible cases (2026-12-03)
- [ ] B10: the 22-record plausibility review (manual)
- [ ] Optional: a separate seed for course difficulties, to split seed variance into course draw and student draw (now only reasoned, not measured)
