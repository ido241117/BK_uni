# Synthetic pipeline and agent model: comparison and redesign (2026-12-03)

**Status: approved and implemented (2026-12-03); agent part superseded the same afternoon.** The agent now follows no plan and the real records are anchors only (`AGENT-MODEL.md`). The case pipeline below stands. Original status: The agent is in `agent.py` (`AGENT-MODEL.md`),
the case pipeline in `evaluation/partial_record_testset/` (its `README.md`). Decisions taken: plan follower with
rates; LLM next, so the case pipeline is built LLM-ready; load levels light 14 / preferred / heavy
25; horizon levels none / exact / minimum + 1. Two changes during implementation: the internship is
registered before overdue courses when due (section 4.2), and both solvers get the internship's
summer exception (section 3). The text below is the proposal as approved. It compares the current pipeline with Part B of `docs/test-case-construction-plan.md`
(a suggestion, not an instruction), then proposes a new plan and a new agent model.

Inputs read: `DESIGN.md`, `AGENT-MODEL.md`, `README.md`, `REPORT.md`, the code, Part B, the real
records (`docs/REAL-STUDENT-RECORD.md`, 4 students per term; `docs/DB-STUDENT-RECORDS.md`,
4 students per curriculum block).

Decisions already made by the user and kept here: the official plan is a recommendation only, and
each course's semester is drawn from the official plan and the real records (2026-12-03); semester 1
is fixed by the university; PE and military are graduation requirements, not planned; free
electives stay placeholders; the highest grade counts; **no improvement retakes** (2026-12-03);
attrition follows `docs/ATTRITION.md`; English transfer credit as in `README.md` section 4.

---

## 1. The two pipelines side by side

The two pipelines answer different questions.

- **Current:** "how would a cohort of students move through the program, and how do solver plans
  compare with the official plan for them?" It simulates every student's whole career, then cuts
  planning cases out of the records (steps 0-3 here, steps 3-5 in `evaluation/cohort`).
- **Part B:** "which planning cases make a fair, covering, verified test set?" It uses the ABM only
  to make one transcript realistic, and gets coverage from factor settings it controls.

| Part B step | What it asks | Current pipeline | Gap |
|---|---|---|---|
| B1 scope | One program, one catalog year | CS-2023-KHMT, cohort 2023 | None |
| B2 factors | ~5 factors: progress, failed courses, transfer, remaining terms, load limit, interests | Progress, fails, transfer and interests vary only as the ABM happens to produce them; remaining terms and load limit do not exist | **Large**: no controlled factors; rare situations stay rare |
| B3 sampling | Factor combinations from the product, seeded, no repeats; optional pairwise coverage | Seeded draws of (student, k) by a k mix and record type (`cases.select_cases`) | **Large**: samples records, not factor combinations |
| B4 ABM + injection | ABM transcript up to the stage, then apply factor settings; one structured record per case | ABM transcript and cut: yes. Injection: no | **Medium**: injection step missing |
| B5 solve and filter | Both solvers, same optimum, proven; log discards | Done for the ASP benchmark (`evaluation/benchmark/build.py`) | Small: reuse |
| B6 binding constraints | Horizon and load limit set from the solver minimum | None | **Large** |
| B7 features | Remaining required courses, solver minimum terms, solve time, optionally number of plans | k, record type, fails, skips, solve times, optima | Medium: remaining courses and minimum terms missing |
| B8 tiers, dev/test | Tiers by remaining required courses; 20 per tier test, 10 dev, disjoint, deduplicated | Grouped by k; no split | **Large** |
| B9 infeasible | 10 cases by known mutations, confirmed by both solvers | None (every case has a plan) | **Large** |
| B10 review | 22 records checked against a checklist | None | Medium (manual) |
| B11 templates | One fixed prompt template | None | Medium |
| B12 freeze | Code, seed, solver versions, final records | Done for the ASP benchmark | Small: reuse |

What the current pipeline has that Part B does not ask for: whole-career records, attrition
(warnings, suspensions, withdrawal), fees, the cohort comparison of solver vs official plan
(`evaluation/cohort`), sensitivity analysis. These serve the cohort question, not the test set.

## 2. Problems in the current agent (from the code, the pilots and the real records)

