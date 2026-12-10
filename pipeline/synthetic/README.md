# Synthetic students (CS K2023)

Generates synthetic students for one curriculum (`instances/hcmut/curricula/CS-2023-KHMT/curriculum.json`,
through `instances.loader`): their traits, one record per student (what they registered each
term, their grades, warnings, graduation or withdrawal), and planning cases cut from those records.
No solver runs here. The generator makes **records only**: student requests (skipped terms,
deadline, load limit, retakes) are added afterwards by a structured, labelled input builder, never
drawn here (plan Part A).

Downstream users:

| User | What it takes |
|---|---|
| `evaluation/plan_quality/` | Pools (steps 1-2): solves and evaluates full plans and cut records with any solver (default: the optimized ASP encoding) |
| `evaluation/solver_vs_llm/` | Pool `main`: the test set of partial student records for all solvers and an LLM (`build.py`; rebuilt 2026-12-09 from the restructured pool `main`) |

**What it can claim:** the generator is built correctly (tests, checks, extreme-condition tests),
applies the university's attrition rules as written (`docs/ATTRITION.md`), and states every
other assumption (`config.toml`, this file, `DESIGN.md`). It does not show that the records match
real students: no parameter is estimated from data.

## 1. Pipeline

```
Step 0  official_plan.py   the official plan (instances/.../official_plan.json) checked against the curriculum
Step 1  population.py      traits, interests, English requirement, declared major or none
Step 2  agent.py           one record per student: the agent ranks the legal courses each term, no plan, no solver;
        simulate.py        grades, transfer credits, attrition rules
Step 3  cases.py           planning cases: records cut after k = 0..7 finished main semesters
Checks  checks.py          legality of every registration, determinism, common random numbers
        sensitivity.py     seed variability of the pool outcomes
        anchors.py         the records against the real anchor students (docs/REAL-STUDENT-RECORD.md),
                           first-attempt scores described beside the real scores
```

| File | Role |
|---|---|
| `config.toml` | Every parameter; ranged ones with base/low/high (low/high: documented assumed range, read by no analysis) |
| `regulations.py` | Attrition rules, numbers from `instances/hcmut/policy/regulation.json` (`docs/ATTRITION.md`) |
| `curriculum.py` | Planner input through `instances.loader`, grade scale, fees, standing rules, tags; legality and graduation through `evaluation.validate` |
| `population.py` | Traits, interests, English requirement, declared major or none (`p_no_major`) |
| `grades.py` | Score model (workload term included), pass marks, keyed noise, the project courses' mean |
| `plans.py` | Official and baseline plan specs, plan following, plan legality |
| `agent.py`, `simulate.py` | The plan-free agent (`AGENT-MODEL.md`; the official-plan follower as `mode = "official"`); the term loop |
| `anchors.py` | Anchor check: the pool against the real per-term records, which the generator never reads |
| `cases.py` | Cut states, planner input of a state (`state_input`), case selection |
| `run.py` | Driver of steps 1-2; writes `data/<pool>/` |
| `show.py` | One student's record, readable (Markdown, or the LaTeX table of `docs/latex/main.tex`) |
| `summary.py` | Summary figures of a pool (outcomes, attempts, drops, summers, transfer); writes `data/<pool>/summary.md` |
| `sensitivity.py` | Seed variability of the records (section 6); writes `data/analysis/<name>/` |

The break-even scans of the workload and year effects (plan Part G) are step 5 of
`evaluation/plan_quality` (`breakeven.py`): they re-score stored solver and official plans.

## 2. How to run (from `pipeline/`)

```
python -m pytest synthetic/tests -q
python -m synthetic.official_plan                                  # step 0 check
python -m synthetic.run --pool base --n 200 --seed 1 --workers 4   # steps 1-2
python -m synthetic.cases --pool base --per-k 8 --seed 2026        # step 3 -> data/base/cases.csv
python -m synthetic.checks pool --pool base
python -m synthetic.anchors --pool base                            # -> data/base/anchors.md
python -m synthetic.show 97                                        # one student's record, readable (example pool: n 200, seed 2026)
python -m synthetic.summary --pool main                            # -> data/main/summary.md
python -m synthetic.sensitivity seeds  --name main --n 300 --seeds 1-10 --workers 8
python -m synthetic.sensitivity report --name main
```

Step 1 refuses an existing pool. A pool keeps the config it was made with (`pool.json`).
Outputs go to `synthetic/data/` (ignored by git):

```
data/<pool>/  pool.json, students.csv, outcomes.csv, semesters.csv, transcripts.csv, cases.csv
```

