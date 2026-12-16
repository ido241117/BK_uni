# Constraints

Every rule the planner enforces (**hard constraints**), every preference it ranks plans by
(**soft goals**), the assumptions behind a plan, and what it only reports. The rules are the
planner's, not one solver's: CP-SAT (`planner/solvers/cp_sat/cpsat/solver.py`), the ASP planner
(`planner/solvers/asp/asp/`, the production engine) and the legacy ASP engine
(`planner/solvers/asp/asp_set/`, kept only to compare versions) implement the same list, and the validator (`evaluation/validate.py`)
re-checks the hard ones independently. Where a solver does not implement a rule, the table
says so; the details and the plan to close each gap are in
[PLANNER-PARITY.md](PLANNER-PARITY.md).

Rule values (credit bounds, thresholds, bands) come from the input, not from solver code:
the curriculum (`instances/<uni>/curricula/<id>/curriculum.json`), the policy files and the
request ([USER-INPUT.md](USER-INPUT.md)). Values quoted below are those of HCMUT, CS-2023-KHMT.
Shared rule code lives in `planner/model/facts.py` (input checks, credit limits, summer rule,
goal order) and `planner/model/normalize.py` (reshaping, no rules).

For the distinction between school regulations, planner strategy and assumptions, read
[Planner rules: sources and treatment](README.md). Hard, soft and warning describe treatment,
not the source of a rule.

- **Hard constraint**: a plan that breaks it is never returned. If no plan satisfies them all,
  the status is `UNSAT` and the planner explains what blocks it (FEATURES.md F-07).
- **Soft goal**: a quantity the solver minimizes. Goals are ranked lexicographically: a higher
  goal is never traded for any amount of a lower one.
- **Report**: computed and shown, not enforced.

Principle (reviewer, 18/11/2026): **what the student says "must" is hard, what the student
"wants" is soft**, and every soft goal is reported back as met or not.

Sources: "QĐ 285" is the university's consolidated academic regulation (*Quy định về học vụ
và đào tạo, phiên bản hợp nhất*, 58 pages, read in full on 18/11/2026); article (Đ) and page
numbers are those printed on the page. Section 6 summarises its planning rules. "QĐ 1260" is
decision 1260/QĐ-ĐHBK dated 16/03/2026, amending QĐ 2933 and effective from signing (Đ3, p.6);
where it changes a provision, that newer text controls. "KHMT curriculum" is decision
4468/QĐ-ĐHBK dated 01/11/2023 (9-page PDF dated 12/06/2025); its page numbers are PDF pages because
no folios are printed. "Team" marks a rule the team set where the regulation is silent or was
overridden on purpose.

---

## 1. Hard constraints