| # | Problem | Evidence |
|---|---|---|
| 1 | **Weights are guesses that set the outcomes.** Five utility weights with no data behind them decide how often the agent drops a course, and so the on-time rate | `drop_hardest` in about a quarter of terms; 21.5% graduate within 8 semesters (pool seed 1). Real: 4 of 4 per-term records graduate within 8 (one in 7); the 4 DB students have 106-118 credits at semester 261 |
| 2 | **Summer is scored against the main-semester load** (flaw 2 of `AGENT-MODEL.md`) | With summer `ahead` (2026-12-03) opted-in students fill most summers to the 12-credit cap; real: 2-6 credits, 2 of 4 students use summers |
| 3 | **Summer opt-in ignores cost** (flaw 1), and the cost term is too weak (flaw 3) | `AGENT-MODEL.md` §5 |
| 4 | **The utility's parameters are not observable.** No real data can fix `w_load` or `panic_gain`; every quantity we can observe (drop rate, summer use, credits by semester) is a downstream effect of several weights at once | Sensitivity: the weights move the bundle choice, not graduation (`README.md` §6) |
| 5 | **Real behaviours absent**: courses taken earlier than the official plan; summer for new courses | Fixed 2026-12-03 by the combined plan and `ahead` (problem 2 remains) |

## 3. Proposed pipeline

**Goal:** partial student records (a record cut after k semesters, plus the case settings) that
every solver gets as the same structured input: the ASP versions and CP-SAT now, an LLM next
(user, 2026-12-03). One record is the single source of the ASP facts, the CP-SAT data and the
LLM prompt. Steps 0-2 (inputs, population, records) stay as the realism source; cases are then
built the Part B way. `evaluation/cohort` keeps using the records unchanged.

```
Step 0  Inputs         curriculum, official plan, real records, rules, fees, grade scale
Step 1  Population     traits (section 4.1)
Step 2  Records        agent (section 4) + score model + attrition -> one transcript per student
Step 3  State pool     every (student, k) cut of every record, with its natural factors
Step 4  Combinations   factor combinations per tier, seeded, no repeats, pairwise coverage
Step 5  Cases          per combination: pick a matching state, set the input factors
Step 6  Solve, filter  both solvers; keep if both prove the same optimum; log discards
Step 7  Bind           horizon "exact"/"+1" from the solver minimum; re-solve and re-filter
Step 8  Features       remaining required courses, minimum terms, solve times, (number of plans)
Step 9  Tiers, sets    tiers by remaining required courses; 20 per tier test, 10 dev; dedupe
Step 10 Infeasible     10 mutated cases, confirmed by both solvers
Step 11 Review, freeze 22-record review; prompt template; freeze with seeds and versions
```

### 3.1 Factors (step 4)