`transcripts.csv` has one row per graded attempt (`attempt` ≥ 1, `score`) and one per transfer
credit (`transfer` = true, `attempt` 0, no score). `semesters.csv` has one row per studied term
(`event` = `studied`); a skipped summer has no row, and every main semester has a row until the
record ends (no suspension, no leave).

Cost (4 cores, 4 workers): steps 1-2 for 200 students in about 20 s.

## 3. Model

**Attrition: `docs/ATTRITION.md` is the ground truth.** Warning at the end of each main semester
(failed share > 50%, outstanding failed credits > 24, semester GPA, cumulative GPA by year
level); a main semester under 11 credits emits `load_warning = "below_minimum"`, which is not an academic warning and does not suspend the student, because the student can report reasons in the school's review (the same soft-load policy as the solvers); a term that completes the degree gets no label (as the planner's `low_credits`). Withdrawal after more than 2 consecutive warnings, past 12 main semesters, or with no registration in a main semester.

**No suspension, no leave** (plan A5). QD 285 Art. 37.2 suspends only for underload, which is
treated as soft, or for discipline, which is out of scope. Approved leave (QD 285 Art. 32.1) is a
student request, so it belongs to the planner inputs (the input builder), not to the records.

**Scores.** `score = clip(mu + a(θ − b_c) + year_effect·(year−1) + retake_effect·[attempt>1]
− workload_effect·max(0, L − 18) + ε, 0, 10)`, L = credits registered in the term,
rounded to 0.1; θ ~ N(0,1); b_c = difficulty_sd · z_c, z_c ~ N(0,1) shared by all students;
ε ~ N(0, noise_sd), drawn from a generator keyed on (seed, student, course, attempt), so the same
attempt gets the same draw everywhere (common random numbers). Pass marks: 4.0, and 5.5 for the
graduation courses (internship, specialized project, thesis). `workload_effect` is 0 at base, so a
heavy term (19 credits or more) changes nothing in the records; the break-even scan varies it.

**Project courses** (user, 2026-12-03: special courses toward graduation, not normal courses).
The programming integration projects (group A, with the computer networks project), the
multidisciplinary projects (group B), the internship, the specialized project and the capstone
(`[run] project_courses`) have b_c set so that an average student expects `project_mu` = 8.0
(`[grades]`). At the 5.5 mark about 7% of all students would fail a first attempt of the internship,
far fewer of those who reach it (target: under 10%, user 2026-12-02).

**Internship** (plan D16). A normal course under the one offering input (CO3335: terms 1 and 2),
its prerequisites and its 65% credit milestone; ranked as an ordinary required course. Special
only in grading (`project_mu`, the 5.5 pass mark).

**Students** (step 1). θ; one of the 5 group-C specializations (uniform), or no declared major with
probability `p_no_major` = 1/6 (the fall-back specialization: 5 courses from all of group C);
preferred load
`[max−3, max]` with max ~ N(18, 1.5) clipped to [14, 22] (the load cap); summer user with
probability `p_summer` = 0.5, with a summer load uniform on 2-6 credits; 1-3 interest tags, weighted
by the specialization's group-C courses (all of group C without a major); the English requirement
(section 4). Traits are independent.

**Records** (step 2; `AGENT-MODEL.md` §3). The student follows no plan (user, 2026-12-03). Each
main semester the agent takes every still-needed course that is legal now, ranks them, and registers
them greedily within its load cap.
- **Ranking:** failed courses, then required courses (the internship among them), then electives
  and the free-elective slots still owed (the agent counts its passed placeholders: the planner input lists the free-slot codes as options whatever is passed (passed free electives count toward the group's credits there)). Within a group, courses go by `chain − level + rank_noise · taste`, where `chain`
  is the longest chain of courses that need it.
- **Agent rules beyond legality:** the curriculum's "recommended" relations act as prerequisites
  (SP1031 → SP1033 → ...), and main semester 2 holds no SP course. The validator and the solvers do
  not enforce either rule.
- **Drop:** the riskiest course is dropped with probability `min(1, p_drop · risk / 0.15)`, where
  `risk` is the student's true fail probability under the score model (workload term of the bundle
  included) and `p_drop` is 0.05 (0.25 after a fail or warning). It applies only if 11 credits remain.
- **Nothing legal:** retried without the advised order (source `all_left`), so an advised-first
  course that is not offered this term cannot withdraw the student.
- **Summers:** summer users register failed and then ranked courses within their summer load, under
  the usual registration rules (offered in summer, level, prerequisites). Others register nothing in
  summer.
- **Main semester 1** is set by the university: CO1005, CO1023, MT1003 and PH1003, plus LA1003 when
  the English requirement is not met at entrance (14 or 16 credits).

The real per-term records are anchors only (`anchors.py`); the generator never reads them. Condition courses (PE1003, PE1005,
MI1003, ENG_GC, SA4001) are graduation requirements met outside the plan and are never registered
(user, 2026-12-03); the validator rejects them in records as in plans.

**Cases** (step 3): see `cases.py`. A case is a state (passed and failed courses, current term)
plus the student's traits; `state_input` turns it into the planner input. A case states no request.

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
  baseline plans of `evaluation/plan_quality` drop them).