IDs H1–H15 are used in code, tests and warnings. ✓ = implemented. In the table, **ASP** is the legacy engine (`planner/solvers/asp/asp_set`, for version comparison only); **ASP optimized** is the ASP planner, the production engine, `planner/solvers/asp/asp/planner.lp` (its own adapter; since 2026-12-03 one encoding with the generate, check, repair and explain modes; before, the study's `optimized.lp`, now in `evaluation/asp_speed_study/versions/`). Each constraint has accepted and rejected hand cases and most a solve case (`evaluation/constraint_cases/cases/PLAN.md`), run on the validator, every ASP version and CP-SAT. H6 has none: it is enforced as H4, and later cohorts no longer use it.

| ID | Constraint | Source | CP-SAT | ASP | ASP optimized | Validator |
|---|---|---|---|---|---|---|
| H1 | Each course is planned in at most one term | Obvious | ✓ | ✓ | ✓ | ✓ |
| H2 | Every mandatory course is completed (passed, in progress and assumed passed, or planned) | Curriculum | ✓ | ✓ | ✓ | ✓ |
| H3 | Each elective group reaches its credit minimum. There is **no maximum**: courses beyond the minimum are surplus. A course counts as a whole, in at most one group, and no counted course is redundant (without it the group would miss its minimum). A surplus course counts in another group that accepts it and still needs credits (H13); otherwise it is **unused**: recorded only, with no accumulated credits (H11, H12) and no GPA. Passed and requested courses fill a group before any other. An unused elective is planned only if the student requested it (pin, retake, wanted course, free choice). Which groups give up their surplus, and to whom, is data (`surplus_transferable`, `surplus_to`; KHMT: only C, to the free electives). The student may choose where a course counts (`block_overrides`); a choice the rules do not allow is applied with a warning | QĐ 285 Đ20.1, p.15; team decision 2026-12-16 (replaces the capped groups of 2026-12-08) | ✓ | ✓ | ✓ | ✓ |
| H4 | Prerequisite: the related course is **passed** in an earlier term. An in-progress course assumed passed counts; a failed one does not | QĐ 285 Đ2.1, p.2 | ✓ | ✓ | ✓ | ✓ |
| H5 | Corequisite (song hành): the related course is passed earlier **or** taken in the same term. Same term is allowed with a warning: the course is only credited once the corequisite passes. KHMT's SHT marker means song hành and maps CO4029–CO3335 here. Known gaps: section 7 | QĐ 285 Đ2.1, p.2; reviewer-approved SHT mapping 2026-12-07 | ✓ | ✓ | ✓ | ✓ |
| H6 | Prior relation (HT/học trước): approved as a hard prerequisite and enforced as H4 (`normalize` turns `prior` into `prerequisite`). KHMT 2023 has CO3031 after CO2003 and PE1005 after PE1003 (not scheduled because PE courses are condition courses). The wider database has 50 `prior` relations over 96 programs | Reviewer decision 28/11, confirmed 2026-12-07; prerequisite meaning QĐ 285 Đ2.1, p.2 | ✓ | ✓ | via `normalize` (as H4) | ✓ |
| H8 | A course is not planned in a term where it is not offered (details in 1.3) | Offering data, request | ✓ | ✓ | ✓ | ✓ |
| H9 | A pinned course is in the term the student pinned it to (request `locked`); details in 1.4 | Request | ✓ | ✓ | ✓ | ✓ |
| H10 | Everything is finished by a given term (request `graduate_by`). Without one, the horizon is at most 12 regular terms from enrollment; a skip that pushes past it gives UNSAT with the fix "do not skip term X" (no dedicated message) | Request; QĐ 285 Đ5.2 | ✓ | ✓ (horizon) | ✓ | ✓ |
| H11 | **Hard course-level gate:** course level 1 for everyone; levels 1–2 from study year 2; levels 1–5 from study year 3. The course level is the first digit of the course code. Current HCMUT uses registration-specific M = 28 and `year_credit_thresholds = [28,56,84]`, so year starts at 28/56/84 accumulated credits for years 2/3/4 | Reviewer decision 2026-12-07, enforcing official QĐ 285 Đ15.4, p.12 and Đ24, p.17. QĐ 1260 Đ2.2, p.6 subsequently repeals Đ15.4; the project deliberately retains the documented rule | ✓ | ✓ | ✓ | ✓ |
| H12 | Graduation courses: internship ≥ 65 %, specialized project ≥ 70 %, thesis ≥ **82.5 %** of the program's total credits, counted **through the course's own term, the course itself excluded**. Internship credits count through the main registration term up to that term, internship excluded. In-progress courses count as passed | QĐ 1260 Đ1.2c → Đ5.5, pp.3–4; PL7, p.36; PL9, p.40 | ✓ | ✓ | ✓ | ✓ |
| H13 | Free-elective requirements are allocation groups: native `FREE_k` slots (3 credits), known outside courses and transferable surplus electives can be assigned there, once per course. The block counts **credits, not slots**: when the missing credits are no multiple of 3, one remainder slot `FREE_k_r1` or `FREE_k_r2` (1 or 2 credits) closes the gap, so a planned slot never takes more credits than are missing. Surplus replaces slots. A course the block does not need is unused (H3) | Curriculum; reviewer testimony on surplus/outside courses, 2026-12-07; credits counted exactly 2026-12-16 | ✓ | ✓ | ✓ | ✓ |
| H14 | A summer term holds courses only if the student opted into it (details in 1.2) | QĐ 285 Đ14.1, p.10; team | ✓ | ✓ | ✓ | ✓ |
| H15 | Specialization: when the student declares a target major, the electives counted toward its parent group (KHMT group C, 15 credits) must come from that major's own list; without a declared major the general Computer Science list is used | KHMT 2023 curriculum, Bn.4, PDF pp.2–8, decision 4468/QĐ-ĐHBK | ✓ | ✓ | ✓ | (normalize) |
| HC | Condition courses are never planned: `kind: condition` and **every 0-credit course** (ENG_GC, SA4001, PE1003, PE1005, MI1003 in KHMT) are external requirements (section 4). A 0-credit course outside the curriculum is never planned either and is no free-elective candidate | Team, 21/11 and 28/11 | ✓ | ✓ | ✓ | ✓ (agent records never register them either, 2026-12-03) |
| HS | Skipped terms (request `skip_semesters`) stay empty, including pinned courses and assumed-failure attempts. Two consecutive skipped regular terms give a warning (leave of absence needs a request to the training office; at most 4 terms, QĐ 285 Đ32.1) | Request | ✓ | ✓ | ✓ (generation; repair retains soft request relaxation) | ✓ |
| HF | Frozen terms (request `frozen_semesters`): no course except pinned ones | Request | ✓ | ✓ in the core (2026-12-12); the legacy adapter does not pass the request | ✓ | ✓ |
| HA | Assumed failure (request `assumed_fail`): the course is taken in that term (its credits count in the term's load) but not passed, and must be retaken later; courses that need it move with it. The failed attempt is an attempt of the plan (2026-12-12): every rule on an attempt applies to it (open and opened term, offering, prerequisites and corequisites, course level, credit thresholds), and a lock in its term is that attempt | Request (W1, 23/11) | ✓ | ✓ in the core (2026-12-12); the legacy adapter does not pass the request | ✓ | ✓ |
| HM | A student-set minimum for a term (`semester_limits[term].min`) is hard | Request | ✓ | ✓ | ✓ | ✓ |
| HI | Improvement retake (học cải thiện): a passed course is planned again only when the student requests it (request `retakes`); the solver chooses its term. It is then planned exactly once and treated as an open course: every per-term rule applies, it adds load (and tuition) but no degree credits. A requested retake that is also pinned has the student's term instead (H9). It may follow all remaining degree coursework; the request stays hard and gives an `improvement_retake` informational warning instead of moving degree courses later. Earliest-plan optimization still includes the retake's term | Request | ✓ | ✓ | ✓ | ✓ |


**What each constraint restricts** (report section "Context and Constraint Analysis"; counts:
`python -m profiling.constraint_analysis`). The report numbers the *regulation rules* Reg1–Reg17 separately
from the constraint IDs above (its Reg7, the graduation-project rule, is H12 here).

| To check it, look at | Constraint IDs | Report's regulation rule |
|---|---|---|
| One course in one term | H8, H9, H14, HS, HF | Reg10 |
| Two courses | H4, H5, H6 | Reg4, Reg5 |
| All earlier terms | H11, H12 | Reg8, Reg7 |
| One term | H7, HM | — (school loads, Reg9, are soft) |
| The whole plan | H1, H2, H3, H10, H13, H15, HI | Reg1, Reg2, Reg3, Reg11, Reg14 |

HC (0-credit courses are never planned) and HA (an assumed failure is an extra attempt that meets every
other constraint) fit no single row.

### 1.1 Credits per term: soft school references, hard student limits (H7)

The solver plans all remaining terms at once. **School reference loads are soft**, so a plan may
violate them and be returned with an explicit warning: students can report reasons during the
school's suspension or registration review. They are not hidden personal caps. S11 measures
under/overload and ranks above earliest graduation, so an overloaded plan is not chosen merely
because it finishes sooner. An overloaded plan is still possible when prerequisites, pinned
courses, a credit target, a deadline or a student's other hard choice leaves no better alternative.

| Situation | Planner behavior | Source / treatment |
|---|---|---|
| Regular term below 11, not the last | Allowed; `low_credits` warning and S11 shortfall. No automatic suspension and no courses added solely to fake a load | QĐ 1260 Đ1.2b → Đ5.3; QĐ 285 Đ37.2; reviewer-confirmed soft treatment |
| Last term below 11 | Allowed without `low_credits` | Separate team/practice assumption, 28/11; no current regulatory exception found |
| Regular term above 25 | Allowed; `high_credits` warning and S11 excess | QĐ 1260 maximum plus QĐ 285 Đ16.1 possible registration cancellation; soft treatment |
| Summer above 12 | Allowed; `high_credits` warning and S11 excess. No summer minimum | Team-selected reference maximum; neither QĐ 285 nor QĐ 1260 sets one |
| Student `max_credits` or `semester_limits[term].max` | **Hard**: plans above it are rejected; another term takes the load if possible | Explicit student limit; independent of the soft school maximum |
| Student `semester_limits[term].min` | **Hard**, in every term (summer and the last used term included) | Explicit student limit (HM) |
| Student `semester_targets` (ST) | Soft, ahead of S11; never raises a student hard cap. Actual over/underload still gets its warning | Student target plus team treatment |

The independent validator accepts school-only under/overload but rejects violation of the
student's hard limits. All three solver families and the synthetic standing model use this same
soft classification; synthetic underload produces a load warning rather than automatic suspension.

### 1.2 Summer terms (H14)

- A summer term holds courses only if the student opted into it (`summer_opt_in`, a list of
  terms; reviewer, 19/11). The summer reference maximum is 12 credits and is soft with an overload
  warning (1.1); no summer minimum applies.
- Which courses run in a summer is offering input (H8), not a summer rule.
- The external internship (CO3335) has no placement exception in CP-SAT, legacy ASP or optimized
  ASP: it may use a summer only when the student opted in and `offered_terms` (or a named-term
  exception) offers it there. `graduation_courses.internship` is the sole internship identifier.
  It carries no placement meaning. Every solver and the shared scorer exclude internship credits
  from the S7 and S10 summer soft-goal calculations. Frozen terms still admit only pins, and
  frozen pins give no exemption from summer opt-in. An assumed failure is an attempt of the plan,
  so it requires a legal, opened registration term like any attempt (HA).

### 1.3 Offering (H8)

**Input.** A year has three term types, the last digit of the term code (`201` is type 1, `202`
type 2, `203` the summer). The offering input is therefore per course and per term type, plus
exceptions for named terms:

- `offered_terms` of each course in the curriculum: the term types it is offered in; omitted =
  every type. Built from the offering history by `python -m instances.importers.hcmut.offerings`.
- `allowed_terms`: a **team placement rule**, not a regulatory prohibition or offering data.
  Projects never go in summer (`[1, 2]`: the "đồ án" courses CO3101–CO3111, CO3119, CO3127,
  CO4029, CO4337; reviewer, 19/11). QĐ 285 Đ14.1, p.10 makes external internship the usual
  exception for regular classes in summer but also permits audit classes in supplementary terms;
  neither it nor the KHMT curriculum establishes a universal summer ban for these projects.
- `offerings.records`: a named term is `not-offered` or `confirmed`.
- Request `not_offered` / `offered` (W2): the student reports a named term closed or open.

**From history to `offered_terms`** (team, 2026-12-06). Only the two latest academic years
count: 2024–25 and 2025–26 (terms 241–243, 251–253). A course offered there gets the term types it
ran in; a course with no offering there (never recorded, or not since) is assumed offered in every
type. Human reviews in `instances/hcmut/offering-reviews.json` then replace the window's answer
for their course (the builder warns when the window behind a review changes). Figures:
`profiling/reports/hcmut/offerings.md`. In KHMT, 84 courses are offered in every type, 6 are
restricted (CO3129 and CO3153: type 2; CO3133 and CO3135: types 2 and 3; SA4001: type 1;
CO3335, the internship: types 1 and 2 by review, 2026-12-06, where the window gave 1 and 3) and 6
are assumed offered.

The synthetic students read the same input: registration legality goes through the validator,
and the official and baseline plans give each elective slot the most preferred elective offered
in that term (`synthetic/plans._spec_from_slots`).

> **Summer 243: accepted history with safeguards (team, confirmed 2026-12-07).** Its 1084 entries
> look like a catalogue import rather than proof of actual classes, but the source does not let me
> verify each class. I therefore use the records as an availability **assumption**, not a school
> rule: only the latest two academic years feed `offered_terms`; no recent record means assume-open;
> `offering-reviews.json` supplies persistent human corrections and warns when its window changes;
> named-term records and student reports override history; and `rules.offering_soft` turns the whole
> recurring-history assumption into goal OH instead of a hard feasibility filter. This policy applies
> uniformly to summer 243 and every other term. Synthetic registration uses the same validator and
> offering input, so no engine has a separate summer-243 rule.

**Rule** (`facts.is_offered`, used by CP-SAT, both ASP engines and the validator; first match wins):

1. a rule forbids the term type (`allowed_terms`, as `summer_excluded`) → not offered;
2. the student reports the term not offered → not offered; reported offered → offered;
3. an offering record for the term: `not-offered` → not offered, `confirmed` → offered;
4. otherwise offered when the term type is in `offered_terms`.

A free-elective slot (`FREE_k`) is any course, so no history applies to it. With
`rules.offering_soft` the history is not a rule but the soft goal OH. Whether a summer holds
courses at all is H14 (opt-in). `offered_terms` is the only recurring-offering source for all
three term types; the input converter maps it to the planner's `offering_history` field.

### 1.4 Pins (H9)

The student may pin any course to any planned term (request `locked`). The pin is hard and
every school rule still applies to it: when a pin breaks one, the solver returns no plan and
the UNSAT explanation names the hard constraints the pin violates (`cli._pin_breaks`), so the
student can move or drop the pin. A pin of an already passed course is a requested retake in
that term (`facts.with_pinned_retakes`; HI, Q20, 22/11).

---

## 2. Soft goals

Goal ids are shared by every solver (`facts.py`). Definitions are those of `cp_sat/cpsat/solver.py`; the ASP
engine implements the same definitions in `core/optimize.lp`, and the ASP planner
(`planner/solvers/asp/asp/planner.lp`, since 2026-12-04) every goal of both, RT, FEE, LO and TA with the
legacy engine's definitions.

| ID | Minimizes | Active | Reported back as | CP-SAT | ASP | ASP planner |
|---|---|---|---|---|---|---|
| ST | Absolute deviation from the credits the student wants per term (`semester_targets`) | When targets are set; always first | Credits per term vs target | ✓ | ✓ | ✓ |
| S1 | Index of the last used term (earliest graduation) | Always | Expected graduation term | ✓ | ✓ | ✓ |
| S6 | Number of recommended relations (`recommended`, KN) broken: the course is planned while the recommended course is neither passed nor planned earlier | Always | Broken pairs, "this plan does not follow recommendation X before Y" | ✓ | ✓ | ✓ |
| S4 | Wanted courses (`preferences.wanted_courses`, not passed) left out | When wanted courses are given | Met / not met per course | ✓ | ✓ | ✓ |
| S7 | Per summer with study: credits outside the 6–9 band (`summer_preferred_load`; CP-SAT: internship excluded) | With a summer opt-in | Credits of each summer and the deviation | ✓ | ✓ | ✓ |
| S2 | Total planned credits: the cheapest set of electives that completes the groups | Always (may be disabled) | Total credits | ✓ | ✓ | ✓ |
| S11 | School-load deviation: regular shortfall below 11 before the last used term (empty terms count fully), plus regular excess above 25 and summer excess above 12. Fixed failed-attempt load is included. Ranks above S1, so an overloaded plan is never preferred merely for finishing earlier | Always | Underload/overload amounts with `low_credits` / `high_credits` warnings | ✓ | ✓ | ✓ |
| S8 | Regular-term credits above 15–18 (`preferred_load`), and below it except in the last term | When the curriculum or request has a band (may be disabled) | Total deviation | ✓ | ✓ | ✓ |
| S5 | Load of the heaviest term (balanced load) | `preferences.balanced_load` | Heaviest and lightest term | ✓ | ✓ | ✓ |
| S10 | Minimize total summer credits (CP-SAT: internship excluded): planned courses preferably go into regular terms before summers. | With a summer opt-in | Total summer credits | ✓ | ✓ | ✓ |
| OH | Placements in a term part where the course has not run in the recorded history (`offered_terms`), except pinned or reported-offered pairs | Only with `rules.offering_soft` | Warning per placement, with an "it is offered" confirm button | ✓ | ✓ | ✓ |
| RT | Retakes of failed courses as early as possible; no unneeded retakes | Always | — | — | ✓ | ✓ |
| FEE | Total future tuition | When the tuition policy is in the input | Fee per term | — | ✓ | ✓ |
| LO | Term index of planned level-1/2 courses (lower levels first) | Always | — | — | ✓ | ✓ |
| TA | Minus the interest score of planned electives (`interests`, course tags) | When interests are given | Planned courses per interest | — | ✓ | ✓ |

### 2.1 Order

Goals are compared one at a time, from the top: a plan is better if it wins on the first goal
where the two plans differ, whatever the goals below say.

**Current code order** (`facts.DEFAULT_ORDER`, decided 2026-12-08):

| Rank | Goal | Why it sits here |
|---|---|---|
| 1 | S11 school-load deviation | A slower plan within the school reference beats an overloaded earlier plan; overload is only chosen when necessary or explicitly requested |
| 2 | S1 earliest graduation | The next objective after respecting soft school loads |
| 3 | S6 recommendations kept | Advice only, unless "recommendations first" is selected |
| 4 | S4 wanted courses | An explicit student wish |
| 5 | S7 preferred summer load 6–9 | Active only with a summer opt-in |
| 6 | S2 few total credits | Chooses among the sets of electives that complete the groups; an elective that counts nowhere is not planned unless requested (H3) |
| 7 | S8 preferred regular load 15–18 | Tracks the separate planning band; school under/overload is already handled by S11 |
| 8 | S5 balanced load | Only when asked (`preferences.balanced_load`) |
| 9 | S10 few summer credits | Among otherwise equal plans, regular terms before summers |

**Variants of the order:**

- **Targets:** ST is always first when `semester_targets` is set, above S11.
- **Offering soft:** with `rules.offering_soft`, OH sits just above S2.
- **Recommendations first** (`preferences.recommendations_first: true`): the order starts
  S6 > S11 > S1, so recommendations precede school load only when that variant is explicitly chosen.
- **Student order** (`preferences.order`): S11 is inserted before the student's ordered goals;
  the remaining internal order after them is S7, S2, S8. S2 and S8 can be disabled through
  `preferences.disabled`. This keeps soft-load satisfaction ahead of merely early graduation for
  the web requests as well as the default order.
- **Solver-specific goals** RT, FEE, LO, TA come after every shared goal, in that order; a
  request may move or disable them too.

Each result lists the goals that ranked the plan ("Goals used by …, highest priority first").

Earlier orders, for the record: S1 > S4 > S2 > S5 > S3 (proposal, 18/11); S1 > S6 > S4 > S7 >
S9 > S2 > S8 > S5 > S3 (proposal, 19/11).

The reviewer's view on recommendations (18/11): a recommendation is advice; when no plan keeps
it, break it, but tell the student which pair and offer "keep recommendations first". KHMT 2023
has 18 recommended relations.

---

## 3. Plan revision, check, repair and explanation

These operations are separate from ordinary preference ranking. **R1** is a revision objective,
not a normal soft goal: it appears only when `previous_plan: {course: term}` is supplied. It
minimizes previous course–term pairs that the revision does not keep, including courses omitted
by the new plan. The revision order is **ST (if present) > S11 > R1 > the remaining ordinary soft goals**:
school-load safety is preserved first, then disruption is minimized before the other quality
goals. R1 is not accepted in `preferences.order`, and the moved-course count is reported with the
plan differences.

S9 was not independent student input to repair: course availability belongs to H8 offering input.
Its level-based summer penalty is therefore retired, not replaced by another soft goal.

| Operation | CP-SAT | Legacy ASP (`solvers/asp/asp_set`) | ASP planner (`solvers/asp/asp`) |
|---|---|---|---|
| Generate an optimized plan (`solve_cpsat`, `solve_asp`, `solve`) | ✓ | ✓ | ✓ |
| Revise a previous plan with R1 (`previous_plan`) | ✓ | ✓ | ✓ |
| Check a supplied plan and report hard-rule errors (`validate_plan`, `violations`) | ✓ shared validator | ✓ shared validator | ✓ shared validator |
| Explain UNSAT and suggest repairs heuristically (`infeasible_reason`, `infeasible_fixes`) | ✓ CLI | via CP-SAT CLI | via CP-SAT CLI |
| Check an exact draft by solver with every other future placement forbidden | ✓ evaluation: locks plus `not_offered` | ✓ evaluation: pins plus bans | ✓ `Planner.check` |
| Return draft violations as rule instances, optimizing the elective counting | — | — | ✓ `Planner.check` |
| Find minimum correction sets for an UNSAT request or draft | — | — | ✓ `Planner.repairs` |
| Explain an UNSAT request with minimal conflicting rule sets | — | — | ✓ `Planner.explanations` |

At the application level CP-SAT therefore **does have UNSAT explanation and repair behavior**, but
it is heuristic: `cli._explain_unsat` tries individually removing or changing student choices,
reports pin/rule diagnoses, and returns one-click repair suggestions. It does not enumerate minimum
correction sets or minimal unsatisfiable subsets. The CLI runs this CP-SAT diagnosis even when a
different engine generated the UNSAT result. `validate_plan` provides the ordinary check operation
for every solver, independently of any solver; `pin_rule_breaks` adds focused CP-SAT CLI diagnosis.

There are also solver-based exact-draft checks. `constraint_cases.solvers.CpSat.check` locks the
supplied cells and marks every other future course–term pair `not_offered`, with special handling for
closed terms and improvement retakes. It returns acceptance/status, not detailed violation instances.
`AspVersion.check` provides the analogous pins-and-bans check for legacy ASP. The optimized ASP
`Planner.check` instead returns `viol(...)` rule instances and chooses the elective counting with the
fewest violations. All three verify the exact supplied placements; their diagnostics differ.

R1 plan revision and UNSAT repair are also different: R1 searches for a valid revision close to an
earlier plan; repair identifies which soft student decisions can be relaxed when the request has no
valid plan.

---

## 4. Assumptions shown with every plan

- Every course planned in the future is assumed passed.
- An in-progress course is assumed passed unless the request says it fails (matches QĐ 285
  Đ15.1).
- A course without offering information is assumed offered.
- The prior relation (HT) is a prerequisite; recommendations (KN) are wishes, not rules.
- Recommended terms in the curriculum are not binding.
- Regular terms try to reach 11 credits but are never padded; a term below 11 gets a note.
- The course-level gate is a **hard project rule**: QĐ 285 Đ15.4 and Đ24 support its exact shape
  and M = 28, although QĐ 1260 later repeals Đ15.4. The reviewer decided on 2026-12-07 to retain it.
  Current HCMUT uses accumulated credits with M = 28.
- Summers: only opted-in summers, only courses offered there (H8), above 12 credits only with a warning (soft, S11); without
  an opt-in, no course goes in summer, the internship included.
- Language standard, MOS, military and physical education not declared by the student are
  assumed met for warnings (the thesis warnings use `student.flags`).
- The last regular term may hold fewer credits than the minimum (university practice; team,
  28/11), although QĐ 285 states no such exception (Đ15.3, Đ37.2).

---

## 5. Reports (computed, not enforced)

| Report | Content | Solver |
|---|---|---|
| External requirements | Requirements of `policy/external.json` (language standards, physical and military education, social work, MOS, basic IT, student activities) against the student's progress: missed past deadlines, pending ones, blocking at graduation | ASP |
| GPA | Credit-weighted GPA of the record over the counted attempt of each course (highest completed result, QĐ 285 Đ22 and Đ20.1; else latest pending as a planner convention, else best failed; no grade cap), best reachable GPA, average needed for 2.50 (`grading.gpa.graduation_min`) | ASP |
| Tuition | Fee per planned term from `policy/tuition.json` | ASP |
| Majors | Majors the plan earns: at least the major's required credits (15) of its list credited | ASP |
| Warnings | `warning_items`, each with a rule reference (FEATURES.md F-08) | Both |
| Request report | Each student request met / warning / partial / unmet, with the reason | Both |
| Infeasibility | Which student choice or school rule blocks a plan, with one-click fixes | Both (explained with CP-SAT) |

---

## 6. Regulation reference: QĐ 285 rules that affect planning

### 6.1 Course relations

| Rule | Article, page | Planner |
|---|---|---|
| **Prerequisite** A of B: A must be accumulated before registering B; may require a minimum grade in A | Đ2.1, p.2 | H4 |
| **Corequisite** A of B (song hành): A accumulated earlier, **or** both in the same term; B is credited only once A is accumulated | Đ2.1, p.2 | H5; a failed A does not satisfy it. SHT is KHMT's song-hành marker, so CO4029–CO3335 maps here (reviewer confirmed 2026-12-07) |
| **Recommended**: advice only, does not block registration | Đ2.1, p.2 | S6 (reviewer, 18/11) |
| **Prior** (HT/học trước): the KHMT PDF's marker is interpreted as prior study and normalized to a hard prerequisite | Prerequisite meaning: Đ2.1, p.2; reviewer decision 28/11, confirmed 2026-12-07 | H6 = H4. Current KHMT JSON and snapshot match the PDF's 32 relations, so this approved mapping is the active source of truth |
| Equivalent or replacement course: taking it exempts the original course and earns its credits | Đ2.1, p.2; Đ19.1, p.14 | Not supported |
| English 1–4 form a prerequisite chain: basic English, then English 1, 2, 3 | PL7, p.35 | In the relation data when the program lists it |

### 6.2 Failing a course

| Rule | Article, page | Planner |
|---|---|---|
| A failed mandatory course must be retaken, or replaced by an equivalent when no longer taught | Đ3, p.3 | Hard: still planned |
| A failed elective may be retaken **or replaced by another elective** | Đ3, p.3 | Not forced back; the group only needs its threshold |
| Pass is grade D (4.0) or above; graduation courses need C (5.5) | Đ17.2, p.13; Đ18.3, p.14 | Outside the solver (pass/fail only) |
| Electives beyond a group's requirement count only up to the requirement | Đ20.1, p.15 | H3: surplus goes to an accepting group, else it is unused. The regulation counts the highest scores; with grades in the input the planner picks the counted courses with the best GPA |

### 6.3 Terms and duration

| Rule | Article, page | Planner |
|---|---|---|
| Two regular terms (15 weeks of classes, 2–3 of exams) and one summer term (6–13 weeks) a year | Đ6.1, p.5 | Input: term list |
| Term code `HKYYS`: 211, 212 are terms 1, 2 of 2021–2022; 213 is its summer | Đ6.1, p.5 | Input |
| Regular classes run in regular terms; the **external internship usually runs in summer**; summer classes are mostly audit classes | Đ14.1, p.10; Đ29.1, p.19; PL13, p.52 | H14; the internship is planned as a normal course (1.2) |
| Full-time: 8 planned terms, **at most 12 regular terms**; PFIEV 10 (max 14); part-time max 16 | Đ5.2, p.4 | Horizon (H10) |
| One extra term for priority students or by special decision | Đ5.3, pp.4–5 | Outside |
| Leave of absence: at most 4 terms, counted in the study time | Đ32.1, p.21 | Skip terms; warning for 2 consecutive regular terms |

Neither QĐ 285 nor QĐ 1260 sets a credit limit for summer terms. QĐ 1260 Đ1.2b's 11–25 range
is expressly for a main term. The planner's 12 is a team-selected policy value, not a school rule.

### 6.4 Credits per term

| Rule | Article, page | Planner |
|---|---|---|
| **Current** full-time regular term: average 17; **minimum 11, maximum 25** | QĐ 1260 Đ1.2b → Đ5.3, p.3 | Planner uses 11–25; the minimum is soft with a warning, not enforced as a hard load bound |
| Audit registration: up to 10 credits above the ordinary maximum, **28 total** | QĐ 1260 Đ1.2b, p.3 | Distinct audit mechanism, not a general semester-target override |
| Current part-time/distance regular term: **9–19** | QĐ 1260 Đ1.2b, p.3 | Only for those programs |
| Registering below the applicable minimum in a regular term **forces suspension for one main term**, with case-specific consideration for force-majeure cancellation | QĐ 285 Đ37.2, p.24 (not replaced by QĐ 1260) | Planner warns but does not force the next term empty; its "academic warning" wording must not describe this as the legal consequence |
| Post-registration review **may cancel some courses** for violating prerequisites or the maximum | QĐ 285 Đ16.1, p.13 | Discretionary cancellation is not modelled; no overload academic warning is specified |
| Dropping a course must keep the minimum | QĐ 285 Đ16.2, p.13 | Outside |
| Former full-time range: 14–21; minimum 11 for weak standing/health for at most two terms; maximum 25 with excellent standing and faculty approval | QĐ 285 Đ15.3, pp.11–12 (superseded by QĐ 1260) | Historical comparison only |
| Former part-time range: 11–17, with conditional 9/19 exceptions | QĐ 285 Đ15.3 (superseded) | Historical comparison only |
| **Last-term exception**: only in the transition rules for cohorts ≤ 2020 (one course in terms after the planned study time); expired after term 2 of 2021–2022 | PL14, p.54 | No general current-text exception; the planner's lighter final term is a team/practice assumption (28/11) |

### 6.5 Study year and course level

QĐ 285 Đ15.4 states the gate exactly as H11 uses it: level 2 from study year 2 and levels 3–5
from study year 3. Đ24 supplies registration-specific M = 28. QĐ 1260 Đ2.2, p.6 subsequently
repeals Đ15.4; by reviewer decision on 2026-12-07 the project nevertheless **retains the QĐ 285
gate as a hard project rule**. Thus the gate has an exact official-document basis, while its
continued use after the amendment is an explicit project decision. Current HCMUT uses accumulated
credits with M = 28.

| Rule | Article, page | Planner |
|---|---|---|
| The study year depends on **N = credits accumulated since enrollment**, not the intake year | Đ24, p.17 | H11 with `year_credit_thresholds` |
| General study-year classification: **M = 33 credits** (the planned annual load for this program) | Đ24, p.17 | Synthetic academic-standing model: `credits_per_year` = 33 |
| Registration threshold for full-time: **M = 28 credits** (85 % of 33 planned per year); part-time M = 22 | Đ24, p.17 | One value for every full-time program of the university, whatever its credits per year (team, 28/11): `year_credit_thresholds` = [28, 56, 84] |
| Year 1: N < M. Year 2: M ≤ N < 2M **and** year-2 language standard. Year 3: 2M ≤ N < 3M and year-3 standard. Year 4: 3M ≤ N < 4M and year-4 standard. Year 5: 4M ≤ N < 5M and year-4 standard | Đ24, p.17 | Credits only; language standards are external requirements |
| Military and physical education must be completed to be placed in year 3 | Đ24, p.17 | External requirements (end of year 2) |
| From cohort 2021: basic IT standard after year 1 to be placed in year 2 | PL9, p.40 | External requirement |
| Language standard per year (Vietnamese-taught programs): year 2 English 1; year 3 English 1–3; year 4 English 1–4. Not for the Japanese high-quality, part-time and distance programs | PL7, p.35 | External requirement |
| An in-progress course counts as passed when registering the next term | Đ15.1, p.11 | Assumption |
| Course-level gate: level 1 for all; level 2 from year 2; **levels 3, 4, 5 from year 3** | QĐ 285 Đ15.4, p.12; repealed later by QĐ 1260 Đ2.2, p.6 | Deliberately enforced by H11 as a hard project rule (reviewer decision 2026-12-07) |
| Course code `MMLXXX[T]`: MM faculty or field, **L the level**, XXX a number | PL1, p.27 | Level = first digit |
| PL1 says level 4 is for year 4, levels 5–9 for year 5 | PL1, p.27 | H11 deliberately follows QĐ 285 Đ15.4 instead (levels 3–5 from year 3) |

The registration thresholds for this full-time program are **28/56/84/112**, not
33/66/99/132: Đ24 sets M at 85 % of the planned annual load for registration, while retaining
M = 33 for general study-year classification. The `credits_per_year = 33` policy value is used
only by the synthetic academic-standing model and matches that general classification step. On
2026-12-07 the HCMUT research instance enabled `year_credit_thresholds = [28,56,84]`, so a
level-3 course needs ≥ 56 credits before its term and a failure can delay a whole chain.

### 6.6 Graduation courses

| Rule | Article, page | Planner |
|---|---|---|
| External internship, specialized project and thesis close the program; they need the language standard and accumulated credits | Đ15.5, p.12 | H12 |
| Internship: ≥ **65 %** of the program's total credits | Đ15.5 | H12 |
| Specialized project: ≥ **70 %** | Đ15.5 | H12 |
| Thesis: ≥ **82.5 %**, plus ≥ 70 % of the training (rèn luyện) program, plus the graduation language standard | QĐ 1260 Đ1.2c → Đ5.5, pp.3–4 | H12; the rest are external requirements |
| To register the thesis only **Listening–Reading** of the graduation English standard is needed | PL7, p.36 | Thesis warning (`flags.english_grad_reading`) |
| From cohort 2021: **MOS** certificate (Excel and PowerPoint) to register the thesis | PL9, p.40 | Thesis warning (`flags.mos`); external requirement |
| Internship is a **corequisite** of the specialized project; both are **prerequisites** of the thesis | Đ15.5 | From the relation data (add relations if a program lacks them) |
| In-progress courses count as passed for accumulated credits | Đ15.1, p.11 | Matches |
| PFIEV: technical internship ≥ 55 %, engineering internship ≥ 75 %, thesis ≥ 85 %; chain worker → technical → engineering internship → thesis | PL10, pp.43–44 | Only if PFIEV is supported |

"Total program credits" is the denominator: for KHMT 2023 (128 credits) the internship needs
84, the specialized project 90, the thesis 106 (rounded up). The planner computes it as the
mandatory credits plus each top-level elective group's threshold (`normalize._total_credits`).

### 6.7 Graduation language standard

| Program | Listening–Reading (TOEIC) | Speaking–Writing | Page |
|---|---|---|---|
| Standard | 500 (cohort ≤ 2018), 550 (2019), 600 (from 2020) | 200 | PL7, p.35 |
| Talented engineers | 600, 650, 700 (same cohorts) | 245 | PL7, p.35 |
| PFIEV | as Talented, plus DELF B1 | 245 | PL7, p.35 |
| Part-time | 400–600 by cohort | 200 (from 2021) | PL7, p.35 |
| High-quality, Advanced (taught in English) | IELTS 6.0 or TOEIC 730 | 280 | PL8, p.38 |

TOEIC to English exemption: 400 exempts basic English; 450 also English 1; 500 also English 2;
550 also English 3; 600 also English 4 (PL7, p.36). Certificates are valid 2 years. The solver
does not derive language standards; it reads what the student declares.

### 6.8 The plan's assumptions against the regulation

| Assumption | Verdict | Basis |
|---|---|---|
| Future planned courses are assumed passed | Kept (a solver assumption; the regulation is silent) | — |
| An in-progress course is assumed passed unless stated otherwise | **Confirmed** | Đ15.1, p.11 |
| A course without offering information is assumed offered | Kept (assumption) | — |
| The last term may fall below the minimum | Not in the current text (only the expired transition rules), but **allowed in practice** (team, 28/11) | Đ15.3; PL14, p.54; Đ37.2 |
| Course level from the first digit of the code | **Confirmed** | PL1, p.27 |
| Study year from accumulated credits | **Confirmed and enabled for current HCMUT**: M = 28 for registration, thresholds 28/56/84 | Đ24, p.17; reviewer decision 2026-12-07 |
| No regular courses in summer | Kept for regular courses (18/11), replaced by the student's summer opt-in (19/11), which since 2026-12-06 also governs the internship; no summer credit limit in the text | Đ14.1; Đ29.1 |
| H6 "prior" / HT | Approved mapping: HT is prior study and is treated as a hard prerequisite | Reviewer decision 28/11, confirmed 2026-12-07; Đ2.1, p.2 |
| H12 thresholds plus English | **Confirmed and extended**: the denominator is the total program credits; the thesis also needs 70 % of the training program and MOS (cohort ≥ 2021), and only Listening–Reading | Đ15.5; PL7, p.36; PL9, p.40 |

## 7. Known gaps (not handled)

Edge cases that the planner does not model. They are recorded here on purpose and deliberately left
alone for now (team decision 2026-12-16): no solver, validator or test case addresses them.

Both come from courses of the **same term**. Let B need corequisite A (H5), or let T be a graduation
course whose credit milestone counts A through T's own term (H12).

**Intended reading (team, 2026-12-16).** A failed course does not count as taken. A course whose
corequisite or milestone depended on it is then not counted as passed either: it is on hold until the
failed course is passed. QĐ 285 Đ2.1 says this for corequisites; that it also holds for milestones is
the team's reading, not a quoted rule.

| Gap | Situation | What the planner does | What is missing |
|---|---|---|---|
| G1 | The request assumes that A **and** B (or A and T) both fail in the same term (`assumed_fail`) | Returns no plan (UNSAT): the failed attempt of B needs A *credited* by that term, and a failed A is not. Checked 2026-12-16 for the corequisite on CP-SAT, the ASP planner and the legacy engine; for the milestone this follows from the code (not run) | Both registrations were legal, so the situation can happen. The right answer is a plan that takes both again |
| G2 | The record has A failed and B (or T) passed in the same term | Counts B as passed at once: its credits count, it satisfies prerequisites, and it enters the GPA | B should be on hold until A is passed. The plan may therefore be too optimistic. Only a requested *retake* of B is checked against A again (cases `retake/09`, `retake/10`) |

**Decision (team, 2026-12-16): warn only.** It is not settled whether the school suspends the dependent course's
result or has it repeated, so the case is not modelled. The warning `corequisite` (`planner/model/report.py`) appears
whenever a plan puts a course and its corequisite in the same term. Milestones have no such warning yet.

**Until this is handled:** for G1, assume only one of the two courses failed, or enter the failed term as
part of the record. For G2, check by hand any record with a passed course whose corequisite was failed in
the same term.
