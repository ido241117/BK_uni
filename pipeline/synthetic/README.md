# Synthetic students (CS K2023)

Generates synthetic students for one curriculum (`instances/hcmut/curricula/CS-2023-KHMT/curriculum.json`,
through `instances.loader`): their traits, one record per student (what they registered each
term, their grades, warnings, suspensions, graduation or withdrawal), and planning cases cut from
those records. No solver runs here.

Downstream users:

| User | What it takes |
|---|---|
| `evaluation/cohort/` | Pools (steps 1-2): solves and evaluates full plans and cut records with any solver (default: the optimized ASP encoding) |
| `evaluation/partial_record_testset/` | Pool `main`: the frozen test set of partial student records for all solvers (and an LLM next) |
| `evaluation/benchmark/build.py` | Steps 1-3 in memory (rebuilt 2026-12-04 with the plan-free agent): the frozen benchmark `evaluation/benchmark/synthetic.json` (realistic tier R3 and the 40 B cases of the ASP study) |

**What it can claim:** the generator is built correctly (tests, checks, parameter recovery),
applies the university's attrition rules as written (`docs/ATTRITION.md`), and states every
other assumption (`config.toml`, this file, `DESIGN.md`). It does not show that the records match
real students: no parameter is estimated from data.

## 1. Pipeline

```
Step 0  official_plan.py   the official plan (instances/.../official_plan.json) checked against the curriculum
Step 1  population.py      traits, interests, English requirement, optional per-student parameters
Step 2  agent.py           one record per student: the agent ranks the legal courses each term, no plan, no solver;
        simulate.py        grades, transfer credits, internship summer, attrition rules
Step 3  cases.py           planning cases: records cut after k = 0..7 finished main semesters
Checks  checks.py          legality of every registration, determinism, common random numbers,
                           prior predictive check of the score model
        recovery.py        parameter recovery of the score model
        sensitivity.py     how the records move with the parameters: seed variability, one at a
                           time (paired runs), global (per-student Latin hypercube)
        anchors.py         the records against the real anchor students (docs/REAL-STUDENT-RECORD.md)
```

| File | Role |
|---|---|
| `config.toml` | Every parameter, with base/low/high (the sensitivity range) |
| `regulations.py` | Attrition rules, numbers from `instances/hcmut/policy/regulation.json` (`docs/ATTRITION.md`) |
| `curriculum.py` | Planner input through `instances.loader`, grade scale, fees, standing rules, tags; legality and graduation through `evaluation.validate` |
| `population.py` | Traits, interests, English requirement, Latin-hypercube parameter draws |
| `grades.py` | Score model, pass marks, keyed noise, the project courses' mean |
| `plans.py` | Official and baseline plan specs, plan following, internship placement, plan legality |
| `agent.py`, `simulate.py` | The plan-free agent (`AGENT-MODEL.md`; the official-plan follower as `mode = "official"`); the term loop |
| `anchors.py` | Anchor check: the pool against the real per-term records, which the generator never reads |
| `cases.py` | Cut states, skipped terms, planner input of a state (`state_input`), case selection |
| `run.py` | Driver of steps 1-2; writes `data/<pool>/` |
| `show.py` | One student's record, readable (Markdown, or the LaTeX table of `docs/latex/main.tex`) |
| `summary.py` | Summary figures of a pool (outcomes, attempts, drops, summers, transfer); writes `data/<pool>/summary.md` |
| `sensitivity.py` | Sensitivity of the records to the parameters (section 6); writes `data/analysis/<name>/` |

## 2. How to run (from `pipeline/`)

