# Planner parity

The planner (`pipeline/planner/`) has more than one solver. Parity means every solver reads
**the same input**, enforces **the same hard constraints**, accepts **the same request fields**
and ranks plans by **the same soft goals**, so that comparing solvers measures the solvers, not
their inputs. This file tracks where the solvers still differ, why, and how to close each gap.
The rules themselves are in [CONSTRAINTS.md](CONSTRAINTS.md), the features in
[FEATURES.md](FEATURES.md), the inputs in [USER-INPUT.md](USER-INPUT.md).

Solvers today: **CP-SAT** (`planner/solvers/cp_sat/cpsat/solver.py`, the one students use) and the **ASP
engine** (`planner/solvers/asp/asp_set/`). Every claim below was read from the code or measured on
2026-11-28, unless marked *reasoning*.

---

## 1. How parity is kept

| Mechanism | Where | What it guarantees |
|---|---|---|
| One input | `planner.model.input.to_planner_fixture` / `load_fixture`; the web backend sends the same shape | Same curriculum, student record, request and policy for every solver |
| One normalization | `planner/model/normalize.py` | Same condition courses, specialization lists, free-elective slots, total credits |
| Shared rule functions | `planner/model/facts.py`: `credit_limits`, `is_offered`, `summer_allowed`, `graduation_needs`, `year_thresholds`, `preference_order`, `goal_order`, … | Same bounds, offering and summer rules, thresholds and goal order; no solver keeps its own rule values |
| One goal list | `facts.preference_order` for ordinary goals; `facts.goal_order` adds R1 only with a previous plan (CONSTRAINTS.md 2–3) | Same goals in the same order; solver-specific goals come after the shared ones |
| Capability declarations | `CAPABILITIES` in each solver, `facts.check_capabilities` | A request field or goal a solver lacks gives a warning (or an error with `strict=True`), never a silent skip; each result lists the goals used |
| Independent referee | `evaluation/validate.py` | Every plan of every solver is checked against the hard rules with code no solver shares |
| Cache fingerprints | `registry.shared_model_files` in every solver fingerprint | A change in shared planner code invalidates every solver's cached results |

---

## 2. Capability matrix

### 2.1 Request fields

| Field | CP-SAT | ASP | Note |
|---|---|---|---|
| `in_progress_results`, `locked`, `not_offered`, `graduate_by`, `max_credits`, `semester_limits`, `summer_opt_in`, `skip_semesters` | ✓ | ✓ | |
| `offered` | ✓ | ✓ | Overrides `offered_terms` for the named course-term pair |
| `assumed_fail` | ✓ | ✓ ASP planner; legacy core only | The ASP planner (`asp_opt`) reads it; the legacy core states it since 2026-12-12, but the legacy adapter does not translate it (the speed study adds the facts, `engines.study_facts`) |
| `frozen_semesters` | ✓ | ✓ ASP planner; legacy core only | As `assumed_fail`; removed from the web page |
| `semester_targets` (goal ST) | ✓ | ✓ | Absolute load–target deviation in both engines |
| `interests` (goal TA) | — | ✓ | ASP only |

### 2.2 Goals

| Goal | CP-SAT | ASP |
|---|---|---|
| ST, S1, S2, S4, S5, S6, S7, S8, S10, S11, OH | ✓ | ✓ (same definitions) |
| R1 revision objective (`previous_plan`) | ✓ | ✓ | Separate from normal goals and UNSAT repair; see CONSTRAINTS.md 3 |
| RT, FEE, LO, TA (`facts.SOLVER_GOALS`) | — | ✓ |

### 2.3 Revision, repair and explanation modes

| Capability | CP-SAT | Legacy ASP | ASP planner (`asp_opt`) |
|---|---|---|---|
| Generate | ✓ | ✓ | ✓ |
| Previous-plan revision (R1) | ✓ | ✓ | ✓ |
| Supplied-plan hard-rule validation (`validate_plan`) | ✓ shared | ✓ shared | ✓ shared |
| Heuristic UNSAT explanation and one-choice repair suggestions (CLI) | ✓ | via CP-SAT CLI | via CP-SAT CLI |
| Exact solver-based draft check, all other placements forbidden | ✓ evaluation locks/`not_offered` | ✓ evaluation constraints/bans | ✓ `Planner.check` |
| Draft violation instances with best elective counting | — | — | ✓ |
| Minimum correction sets (repair) | — | — | ✓ |
| Minimal UNSAT explanations | — | — | ✓ |

