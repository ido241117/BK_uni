# Case plan

The index of the suite. **Status:** `written` = the case file exists (all rows, 2026-12-02). Results
are in `../results/report.md` (CP-SAT, ASP, legacy ASP: `python -m evaluation.constraint_cases.run_cases`)
and `../../asp_speed_study/results/version_grid.md` (every ASP version of the speed study); both
generated, not edited by hand.

**Kind:** `reject` = a given plan must be rejected; `accept` = a given plan must be accepted;
`solve` = the engine plans and its result is checked. **Layers** (solve only, see
`../BRUTEFORCE.md`): `g` = goal values, proven optimal; `b` = brute force; `c` = CP-SAT.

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
| 116 | solve | g, b | The retake of a passed course needs its corequisite again when that corequisite was failed in the same term | written: `retake/09-retake-needs-failed-corequisite` (added 2026-12-15) |
| 117 | solve | g, b | The retake of a passed graduation course needs its milestone again when a same-term course that counted toward it was failed | written: `retake/10-retake-needs-own-milestone` (added 2026-12-15) |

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
| 50b | solve | g, b | A personal cap that exactly fits the remaining credits in one term does not delay graduation (catches a wrong implied bound O6 of the ASP encoding) | written: `request/10-cap-fits-degree-in-one-term` (added 2026-12-12) |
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

## Specialization (added 2026-12-02)

The declared specialization (`student.target_specialization`) keeps only its own course list in
the elective group it refines (`planner.model.normalize`), for every engine, the validator and
CP-SAT. The ASP engines also require the specialization's own credit minimum (`student_major/1`,
old `student.lp`; `declared/1`, `major_min/1`, `major_list/2` in engine.lp and optimized.lp). On
the real HCMUT data that minimum equals the parent group's (15 credits of group C), so it adds
nothing there; a case with a larger child minimum would separate the ASP engines from the
validator and CP-SAT, which do not read it, so none is written.

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 59 | solve | g, b | A declared specialization keeps only its own courses in the group it refines | written: `specialization/01-restricts-group` |
| 60 | reject | | An elective outside the declared specialization's list does not count: the plan is rejected | written: `specialization/02-outside-course-rejected` |

Check, repair and explain have their own cases in `../../mode_cases/cases/` (hand answer = brute-force
reference = planner.lp, `../../tests/test_modes_check.py` and `test_modes_repair_explain.py`).

## Every hard constraint (A1, added 2026-12-02)

Following `docs/test-case-construction-plan.md` A1: each hard constraint of `docs/CONSTRAINTS.md`
has a plan that breaks only it (rejected) and a plan that satisfies it (accepted), and most have a
solve case whose answer depends on it. Every check case runs on the validator, every ASP version
and CP-SAT (`../../tests/test_cases_cpsat.py`); a rejected one names the rule the validator must
report (`violates`), and every validator error must be that rule's (`run_cases.RULE_PATTERNS`).

Coverage by constraint (H1-HM of `docs/CONSTRAINTS.md`):

| Constraint | Cases |
|---|---|
| H1 one term per course | 10 |
| H2 mandatory courses | 1, 2 |
| H3 elective groups (credit minimum, no maximum; surplus) | 3, 61, 4, 101, 111, 112, 118–123, 127, 128, 130 |
| H4 prerequisite | 11, 12, 13, 14 |
| H5 corequisite | 15, 16, 17, 91e, 116 |
| H6 prior relation (học trước) | none on purpose: `normalize` turns it into a prerequisite, so it behaves as H4 (cases 11-14 cover it), and later cohorts no longer use it |
| H7 load per term | 20, 62, 21, 47, 48 |
| H8 offering | 18, 63, 19 |
| H9 locked course (every school rule applies; a pinned passed course is a retake) | 64, 65, 66, 92, 93 |
| H10 graduation deadline | 67, 68, 49, 50 |
| H11 course level (cohort year; by credits) | 69, 70, 71; 26, 72 |
| H12 graduation-course thresholds | 24, 73, 25, 91f, 117 |
| H13 free electives and surplus allocation | 74, 75, 76, 100–112, 118–130 |
| H14 summers (opt-in, history, projects, internship, reported offering) | 27, 30, 28, 51-53, 77-81 |
| H15 specialization | 60, 82, 59 |
| HC condition courses (every 0-credit course) | 83, 84, 113–115 |
| HS skipped terms | 45, 85, 46 |
| HF frozen terms | 86, 87, 88 |
| HA assumed failure | 89, 90, 91, 91a-91f |
| HM student's minimum for a term | 96, 97, 98, 99 |
| HR requested retakes | 37-44, 116, 117 |