```
python -m pytest synthetic/tests -q
python -m synthetic.official_plan                                  # step 0 check
python -m synthetic.run --pool base --n 200 --seed 1 --workers 4   # steps 1-2
python -m synthetic.cases --pool base --per-k 8 --seed 2026        # step 3 -> data/base/cases.csv
python -m synthetic.checks pool --pool base
python -m synthetic.checks predictive --n 2000
python -m synthetic.anchors --pool base                            # -> data/base/anchors.md
python -m synthetic.show 97                                        # one student's record, readable (benchmark pool)
python -m synthetic.summary --pool main                            # -> data/main/summary.md
python -m synthetic.recovery --n 500 --seed 1 --workers 4
python -m synthetic.run --pool sens --n 1000 --seed 2 --workers 8 --per-student-params   # ~6 min
python -m synthetic.sensitivity global --name main --pool sens                         # ~1 min
python -m synthetic.sensitivity seeds  --name main --n 300 --seeds 1-10 --workers 8     # ~18 min
python -m synthetic.sensitivity oat    --name main --n 300 --seeds 1-3  --workers 8     # long, see below
python -m synthetic.sensitivity report --name main
```

Step 1 refuses an existing pool. A pool keeps the config it was made with (`pool.json`).
Outputs go to `synthetic/data/` (ignored by git):

```
data/<pool>/  pool.json, students.csv, outcomes.csv, semesters.csv, transcripts.csv, cases.csv
```

`transcripts.csv` has one row per graded attempt (`attempt` ≥ 1, `score`) and one per transfer
credit (`transfer` = true, `attempt` 0, no score). `semesters.csv` has one row per term with an
event: `studied`, `suspended`, or `internship` (the summer the internship is carried out in).

Cost (4 cores, 4 workers): steps 1-2 for 200 students in about 20 s.

## 3. Model

**Attrition: `docs/ATTRITION.md` is the ground truth.** Warning at the end of each main semester
(failed share > 50%, outstanding failed credits > 24, semester GPA, cumulative GPA by year
level); a main semester under 11 credits emits `load_warning = "below_minimum"` rather than automatically forcing suspension, because the student can report reasons in the school's review (the same soft-load policy as the solvers). Withdrawal after more than 2 consecutive warnings or suspensions, past 12 main semesters, or with no registration in a main semester. As a separate team exception, a semester completing the degree may be light without a low-load warning.

**Scores.** `score = clip(mu + a(θ − b_c) + year_effect·(year−1) + retake_effect·[attempt>1] + ε, 0, 10)`,
rounded to 0.1; θ ~ N(0,1); b_c = difficulty_sd · z_c, z_c ~ N(0,1) shared by all students;
ε ~ N(0, noise_sd), drawn from a generator keyed on (seed, student, course, attempt), so the same
attempt gets the same draw everywhere (common random numbers). Pass marks: 4.0, and 5.5 for the
graduation courses (internship, specialized project, thesis).

**Project courses** (user, 2026-12-03: special courses toward graduation, not normal courses).
The programming integration projects (group A, with the computer networks project), the
multidisciplinary projects (group B), the internship, the specialized project and the capstone
(`[run] project_courses`) have b_c set so that an average student expects `project_mu` = 8.0
(`[grades]`). At the 5.5 mark about 7% of all students would fail a first attempt of the internship,
far fewer of those who reach it (target: under 10%, user 2026-12-02). On pool `main`, 2.3% of the
899 first attempts at project courses fail.

