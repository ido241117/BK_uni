# Changelog

One entry per change, newest first. Rules for when to write one: [GUIDELINES.md](GUIDELINES.md), section 0.

Copy this template to the top of the entries:

```markdown
## YYYY-MM-DD HH:MM (+07:00) · <author> · <area>

- **Area:** data | fields | solver | evaluation | docs | other
- **Commit:** `<short hash>`

### What changed
- <file or package>: <what changed, in detail, and why>

### Fields added or removed (fields changes only)
- `<file>`: `<field>` added/removed. Read by: <code that uses it>

### Solver input/output (solver changes only)
- Input format: unchanged / changed: <how>
- Output format: unchanged / changed: <how>

### Tests
- Added or updated: <test files>
- Ran: <command>, result: <passed / failed, and what failed>

### Docs updated
- <doc files, or "none">
```

---

## 2026-12-02 06:17 (+07:00) · kqyuu22 · solver

- **Area:** solver
- **Commit:** `<fill in after commit>`

### What changed
- `planner/solvers/asp/core/*.lp`, `planner/solvers/asp/adapter.py`: the domain predicates of the
  production ASP engine use the names of the new engine (`planner/solvers/asp_opt/engine.lp`), so
  both encodings share one vocabulary. Only names change, no rule. Names now used: `pre/3`, `co/3`,
  `need_before/2`, `need_upto/2`, `elective/1`, `load_cap/2`, `allow_summer/1`, `type/2`,
  `offer/2`, `pre_ok/3`, `co_ok/3`, `eta/2`, `hist_cr/1`, `singled/1`, `must_retake/1`,
  `budget_total/1`, and the horizon constant `horizon` (`-c horizon=`).
- Unchanged: the set layer (`in/2`, `map/3`, `card`, `equal`, `subseteq`, `sum`, `sum_dom`,
  `empty`, `int`, ...) and names without a counterpart in the new engine, or with another shape
  there (`t`, `placed/2`, `load_bound/3`, `formal_load/3`, `sem_min/2`, `offered_slot/2`,
  `extra_term/1`, `recommended/2` and `kn_broken/2` (arguments in the other order in the new
  engine), `hist/2`).

### Solver input/output (solver changes only)
- Input format: unchanged (planner input JSON). The ASP facts the adapter emits use these names.
- Output format: unchanged (result JSON). The clingo `#show` output lists `type/2`; nothing reads it.

### Tests
- Updated: `planner/tests/test_solve_asp.py` (fact strings).
- Ran: `python -m pytest -q`, result: 356 passed (356 before the change).
- Ran: 67 instances (the 47 of `evaluation/asp_ablation/realistic.benchmark()`, scenario variants on
  the toy and KHMT inputs with summer opt-in, pins, skips, load limits, not-offered terms, a deadline
  and study years by credits) through `solve_asp` with 1 thread and a conflict limit, before and
  after: facts equal up to the renaming, ground atoms and the full results identical.
- Ran: `python -m evaluation.asp_ablation.run_cases`, result: 55 rows, 27 versions, 0 failures; the
  ground size of old and every patched version equals the size recorded in the ablation runs.

### Docs updated
- `planner/solvers/asp/README.md`, `docs/ASP_CHANGES.md`, and the older entries of this changelog
  (current names throughout).

## 2026-11-30 23:00 (+07:00) · kqyuu22 · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `docs/GUIDELINES.md`, section 0: the two rules "add or update tests for every data change /
  field change" replaced by: add a test only when a change creates a new way to fail (a new
  field, or a removed or renamed field that might be read silently); otherwise make no test
  edits and the existing tests must still pass. A change that alters results on purpose updates
  the known-answer tests with answers worked out by hand. Field changes are still documented.

### Tests
- None (docs only).

### Docs updated
- `docs/GUIDELINES.md`, `docs/CHANGELOG.md`

---

## 2026-11-30 22:45 (+07:00) · kqyuu22 · fields

- **Area:** fields
- **Commit:** `<fill in after commit>`

### What changed
- `instances/hcmut/policy/tuition.json`: the 13–18 credit tier's `percentage: 0.0` renamed
  `discount: 0.0`, so every tier uses `discount`; description text updated. Fees unchanged
  (13–18 credits: 13.75).
- `instances/policy.py` (`fee_tiers`): reads `discount` only; a tier with the former
  `percentage` raises `ValueError` instead of being read as no discount.

### Fields added or removed (fields changes only)
- `tuition.json` tiers: `percentage` removed (renamed `discount`). Read by: `instances.policy.fee_tiers`
  (ASP tuition facts, synthetic fees, evaluation cost).

### Tests
- Updated: `instances/tests/test_instances.py::test_fee_tiers_round_half_up_and_match_programs`
  (the former key is rejected).
- Ran: `python -m pytest instances/tests planner/tests/test_solve_asp.py planner/tests/test_parity.py
  synthetic/tests evaluation/tests`, result: 128 passed.

### Docs updated
- `instances/FIELDS-V1.md` (tier example), `docs/ASP_CHANGES.md` (status row).

