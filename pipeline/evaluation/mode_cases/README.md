# Mode cases: check, and repair and explain

Small cases with hand answers and a brute-force reference, in two groups that are tested and reported apart:

- **Check** (`[check]` blocks): the violations the ASP planner reports for a draft. Generate mode, and check as a
  verdict on every solver, are tested by `../constraint_cases`.
- **Repair and explain** (`[repair]`, `[explain]`, `[draft_repair]`, `[fixes]` blocks), for an input without a plan:
  the ASP planner's modes (`planner/solvers/asp/asp/planner.lp`, through `driver.py`), and the CLI's CP-SAT routine
  on our model and on the solver of branch `cp_sat_solver`.

The CP-SAT solvers have no repair or explain mode. The routine (`planner/cli.py`, `_explain_unsat`) drops one
student decision at a time, then relaxes one of three groups of school rules. `[fixes]` states the hand answer.
Repairs of two decisions and giving up a requested retake are outside what it claims.

Full-size inputs without a plan (family C): `../solver_comparison/explain_compare.py`.

| File | Role |
|---|---|
| `reference.py` | For every plan of a small instance, the set of constraint families it violates. Check, repairs (minimal correction sets of the student's decisions), draft repairs and explanations (minimal unsatisfiable subsets) follow without a solver. Family names are engine.lp's; keys are readable (course, term and group codes). |
| `engine_modes.py` | Runs the engine's modes on a planner input (facts from the planner's adapter, `planner/solvers/asp/asp/adapter.py`) and translates its answers into the reference's keys. |
| `cpsat_repair.py` | The CP-SAT routine with either solver, and its reference: the same routine with a brute force over all plans in place of the solver. |
| `run_cases.py` | Plays every case and writes `results/report.md`, one part per group. |
| `cases/*.toml`, `case_file.py` | One claim per file with its hand answer for any of check, repair, explain, draft repair, fixes; reading them. |

Tests (from `pipeline/`): `python -m pytest evaluation/tests -k modes -q`

- `test_modes_reference.py`: known answers of the reference, its agreement with `evaluation/validate.py`
  on every plan of the ASP case suite, and the engine against it on three hand instances.
- `test_modes_check.py`: check cases, hand answer == reference == engine.
- `test_modes_repair_explain.py`: hand answer == reference == engine; hand answer == brute force == CP-SAT routine on
  both CP-SAT solvers, also on the constraint cases without a plan; engine repairs come
  smallest first, without repeats; repairs and explanations are hitting-set duals.

A case must list every term up to the horizon, summers included (the reference refuses otherwise).
Out of scope of the reference: overlapping groups, upper bounds on electives, the internship summer
rule, `semester_limits` minimum, `frozen_semesters`, `assumed_fail`, `offered` and
free-elective slots; the cross-check with the validator leaves out the cases that use them
(`test_modes_reference.OUT_OF_REFERENCE`). The `surplus` family
cannot occur in scope (every grouped course counts when electives have no upper bound), so no case
covers it yet.