**Internship.** Placement (assumption): within the official plan's 8
semesters only in a main semester followed by a summer; past semester 8, as the last course, or
when nothing else can be registered, in any term. **The summer after the internship's term holds
no course: the student is doing the internship.** No main semester is ever blocked (the solvers'
old "fills the next term" rule is gone). For a cut right before that summer, the planner input
lists the summer in `skip_semesters`: the student states it, the solvers have no internship rule
for it. (QD1260 opens the internship only in summer, `docs/ATTRITION.md` section 6; the model
keeps the official plan's placement in semester 6.)

**Students** (step 1). θ; one of the 5 group-C specializations (uniform); preferred load
`[max−3, max]` with max ~ N(18, 1.5) clipped to [14, 22] (the load cap); summer user with
probability `p_summer` = 0.5, with a summer load uniform on 2-6 credits; 1-3 interest tags, weighted
by the specialization's group-C courses; the English requirement (section 4). Traits are independent.
With `--per-student-params`, every ranged parameter of `[grades]`, `[population]` and `[agent]`
is drawn per student by Latin hypercube; the random draws behind the traits stay the same.

**Records** (step 2; `AGENT-MODEL.md` §3). The student follows no plan (user, 2026-12-03). Each
main semester the agent takes every still-needed course that is legal now, ranks them, and registers
them greedily within its load cap.
- **Ranking:** failed courses, then the internship when its window is open, then required courses,
  then electives. Within a group, courses go by `chain − level + rank_noise · taste`, where `chain`
  is the longest chain of courses that need it.
- **Agent rules beyond legality:** the curriculum's "recommended" relations act as prerequisites
  (SP1031 → SP1033 → ...), and main semester 2 holds no SP course. The validator and the solvers do
  not enforce either rule.
- **Drop:** the riskiest course is dropped with probability `min(1, p_drop · risk / 0.15)`, where
  `risk` is the student's fail probability under the score model and `p_drop` is 0.05 (0.25 after a
  fail or warning). It applies only if 11 credits remain.
- **Summers:** summer users register failed and then ranked courses within their summer load, under
  the usual registration rules (offered in summer, level, prerequisites). Others register nothing in
  summer.
- **Main semester 1** is set by the university: CO1005, CO1023, MT1003 and PH1003, plus LA1003 when
  the English requirement is not met at entrance (14 or 16 credits).

The real per-term records are anchors only (`anchors.py`); the generator never reads them. Condition courses (PE1003, PE1005,
MI1003, ENG_GC, SA4001) are graduation requirements met outside the plan and are never registered
(user, 2026-12-03); the validator rejects them in records as in plans.

**Cases** (step 3): see `cases.py`. A case is a state (passed and failed courses, current term,
stated skips) plus the student's traits; `state_input` turns it into the planner input.

## 4. Transfer credit: the English requirement

The one transfer credit the model has, used to make records realistic. It is not a planner
feature: a transferred course is simply a passed course in the student's state.

- **Rule** (user decision, 2026-12-02): once a student meets the English requirement, the four
  English courses still not passed, LA1003, LA1005, LA1007, LA1009 (English 1-4, 2 credits each,
  `[run] english_courses`), count as passed at once, with no grade: up to 8 credits.
- **When** (`[population]`, placeholders, not estimated from data): met at entrance with
  probability `english_at_entry` = 0.5; otherwise met later with probability `english_later` =
  0.5, after a main semester drawn uniformly from `english_later_after` = [1, 8]; otherwise never
  (the student takes the courses). The trait is `english_met` (finished main semesters when met;
  0 = at entrance; empty = never). Drawn on its own random stream.
- **In the record**: rows with `transfer` = true, dated with the last finished term (the term
  before enrollment for an entrance transfer), so a cut at that term holds them. English courses
  are never attempted after the transfer.
- **Effects**: transferred credits count as accumulated credits (year level, graduation
  thresholds, completion) and cost no fee; they are not in any GPA. A student who met the
  requirement at entrance starts every plan with the four courses passed (the official and
  baseline plans of `evaluation/cohort` drop them).
- **Not modelled**: the graded exemptions by TOEIC level (`docs/CONSTRAINTS.md` 5.7: 400 exempts
  basic English, ... 600 English 4), certificate validity, and the duration reduction for exempted
  credits (QD1260 Điều 1.1: ⌊8 × 8 / 128⌋ = 0 semesters here).

## 5. Checks run (2026-12-03, plan-free agent)

