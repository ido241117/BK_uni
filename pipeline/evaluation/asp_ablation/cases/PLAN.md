# Case plan

The index of the suite. **Status:** `written` = the case file exists (all rows, 2026-12-02). Results
are in `../results/report.md` (generated, not edited by hand).

**Kind:** `reject` = a given plan must be rejected; `accept` = a given plan must be accepted;
`solve` = the engine plans and its result is checked. **Layers** (solve only, see
`../bruteforce/README.md`): `g` = goal values, proven optimal; `b` = brute force; `c` = CP-SAT.

## Degree requirements and the student's record

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 1 | reject | | A plan missing a required course is rejected | written: `degree/01-missing-required-rejected` |
| 2 | accept | | A plan with every required course is accepted | written: `degree/02-all-required-accepted` |
| 3 | reject | | An elective group below its minimum credits is rejected | written: `degree/03-elective-below-minimum-rejected` |
| 4 | solve | g, b | Two electives, a 3-credit minimum: only one is planned (decided by S2, not graduation) | written: `degree/04-one-elective-enough` |
| 5 | solve | g, b | A completed course is not planned again, so graduation is earlier | written: `degree/05-completed-not-replanned` |
| 6 | reject | | Replanning a passed course the student did not ask to retake is rejected | written: `degree/06-replan-passed-rejected` |
| 7 | solve | g, b | A failed required course must be retaken | written: `degree/07-failed-must-retake` |
| 8 | solve | g, b | A course in progress, assumed passed, counts for a prerequisite | written: `degree/08-in-progress-pass-counts` |
| 9 | solve | g, b | A course in progress, assumed failed, must be retaken and delays its dependents | written: `degree/09-in-progress-fail-delays` |
| 10 | reject | | The same course in two terms is rejected | written: `degree/10-same-course-twice-rejected` |
| 10b | solve | g, b | A student who has met every requirement and requests nothing gets an empty plan | written: `degree/11-all-passed-empty-plan` (added 2026-12-02) |

## Prerequisite, corequisite, offering

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 11 | reject | | A prerequisite in the same term is rejected | written: `prerequisite/01-same-term-rejected` |
| 12 | accept | | A prerequisite in an earlier term is accepted | written: `prerequisite/03-earlier-term-accepted` |
| 13 | solve | g, b | A prerequisite delays graduation | written: `prerequisite/02-delays-graduation` |
| 14 | solve | g, b | A prerequisite already completed causes no delay | written: `prerequisite/04-completed-no-delay` |
| 15 | accept | | A corequisite in the same term is accepted | written: `corequisite/01-same-term-accepted` |
| 16 | reject | | A corequisite in a later term is rejected | written: `corequisite/02-later-term-rejected` |
| 17 | solve | g, b | A corequisite allows the same term: 261, where a prerequisite gives 262 | written: `corequisite/03-same-term-allowed` |
| 18 | reject | | A course in a term where it is not offered is rejected | written: `offering/01-not-offered-rejected` |
| 19 | solve | g, b | Offering delays graduation | written: `offering/02-delays-graduation` |

## Term loads and credit milestones

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 20 | reject | | A term over the maximum load is rejected | written: `load/01-over-max-rejected` |
| 21 | solve | g, b | The maximum load spreads courses over more terms | written: `load/02-max-spreads` |
| 22 | accept | | A light term before the last one is accepted (the minimum is soft) | written: `load/03-light-term-accepted` |
| 23 | solve | g, b | When graduation ties, the planner avoids a light term before the last (S11 decides) | written: `load/04-avoid-light-term` |
| 24 | reject | | A graduation course before its accumulated-credit threshold is rejected | written: `milestone/01-before-threshold-rejected` |
| 25 | solve | g, b | A credit milestone pushes the graduation course later | written: `milestone/02-pushes-later` |
| 26 | reject | | A higher-level course before the credits needed before that term is rejected (`year_by_credits`) | written: `milestone/03-level-before-credits-rejected` |

## Summers

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 27 | reject | | A course in a summer the student did not open is rejected | written: `summer/01-unopened-summer-rejected` |
| 28 | solve | g, b | Opening a summer moves graduation earlier | written: `summer/02-open-summer-earlier` |
| 29 | solve | g, b | A pin into an unopened summer is rejected (no valid plan) | written: `summer/03-pin-unopened-summer-rejected` |
| 30 | accept | | A pin into an opened summer is accepted | written: `summer/04-pin-opened-summer-accepted` |

## Interactions (each with a "without each rule" re-solve)

| # | Rules | Layers | Claim | Status |
|---|---|---|---|---|
| 31 | prerequisite + offering | g, b | Together they delay graduation more than either alone | written: `interaction/01-offering-delays-prereq-chain` |
| 32 | milestone + max load | g, b | The load limit slows credit build-up, so the milestone course moves later | written: `interaction/02-milestone-max-load` |
| 33 | summer + offering | g, b | An opened summer does not help a course not offered in summer | written: `interaction/03-summer-offering` |
| 34 | failed course + prerequisite | g, b | Retaking a failed prerequisite delays its dependents | written: `interaction/04-failed-prerequisite` |
| 35 | corequisite + max load | g, b | The pair must share a term but exceed the limit unless reordered | written: `interaction/05-corequisite-max-load` |
| 36 | elective + min load | g, b | The elective is placed to fill a light term (S11 decides among ties) | written: `interaction/06-elective-min-load` |

## Retakes requested by the student (`scenario.retakes`)

