# ASP speed study

Which changes make an ASP encoding of the planner fast, measured on the same input:

| Version | Code |
|---|---|
| old | `planner/solvers/asp/asp_set/core/` (legacy engine, unchanged) |
| patched | old with patches applied as text replacements (`engines/__init__.py` PATCHES) |
| new | `versions/engine.lp`, read through `versions/bridge.lp` |
| optimized | `versions/optimized.lp` (part 2), read through the same bridge |

**State 2026-12-17:** `planner_edits` (47 instances) and `ablation` (A01 to A12 only; the machine ran low on memory, 35
instances not run) follow the elective-surplus rule. `explain_edits.md` and `explain_speed.md` (2026-12-04) predate it and
may be outdated; `version_grid.md` is current.

Every version reads the facts of the old adapter (`planner/solvers/asp/asp_set/adapter.build_program`),
so they all see the same data. Study scope: the shared core rules, goals S11, S1, S2
(`evaluation/goals.py`), with internships under the ordinary summer rules (decisions in
`evaluation/constraint_cases/cases/PLAN.md` and the write-up in `docs/latex/main.tex`, section
"Optimizing the ASP encoding"). The optimized encoding against CP-SAT is in
`evaluation/solver_comparison/`.

## Run (from `pipeline/`)

| Command | Output | Time |
|---|---|---|
| `python -m evaluation.asp_speed_study.version_grid` | `results/version_grid.md`: every version on the constraint cases (`n/a` where a version lacks a rule) | ~2.5 min |
| `python -m evaluation.asp_speed_study.explain_speed` | `results/explain_speed.md`: the ASP planner's explain mode on an infeasible input, time to 1, 2, 3, 5 explanations, each re-verified (`docs/ASP-SPEED-FIXES.md`) | ~2 min |
| `python -m evaluation.asp_speed_study.ablation run` then `... report` | `results/ablation_runs.json`, `results/ablation.md` | up to ~12 h (estimate, 4 processes; resumes); `run 12` does the first 12 instances only, ~3.5 h |
| `python -m evaluation.asp_speed_study.planner_edits run` then `... report` | `results/planner_edits_runs.json`, `results/planner_edits.md`: the ASP planner with the closed-term capacity bound (F1) or the S6 guard of the symmetry exemptions removed, on family A (`docs/ASP-SPEED-FIXES.md`) | 65 min |
| `python -m evaluation.asp_speed_study.planner_edits s8` | `results/planner_edits_s8.md`: the implied S8 bound removed, realistic tier, goals S11, S1, S2, S8 | ~5 min |
| `python -m evaluation.asp_speed_study.explain_edits run` then `... report` | `results/explain_edits_runs.json`, `results/explain_edits.md`: explain mode without F2, F3 or the F5 limits | ~15 min |

Set `PYTHONPATH` to `pipeline/` if the module is not found. `results/` is ignored by git: rerun
the commands to regenerate it.

## Files

| File | Role |
|---|---|
| `versions/` | the frozen new and optimized encodings, the elective allocation rules both share (`allocation.lp`, 2026-12-16) and the bridge from the old adapter's facts (the production encoding grew out of `optimized.lp`: `planner/solvers/asp/asp/planner.lp`) |
| `engines/` | runs any version on the adapter facts; the patches; the edits of new and optimized |
| `version_grid.py` | correctness: every version on `evaluation/constraint_cases` |
| `explain_speed.py` | explain mode of the ASP planner (`planner/solvers/asp/asp`), not of a study version |
| `ablation.py` | speed: every version on the realistic tier (`evaluation/instance_set.py`), against CP-SAT |
| `explain_edits.py` | explain mode of the ASP planner with F2, F3 or the F5 limits switched off by text edits |
| `planner_edits.py` | two rules of the ASP planner (`planner/solvers/asp/asp/planner.lp`), each removed by a text edit: optima, proofs and time on the benchmark |

`engines/` also runs the legacy ASP for the rest of `evaluation/` (`constraint_cases/solvers.py`,
`AspVersion("old")`) and the optimized version for the test-set filter (`solver_vs_llm/build.py`).