- **Design rule, not modelled:** the English certificate itself (condition course `ENG_GC`). It is
  left out for simplicity: English 1-4 are passed as courses or as transfer credit, and the
  milestones and other requirements already block graduation. A student who never meets the
  requirement takes the four courses and can graduate.
- **Not modelled**: the graded exemptions by TOEIC level (`docs/core/CONSTRAINTS.md` 5.7: 400 exempts
  basic English, ... 600 English 4), certificate validity, and the duration reduction for exempted
  credits (QD1260 Điều 1.1: ⌊8 × 8 / 128⌋ = 0 semesters here).

## 5. Checks run

Phase 3 of the restructuring plan, 2026-12-09 (commands in section 9).

| Check | Result |
|---|---|
| Tests (`synthetic/tests`, `evaluation/tests/test_plan_quality.py`) | 87 pass |
| `official_plan.py` | No problems |
| Pilot (n 20, seed 1), `checks pool` | No record or CRN problems; records reproducible; 18 graduate, 2 withdraw |
| Pool `main` (n 200, seed 1), `checks pool` | No record or CRN problems; records reproducible |
| `summary --pool main` | 160 graduate, 40 withdraw (39 after 3 consecutive warnings, 1 at 12 semesters); 41 students without a declared major; 61% graduate within 8 main semesters (90% of θ ≥ 0, 33% of θ < 0), 30% within 7; 7.3% of 8038 first attempts fail (project courses 2.2% of 893); 29.5% ever warned; a drop in 13.4% of main semesters 2+; 101 summer users, 2.82 summers each |
| `anchors --pool main` | 73% of first attempts within the 5 records' range (30 courses); largest gap SP1007 (median 3, real 3-7). Scores: synthetic mean 6.56 (sd 1.78, 7.3% fail), real 8.33 (sd 1.16, 0 of 115 fail, 3 records); 41 of 89 courses "hard" (synthetic mean < 6.5) |
| Cohort (`evaluation.plan_quality.run --pool main`, asp_opt, goals S11, S1, S2) | 200 solver plans legal and complete, all FEASIBLE at the 60 s limit (none proven optimal; wall-clock limit, so a rerun may differ). Solver graduates in main semester 4 (46), 5 (105), 6 (49); official and baseline 8. Solver minus official: grad_k -2.99 [-3.09, -2.89], expected failed credits -0.35 [-0.44, -0.25], cost -7.2 M VND. 6 plans have one 26-credit term (soft cap 25, S11 = 1, warned) |
| Break-even (step 5, `breakeven.json`) | β_L: 0.006 [0.004, 0.007] points per credit above 18; β_y: +0.036 [0.027, 0.046]; β_y < 0: no crossing up to -3.33 |
| Test set (`evaluation.solver_vs_llm.build --pool main`) | 118 of 120 combinations kept (2: no unused student matches); 60 test, 10 dev, 10 infeasible (all UNSAT for both solvers); no invalid plan; both solvers proven in 31 cases, all agree; 2 value differences, each with an unproven solver |
| Seeds (`sensitivity seeds`, 10 x 300) | Graduated 0.852 (sd 0.024, 0.817-0.897); within 8 semesters 0.610 (sd 0.038); failed first attempts 0.069 (sd 0.006); `data/analysis/main/report.md` |

Pool `main` graduates 0.80, below the seed range at n 300 (0.817-0.897): seed 1 at n 200 is a
different draw from seed 1 at n 300, and 0.80 is 2.2 seed-sds below the mean.

## 6. Seed variability (`sensitivity.py`)

The one-parameter-at-a-time and global analyses were deleted (plan I.2). What remains: base
values, 10 seeds x 300 students, the between-seed spread of the pool outcomes
(`data/analysis/<name>/report.md`). The assumptions that can change the solver-versus-official
comparison are scanned for their break-even in `evaluation/plan_quality/breakeven.py`.

## 7. Known limits

- **Improvement retakes** of passed courses are not generated (user, 2026-12-03), though two real
  records have them; the GPA counts each course's highest grade.