A requested retake must be planned, once; a retake of a passed course adds load but no credits.
Solve cases also check the attempt number of the planned courses (2 = first retake). Added 2026-12-02.

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 37 | accept | | Replanning a passed course the student asked to retake is accepted (same plan as case 6) | written: `retake/01-requested-retake-accepted` |
| 38 | reject | | A plan that leaves out a requested retake is rejected | written: `retake/02-requested-retake-missing-rejected` |
| 39 | solve | g, b | A requested retake of a passed course is planned and takes load in its term | written: `retake/03-requested-retake-takes-load` |
| 40 | solve | g, b | A retake of a passed course adds no credits: the course is credited once (group credits) | written: `retake/04-retake-adds-no-credits` |
| 41 | solve | g, b | A requested retake of a failed elective is planned, not replaced by a cheaper elective | written: `retake/05-request-forces-failed-elective` |
| 42 | solve | g, b | A retake of a passed course adds no credits toward a credit milestone | written: `retake/06-retake-not-counted-for-milestone` |
| 43 | solve | g, b | A student who has met every requirement still gets the requested retake: the plan adds a term for it | written: `retake/07-retake-after-degree-complete` |
| 44 | solve | g, b | A requested retake with no term left before the horizon has no valid plan (decision 2026-12-02) | written: `retake/08-retake-beyond-horizon` |

## Student requests and offering data (added 2026-12-02)

Every solve row of the suite is also solved by CP-SAT (`../../tests/test_cases_cpsat.py`).

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 45 | reject | | A plan that uses a term the student skips is rejected | written: `request/01-skipped-term-rejected` |
| 46 | solve | g, b | Skipping a term delays graduation | written: `request/02-skipped-term-delays` |
| 47 | solve | g, b | A personal credit cap below the school maximum spreads the courses | written: `request/03-personal-max-spreads` |
| 48 | solve | g, b | A personal maximum on one term moves its courses to later terms | written: `request/04-term-max-one-term` |
| 49 | solve | g, b | A graduation deadline that the loads cannot meet has no valid plan | written: `request/05-graduate-by-too-early` |
| 50 | solve | g, b | A graduation deadline that can be met is met | written: `request/06-graduate-by-met` |
| 51 | solve | g, b | A course that has never run in summer is not placed in an opened summer | written: `offering/03-summer-history-blocks` |
| 52 | solve | g, b | A course excluded from summers is not placed in an opened summer | written: `offering/04-summer-excluded-blocks` |
| 53 | reject | | An offering record 'confirmed' does not open a summer the student did not opt into | written: `offering/05-confirmed-does-not-open-summer` |

## Elective symmetry (added 2026-12-02)

Two electives that look interchangeable but differ; the right plan needs the one later in name
order, so a symmetry rule that wrongly links them fails the case.

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 54 | solve | g, b | Two electives that run in different terms are not interchangeable | written: `elective/01-offering-differs` |
| 55 | solve | g, b | Two electives with different credits are not interchangeable | written: `elective/02-credits-differ` |
| 56 | solve | g, b | A locked elective is planned alone, without the one before it in name order | written: `elective/03-locked-later-elective` |
| 57 | solve | g, b | An elective with a prerequisite is not interchangeable with one without | written: `elective/04-prerequisite-differs` |
| 58 | solve | g, b | An elective that another course needs is not interchangeable | written: `elective/05-prerequisite-of-another` |

Check, repair and explain have their own cases in `../../modes/cases/` (hand answer = brute-force
reference = engine.lp, `../../tests/test_modes_cases.py`).

Not yet covered here, because no ASP engine reads them yet (CP-SAT only, or outside the study
core): `semester_limits` minimum (`sem_min`), `frozen_semesters`, `assumed_fail`, `offered`,
`semester_targets`, `rules.pins_absolute`. They come with the port to the single-file engine.

## Realistic tier (no hand answer)

| # | Instance | Layers | Status |
|---|---|---|---|
| R1 | `instances/toy` demo | g, c | written: `../realistic.py` |
| R2 | HCMUT demo student (`khmt2023-demo`) | g, c | written: `../realistic.py` |
| R3 | 5 synthetic students from the cohort generator | g, c | written: `../realistic.py` |

## Open points

1. **No reject case for a surplus elective** (an elective that counts toward no group). Known
   disagreement, `docs/PLANNER-PARITY.md` P2: old ASP forbids it; `validate.py` and CP-SAT
   allow it and penalise it with S2. Case 4 covers the solver side, since the best plan never
   holds a surplus elective.
2. **Total degree credits as a separate rule:** where the real input sets a total apart from
   the group sums is not yet confirmed. Check before writing case 1 or adding a total case.
3. **R2 may not prove optimality:** a test note (`planner/tests/test_real_khmt.py`) says Clingo
   does not prove optimality on the real HCMUT program within 30 s. R2 may need a longer limit,
   or compare the best plan found, labelled as not proven.

## Deviations from the approved plan (2026-12-02)

- Row 29 is a `solve` case: a check plan pins every cell, so a reject check would repeat
  row 27. The pin comes from the request (`scenario.locked`) and no valid plan is expected.
- Row 25 and row 32 needed a background rule to make the claim testable: a graduation
  milestone counts credits through the course's own term, so on a load-limited instance it
  never moves graduation unless the course cannot simply go last (row 25: T not offered in
  262; row 32: a dependent Z of T). The reason is written in each case file.
- Row 35's claim is reworded: with a 3-credit limit the corequisite pair cannot share a term,
  so B must follow A.
- Realistic tier R3: five synthetic students cut after 2, 4, 5, 6, 7 main semesters (not
  full plans from enrollment): `../realistic.py`. Performance runs: `../ablation.py`.
- Open point 2 (total degree credits): the adapter emits `map(l, total_degree, sum of group
  minimums)`, so no case tests a total apart from the groups.
