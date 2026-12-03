# Modes of the ASP engine: check, repair, explain

Tests of the modes of `planner/solvers/asp_opt/planner.lp` (run through `planner/solvers/asp_opt/driver.py`)
against an independent brute-force reference.

| File | Role |
|---|---|
| `reference.py` | For every plan of a small instance, the set of constraint families it violates. Check, repairs (minimal correction sets of the student's decisions), draft repairs and explanations (minimal unsatisfiable subsets) follow without a solver. Family names are engine.lp's; keys are readable (course, term and group codes). |
| `engine_modes.py` | Runs the engine's modes on a planner input (facts from the planner's adapter, `planner/solvers/asp_opt/adapter.py`) and translates its answers into the reference's keys. |
| `cases/*.toml` | One claim per file with its hand answer for any of check, repair, explain, draft repair. |

Tests (from `pipeline/`): `python -m pytest evaluation/tests/test_modes_reference.py evaluation/tests/test_modes_cases.py`

- `test_modes_reference.py`: known answers of the reference, its agreement with `evaluation/validate.py`
  on every plan of the ASP case suite, and the engine against it on three hand instances.
- `test_modes_cases.py`: for every case, hand answer == reference == engine; engine repairs come
  smallest first, without repeats; repairs and explanations are hitting-set duals.

A case must list every term up to the horizon, summers included (the reference refuses otherwise).
Out of scope of the reference: overlapping groups, upper bounds on electives, the internship summer
rule, `semester_limits` minimum, `frozen_semesters`, `assumed_fail`, `offered` and
free-elective slots; the cross-check with the validator leaves out the cases that use them
(`test_modes_reference.OUT_OF_REFERENCE`). The `surplus` family
cannot occur in scope (every grouped course counts when electives have no upper bound), so no case
covers it yet.
