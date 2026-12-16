# CP-SAT solvers

Three OR-Tools CP-SAT planners, kept side by side so they can be compared.

| Folder | What it is | Used by |
|---|---|---|
| `cpsat/` | The CP-SAT model of this branch (`research-pipeline`): `solver.py`, entry `solve_cpsat`. | Registry, CLI, evaluation, tests, report. |
| `cpsat_branch/` | A copy of the CP-SAT solver of branch `cp_sat_solver`, commit `4f4498f` (2026-12-16). Comparison only. | `evaluation/constraint_cases` (`run_cases branch`), `evaluation/solver_comparison/benchmark.py` (block `branch`). |
| `cpsat_main/` | A copy of the original CP-SAT planner of branch `main` (`pipeline/planner/solve_cpsat.py`, last changed in commit `1d4f035`, 2026-11-24; identical on `feature/ui-redesign` and `origin/feature/goi-y-hoc-phan`), before any later CP-SAT change. Comparison only. | Nothing yet; a later comparison. |

## `cpsat_branch/`

- `solver.py` is the branch's `pipeline/planner/solvers/cpsat.py`.
- `model/` holds the branch's own versions of the model files that `solver.py` imports:
  `facts.py`, `allocation.py`, `normalize.py`, `result.py`, `report.py`, `student_requests.py`
  (branch paths `pipeline/planner/model/*.py`). They differ from this branch's `planner/model/`,
  so the copy does not use this branch's model.
- `adapter.py` is ours, not part of the copy. `solve_branch` takes this branch's input and goal order, so the
  evaluation calls it like `cpsat`'s `solve_cpsat`.
- The only change to the copied files: imports of `planner.model.*` became package-relative
  (`.model.*` in `solver.py`, `.*` inside `model/`). Comments and docstrings that name branch paths are unchanged.
- It is not in the registry or the CLI. Do not use it for production or report results, except
  in a comparison with `cpsat/`.

Differences from `cpsat/` that `adapter.py` maps:

- a requested retake of a passed course is `scenario.improve` (here: `scenario.retakes`);
- every course group needs a `required_count` key (`None` when unused);
- goals come from the branch's `facts.preference_order`; the school credit cap is its own goal `SM`
  (here it is part of `S11`);
- S7 and S10 leave out the internship, which the branch reads from `rules.summer_courses`;
- the branch has no seed parameter, so the adapter sets it on the OR-Tools solver.

Known gaps, kept on purpose (7 of the 191 constraint-case rows fail, `evaluation/tests/test_cpsat_branch.py`):

- free electives are counted in whole 3-credit slots, so a gap of 1 or 2 credits still takes a whole slot;
- a surplus goes only to the free electives (`surplus_to` is not read), a course that counts nowhere still
  accumulates credits, and the student's choice "unused" is ignored.

## `cpsat_main/`

- `solver.py` is `main`'s `pipeline/planner/solve_cpsat.py`, entry `solve_cpsat`.
- `model/` holds `main`'s own versions of the files `solver.py` needs:
  `facts.py`, `normalize.py`, `result.py`, `report.py`, `student_requests.py`
  (`main` paths `pipeline/planner/*.py`). They differ from this branch's `planner/model/`.
- The only change to the copied files: imports of `planner.*` became package-relative
  (`.model.*` in `solver.py`, `.*` inside `model/`). Comments and docstrings are unchanged.
- It is not in the registry or the CLI. Comparison only.

Input differences from `cpsat/` (handled by the caller, not patched in the copy):

- no free-elective candidates: only curriculum courses can be planned;
- no requested retake; a pin on a passed course becomes a fixed retake only under `rules.pins_absolute`;
- course groups use `required_count` (a course count; this branch's rules are credit-only);
- goals come from `main`'s `facts.preference_order`.