| Factor | Levels | Natural (from the record) or set (in the input) |
|---|---|---|
| Progress | early (k = 1-2), middle (3-4), late (5-7) | Natural |
| Open failed courses | 0 / 1 / 2+ | Natural |
| Transfer credit | none / English | Natural (trait) |
| Remaining terms | generous (no limit) / exact (= solver minimum) / minimum + 1 | Set: `graduate_by` |
| Load limit | light (max 14) / preferred (student's band) / heavy (max 25) | Set: `max_credits` |
| Interests | none / 1-2 tags | Set (the trait, or cleared) |

Tiers come from remaining required courses (step 9), not from progress, as Part B says.

The utility (or agent) parameters do not replace these factors: they shape the mix of records,
not the case. Natural factors are selected, not generated: in the 200-student pilot pool every
progress × open-fail cell has 45-403 cut states, so no injection is needed. Only the remaining
terms and the load limit are new, and both are planner inputs no agent parameter sets.

### 3.2 Infeasible mutations (step 10)

`graduate_by` below the solver minimum; `max_credits` below what the remaining courses need within
the horizon; a required course made unavailable before the horizon ends. Each confirmed by both
solvers, with the mutation recorded.

## 4. Proposed agent model

The agent only has to make the transcript up to a cut realistic: which courses are passed or failed
by semester k, at plausible loads, with summers used as real students use them. I propose replacing
the utility with a **plan follower with stochastic deviations**, whose parameters are rates we can
observe and calibrate.

### 4.1 Traits

| Trait | Distribution | Change |
|---|---|---|
| Ability θ | N(0, 1) | Kept |
| Specialization | Uniform over the 5 | Kept |
| Interests | 1-3 tags weighted by specialization | Kept |
| Load cap (max credits per main semester) | round(N(18, 1.5)), clipped to [14, 22] | Kept (real per-student maxima 18-19) |
| Summer user | Bernoulli(p_summer) | **Replaces** early-finish preference > 0.5 and cost sensitivity |
| Summer load | Uniform{2, ..., 6} credits | **New** (real summers: 2, 5, 6 credits) |
| English requirement | As now | Kept |

### 4.2 Each term

**Plan:** `plans.combined_spec` (per-course draw from the official plan and the real records,
prerequisites repaired). Kept.

**Main semester k:**
1. k = 1: the plan's semester-1 courses (the university sets it).
2. Otherwise: failed courses first, then overdue plan courses, then this semester's plan courses,
   legal ones only, greedily within the load cap (at most 25).
3. If this is under 11 credits, add later plan courses that are legal now until 11 is reached
   (real students pull courses forward); if still under 11, register what is possible (the attrition
   rules then apply).
4. **Deviation:** with probability p_drop (p_drop_shock after a semester with a fail or a warning),
   drop the hardest course, if the rest still reaches 11 credits.
5. Internship placement as now (a term followed by a summer, within semesters 1-8).

**Summer** (summer users only): failed courses first, then plan courses from the next semesters
that are legal in summer (offered, level, prerequisites), within the student's summer load. Non-users
register nothing.

### 4.3 Parameters and calibration targets

| Parameter | Base (range) | Target it is set against |
|---|---|---|
| p_drop | 0.05 (0-0.2) | Share graduating within 8 semesters among students of average-or-better ability; credits after 6 main semesters (real: 100-115 in the per-term records; 106-118 in the DB exports at semester 261) |
| p_drop_shock | 0.25 (0-0.5) | Same targets, among students with a fail |
| p_summer | 0.5 (0.25-0.75) | Real: 2 of 4 per-term records use summers (sample too small to estimate) |
| Summer load | U{2..6} | Real summers: 2, 5, 6 credits |

The score model, attrition rules, internship rule, English transfer and course difficulties are
unchanged.

### 4.4 What this gives up

The cost and risk reasoning of the utility (fees, expected failed credits) goes. Its effect is
folded into p_drop and p_summer, which can be read off data; the utility's weights cannot. Fees are
still computed for the cohort evaluation. If you want cost-aware summers back later, p_summer can
become a logit on cost sensitivity (`AGENT-MODEL.md` §6) once there is a target.

## 5. Code changes if approved

| Keep | Change | Remove |
|---|---|---|
| `population.py` (θ, specialization, interests, load, English), `grades.py`, `regulations.py`, `simulate.py`, `real_records.py`, `plans.combined_spec`, `checks.py`, `recovery.py`, `cases.cut_state`/`state_input` | `agent.py` → plan follower (section 4); `config.toml` `[agent]`; `cases.py` → state pool and factor sampling (steps 3-5); `evaluation/benchmark/build.py` reused for steps 6-8 | Utility, options `plus_one`/`catch_up`/`all_left`, Gumbel choice, `cost_sensitivity`, `early_pref`; `sensitivity.py` parameter lists follow the new `[agent]` |

New: steps 7-11 (binding, features, tiers, infeasible mutations, freeze), probably in
`evaluation/` beside `evaluation/benchmark/build.py`, since they need the solvers.

## 6. Decisions needed

1. **Scope:** answered 2026-12-03: the LLM comes next, so build steps 3-11 LLM-ready now (the
   dev/test split and the prompt template matter only for the LLM; the rest serves the solver
   comparison too).
2. **Agent:** the plan follower with rates (section 4), or keep the utility and fix flaws 1-3
   (`AGENT-MODEL.md` §6)?
3. **Factor levels** (section 3.1): especially the load-limit levels (light 14 / heavy 25) and
   whether "minimum + 1" or "generous" is the third horizon level.