| Check | Result |
|---|---|
| Tests (`synthetic/tests`) | 65 pass: rule thresholds, standing counters, score model, project courses' mean, internship fail rate, fees, official plan (and that it catches a moved course), graduation needs every requirement, interests, English draws and transfers, Latin hypercube, plan-free agent (semester 1 with English 1 only when needed, chain lengths, legal ranking with failed courses first and required before electives, advised order, no SP course in semester 2, internship first in its window, summer load), drop probability and riskiest course dropped, official-plan follower, anchor parsing, condition courses never registered, internship placement and its summer, records deterministic and legal (and an illegal one caught), common random numbers, plan naming, cases, skipped terms, recovery on known data |
| `official_plan.py` | No problems |
| `checks pool --pool main` | No legality or CRN problems; records reproducible (true on 2026-12-03; no longer since the offering input changed on 2026-12-06, section 8) |
| Pool `main` (200, seed 1) | 159 graduate, 41 withdraw (40 after 3 consecutive warnings, 1 at 12 semesters); 10 suspended semesters; 61% graduate within 8 semesters (91% of θ ≥ 0, 32% of θ < 0), 28% within 7; by ability tercile 39%, 100%, 100% graduate; 7.2% of first attempts fail (project courses 2.3%); 30.5% ever warned; a drop in 14.1% of main semesters 2+ (weakest third 32%, strongest 0.2%); 101 summer users study 2.16 summers each, 1-6 credits; median 104 credits after 6 main semesters; 119 students get the English transfer (96 at entrance) |
| Anchor check (`anchors.py`, `data/main/anchors.md`) | 77% of first attempts within the 4 records' range (30 courses); loads 15-18 vs 13-19; largest gap SP1007 (median semester 3, real 3-7) |
| Cohort evaluation (`evaluation/results/main/`) | Solver plans graduate in semester 6, official and baseline in 8; solver minus official: cost -6.88 M VND, expected failed credits -0.23 [-0.32, -0.15]; all 400 solves proven optimal |
| Prior predictive (`--n 2000`) | 3 of 4 targets pass; `course_means_in_range` fails as before (10th percentile of normal-course means 5.72, target ≥ 5.8; now computed without the project courses, whose mean is set). The targets are assumed ranges; they need expert input or data |
| Parameter recovery (n = 500, seed 1; 2026-12-03, project courses at `project_mu`) | Discrimination 1.20 (true 1.2), noise 1.17 (1.2), retake effect 0.53 (0.5), year effect 0.036 (0), difficulty spread 0.57 (0.60 realized, project courses included), intercept 6.38 (6.3; the courses actually taken are easier on average) |
| Benchmark build (`evaluation/benchmark/build.py`, 2026-12-04, plan-free agent) | 64 candidates, all kept (both solvers proved the same optimum); 45 chosen |

## 6. Sensitivity (`sensitivity.py`, rerun 2026-12-03 with the plan-free agent)

How much the records move with the 14 ranged parameters (`config.toml` low/high, assumptions).
Output: `data/analysis/free/` (`report.md`, `seeds.csv`, `oat.csv`, `global.csv`, `tornado.png`,
`global_src.png`); solver part: `evaluation/results/sens-free/solver-asp_opt/`. Write-up with tables:
`docs/latex/main.tex`, section "Synthetic Data", subsection "Sensitivity Analysis".

| Analysis | Design | Status |
|---|---|---|
| `seeds` | Base values, 10 seeds x 300 students | Run (7 min) |
| `oat` | Each parameter at low and high, others at base, seeds 1-3 x 300 students, paired by seed (84 runs) | Run (35 min on 4 workers) |
| `global` | Pool `sens-free`: 1000 students (seed 2), every parameter drawn per student by Latin hypercube; SRC and SRRC with ability as a control, 500 bootstrap resamples | Run |
| Solver part | `evaluation.cohort.run --pool sens-free`: optimized ASP plans from enrollment against the official plan, regressed on the parameters | Run (5 min) |

**Findings.**
1. Seeds: at base values graduation ranges 0.82-0.88 (sd 0.020, about the binomial noise of 300
   students) and on time 0.57-0.67.
2. The score model decides graduation: year effect, intercept, discrimination, noise and difficulty
   spread move graduation, first fails or warnings beyond twice the seed sd (OAT high - low on
   graduation: year effect +0.27, intercept +0.21, discrimination -0.19).