---

## 2026-11-30 22:30 (+07:00) · kqyuu22 · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `planner/solvers/asp/README.md`: rewritten from the current code. Covers the files and load
  order, policy and adapter facts, what `extension.lp` derives (with the formulation's names),
  goals, output and `engine_report`, and a table of where the encoding departs from
  `knowledge_representation.pdf` and why. It replaces the description of the deleted
  `policy.lp`, standalone command and grade cap.
- `planner/solvers/asp/ADAPTER.md`: rewritten (Vietnamese) for the current paths: flow, files,
  how to call, output (points to the README), timing, how to change. The 20/11 measurements and
  the old "differences from CP-SAT" table are dropped (they describe the deleted encoding;
  current measurements are in PLANNER-PARITY 5).
- `planner/README.md`: section 1 (diagram, file table) for the `model/` and `solvers/` layout;
  3.2, 4.3, 5, 6 pointers. Sections 2–6 otherwise keep their old content (noted at the top).
- `instances/FIELDS-V1.md`: `retake.counted_attempt` replaces `gpa_attempt_selection` and
  `grade_cap`; `gpa.graduation_min`; `effective_grades`; the oracle notes. The curriculum and
  graduation sections are marked superseded.
- `docs/ASP_CHANGES.md`: status header, with what was implemented differently from the
  suggestion.
- `docs/FEATURES.md` (F-12), `docs/CONSTRAINTS.md` (GPA, majors), `docs/USER-INPUT.md`
  (`policy`): counted attempt without cap, majors by credits, no `graduation` document.
- `README.md` (known issues: hand-merged curriculum fields, stale docs), `synthetic/README.md`,
  `synthetic/DESIGN.md`, `synthetic/AGENT-MODEL.md`, `evaluation/cohort/EVALUATION.md`,
  `tag_classifier/README.md`: `policy.lp`, `engine/asp`, `solve_asp.py`, `solvers.py`,
  `planner/fixtures` and broken links replaced by the current files.
- Comments: `planner/solvers/asp/adapter.py` (THREADS pointer), `core/optimize.lp`
  (PLANNER-PARITY instead of SOLVER-PARITY).

### Tests
- Ran: the full suite (276 passed); every relative link in the edited docs resolves.

### Docs updated
- As above.

---

## 2026-11-30 21:30 (+07:00) · kqyuu22 · data

- **Area:** data, fields
- **Commit:** `<fill in after commit>`

### What changed
Every value is stored once. Database data stays as extracted. Rules the database does not hold
are written by hand in `policy/`. The loader derives everything else (instances/SCHEMA.md,
"One copy of every value").
- `instances/hcmut/catalog.json`: deleted. It was generated from `raw/relations-snapshot.json`,
  and profiling now builds it in memory (`relations.to_catalog`). The snapshot is the only
  copy; the `relations catalog` command is removed.
- `instances/hcmut/curricula/CS-2023-KHMT/graduation.json`: deleted. "All groups" and 128
  credits repeated the groups of `curriculum.json` (their sum is 128). The minimum GPA 2.50
  moved to `policy/grading.json` as `gpa.graduation_min`.
- `policy/standing.json` renamed to `policy/regulation.json`. It now also holds the planning
  rules that were inside `curriculum.json` (`planning`, milestone percentages), each with its
  source: `max_main_load` 25, `summer_terms`, `summer_max_load` 12, `preferred_load`
  `summer_preferred_load`, `level_min_year`, `graduation_course_min_credit_percent`,
  `summer_always_allowed_kinds`. `min_main_load` (11) and `max_main_terms` (12, giving the
  horizon of 18 terms) were stored twice before; now only here.
- `curricula/*/curriculum.json` (KHMT and toy): `planning` removed (`duration_years`, a
  database field, moved to the top level), `milestones[].min_credit_percent` removed. Milestones
  keep course and kind (database course categories).
- `curricula/CS-2023-KHMT/official_plan.json`: `required` lists removed. All 37 equalled the
  database recommended terms; the loader adds them (`with_required_courses`). Elective slots
  and the printed credits stay (only the PDF has them).
- `instances/toy/policy/regulation.json`: new, with the toy's former planning values.
- `instances/loader.py`: `curriculum_view` (the curriculum plus the regulation's planning
  rules, the in-memory shape every consumer read before), `validate_regulation`,
  `with_required_courses`. It rejects `planning`, milestone percentages and official-plan
  `required` in the files. The catalog is gone from the loader.
- Consumers: `planner/model/input.py` (`university_policy(uni)` without `graduation`),
  `planner/solvers/asp/policy.py` (graduation GPA from grading), `synthetic/curriculum.py`
  and `plans.py` (through the loader), `profiling` (no graduation document; catalog from the
  snapshot), `importers/hcmut/convert.py` and `fetch_curriculum.py` (no rules written into
  the curriculum; the hard-coded rules of `build()` removed).

### Fields added or removed (fields changes only)
- `policy/regulation.json`: the fields above added. Read by: `instances.loader.curriculum_view`,
  `synthetic.regulations.load_rules`.
- `policy/grading.json`: `gpa.graduation_min` added. Read by: `planner/solvers/asp/policy.py`.
- `curriculum.json`: `planning` and `milestones[].min_credit_percent` removed, `duration_years`
  added at the top level. `official_plan.json`: `semesters[].required` removed.

### Solver input/output (solver changes only)
- Input format: unchanged. The planner inputs built from every committed request and oracle
  student, and the compiled ASP policy facts, are identical before and after (compared by
  script); `fixture["policy"]` no longer has a `graduation` document.
- Output format: unchanged. Profiling metrics identical; one report heading renamed.

### Tests
- Added: `test_validator_rejects_broken_regulation`,
  `test_curriculum_view_takes_the_planning_rules_from_the_regulation`,
  `test_official_plan_required_courses_come_from_the_recommended_terms`, two rejection cases.
  Removed with their features: the catalog-file validation, the graduation credits override.
- Ran: `python -m pytest planner/tests instances/tests evaluation/tests synthetic/tests
  profiling/tests instances/importers/hcmut/tests`, result: 276 passed.
  `python -m instances.loader` (both instances) and `python -m synthetic.official_plan`: ok.

### Docs updated
- `instances/SCHEMA.md`, `docs/GUIDELINES.md` (1.1), `README.md`, `docs/CONSTRAINTS.md`,
  `profiling/reports/hcmut/report.md` (regenerated).

---

## 2026-11-30 19:20 (+07:00) · kqyuu22 · solver

- **Area:** solver, data
- **Commit:** `<fill in after commit>`

### What changed
- `planner/solvers/asp/core/*.lp`: ASP encoding derived from `docs/knowledge_representation.pdf`,
  using the suggestions in `docs/ASP_CHANGES.md` and the team decisions of 29–30/11. Attempts
  and one counted attempt (`att/3`, `cnt/2`, `cnt_status/2`; best passed, else latest pending,
  else best failed; no grade cap). The record GPA uses `rec_cnt/2`. Requisites are clauses
  (`pre/3`, `co/3`; "prior" is a prerequisite). `l`/`u` are partial. Majors
  are groups earned by credits (`major_group/1`, `major_credits/2`). The offering function is
  `offered_slot/2`, with authority overrides `offer_x/3` in the new `exogenous.lp`. Student
  constraints are in the new `student.lp` (opt-in summers replace `closed/2`). Allowed load
  `load_bound/3` (hard) vs regulation load `formal_load/3` (soft, S11). Course level is
  `not_before/2` / `need_before/2`. Kept as reports, not constraints: graduation GPA and
  external requirements. No math deadline. The `m(w)`, `m(s)`, `before/1` leftovers are
  removed from `encoding.lp`.
- `planner/solvers/asp/adapter.py`, `policy.py`: emit the new vocabulary. Groups follow the data,
  including `max_count` -> `map(max_courses, G, M)` (ASP only, decided 30/11).
- `instances/hcmut/policy/grading.json`: `retake.counted_attempt: best_passed_else_latest_pending`
  replaces `gpa_attempt_selection: latest` and `grade_cap` (HCMUT has no cap).
- `instances/hcmut/students/khmt2023-oracle.json`: expectations of S001, S003 and S004 re-derived
  for the new retake rule (cgpa 3.27 -> 3.82, 3.00 -> 4.00, 3.00 -> 3.50; `effective_grades`
  empty; notes reworded). They were recomputed in plain Python, independently of the engine,
  and that script reproduces the old values of the four students without a capped retake.

### Solver input/output (solver changes only)
- Input format: unchanged (planner input); ASP facts changed as above.
- Output format: `engine_report.majors[].count` -> `credits`.

### Tests
- Updated: `planner/tests/test_parity.py`, `planner/tests/test_solve_asp.py` (new fact names, best
  passed attempt, majors by credits).
- Ran: `python -m pytest planner/tests instances/tests evaluation/tests`, result: 210 passed.
- Parity on real size measured by hand: `docs/PLANNER-PARITY.md` section 5 (30/11).

### Docs updated
- `docs/PLANNER-PARITY.md` (2.3, P2, P3, 5), `docs/CHANGELOG.md`.
- Still describe the old retake rule (cap, latest attempt): `planner/solvers/asp/README.md`,
  `planner/solvers/asp/ADAPTER.md`, `instances/FIELDS-V1.md`.

---

## 2026-11-28 19:15 (+07:00) · kqyuu22 · docs

- **Area:** docs
- **Commit:** `<fill in after commit>`

### What changed
- `docs/GUIDELINES.md`, section 0: replaced "one branch per change, off `research-pipeline`"
  with direct commits to `research-pipeline`, plus test and documentation rules for
  data changes, field changes and solver changes, and this changelog.
- `docs/CHANGELOG.md`: created, with the entry template above.

### Tests
- None (docs only).

### Docs updated
- `docs/GUIDELINES.md`, `docs/CHANGELOG.md`