Which version implements what (`solvers.ASP_UNSUPPORTED`; a case with a rule a version does not
implement is `n/a` for it, not a failure): the optimized encoding implements every rule above (all
but H6, which `normalize` removes). Old implements every rule too (frozen terms and assumed
failures added 2026-12-12); engine.lp (new) reads none of: student's term minimum, frozen terms, assumed
failures. The engines get the request fields the
old adapter does not translate from `engines.study_facts` (study only).

**Absolute pins removed (2026-12-02).** Absolute pins (former HP, cases 92-95) kept a pin against
the school rules and had the validator flag it. They were removed from every solver: a pin now
follows every school rule, and a pin of a passed course is a requested retake
(`facts.with_pinned_retakes`). Cases 92 and 93 were rewritten for that; 94 (a moved pin is rejected)
duplicated case 64 and 95 became case 93.

**Condition courses and the validator.** The validator rejects a condition course in a plan (HC),
and in a synthetic record: since 2026-12-03 the generator never registers physical and military
education (graduation requirements met outside the plan).

| # | Kind | Layers | Claim | Status |
|---|---|---|---|---|
| 61 | accept | | An elective group that reaches its minimum credits is accepted | written: `degree/12-elective-minimum-met-accepted` |
| 62 | accept | | A plan whose every term is within the maximum load is accepted | written: `load/05-at-max-accepted` |
| 63 | accept | | A course placed in a term where it is offered is accepted | written: `offering/06-offered-term-accepted` |
| 64 | reject | | A plan that moves a locked course out of its locked term is rejected | written: `locked/01-elsewhere-rejected` |
| 65 | accept | | A plan with a locked course in its locked term is accepted | written: `locked/02-in-locked-term-accepted` |
| 66 | solve | g, b | A course locked in a late term moves graduation to that term | written: `locked/03-lock-delays-graduation` |
| 67 | reject | | A course planned after the graduation deadline is rejected | written: `request/08-after-deadline-rejected` |
| 68 | accept | | A plan that finishes by the deadline is accepted | written: `request/09-by-deadline-accepted` |
| 69 | reject | | A level-3 course in study year 2 is rejected (cohort year) | written: `level/01-level3-in-year2-rejected` |
| 70 | accept | | A level-3 course in study year 3 is accepted | written: `level/02-level3-in-year3-accepted` |
| 71 | solve | g, b | The level rule moves a level-3 course to the first term of year 3 | written: `level/03-level-delays-graduation` |
| 72 | accept | | A higher-level course once the credits before its term are passed is accepted (by credits) | written: `milestone/05-level-after-credits-accepted` |
| 73 | accept | | A graduation course once its threshold is met is accepted | written: `milestone/04-after-threshold-accepted` |
| 74 | reject | | A plan without the free-elective credits is rejected | written: `free/01-slots-missing-rejected` |
| 75 | accept | | A plan with the free-elective slots is accepted | written: `free/02-slots-planned-accepted` |
| 76 | solve | g, b | Free-elective slots are planned like courses and take load | written: `free/03-slots-take-load` |
| 77 | solve | g, b | The internship does not use a summer the student did not open (a normal course since 2026-12-06; was: it uses it) | written: `summer/05-internship-no-closed-summer` |
| 78 | reject | | The internship in a summer the student did not open is rejected (since 2026-12-06; was: accepted) | written: `summer/06-internship-in-closed-summer-rejected` |
| 79 | solve | g, b | A course reported as offered in an opened summer may go there despite the history | written: `offering/07-reported-offered-opens-summer` |
| 80 | accept | | A course reported as offered in an opened summer is accepted | written: `offering/08-reported-offered-accepted` |
| 81 | reject | | A course that never ran in a summer is rejected in an opened summer | written: `offering/09-not-in-summer-history-rejected` |
| 82 | accept | | An elective from the declared specialization's list counts for the group | written: `specialization/03-own-course-accepted` |
| 83 | reject | | A plan with a condition course is rejected | written: `condition/01-planned-rejected` |
| 84 | accept | | A plan without the condition course is accepted | written: `condition/02-left-out-accepted` |
| 85 | accept | | A plan that leaves the skipped term empty is accepted | written: `request/07-skipped-term-empty-accepted` |
| 86 | reject | | A course that is not locked in a frozen term is rejected | written: `frozen/01-unlocked-course-rejected` |
| 87 | accept | | A frozen term with only its locked course is accepted | written: `frozen/02-locked-course-accepted` |
| 88 | solve | g, b | A frozen term without locked courses stays empty and delays graduation | written: `frozen/03-frozen-delays-graduation` |
| 89 | reject | | A course planned in the term of its assumed failure is rejected | written: `assumed_fail/01-retake-in-failed-term-rejected` |
| 90 | accept | | A course retaken after its assumed failure is accepted | written: `assumed_fail/02-retake-later-accepted` |
| 91 | solve | g, b | An assumed failure loads its term, is retaken as attempt 2 and delays graduation | written: `assumed_fail/03-failure-loads-its-term` |
| 91a | solve | g, b | An assumed failure in a term where the course is not offered has no valid plan (decision 2026-12-12: the failed attempt obeys every rule of a planned attempt) | written: `assumed_fail/04-failure-where-not-offered` (added 2026-12-12) |
| 91b | solve | g, b | An assumed failure before the course's prerequisite is credited has no valid plan | written: `assumed_fail/05-failure-before-prerequisite` (added 2026-12-12) |
| 91c | solve | g, b | A prerequisite planned before the assumed failure satisfies it | written: `assumed_fail/06-prerequisite-planned-before-failure` (added 2026-12-12) |
| 91d | reject | | A plan is rejected when the assumed failure comes before the course's prerequisite | written: `assumed_fail/07-failure-before-prerequisite-rejected` (added 2026-12-12) |
| 91e | solve | g, b | A corequisite passed in the term of the assumed failure satisfies the failed attempt | written: `assumed_fail/08-corequisite-in-failed-term` (added 2026-12-15) |
| 91f | solve | g, b | The failed attempt of a graduation course needs its milestone, and a course passed in the same term counts toward it | written: `assumed_fail/09-milestone-in-failed-term` (added 2026-12-15) |
| 92 | solve | g, b | A pin before its prerequisite has no valid plan | written: `pins/01-pin-before-prerequisite-no-plan` |
| 93 | solve | g, b | A pin of a passed course is a retake in that term (load, no credits, attempt 2) | written: `pins/02-pin-of-passed-course-is-retake` |
| 96 | reject | | A term below the student's own minimum is rejected | written: `load/06-below-term-min-rejected` |
| 97 | accept | | A term that reaches the student's own minimum is accepted | written: `load/07-term-min-met-accepted` |
| 98 | solve | g, b | A minimum the prerequisites cannot fill leaves no valid plan | written: `load/08-term-min-unreachable` |
| 99 | solve | g, b | A minimum binds even in a term the plan could leave empty after graduating | written: `load/09-term-min-binds-after-last` |
| 100 | accept | | Six 3-credit C courses reach C = 15 and fill one free slot without an extra slot | written: `free-elective/04-surplus-replaces-slot-accepted` |
| 101 | reject | | The surplus of a group that is not transferable does not count as a free elective | written: `free-elective/05-untransferable-surplus-not-free-rejected` |
| 102 | accept | | A catalogue-known but unselected outside course counts as a free elective without `free_choices` | written: `free-elective/06-outside-course-accepted` |
| 103 | reject | | Four 4-credit courses are all needed for C = 15; none also supplies free credits (16 − 15 is not real surplus) | written: `free-elective/07-one-course-one-group-rejected` |
| 104 | reject | | Completed surplus no longer generates required future slots merely through aggregate subtraction | written: `free-elective/08-completed-surplus-still-short-rejected` |
| 105 | reject | | Four completed 4-credit courses are all required at origin; their 1-credit arithmetic excess cannot be reused as free credit | written: `free-elective/09-fractional-history-rejected` |
| 106 | accept | | A 4-credit outside course and two 3-credit slots reach a 9-credit free block (credits, not slots, are counted) | written: `free-elective/10-four-credit-and-slots-accepted` |
| 107 | reject | | A 4-credit outside course and one 3-credit slot (7 credits) do not reach a 9-credit free block | written: `free-elective/11-four-credit-and-one-slot-rejected` |
| 108 | solve | g, b | 9 free credits: three 3-credit slots (9) beat any set with the 4-credit course (10) on S2 | written: `free-elective/12-slots-cheaper-than-four-credit` |
| 109 | solve | g, b | A locked 4-credit outside course leaves 5 of 9 free credits: one slot and a 2-credit remainder | written: `free-elective/13-locked-four-credit-plus-slot-and-remainder` |
| 110 | solve | g, b | 4 free credits: the 4-credit course ties with a slot and a 1-credit remainder | written: `free-elective/14-four-credit-ties-slot-and-remainder` |
| 111 | accept | | A group met exactly, free electives from slots, is accepted | written: `free-elective/15-group-exact-accepted` |
| 112 | accept | | A record with more courses than a group needs stays valid; the extra course is unused | written: `free-elective/16-record-surplus-unused-accepted` |
| 113 | accept | | A 0-credit course not listed in `conditions` is still a condition course: the plan without it is accepted | written: `condition/03-unlisted-zero-credit-is-condition-accepted` |
| 114 | reject | | A 0-credit course outside the curriculum is never planned | written: `condition/04-zero-credit-outside-rejected` |
| 115 | reject | | A 0-credit outside course is no free-elective candidate: it fills no free credit | written: `condition/05-zero-credit-fills-no-free-credit-rejected` |
| 118 | reject |  | A plan may not add an elective that counts in no group unless the student asked for it | written: `free-elective/17-unrequested-surplus-rejected` (added 2026-12-16) |
| 119 | solve | g, b | Two locked courses of a 3-credit group are both planned; the surplus one replaces no free elective | written: `free-elective/18-locked-surplus-unused` (added 2026-12-16) |
| 120 | accept |  | Surplus counts in the group the curriculum names, not only in free electives | written: `free-elective/19-surplus-to-named-group-accepted` (added 2026-12-16) |
| 121 | solve | g, b | Surplus beyond what the destination still needs is unused | written: `free-elective/20-transfer-stops-when-destination-is-full` (added 2026-12-16) |
| 122 | reject |  | An unused surplus course adds nothing to the accumulated credits of a milestone | written: `free-elective/21-unused-surplus-not-accumulated-rejected` (added 2026-12-16) |
| 123 | accept |  | A surplus course that counts in another group accumulates credits | written: `free-elective/22-transferred-surplus-accumulated-accepted` (added 2026-12-16) |
| 124 | solve | g, b | With 5 free credits left, locked choices of 4 and 3 credits complete the block | written: `free-elective/23-two-free-choices-complete-the-block` (added 2026-12-16) |
| 125 | solve | g, b | After F2 is removed, 1 free credit is left, not a 3-credit slot | written: `free-elective/24-one-credit-left-is-one-credit` (added 2026-12-16) |
| 126 | solve | g, b | A free choice assumed failed need not be retaken: the 1 missing credit can come from any free elective | written: `free-elective/25-failed-free-choice-leaves-one-credit` (added 2026-12-16) |
| 127 | accept |  | A passed course the student sets to unused no longer fills its group | written: `free-elective/26-choice-unused-needs-another-course` (added 2026-12-16) |
| 128 | accept |  | A student's choice of group is respected even where the curriculum does not transfer surplus; the report warns | written: `free-elective/27-ineligible-choice-respected` (added 2026-12-16) |
| 129 | reject |  | A slot may not take more credits than are still missing in the free block | written: `free-elective/28-oversized-slot-rejected` (added 2026-12-16) |
| 130 | solve | g, b | A requested course fills its group before any other: no extra elective is added to fill a light term | written: `free-elective/29-requested-course-counts-first` (added 2026-12-16) |