- **Not calibrated.** The agent's rates (`rank_noise`, `p_drop`, `p_drop_shock`, `p_summer`, summer
  load) are placeholders, because four per-term records cannot estimate them. The anchor check
  (`data/main/anchors.md`) is a comparison, not a fit. A heavier semester lowers grades only through
  `workload_effect`, 0 at base.
- **The agent knows its true fail risk** (plan I.4): its drops are better aimed than a real
  student's, so failed attempts may be slightly underestimated.
- **Course difficulties** are random and redrawn with each seed, not taken from real courses.
- **Free electives** are placeholder codes `ELECTIVE_j`, not real courses.
- **Rules not modelled** (`docs/ATTRITION.md`): discipline, suspension, approved leave, deferrals, the GPA ≥ 2.0 condition for graduation courses, the graduation CPA
  condition, language and other non-course conditions.
- **One curriculum, one cohort.** Infeasible cases are made by mutation in `evaluation/solver_vs_llm`.

## 8. Known inconsistencies

| # | Inconsistency | Effect |
|---|---|---|
| 1 | **Improvement retakes.** The planner plans a requested retake of a passed course (HI, request `retakes`); the generator never makes one (section 7). | No synthetic case exercises HI until the input builder adds it. |
| 2 | **Free electives.** Records use placeholders `ELECTIVE_j`, the planner slots `FREE_k`; `plans.to_slots` maps one to the other. `Curriculum.free_slots` lists the free-slot codes as options, not as what is still owed: 3 codes after semester 4 with 0 to 4 placeholders passed (checked 2026-12-09). | None for the solvers: the passed `ELECTIVE_j` count toward the free group's 9 credits (checked 2026-12-09: with 3, 2, 1 passed, CP-SAT plans 0, 1, 2 more). The agent counts its own passed placeholders. |

## 9. Updating the data

**Guidelines.**
- A pool is regenerated whole, never edited. Step 1 refuses an existing pool: move the old
  folder away first.
- Keep each pool's size and seed (in its `pool.json`): `main` n 200, seed 1.
- Input first, data second: when the offering history or a review changes, rebuild
  `offered_terms` before any pool.
- Pilot first: a small pool must pass `checks pool` with no record problem before the full pools run.
- The test set of `evaluation/solver_vs_llm` is what the solvers and the LLM are compared on:
  build it from the new pool only when that is decided explicitly.
- Afterwards every number of `docs/latex/main.tex` that comes from these outputs is re-read from
  its command (`docs/latex/NUMBERS.md`), and section 5 here is updated.

**Commands** (from `pipeline/`, in order):

```
# 0. input (only when the offering history or a review changed)
python -m profiling.offerings --pull                # backend running; -> profiling/reports/hcmut/
python -m instances.importers.hcmut.offerings       # offered_terms in the curricula, reviews applied
python -m pytest synthetic/tests -q
python -m synthetic.official_plan                   # step 0 check

# 1. pilot
python -m synthetic.run --pool pilot --n 20 --seed 1 --workers 4
python -m synthetic.checks pool --pool pilot        # record_problems must be []

# 2. pool
python -m synthetic.run --pool main --n 200 --seed 1 --workers 4
python -m synthetic.checks pool --pool main
python -m synthetic.summary --pool main
python -m synthetic.anchors --pool main
python -m synthetic.sensitivity seeds  --name main --n 300 --seeds 1-10 --workers 4
python -m synthetic.sensitivity report --name main

# 3. downstream
python -m evaluation.plan_quality.run --pool main --workers 4     # steps 3a, 3r, 4, 5 (break-even), viz: condition A
python -m evaluation.plan_quality.run --pool main --steps 3r,4,5,viz --workers 4   # A: re-solve its flagged plans at 240 s only

# 3b. solver conditions B and C (DESIGN.md B2; each after its pilot)
python -m evaluation.plan_quality.run --pool main --load-mapping preferred --workers 4            # B -> solver-asp_opt-preferred/
python -m synthetic.run --pool main-nosummer --n 200 --seed 1 --no-summer --workers 4             # C: the pool
python -m synthetic.checks pool --pool main-nosummer
python -m synthetic.sensitivity seeds --name main-nosummer --no-summer --n 300 --seeds 1-10 --workers 4   # C: seeds
python -m evaluation.plan_quality.run --pool main-nosummer --load-mapping preferred --workers 4   # C
python -m evaluation.solver_vs_llm.build --pool main              # writes frozen/testset.json, review.md
python -m evaluation.solver_vs_llm.report
```
