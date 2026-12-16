# Canonical instance format (schema 3)

One folder per university. Every module (synthetic students, input profiling, solvers,
evaluation) reads this format; university-specific code lives only in importers.

```
instances/<university>/
  policy/grading.json             grade scale, GPA, retakes, graduation GPA   (hand-written)
  policy/tuition.json             fees by program and term type               (hand-written)
  policy/regulation.json          planning rules and academic standing        (hand-written)
  policy/external.json            requirements outside the course plan        (hand-written, optional)
  curricula/<id>/curriculum.json  courses, relations, groups, majors          (from the database)
  curricula/<id>/popularity.json  past enrollment per elective                (optional)
  curricula/<id>/official_plan.json  elective slots of the published plan     (from the PDF, optional)
  raw/relations-snapshot.json     courses and relations of every program      (from the database, optional)
  students/<set>.json             student histories as flat tables
  requests/<set>.json             planning requests / what-if scenarios
```

Validate with `python -m instances.loader instances/<university>`.

**One copy of every value.** Data that the database holds is stored once, as extracted
from it (`curriculum.json`, `raw/relations-snapshot.json`). Rules the database does not
hold (regulations, policies, team decisions) are written by hand in `policy/`, once, with
their source. Nothing derivable from either is stored: the loader derives it.

| Derived in memory | From | By |
|---|---|---|
| `curriculum["planning"]`, `milestones[].min_credit_percent` | `curriculum.json` + `policy/regulation.json` | `instances.loader.curriculum_view` |
| The required courses of each semester of the official plan | the curriculum's `typical_year`, `typical_part` | `instances.loader.with_required_courses` |
| Catalog of every program (profiling) | `raw/relations-snapshot.json` | `instances.importers.hcmut.relations.to_catalog` |
| Degree credits | the groups' bounds | the solvers, `profiling.curriculum.required_credits` |

`policy/grading.json`, `policy/tuition.json`, `popularity.json` and the student tables keep the
field definitions of the former `data/` format ([FIELDS-V1.md](FIELDS-V1.md)); the changes
are listed in their sections below. Its `curriculum.json` and `graduation.json` sections are
replaced by this file.

## Conventions

- **Terms** are `YYYY-P`: academic year in which the term starts, then the part
  (`1`, `2` = regular terms, `3` = summer). `2023-3` is the summer after `2023-2`.
- **IDs** are stable strings. Folder name = curriculum `id`.
- **Decimals** (GPA, grade points, money) are strings, as in `data/`. Credits and counts are integers.
- `null` means "unknown" or "not used", never "false".
- Keys starting with `_` (e.g. `_provenance`) are notes for people; code ignores them.

## curriculum.json

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | `3` | |
| `id`, `name` | string | |
| `program` | string, optional | Program name used to match tuition rules |
| `cohort` | int | Intake year; the first planned term is `<cohort>-1` |
| `duration_years` | int | Nominal program length |
| `total_credits` | int, optional | Degree credit total, when it differs from the groups' sum |
| `courses` | list | Below |
| `relations` | list | Below |
| `groups` | list | Below |
| `majors` | list | Below |
| `default_major` | string or null | Label shown when the student declares no major |
| `milestones` | list | Below |
| `offerings` | object, optional | Known offering exceptions for future terms, below |
| `equivalents` | object, optional | Course equivalences (as in `data/`) |

`curriculum.json` has no `planning` block and no milestone percentages (the loader rejects
them): those are rules, in `policy/regulation.json`. The loader's view of the curriculum
(`curriculum_view`) adds `planning`, built as follows:

| `planning` field | Value |
|---|---|
| `first_term` | `<cohort>-1` |
| `horizon` | `max_main_terms`, plus `max_main_terms // 2` summers when `summer_terms` |
| `summer_terms`, `summer_max_load`, `preferred_load`, `summer_preferred_load`, `level_min_year`, `year_credit_thresholds` | Same-named fields of the regulation |
| `min_load`, `max_load` | `min_main_load`, `max_main_load` of the regulation |
| `duration_years` | The curriculum's |

### courses[]