3. The load cap decides timing: the mean preferred load moves on time by +0.33, the semesters of
   graduates by -1.2 and their tuition by -10.9 M VND, graduation not at all (global SRC on on time
   0.19). The plan-free agent fills every term to its cap.
4. The agent's own parameters hardly matter: `rank_noise` changes nothing beyond the yardstick;
   `p_drop` 0 -> 0.2 changes on time by -0.06 and graduation by 0.00; their global SRC intervals
   include 0 for graduation, on time, semesters, first fails and warnings. `p_summer` drives
   summers studied (SRC 0.28) and slightly on time (OAT +0.08).
5. Solver part: the solver plan graduates in semester 6 for every student; its expected failed
   credits minus the official plan's have SRC 0.62 on the year effect (R^2 0.41; all others < 0.09)
   and change sign with it: -1.98 (year effect -0.3 to -0.15), -0.97, +0.09, +0.68 (0.15 to 0.3);
   -0.54 overall. Whether faster plans cost more failures needs grades by study year.

## 7. Known limits

- **Improvement retakes** of passed courses are not generated (user, 2026-12-03), though two real
  records have them; the GPA counts each course's highest grade.
- **Not calibrated.** The agent's rates (`rank_noise`, `p_drop`, `p_drop_shock`, `p_summer`, summer
  load) are placeholders, because four per-term records cannot estimate them. The anchor check
  (`data/main/anchors.md`) is a comparison, not a fit. A heavier semester does not lower grades.
- **Course difficulties** are random and redrawn with each seed, not taken from real courses.
- **Free electives** are placeholder codes `ELECTIVE_j`, not real courses.
- **Rules not modelled** (`docs/ATTRITION.md`): discipline, voluntary leave, deferrals, the GPA ≥ 2.0 condition for graduation courses, the graduation CPA
  condition, language and other non-course conditions.
- **One curriculum, one cohort.** Infeasible cases are made by mutation in `evaluation/partial_record_testset`.

## 8. Known inconsistencies (2026-12-06)

The code reads the planner's current input; the stored data (`data/`) and everything built from
them were generated before that input changed. Nothing below is regenerated yet (user,
2026-12-06); section 9 says how.

