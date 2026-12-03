# Solver comparison

Different solvers on the same input: do they reach the same optimum, and how fast?

| File | Compares | Instances | Output |
|---|---|---|---|
| `versus_cpsat.py` | optimized ASP (the study's `evaluation/asp_speed_study/versions/optimized.lp`) vs CP-SAT, goals S1, S2, S11, one thread each | `evaluation/benchmark` (47) | `results/versus_cpsat_runs.json`, `results/versus_cpsat.md` |
| `compare.py` | legacy ASP vs CP-SAT, the planner's own goals | toy scenarios, or random data with `--benchmark` | printed table |

```
cd pipeline
python -m evaluation.solver_comparison.versus_cpsat run     # ~45 min (4 processes)
python -m evaluation.solver_comparison.versus_cpsat report
python -m evaluation.solver_comparison.compare [--benchmark]
```

Agreement on the small hand cases is in `evaluation/constraint_cases` (`run_cases.py` plays every
case on each solver). `results/` is ignored by git.