| Field | Meaning |
|---|---|
| `id`, `name`, `credits` | Required |
| `kind` | `regular` (default) or `condition`: a non-credit requirement recorded as a course (e.g. a language certificate). Every 0-credit course must be `condition` (an external requirement, never planned) |
| `level` | Course level (int), optional |
| `typical_year`, `typical_part` | Term the official plan puts the course in; not a constraint |
| `allowed_terms` | Term parts where the rules allow the course (hard); omitted = all |
| `offered_terms` | Term parts where it is offered (1, 2, 3 = summer); omitted = every part. Built from the offering history of the latest two academic years (`instances/importers/hcmut/offerings.py`) |
| `note`, `fills_next_term` | As in `data/` |

`allowed_terms` is a rule; `offered_terms` is offering data (hard, or the soft goal OH with
`rules.offering_soft`). docs/core/CONSTRAINTS.md 1.3.

### relations[]

One row is one AND-clause; its `any_of` list is the OR alternatives.
`{"course": "C", "type": "prerequisite", "any_of": ["A", "B"]}` = C needs A or B.

| Field | Meaning |
|---|---|
| `course` | The course that has the requirement |
| `type` | `prerequisite` (passed before), `corequisite` (before or same term), `recommended` (soft), `prior` (HT/prior study, reviewer-approved mapping to `prerequisite`; SHT maps to `corequisite`) |
| `any_of` | Non-empty list of course ids |
| `source` | `curriculum` (from this program) or `inferred` (from other programs); optional |

### groups[]

| Field | Meaning |
|---|---|
| `id`, `name` | `name` is shown to users |
| `type` | `mandatory` (all listed courses) or `elective` |
| `course_ids` | Members |
| `min_courses`, `min_credits` | Minimums; null = none. An elective group has no maximum: courses beyond `min_credits` are surplus |
| `surplus_transferable` | Elective groups: whether surplus courses may count in another group (default `true`). If `false`, they are recorded only: no accumulated credits, no GPA |
| `surplus_to` | Ids of the elective groups that accept the surplus when it is transferable (default: the free-elective groups, `scope` `any`) |
| `scope` | `listed` (default) or `any`: any course of the university counts, planned as slots |
| `slot_credits` | Credits per slot when `scope` is `any` |

### majors[]

`{"id", "name", "rule": {"type": "required_courses", "min_courses", "min_credits"?, "course_ids"}, "refines_group"?}`.
`refines_group` names the elective group whose course list the major narrows (the
student takes the group's courses from the major's list).

### milestones[]

`{"course", "kind"}`: which course is the `internship`, `specialized_project`, `thesis`, ...
(database course categories). The credit share each kind needs before the course is the
regulation's `graduation_course_min_credit_percent`; the curriculum view adds it as
`min_credit_percent`.

### offerings

`{"unknown_policy": "assume-open", "records": [{"course", "term", "status": "not-offered" | "confirmed"}]}`.
A term without a record follows `unknown_policy`.

## students/<set>.json

Flat tables, as in `data/student_history.json`:

- `students[]`: `student_id`, `curriculum_id`, `grading_policy`, `cohort`,
  `enrollment_term`, plus new optional fields `current_term`, `declared_major`, `source`
  (`synthetic`, `simulated`, `real`, …), `note`.
- `attempts[]`: `student_id`, `attempt_id`, `course`, `term` (may be null when the source
  has no term), `grade` and/or `result` (`passed`, `failed`, `in_progress`), `course_kind`.
- `external_progress[]`, `expected[]`: as in `data/` (`expected` = oracle answers for tests).

## requests/<set>.json

A list of planning requests. Each has `id`, `label`, `curriculum_id`, `student_id`, then
any of:

| Field | Meaning |
|---|---|
| `in_progress_results` | `{course: "pass" | "fail"}` assumed result of in-progress courses |
| `locked` | `[{course_code, term}]` course pinned to a term |
| `not_offered`, `offered` | `[{course_code, term}]` student-reported offering |
| `assumed_fail` | `[{course_code, term}]` taken in that term and failed |
| `graduate_by` | Latest finishing term |
| `max_credits` | Cap on every term |
| `semester_limits` | `{term: {"min"?, "max"?}}` |
| `semester_targets` | `{term: credits}` |
| `summer_opt_in` | Summer terms the student is willing to study |
| `preferences` | Soft-objective settings (solver-specific keys) |

## policy/external.json

Optional. Requirements a student must meet outside the course plan (language standard,
physical education, social work, ...). The ASP engine reports their state (`engine_report`:
`graduation_blocked`, `external_pending`, `external_missed`); no solver schedules them.

`{"schema_version": 1, "requirements": [...]}`, each requirement:

| Field | Meaning |
|---|---|
| `id`, `name` | `id` is what `students[].external_progress[].requirement` names |
| `unit` | What is counted: `days`, `courses`, `certificate`, `level`, ... |
| `enforcement` | `blocking` (graduation waits for it) or `warning` |
| `cohorts` | `{"from", "to"}` intake years it applies to; null = open |
| `satisfied_by_courses` | Optional: condition courses (`kind: condition`) whose pass counts 1 each |
| `milestones` | `[{"deadline": {"type": "end_of_year", "year": Y} or {"type": "graduation"}, "min": N}]`: at least N units by the deadline |
| `source`, `review` | Where the rule comes from; `review: true` = not yet checked against the regulation |

Progress = passed `satisfied_by_courses` + the student's `external_progress` amounts.

## How the solvers receive the policy

`planner.model.input.to_planner_fixture(..., policy=...)` copies `grading`, `tuition` and
`external` into the planner input (`fixture["policy"]`), together with every attempt (term,
grade) and the external progress of the student. The solvers read nothing else, so the
evaluation cache key (a hash of the input) covers the policy. The ASP engine compiles it with
`planner/solvers/asp/asp_set/policy.py`; the minimum graduation GPA is `grading.gpa.graduation_min`.
Per-term load bounds always come from the curriculum view's `planning` (that is, from
`policy/regulation.json`), for every solver.

## policy/regulation.json

Required. The study rules the database does not hold, each with its source in `_sources`
(free text). Read by the loader (the curriculum view, for every solver) and by the synthetic
student model (`synthetic/regulations.py`, academic standing). For standing, a warning is
given at the end of a main term when a threshold is crossed; more than N consecutive warnings
or suspensions, or reaching `max_main_terms`, means withdrawal.

| Field | Meaning |
|---|---|
| `max_main_terms` | Maximum number of main terms (suspended ones count); sets the planning horizon |
| `min_main_load`, `max_main_load` | Soft school reference credits per main term. Underload/overload costs S11 and produces a warning in the planner and synthetic model, not automatic suspension or rejection. Explicit student limits remain hard |
| `summer_terms` | Whether the calendar has summer terms (bool) |
| `summer_max_load` | Soft reference credits per summer term (default 12); overload gives `high_credits` and S11 excess rather than rejection, optional |
| `preferred_load`, `summer_preferred_load` | `[low, high]` soft targets (goals S8, S7), optional |
| `level_min_year` | `{"<level>": <earliest study year>}`, optional. Uses `courses[].level` |
| `year_credit_thresholds` | Optional, with `level_min_year`: accumulated credits that start study years 2, 3, 4, ... (e.g. `[28, 56, 84]`). Then the study year of a term is reached by credits earned before it, not by cohort year. Read by both solvers and the validator (`rules.year_by_credits`) |
| `graduation_course_min_credit_percent` | `{kind: percent}`: share of the degree credits needed before the milestone course of that kind, counted through its own term |
| `credits_per_year`, `max_year` | Year level = accumulated credits // `credits_per_year` + 1, capped (synthetic model) |
| `warning.failed_share_above` | Failed credits above this share of registered credits |
| `warning.outstanding_failed_credits_above` | Failed, never-passed credits above this |
| `warning.term_gpa_below` | `{"first", "later"}`: term GPA thresholds |
| `warning.cumulative_gpa_below_by_year` | `{"1": x, ..., "later": y}` by year level |
| `withdraw_after_consecutive` | `{"warnings", "suspensions"}` |
| `_sources` | Where each number comes from (free text) |

## curricula/<id>/official_plan.json

Optional; the plan the university publishes, used as the "follow the official plan"
baseline (synthetic, evaluation). `semesters[]`: `{"semester": k, "credits", "slots":
{group id: number of courses}}`, with `k` the main-term index from 1 and `credits` the
total printed in the document. `total_credits` is the sum. Group ids must exist in
`curriculum.json`. The required courses are not stored (the loader rejects `required`):
they are the courses whose `typical_year`/`typical_part` is that semester (semester k is
part 1 of year (k+1)//2 when k is odd, part 2 when even); the loader adds them as
`required`.

## raw/relations-snapshot.json

Optional; the database's courses and relations of every program, as fetched
(`python -m instances.importers.hcmut.relations snapshot ...`). Read by the planner CLI
(relations inferred from other programs) and by profiling, which turns it into catalog
entries `{"id", "cohort", "course_ids", "relations"}` in memory (`to_catalog`).