| # | Inconsistency | Effect |
|---|---|---|
| 1 | **Offering.** Since 2026-12-06 each course has `offered_terms` (term types 1, 2, 3, from the 2024-25 and 2025-26 history plus the human reviews of `instances/hcmut/offering-reviews.json`; `docs/core/CONSTRAINTS.md` 1.3). The generator reads it like the solver does: registration legality goes through the validator (`facts.is_offered`), and each elective slot of the official and baseline plans takes the most preferred elective offered in its term (`plans._spec_from_slots`). The stored pools were generated without it. | Registrations in a term where the course is now not offered (`synthetic.checks.record_problems`, 2026-12-06): pool `main` 39, in 37 of 200 students (CO3129 14, CO3135 13, CO3133 6, CO3153 6); pool `sens-free` 239, in 222 of 1000 (CO3153 93, CO3129 57, CO3135 54, CO3133 35). No other problem. `checks pool` prints at most 20 of them and reports `records_reproducible: false`. |
| 2 | **Data built from the old pools**: `data/main/summary.md`, `data/main/anchors.md`, `data/analysis/free/`, `evaluation/results/main/` and `sens-free/`, the frozen test set `evaluation/partial_record_testset/frozen/testset.json` (pool `main`), the frozen benchmark `evaluation/benchmark/synthetic.json` (steps 1-3 rerun in memory by the old code), and the numbers of `docs/latex/main.tex` that come from them (`docs/latex/NUMBERS.md`). | They describe the old records. Their tests still pass (`test_show` checks the benchmark's frozen cuts against the current generator), but a rebuild changes them. |
| 3 | **Internship.** The generator registers it in a main term and carries it out in the next summer (event `internship` in `semesters.csv`, nothing else in that summer); it finds the internship through `graduation_courses.internship` and grades it with `project_mu`. Every solver treats it as a normal course for placement (`CONSTRAINTS.md` 1.2): the same offered terms and summer opt-in apply. | A solver plan from a cut record may put courses in the summer the record spends on the internship. Cut cases (`synthetic.cases`) mark that summer skipped (`skip_after`); other users of the records must do the same. |
| 4 | **Improvement retakes.** The planner plans a requested retake of a passed course (HI, request `retakes`); the generator never makes one (section 7). | No synthetic case exercises HI. |
| 5 | **Free electives.** Records use placeholders `ELECTIVE_j`, the planner slots `FREE_k`; `plans.to_slots` maps one to the other. | None while the mapping holds; a record with more free electives than slots keeps an `ELECTIVE_m` name the validator does not know. |
| 6 | **This README.** Section 5 (anchor check) and section 7 speak of 4 real records; `data/main/anchors.md` compares against 5 (`docs/REAL-STUDENT-RECORD.md`). Section 2 names the sensitivity pool `sens` and `--name main`; the stored pool and `docs/latex/NUMBERS.md` use `sens-free` and `--name free`. | The section 5 anchor figures may come from 4 records; rerun `synthetic.anchors` before quoting them. |

## 9. Updating the data

**Guidelines.**
- A pool is regenerated whole, never edited. Step 1 refuses an existing pool: move the old
  folder away first (`data/` is ignored by git, so keep a copy to compare against).
- Keep each pool's size and seed (in its `pool.json`): `main` n 200, seed 1; `sens-free` n 1000,
  seed 2, `--per-student-params`. Then the new records differ from the old ones only by the input change.
- Input first, data second: when the offering history or a review changes, rebuild
  `offered_terms` before any pool.
- Pilot first: a small pool must pass `checks pool` with no record problem before the full pools run.
- The frozen test set and the frozen benchmark are what the solvers are compared on: rebuilding
  them replaces the comparison basis. Decide that explicitly, then rebuild both from the new pool.
- Afterwards every number of `docs/latex/main.tex` that comes from these outputs is re-read from
  its command (`docs/latex/NUMBERS.md`), and sections 5, 6 and 8 here are updated.

**Commands** (from `pipeline/`, in order; times from `docs/latex/NUMBERS.md`, 4 workers):

```
# 0. input (only when the offering history or a review changed)
python -m profiling.offerings --pull                # backend running; -> profiling/reports/hcmut/
python -m instances.importers.hcmut.offerings       # offered_terms in the curricula, reviews applied
python -m pytest synthetic/tests -q
python -m synthetic.official_plan                   # step 0 check

# 1. pilot
python -m synthetic.run --pool pilot --n 20 --seed 1 --workers 4
python -m synthetic.checks pool --pool pilot        # record_problems must be []

# 2. pools (old folders moved away)
python -m synthetic.run --pool main --n 200 --seed 1 --workers 4                          # ~1 min
python -m synthetic.checks pool --pool main                                               # ~10 min
python -m synthetic.summary --pool main
python -m synthetic.anchors --pool main
python -m synthetic.run --pool sens-free --n 1000 --seed 2 --workers 4 --per-student-params
python -m synthetic.sensitivity global --name free --pool sens-free
python -m synthetic.sensitivity seeds  --name free --n 300 --seeds 1-10 --workers 4
python -m synthetic.sensitivity oat    --name free --n 300 --seeds 1-3  --workers 4       # long
python -m synthetic.sensitivity report --name free                                        # ~50 min in all

# 3. downstream
python -m evaluation.cohort.run --pool main --workers 4                                   # ~5 min
python -m evaluation.cohort.run --pool sens-free --workers 4                              # ~10 min
python -m evaluation.partial_record_testset.build --pool main   # replaces frozen/testset.json, review.md
python -m evaluation.partial_record_testset.report
python -m evaluation.benchmark.build                            # replaces evaluation/benchmark/synthetic.json
python -m pytest instances planner evaluation synthetic profiling -q
```

