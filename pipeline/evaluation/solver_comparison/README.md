# Solver comparison

Different solvers on the same input: do they reach the same optimum, and how fast?

| File | Compares | Instances | Output |
|---|---|---|---|
| `versus_cpsat.py` | optimized ASP (the study's `evaluation/asp_speed_study/versions/optimized.lp`) vs CP-SAT, goals S11, S1, S2, one thread each | family A of `evaluation/instance_set.py` (47) | `results/versus_cpsat_runs.json`, `results/versus_cpsat.md` |
| `all_goals.py` | the ASP planner (`planner/solvers/asp/asp`) with every goal: vs CP-SAT on five goal variants (shared goals), vs legacy ASP (with RT, FEE, LO, TA); plans scored by an independent scorer; a CP-SAT plan the planner rejects is reported as a rule gap; `pin` locks the planner's plan into CP-SAT where the planner beats a proven CP-SAT optimum | 21 of the 47 | `results/all_goals_runs.json`, `results/all_goals.md`, `results/all_goals_pins.md` |
| `benchmark.py` | the solver benchmark (docs/Solver benchmark plan.md): the ASP planner vs CP-SAT, with the ASP modes; block `branch` runs the CP-SAT of branch `cp_sat_solver` on CP-SAT's runs and on family C | the frozen instance set (127) | `results/benchmark_<block>.jsonl`, `results/benchmark.md` |
| `explain_compare.py` | repair and explanation on inputs without a plan: the ASP planner's modes vs the CLI's CP-SAT routine, on our model and on the branch solver (`run-branch`) | family C (20) | `results/explain_compare.md` |
| `compare.py` | legacy ASP vs CP-SAT, the planner's own goals | a request file (`--fixture`), or random data with `--benchmark` | printed table |

```
cd pipeline
python -m evaluation.solver_comparison.versus_cpsat run     # ~45 min (4 processes)
python -m evaluation.solver_comparison.versus_cpsat report
python -m evaluation.solver_comparison.all_goals run        # ~40 min (sequential)
python -m evaluation.solver_comparison.all_goals report
python -m evaluation.solver_comparison.all_goals pin        # seconds: re-checks CP-SAT proofs the planner beats
python -m evaluation.solver_comparison.benchmark run <block>  # generate, single, rerun, modes, branch; resumes
python -m evaluation.solver_comparison.benchmark report
python -m evaluation.solver_comparison.compare --benchmark | --fixture <requests.json>
```

Agreement on the small hand cases is in `evaluation/constraint_cases` (`run_cases.py` plays every
case on each solver). `results/` is ignored by git.
