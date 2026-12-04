# ASP speed study

Which changes make an ASP encoding of the planner fast, measured on the same input:

| Version | Code |
|---|---|
| old | `planner/solvers/asp/core/` (legacy engine, unchanged) |
| patched | old with patches applied as text replacements (`engines/__init__.py` PATCHES) |
| new | `versions/engine.lp`, read through `versions/bridge.lp` |
| optimized | `versions/optimized.lp` (part 2), read through the same bridge |

Every version reads the facts of the old adapter (`planner/solvers/asp/adapter.build_program`),
so they all see the same data. Study scope: the shared core rules, goals S1, S2, S11
(`evaluation/goals.py`), no `summer_course/1` facts (decisions in
`evaluation/constraint_cases/cases/PLAN.md` and the write-up in `docs/latex/main.tex`, section
"Optimizing the ASP encoding"). The optimized encoding against CP-SAT is in
`evaluation/solver_comparison/`.

## Run (from `pipeline/`)

| Command | Output | Time |
|---|---|---|
| `python -m evaluation.asp_speed_study.version_grid` | `results/version_grid.md`: every version on the constraint cases (`n/a` where a version lacks a rule) | ~2.5 min |
| `python -m evaluation.asp_speed_study.explain_speed` | `results/explain_speed.md`: the ASP planner's explain mode on an infeasible input, time to 1, 2, 3, 5 explanations, each re-verified (`docs/ASP-SPEED-FIXES.md`) | ~2 min |
| `python -m evaluation.asp_speed_study.ablation run` then `... report` | `results/ablation_runs.json`, `results/ablation.md` | ~1 h (4 processes) |

Set `PYTHONPATH` to `pipeline/` if the module is not found. `results/` is ignored by git: rerun
the commands to regenerate it.

## Files

| File | Role |
|---|---|
| `versions/` | the frozen new and optimized encodings and the bridge from the old adapter's facts (the production encoding grew out of `optimized.lp`: `planner/solvers/asp_opt/planner.lp`) |
| `engines/` | runs any version on the adapter facts; the patches; the edits of new and optimized |
| `version_grid.py` | correctness: every version on `evaluation/constraint_cases` |
| `explain_speed.py` | explain mode of the ASP planner (`planner/solvers/asp_opt`), not of a study version |
| `ablation.py` | speed: every version on the realistic tier (`evaluation/benchmark/realistic.py`), against CP-SAT |

`engines/` also runs the legacy ASP for the rest of `evaluation/` (`constraint_cases/solvers.py`,
`AspVersion("old")`) and the optimized version for the benchmark filter (`benchmark/build.py`).
