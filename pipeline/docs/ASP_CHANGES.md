# ASP cleanup: what changed and what the adapter must emit

> **Status (2026-11-30): implemented** in `planner/solvers/asp/` (description:
> [planner/solvers/asp/README.md](../planner/solvers/asp/README.md)). This file is the
> suggestion it was derived from, kept as a record; the suggested code (`docs/asp/`) is in commit
> `3b91ec6` (`git show 3b91ec6:pipeline/docs/asp/extension.lp`).
> Where the implementation differs from the suggestion below (team decisions of 29–30/11):
>
> | Suggestion below | Implemented |
> |---|---|
> | `:- gpa_requirement_impossible.` (graduation GPA as a constraint) | A report only; minimum GPA in `grading.gpa.graduation_min` |
> | `deadline(a1,6)` | No deadline fact (no math deadline); the generic `deadline/2` rule stays |
> | Section 12 (external requirements) removed | Kept as reports (`ext_missed`, `ext_pending`, `graduation_blocked`) |
> | `milestone_before/2` for the credit milestone | Also `not_before/2`: course level by cohort year, the rule of the data |
> | Groups and majors as in `curriculum.lp` | Groups follow the database curriculum (`curricula/CS-2023-KHMT/curriculum.json`); `max_courses` enforced, ASP only |
> | Offering exceptions as exogenous input | Also the student's "not offered" reports and the offering records (`offer_x/3`); student and exogenous input are both treated as student input |
> | `instances.policy.fee_tiers` reads `discount` | Done (2026-11-30): every tier uses `discount`; the reader rejects the former `percentage` |
> | `grading.json` keeps `keep_old_attempts_on_transcript`, ... | Kept; `counted_attempt` replaces `gpa_attempt_selection` and `grade_cap`. `graduation.json` was removed later (instances/SCHEMA.md) |

Files: `encoding.lp`, `extension.lp`, `translate.lp`, `exogenous.lp` (new), `student.lp` (new), `optimize.lp`, `curriculum.lp`,
`policy.py`, `grading.json`, `tuition.json`.
Load order: `encoding.lp extension.lp <policy facts> <adapter facts> translate.lp exogenous.lp student.lp optimize.lp`.

## Removed (redundant or out of scope)

| Removed | Reason / replacement |
|---|---|
| `earns_credit`, `grade_earns_credit/1`, `earned/1`, `pass/1`, `passed_course/1` (as predicates) | identical to `passing`; status comes only from `status/2`, the module status from `cnt_status/2` |
| `retake_grade_cap/1`, `capped/1`, `retake_best/2`, cap cases of `effective_grade/2`, `grade_rank/2` | HCMUT has no cap; the grade of an attempt is `grade_of/2` |
| `gpa_attempt_selection/1`, `gpa_mode/1`, `gpa_sel/2`, `gpa_best_attempt/2`, `gpa_last/2`, `last_attempt/2`, `attempt_count/2` (inputs) | one counted attempt `cnt/2` (rule `cnt_rule(best_pass)`); attempt numbers and `retake_no/2` are derived from the record |
| `course_kind/2`, `kind_known/1`, `included_course_kind/1` | dropped from the formulation |
| `credited/1`, `precred/2` | aliases of `in(E,ok)` and `in(E,ok_before(J))` |
| `prereq/2`, `coreq/2`, `prereq_group/2`, `coreq_group/2` | a single prerequisite is a clause with one option: only `prereq_option/3`, `coreq_option/3` remain |
| `level_need/2` | renamed `milestone_before/2` (credit milestone counted strictly before the term) |
| `group/1`, `in(E,m)`, `in(E,comp)` rules in curriculum.lp; `map(u,..,132)` | derived once in extension.lp; a missing upper bound is simply not stated |
| `offered_slot/2` for every course and part | undeclared = offered in every part; only exceptions are declared |
| `major/1`, `major_min/2`, `major_course/2`, `major_count/2` | majors are groups: `major_group/1`, `in/2`, `map(l,H,L)`; reported as `major_credits/2` |
| `offer/2`, `closed/2`, `avail/2`, offering effect of `pin/2` | the regulation's Offer comes from `offered_slot/2`; exceptions are exogenous input `offer_x/3`; a pin no longer makes a course available |
| `term_lo/2`, `term_min/2`, `soft_min/2`, `core_term/1` | allowed bound `load_bound/3` (hard) and formal bound `formal_load/3` (soft) |
| `retake_due`, `must/1` as a constraint | `subseteq(comp, ok)` already forces the retake of a failed compulsory course; `must/1` only reports |
| `redo_credit/1` | the implied bound `plan_lb` is valid without it |
| section 12 (external requirements), `external_facts`, `applies` | left out |
| `m(w)`, `m(s)`, `before/1` (encoding.lp) | unused leftovers of the paper's example |
| policy facts `grade/1`, `grade_symbol/2`, `grade_points/2`, `grade_in_gpa/1`, `scale_precision/2`, `graduation_requirement/1,2`, `money_scale/1`, `money_currency/1`, `money_unit/1` | not read by any rule (if the planner reads them from the policy string, restore them) |

## Added

| Added | Formulation |
|---|---|
| `att/3`, `status(X,pending)` for planned attempts, `gval/2`, `cnt/2`, `cnt_status/2` | counted attempt: best passed, else latest pending, else best failed |
| `ok_by(J)` (= S_{<=J}), `deadline/2` | deadline constraint G <= S_{<=J} (group a1 by term 6) |
| `:- gpa_requirement_impossible.` | graduation GPA is a constraint (rejected when even the best case misses it) |
| partial l/u: separate `geq` / `leq` sums | l and u are partial functions |
| `exogenous.lp`, `offer_x/3`, `offered_reg/2` | exogenous input: an authority overrides Offer at single (course, term) pairs; exogenous sets and constraints use the set declarations |
| `student.lp` | student input kept apart from the regulation |
| `#const n = 18` | 6 years x 3 terms |

## What the adapter must emit (it was not uploaded, so it is not changed here)

* `group(G)` for every curriculum group; `elective_group(G)`; `map(l,G,..)` / `map(u,G,..)` only when defined; `map(l,total_degree,128)`.
* `major_group(H)`, `in(E,H)`, `map(l,H,15)` instead of `major/1`, `major_min/2`, `major_course/2`.
* One clause id per relation: `prereq_option(C,R,A)`, `coreq_option(C,R,A)` for each option `A`; `recommended(C,A)` unchanged.
* `offered_slot(E,P)` (offered terms, minus part 3 if not offered in summer, intersected with `allowed_terms`); no `offer/2`, `closed/2`.
* `load_bound(regular,0,25)`, `load_bound(summer,0,12)`, `formal_load(regular,11,25)`, `formal_load(summer,0,12)`; no `soft_min/2`.
* `deadline(a1,6)` (in curriculum.lp).
* `milestone(C, ceil(128*p/100))` (in curriculum.lp); `milestone_before(E,Min)` if a credit milestone counted before the term is needed.
* `compile_policy(policy, program)` no longer takes the cohort.

`curriculum.lp` is the HCMUT CS-2023 instance in this vocabulary. `test/` runs it with a sample student (`test/run.py`, `test/planner_facts.lp` for the facts the planner adds).

## Also check

* `instances.policy.fee_tiers` must read the renamed `discount` key of `tuition.json` (was `percentage` in one tier).
* `grading.json` keeps `keep_old_attempts_on_transcript`, `equivalence` and `pipeline_order`; no rule reads them.