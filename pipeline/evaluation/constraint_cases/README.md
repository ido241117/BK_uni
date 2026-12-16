# Constraint cases

Small hand-made cases, one claim each, with the answer worked out by hand: a given plan to accept
or reject, or a case to solve with its expected graduation term and goal values. Solver-neutral:
any solver is played on them through an adapter.

| File | Role |
|---|---|
| `cases/<rule>/*.toml` | one case per file; `cases/bases/` holds the shared base instances; `cases/PLAN.md` is the index |
| `case_input.py` | load a case, convert it to the planner input (`to_input`), the 'without' re-solves, the validator message of each rule |
| `bruteforce.py` | the true optimum of a small case by trying every plan (`BRUTEFORCE.md`) |
| `solvers.py` | one adapter per solver: CP-SAT, the ASP planner (`Asp`: generate mode for solve rows, check mode for check rows), the study's ASP versions (`AspVersion`; `old` = legacy), the CP-SAT of branch `cp_sat_solver` (`CpSatBranch`, comparison only) |
| `run_cases.py` | plays every case on the solvers, the validator and the brute force; writes `results/report.md` |
| `mutation.py` | plays every case on broken versions of the new and optimized encodings (one rule broken each); writes `results/mutation.md` |

```
cd pipeline
python -m evaluation.constraint_cases.run_cases        # CP-SAT, ASP, legacy ASP (run time not measured)
python -m evaluation.constraint_cases.run_cases branch # CP-SAT of branch cp_sat_solver -> results/report-cpsat-branch.md
python -m evaluation.constraint_cases.mutation         # broken encodings (run time not measured)
python -m pytest evaluation/tests/test_cases_cpsat.py evaluation/tests/test_cpsat_branch.py evaluation/tests/test_retakes.py -q
```

Every case is solved under the goals S11, S1, S2 (`evaluation/goals.py`). Check/solve blocks may declare required `warnings` and forbidden `no_warnings`, so a soft school overload must be visible and a within-range plan cannot acquire a spurious warning. Other users of the cases:
`evaluation/asp_speed_study/version_grid.py` (every ASP version), `evaluation/mode_cases`
(validator cross-check of the mode reference).

## Adding a solver

Write a class in `solvers.py` with `solve`, `check` and `unsupported` (the module docstring gives
the contract) and add it to `run_cases.SOLVERS`.
