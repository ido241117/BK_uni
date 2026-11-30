# ASP engine

The second planner solver (`--solver clingo`). It reads the same planner input as CP-SAT
(docs/USER-INPUT.md, part 2), is held to the same rules and goals (docs/PLANNER-PARITY.md),
and returns the same result shape plus an `engine_report`.

The encoding is derived from the formulation in `docs/knowledge_representation.pdf` (the
extended study regulation of Hahn et al.): attempts, grades, one counted attempt per course,
a GPA, tuition, exogenous input and student input. It is an encoding of that formulation, not
a copy of it; where the encoding departs from the document, section 6 says why. How to call
the engine, timing and how to change it (Vietnamese): [ADAPTER.md](ADAPTER.md).

```
planner input (JSON) ──► adapter.build_program ──► facts ─┐
policy (fixture["policy"]) ──► policy.compile_policy ─────┤
                                                          ▼
   core/encoding.lp  core/extension.lp  <policy facts>  <adapter facts>
   core/translate.lp  core/exogenous.lp  core/student.lp  core/optimize.lp
                                                          │  Clingo (optimisation)
                                                          ▼
                     adapter._decode ──► result.make_result ──► evaluation/validate.py
```

---

## 1. Files

| File | Role |
|---|---|
| `core/encoding.lp` | Generic sets: `in/2`, `map/3`, the set declarations `empty`, `subseteq`, `equal`, `card`, `sum`, `sum_dom`, intersection `int(A,B)`. Knows nothing about courses |
| `core/extension.lp` | The regulation layer: calendar, groups, attempts, counted attempt, credited sets, requisites, offering, milestones, deadlines, loads, degree completion, GPA, external requirements (reported), tuition, soft-ordering data |
| `core/translate.lp` | The student record: attempt objects, grade and status of each recorded attempt, the history part of the credited sets |
| `core/exogenous.lp` | Input imposed by an authority: offering overrides `offer_x/3`, extra constraints written with the set declarations |
| `core/student.lp` | Student wishes: opt-in summers, skipped terms, load bounds, pins, bans, requested retakes, declared major, budget, interests |
| `core/optimize.lp` | Goals (one `#minimize` per goal, active only with a `goal/2` fact) and the shown atoms |
| `policy.py` | Compiles `fixture["policy"]` (grading, tuition, external) to facts. No load bound is a policy fact |
| `adapter.py` | `build_program` (input to facts, a pure function), `solve_asp` (Clingo), `_decode` (result), `CAPABILITIES` |