CP-SAT's `planner.cli._explain_unsat` heuristically retries individual student-choice relaxations,
reports pin/rule diagnoses and supplies one-click fixes; it does not enumerate minimum correction
sets or minimal conflicts. This CLI diagnosis also runs after another engine returns UNSAT. Every
solver's supplied plan can be checked by the independent `validate_plan` validator. In the
constraint-case adapters CP-SAT and legacy ASP also perform exact solver-based draft checks: CP-SAT
locks supplied cells and closes every other future placement; legacy ASP requires each supplied cell
by a constraint and bans every other one (not by pins, which are also the student's locks). Neither
closes the term of an assumed failure, which is input, not a supplied cell (2026-12-12). These
return acceptance/status. Optimized ASP's `Planner.check` additionally returns `viol` instances and
chooses the best elective counting. Minimum repair and minimal explanation remain ASP-planner modes
through `asp_opt.driver.Planner`.

R1 is not UNSAT repair: it preserves previous course placements where possible after the school-load
safeguard.

### 2.4 Rules and reports only one solver has

| Item | Only in | Status |
|---|---|---|
| Frozen terms, assumed failure (CONSTRAINTS.md HF, HA) | — | Closed: CP-SAT, the ASP planner and the legacy core implement both (legacy core 2026-12-12; its adapter does not pass the requests). Absolute pins (former HP) removed from every solver on 2026-12-02 |
| GPA, tuition, external requirements, majors (reports) | ASP | See 4 (recommendation for CP-SAT) |

---

## 3. Open parity issues

| # | Issue | Evidence | Recommendation |
|---|---|---|---|
| P1 | **ASP does not prove optimality on real-size cases** | KHMT demo student: not proven after 180 s with 1 thread (about 30 s before 28/11, when ASP planned under the hard 14–21 credits of the former `policy.lp`). Its best plan had the optimal CP-SAT values of every shared goal in every case measured (KHMT, two synthetic students) | Compare at a fixed budget (the evaluation's conflict limit) and report "not proven" honestly; or profile the encoding first, then tune (grounding of the credit sums, symmetry) |
| P4 | **`year_credit_thresholds` slows CP-SAT** | Both solvers and the validator support the hard gate, and current CS-2023-KHMT now sets `[28, 56, 84]` (M = 28; reviewer decision 2026-12-07). A previous from-enrollment measurement with those values did not prove optimality within 60 s (graduation 271, unproven); QĐ 285 supplies the rule and QĐ 1260 subsequently repealed its basis, which the project deliberately overrides | Reformulate the CP-SAT constraint (one accumulated-credit variable per term with `only_enforce_if`, instead of a sum per course and term), then measure at the review/rerun gate |
| P5 | **Raw objective values differ** | S1 is a term index in ASP, a plan position in CP-SAT (constant offset) | Always compare through `planner.model.report.objective` (recomputed from the plan), as the tests do |

---

## 4. Recommendations for CP-SAT

Only the ASP engine computes GPA, tuition and external requirements. For a full comparison,
CP-SAT should add them as reports, and tuition as goal FEE. *Reasoning, not built:*

- **GPA.** It depends on the history only, not on the plan: compute it once in Python from
  `fixture["student"]["attempts"]` and `fixture["policy"]["grading"]`, as a shared function both
  solvers report; the ASP value becomes a cross-check. Known answers: the 7 oracle students of
  `instances/hcmut/students/khmt2023-oracle.json` (test `test_engine_gpa_matches_the_oracle`).
- **Tuition (goal FEE).** Fee per term = tier(load): one Boolean per (term, tier) with the load
  inside the tier bounds, and a linear fee expression. `instances.policy.fee_tiers` gives the
  tiers; the ASP test `test_tuition_is_computed_from_the_policy` gives a hand-computed answer.
- **External requirements.** Plan-independent like GPA, except the end-of-year deadlines: a
  shared Python report from `fixture["policy"]["external"]` and the progress covers both solvers.
- **Interests (goal TA).** `instances/hcmut/course-tags.json` gives each course's tags; the goal
  is a weighted sum over planned electives.
- **New solver fields.** When a solver gains a field or goal, update its `CAPABILITIES`, add the
  same-answer case to `planner/tests/test_parity.py`, and move the row in section 2.

---

## 5. How parity is checked

| Check | Test |
|---|---|
| Same rule on both solvers: course level by credits | `test_parity.py` |
| Policy compiled for ASP equals the former hand-kept policy | `test_parity.py::test_policy_compiler_reproduces_the_former_policy_lp` |
| Validator as referee | every solver test calls `validate_plan` |

Measured on 2026-11-28: KHMT
demo both graduate in 262 with the same shared-goal values; two synthetic students from
enrollment both graduate in 252 with the same shared-goal values.

Measured on 2026-11-30, after the ASP encoding was aligned with knowledge_representation.pdf
(ASP 1 thread; CP-SAT proven optimal in every case; every plan valid):

| Case | Graduation (CP-SAT / ASP) | Shared goals | ASP status |
|---|---|---|---|
| KHMT demo, `base` | 262 / 262 | identical | not proven at 60 s |
| KHMT program from enrollment (history cleared) | 262 / 262 | identical | not proven at 120 s |
| Same, summers 243 and 253 opted in | 261 / 261 | differed before the 2026-12-08 allocation fix | not proven at 120 s |
| Same, two group-A courses pinned | 262 / UNSAT | — | historical hard `max_count` behavior; now origin allocation only, with surplus to free electives |

---

## 6. Resolved

What differed before, and how it was resolved.

| Issue | Was | Resolution |
|---|---|---|
| Two curriculum files for one program | `cs_2023` (ASP command) vs `CS-2023-KHMT`; 18 relations hard in one, recommended in the other | `cs_2023` merged into `CS-2023-KHMT` and deleted; recommended relations are soft prerequisites (S6) in both solvers |
| Rule values | ASP read 14–21 credits from a hand-kept `policy.lp` | Every bound from the input; `policy.lp` replaced by `planner/solvers/asp/asp_set/policy.py` (compiles grading, tuition, graduation GPA, external requirements from the JSON) |
| Regular-term minimum | Hard 14 in ASP, soft 11 (S11) in CP-SAT | Soft in both |
| Graduation-course thresholds | CP-SAT counted strictly before the term; ASP and validator through the term | Through the course's own term, the course excluded, everywhere (also in the request report) |
| Summer rule | ASP opened every summer to every course once any summer was opted in | Per-term opt-in, `offered_terms` and project exclusion in every solver |
| Offering and internship placement | `summer_history` filtered only summer; CP-SAT and legacy ASP allowed internships into closed summers | `offered_terms` governs parts 1/2/3 everywhere; internships have no placement bypass |
| Internship fills the next term; no-gap goal | ASP only | Removed |
| Course level by credits | CP-SAT only, no canonical field | `planning.year_credit_thresholds`, both solvers and the validator |
| Goals | Different lists; only S1 shared | One ordinary goal list including ST; R1 is shared revision behavior, not a normal preference. S3 was renamed R1 and S9 retired in favor of existing H8 offering input |
| Student record | Grades, attempt terms and external progress never reached the solvers; ASP read keys nothing wrote | Carried in the planner input; ASP retakes, GPA and progress from it |
| Unsupported request fields | Silently ignored by ASP | Capability declarations, warning or strict error |
| Offering history | ASP read a key nothing wrote | Goal OH from `offering_history`, as CP-SAT |
| Standalone ASP command | A second ASP path with its own loaders | Deleted; only the policy compiler kept |
| 0-credit courses | Military training (MI1003) still planned | Every 0-credit course is an external requirement, never planned by either solver |
| School loads and targets (2026-12-07/08) | School maxima were hard; targets could raise personal caps and the validator disagreed | Regular 11–25 and summer 12 are soft S11 references. Actual under/overload gives `low_credits` / `high_credits`; S11 precedes S1, student limits remain hard and targets never raise them. Validator, evaluation and synthetic standing agree |
| Study year and relations (2026-12-07/08) | Cohort-year prompts and profiling disagreed with M = 28; profiling excluded prior | HCMUT uses `[28,56,84]` and first-digit levels everywhere. HT/prior is a hard prerequisite; SHT is corequisite. Adapters, evaluation prompts and profiling agree |
| Free-elective allocation and `max_count` (2026-12-07/08) | ASP forced remaining free placeholders and rejected surplus; CP-SAT/validator could fractionally double-count nonuniform credits; no outside-course or zero-credit free-pool path | Whole-course single-group allocation everywhere: origin surplus and known outside courses can fill free electives, including when its requirement is zero. `max_count` limits origin assignment only. Cases `free-elective/04`–`09` check surplus, origin-only `max_count`, outside candidates and fractional/double-count rejection. History is not arithmetically reduced before whole-course allocation. Raw outside credits count once for milestones across all pools; full constraint suite 149 rows, 0 failures on 2026-12-08 |
| Closed-term registration and scoring (2026-12-08) | Frozen pins could bypass summer opt-in in optimized ASP; fixed failures could occupy skipped or closed terms; optimized internship soft-goal scoring differed | Every implemented generator requires summer opt-in for frozen pins and a legal term for assumed failures. Validator checks those attempts too; repair retains documented soft relaxation. S7/S10 exclude internships (and S9 did before its retirement) in every solver and the shared scorer |

---

## 7. Files

| File | Role |
|---|---|
| `planner/model/input.py`, `normalize.py`, `facts.py` | Shared input, reshaping, rules, goal order, capability check |
| `planner/solvers/cp_sat/cpsat/solver.py` | CP-SAT and its `CAPABILITIES` |
| `planner/solvers/asp/asp_set/adapter.py`, `policy.py`, `core/*.lp` | ASP engine, policy compiler, `CAPABILITIES` |
| `planner/solvers/registry.py` | Adapters, fingerprints |
| `evaluation/validate.py` | Referee |
| `planner/tests/test_parity.py` | Parity tests |