**Electives and surplus (QĐ 285 Art. 20.1; team decision 2026-12-16).** A group has a credit minimum
and no maximum. A surplus course counts in one other group that accepts it, or is unused. Case 100
moves group C's surplus to the free block; 101 and 120 show that the destination is data; 111 and 112
replace the former capped groups; 118, 119, 130 show that an unused elective needs a request and that
requested courses count first; 121–123 cover a full destination and the credit milestones; 127 and
128 the student's own choices; 124–126 and 129 that the free block counts credits, not slots. 103
proves that aggregate credit subtraction cannot allocate the same course twice. Cases 106–110 let a
4-credit outside course compete with 3-credit slots: the free block counts credits, not slots, and
S2 picks whichever set has fewer credits (slots for 9 free credits, the course for 4). School loads above the
reference are accepted with `high_credits`; checks declare required or forbidden warnings directly.

**Mutation check (2026-12-15, `../results/mutation.md`).** 18 mutants, one rule broken each, all caught on 176 rows (run of 2026-12-15 15:39); the unbroken encodings fail none. The six request-rule mutants are a closed summer treated as open, frozen terms ignored, frozen terms dropping their locks, the assumed failure dropped as an attempt (no load, no rules), a retake allowed in the failed term, and the failure not counted as an attempt. The two student-minimum mutants were dropped on 2026-12-12 (the minimum now binds in every term; not checked by a mutant), and the internship-summer mutant went with `summer_course` (2026-12-07). Case 50b was added on 2026-12-12 because O6 now fires only under student caps and no earlier case caught the `S < T` form of the bound. The pinned-retake path has not been mutation-tested. `semester_targets` (goal ST) is a goal, not a hard constraint, and is not covered.

## Realistic tier (no hand answer)

| # | Instance | Layers | Status |
|---|---|---|---|
| R2 | HCMUT demo student (`khmt2023-demo`) | g, c | deleted 2026-12-09 (with `evaluation/benchmark`) |
| R3 | 5 synthetic students, records cut after 2, 4, 5, 6, 7 terms | g, c | deleted 2026-12-09 (with `evaluation/benchmark`) |

## Open points

1. **Total degree credits as a separate rule:** where the real input sets a total apart from
   the group sums is not yet confirmed. Check before writing case 1 or adding a total case.
2. **R2 may not prove optimality:** a test note (`planner/tests/test_real_khmt.py`) says Clingo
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
- Realistic tier R2-R3: deleted on 2026-12-09 together with `evaluation/benchmark` (frozen under
  old rules). A new instance set goes
  into `../../instance_set.py`.
- Open point 2 (total degree credits): the adapter emits `map(l, total_degree, sum of group
  minimums)`, so no case tests a total apart from the groups.