Terms are numbered from the student's first term: term `i` has part `((i + Q - 2) mod 3) + 1`
(`Q` = part of the first term); part 3 is the summer. `t` = number of recorded terms,
`n` = last plannable term (the request's `graduate_by`, else the end of the horizon).

---

## 2. Facts

### 2.1 Policy facts (`policy.py`)

| Fact | From |
|---|---|
| `term_parts(3)`, `term_part_type(P, regular|summer)`, `extra_semester_type(summer)` | HCMUT calendar |
| `scale/3`, `scale_role/2`, `default_scale(gpa_4)` | 4-point GPA scale and 10-point score scale (values x 100) |
| `grade_min_score/3`, `grade_points/3`, `grade_passing/1`, `grade_in_gpa/2` | `grading.grade_scale`. On the score scale a band is worth the midpoint of its range |
| `cnt_rule(best_pass)` | `grading.retake.counted_attempt = best_passed_else_latest_pending` (the only supported rule) |
| `min_gpa(gpa_4, 250)` | `grading.gpa.graduation_min` |
| `fee_rule(Type, Min, Max, Base, Rate, Over)` | `tuition.json` tiers of the curriculum's `program` (thousandths of the money unit) |
| `external_requirement/4`, `external_milestone/3,4` | `external.json`, requirements that apply to the cohort |

### 2.2 Adapter facts (`adapter.py`)

| Fact | Meaning | From the input |
|---|---|---|
| `group(G)`, `in(E, G)`, `elective_group(G)` | Curriculum groups (`g1`, `g2`, ...) | `course_groups` (normalized: the free elective becomes slots) |
| `map(l, G, L)`, `map(u, G, U)` | Credit bounds; partial (only what the data defines). Compulsory group: `l = u` = its credits; elective group: `l` = `required_credits` | same |
| `map(min_courses, G, M)`, `map(max_courses, G, M)` | Course-count bounds | `required_count`, `max_count` (only groups whose curriculum JSON has `max_courses`) |
| `map(l, total_degree, L)` | Degree credits = sum of the groups' lower bounds | same |
| `map(c, E, C)` | Credits | `courses` |
| `prereq_option(C, rK, A)`, `coreq_option(C, rK, A)` | One clause per relation (`rK` = position of the relation); a `prior` relation arrives as a prerequisite | `course_relations` |
| `recommended(B, A)` | Soft prerequisite (goal S6) | `course_relations` of type `recommended` |
| `course_level(E, L)`, `not_before(E, J)` | Course level; a level-L course only from the first term of study year L (cohort year) | `rules.course_level` |
| `milestone_before(E, Min)` | Instead of `not_before`, when the study year is reached by credits (`rules.year_by_credits`) | same |
| `milestone(C, Min)` | Internship / specialized project / thesis: `Min` credits through C's own term, C excluded | `graduation_courses`, `rules.graduation_thresholds` |
| `offered_slot(E, 1..2)` | Course without summer classes: projects (`summer_excluded`) and, when the history is a rule, courses never run in summer (`summer_history`) | same |
| `offer_x(E, I, false)` | Offering exception at one (course, term) | `offerings.records` with `not-offered`, `scenario.not_offered` |
| `opt_in(I)`, `summer_course(E)` | Summers the student opts into; courses that may always use a summer (the internship) | `summer_opt_in`, `rules.summer_courses` |
| `load_bound(Type, 0, Max)`, `formal_load(Type, Min, Max)` | Allowed load (hard, no minimum) and the regulation's load (soft minimum, goal S11) | `planner.model.facts.credit_limits` |
| `sem_max(I, X)`, `sem_min(I, X)` | Per-term load wishes | `max_credits`, `semester_limits` |
| `pin(E, I)`, `skip(J)` | Pinned course, term kept empty | `locked`, `skip_semesters` |
| `student_major(H)`, `major_group(H)`, `in(E, H)`, `map(l, H, L)` | Majors are groups earned by credits; a declared major is a constraint | `_specializations`, `target_specialization` |
| `taken(X, I)`, `map(g, X, G)`, `raw_score(X, V)`, `result(X, S)` | The record: one attempt object per recorded attempt (`E`, then `rt(E, 1)`, `rt(E, 2)`, ...) | `student.attempts`, else `student_courses` and myBK `scores` |
| `goal(Id, P)`, `pref_band/2`, `summer_band/2`, `wanted/1`, `prev/2`, `internship/1`, `summer_heavy/1`, `oh_pair/2`, `tag/2`, `interest/2` | Goal inputs, same definitions as CP-SAT | `facts.preference_order`, preferences, `previous_plan`, `offering_history`, `course-tags.json`, `interests` |
| `external_progress/3` | Progress on external requirements | `external_progress`, passed condition courses |

An in-progress course is a recorded attempt without a grade (status pending); with
`in_progress_results: fail` it gets `result(X, failed)`. Not emitted by the adapter, though the
encoding supports them: `ban/1,2`, `request/1` (improvement retake), `budget/1`, `deadline/2`.

---

## 3. What the encoding derives (`extension.lp`)

Section numbers of `extension.lp` in brackets; the formulation's names in *italics*.

- **Calendar [1].** `part/2`, `semester_type/2` (*τ*), `extra_term/1` (summers).
- **Groups [2, 4].** `in(E, m)` = courses of some group (*M*); `in(E, comp)` = courses of a
  compulsory group, with `subseteq(comp, ok)`: every compulsory course is passed or pending
  (*G1, compulsory*). An elective counts in at most one elective group (`counted/2`, the
  partial function *α* of *G3*). `sum(credit(G), c, geq|leq, ...)` for each defined bound
  (*G1*), `card(credit(G), ...)` for the course counts (*G2*). Only courses that count toward a
  group may be planned (`planned_base ⊆ credit(total_degree)`).
- **Attempts [2].** Attempt objects `E` (first attempt) and `rt(E, K)` (attempt K+1); `att/3`
  numbers them. Each object is in at most one term (*A1*); a planned retake follows the recorded
  attempts (*A2* by construction). One future retake per course is generated, and only when no
  recorded attempt is passed or pending, or on `request/1` (a search restriction).
- **Status and counted attempt [3].** Recorded attempts get passed / failed / pending in
  `translate.lp` (band of the score, else the grade, else `result`); planned attempts are
  pending. `cnt(E, X)` (*Definition 3*): the passed attempt with the best grade (later on ties),
  else the latest pending one, else the failed attempt with the best grade. `cnt_status/2`.
- **Credited sets [3].** `ok(I)` = courses with a passed or pending attempt in term I;
  `ok` = *Pass ∪ Pend*; `ok_before(J)` = *S<J*; `ok_by(J)` = *S≤J*.
- **Majors [5].** `major_credits/2`, `major_earned/1` when `l(H)` is reached.
- **Requisites [6].** For every clause, one option credited in an earlier term (*M3*) or by the
  same term (*M4*). `kn_broken/2` for a broken recommended order (soft).
- **Offering [7].** `offered_reg/2` from `offered_slot/2` (undeclared = every term), overridden
  by `offer_x/3`: `offered/2` (*Offer ⊕ Offer_x*). Planning a course where it is not offered is
  rejected (*M1*).
- **Milestones [8].** `not_before/2`; `milestone_before/2` (*M2*, credits before the term);
  `milestone/2` (*M2*, through the term, the course excluded).
- **Deadlines [9].** `deadline(G, J)`: `G ⊆ S≤J`. Supported, not used by the HCMUT instance.
- **Loads [10].** `sum(s(I), c, leq, Max)` from `load_bound/3`; `deficit/2` below `formal_load`'s
  minimum in a term before the last used one (goal S11); `semester_credits/2`,
  `semester_earned/2`, `total_planned/1`. A 0-credit term is a skipped term.
- **Degree [11].** `group_met/1`, `total_credit/1`, `degree_complete/0`.
- **GPA [12].** `gpa(Scale, G)` (*Definition 4*): credit-weighted mean over the counted attempt of
  the **record** (`rec_cnt/2`, recorded attempts only), rounded half-up once; failed grades count.
  `gpa_best_case/1`, `gpa_required_avg/1`, `gpa_already_satisfied/0`,
  `gpa_requirement_impossible/0` against `min_gpa/2` (a report, see section 6).
- **External requirements [13].** `ext_missed/2`, `ext_pending/3`, `graduation_blocked/1`,
  `ready_to_graduate/0`. Reports only.
- **Tuition [14].** `fee/2` per billed term from `fee_rule/6`; with fee rules, a billed term
  without a matching rule is rejected.
- **Earliest term, ordering, tags, slots [15–17].** `can_at/2`, `ready_by/2` (static);
  `order_violation/3` for `soft_order/1`; `tag/2`, `oh/2`; symmetry breaking over
  interchangeable electives (`elective_class/3`); `elective_slot/2`, `slot_option/2`.

`student.lp`: summers stay empty unless `extra_sem = 1`, and in a summer without `opt_in` only
`summer_course/1` courses may be placed; `skip/1`, `sem_min/2`, `sem_max/2`, `pin/2` (a pin
does not make a course offered), `ban/1,2`, `request/1`, `student_major/1`, `budget/1`,
`score/2` from `interest/2`.

---

## 4. Goals (`optimize.lp`)

The request decides which goals are on and in which order (`planner.model.facts.preference_order`);
the adapter emits `goal(Id, P)` for each active goal this engine implements, higher `P` first.

| Goal | Minimised | Same as CP-SAT |
|---|---|---|
| S1 | Last used term | yes (raw value is a term index; compare through `planner.model.report.objective`) |
| S2 | Credits of every planned attempt | yes |
| S3 | Pairs of the previous plan not kept | yes |
| S4 | Wanted courses not planned | yes |
| S5 | Heaviest future term | yes |
| S6 | Broken recommended orders | yes |
| S7, S8 | Credits outside the summer / regular band | yes |
| S9 | Level-3+ credits in summer | yes |
| S10 | Summer credits (internship excluded) | yes |
| S11 | Credits below the regular minimum, before the last used term | yes |
| OH | Placements where the course has not run in that part of the year | yes |
| RT | Late retakes of failed courses; voluntary retakes | ASP only |
| FEE | Future tuition | ASP only |
| LO | Late placement of level-1/2 courses | ASP only |
| TA | Interest score of planned electives (maximised) | ASP only |

Goal ST (semester targets) is CP-SAT only. `CAPABILITIES` in `adapter.py` lists what this
engine implements; a request field or goal it lacks gives a warning (an error with `strict=True`).

---

## 5. Output

Shown atoms (`optimize.lp`): `plan(X, I)` for every planned attempt, plus the report atoms
(`semester_credits/2`, `semester_fee/2`, `cnt/2`, `cnt_status/2`, `rec_cnt/2`, `credited/1`,
`passed_course/1`, `assumed_pass/1`, `must/1`, `gpa/1,2`, the GPA requirement atoms,
`major_credits/2`, `major_earned/1`, the external requirement atoms, `elective_slot/2`,
`slot_option/2`, `interest_match/2`, `course_note/2`, `oh/2`, `kn_broken/2`, `deficit/2`,
`degree_complete/0`, `ready_to_graduate/0`).

`solve_asp` returns the common result (`result.make_result`) and `engine_report`:

| Key | Content |
|---|---|
| `objective` | `[{level, priority, value}]` per active goal |
| `gpa` | `{"gpa_4", "score_10"}` of the record; `gpa_best_case`, `gpa_required_avg` and the flags `gpa_already_satisfied`, `gpa_requirement_impossible` when present |
| `majors` | `[{code, credits, earned}]` |
| `fees` | Tuition per planned term (thousandths of the money unit) |
| `recommendations_broken`, `offering_misses`, `load_deficits` | Soft-goal violations |
| `graduation_blocked`, `external_missed`, `external_pending` | External requirements |
| `course_tags`, `interests` | Tags of planned courses; planned courses per requested interest |
| `degree_complete`, `ready_to_graduate` | Engine flags |
| `ground_and_solve_ms`, `stopped_by` | Time; `proven`, `time_limit` or `solve_limit` |

`status`: `OPTIMAL`, `SAT_NOT_PROVEN_OPTIMAL` (a plan, optimality not proven), `UNSAT`,
`TIMEOUT` (no plan in time).

---

## 6. Where the encoding departs from knowledge_representation.pdf

Team decisions of 29–30/11/2026 unless stated; the data (the database) wins over the document.

| Document | Encoding | Why |
|---|---|---|
| Deadline for mathematics, `H_math ⊆ S≤6` (2.5) | Not stated (`deadline/2` exists, no fact) | Decision: no math deadline (the PDF still states it) |
| Prior module *M5* (2.5) | A `prior` relation is a prerequisite | Decision: prior = prerequisite |
| Graduation GPA ≥ 2.50 as a constraint (2.5) | Report (`gpa_requirement_impossible`) | Every future attempt is ungraded, so the bound would reject all plans or none; parity with CP-SAT |
| Course level by credits, `33·(level-1)` (2.5) | By cohort year (`not_before/2`); by credits only with `rules.year_by_credits` (not set for KHMT) | Decision: the rule of the data (`policy/regulation.json` `level_min_year`) |
| Offer = true everywhere (2.1) | Courses without summer classes are offered in parts 1 and 2 only | The summer rule of both solvers (`facts.summer_allowed`) |
| External requirements left out (2.1) | Reported, never constrain a plan | Decision: reports only |
| `|C_H| = 1` for groups A, B, D (2.5) | Enforced (`max_courses`); CP-SAT does not | Decision: ASP only (PLANNER-PARITY 2.3) |
| Retakes unlimited, improvement retakes (2.5) | One future retake per course; improvement retakes only on `request/1`, which the adapter does not emit | Search restriction; no request field yet |
| Free elective = the courses of b3,4 (2.1) | The data's free-elective group (slots) | Decision: groups follow the database |
| Grade cap (1.5, an example rule) | None | HCMUT has no cap |

---

## 7. Running and testing

```bash
cd pipeline
.venv/Scripts/python -m planner.cli --solver clingo --time-limit 30 < input.json
.venv/Scripts/python -m evaluation.run_scenarios --facts base      # the facts of a toy request
.venv/Scripts/python -m pytest planner/tests/test_solve_asp.py planner/tests/test_parity.py
```

```python
from planner.solvers.asp.adapter import build_program, solve_asp
facts, ctx = build_program(normalized_fixture, scenario)            # no Clingo call
result = solve_asp(fixture, scenario, previous_plan=None, time_limit=30.0)
result = solve_asp(fixture, scenario, None, 120.0, threads=1, solve_limit=20000)   # reproducible
```

Hand-computed answers: `planner/tests/test_solve_asp.py` (engine and adapter),
`test_parity.py` (both solvers; the GPA oracle `instances/hcmut/students/khmt2023-oracle.json`).

---

## 8. Limitations

- Optimality is not proven on real-size cases within the usual budgets (PLANNER-PARITY P1).
- Electives beyond a group's need are never planned; CP-SAT may plan them and count them toward
  the free elective (P2). Measured differences: PLANNER-PARITY section 5.
- The suggested encoding the current one was derived from (`docs/asp/`, deleted) is in commit
  `3b91ec6`; `docs/ASP_CHANGES.md` describes it and how the implementation differs.
