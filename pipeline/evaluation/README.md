# Evaluation

Everything that checks or measures the planner's solvers. Each folder answers one question.
Run every command from `pipeline/`.

| Folder / file | Question it answers | Input | Output |
|---|---|---|---|
| `validate.py` | Does a plan break a school rule? Written apart from every solver, so a solver bug cannot confirm itself | a plan + the planner input | list of violations |
| `goals.py` | (shared) The goal order S1, S2, S11 that every solver and the scorer use here | | |
| `run_scenarios.py` | What does the planner return on each scenario of a fixture? | `instances/` fixtures | printed results |
| `constraint_cases/` | Does each solver get the hand answer on small cases, one rule per case? | `cases/<rule>/*.toml` | `results/report.md` |
| `mode_cases/` | Are the ASP engine's check, repair and explain answers right? | `cases/*.toml`, brute-force reference | pytest |
| `benchmark/` | (shared data) Realistic instances: toy, HCMUT demo student, frozen synthetic students | `synthetic/` records | `synthetic.json` |
| `asp_speed_study/` | Which encoding changes make ASP fast? (old vs patched vs new ASP) | `benchmark/`, `constraint_cases/` | `results/ablation.md`, `results/version_grid.md` |
| `solver_comparison/` | Optimized ASP vs CP-SAT: same optimum? how fast? | `benchmark/` | `results/versus_cpsat.md` |
| `partial_record_testset/` | The frozen test set: partial student records that every solver (and later the LLM) answers | `synthetic/` records | `frozen/testset.json` |
| `cohort/` | Over a simulated cohort, how do solver plans from enrollment compare with the agent's record and the official plan? Sensitivity to the synthetic parameters | `synthetic/data/<pool>/` | `results/<pool>/`, `cache/` |
| `tests/` | pytest for all of the above | | |

## Which folder for which kind of test

- **One rule, hand-checked answer** → `constraint_cases/`. Solver-neutral: a solver joins by adding
  an adapter in `constraint_cases/solvers.py`.
- **Check / repair / explain modes** → `mode_cases/`.
- **Realistic size, no hand answer, speed or agreement** → `benchmark/` instances, run by
  `asp_speed_study/` or `solver_comparison/`.
- **Many realistic partial records with controlled factors** → `partial_record_testset/`.
- **Whole-career plans against the official plan** → `cohort/` (plans from enrollment only; plans
  from partial records are the test set's job).

## Dependencies between folders

```
validate.py, goals.py  <-  every folder
constraint_cases/case_input.py  <-  mode_cases, asp_speed_study, tests
benchmark/                      <-  asp_speed_study, solver_comparison, partial_record_testset (build reuses its filter)
asp_speed_study/engines/        <-  constraint_cases/solvers.py (legacy ASP and the study versions), benchmark/build.py
```

The ASP planner (`planner/solvers/asp_opt/`: `planner.lp`, `adapter.py`, `driver.py`) is
independent of the study: `constraint_cases` (`Asp`), `mode_cases` and `cohort` call it directly.

## Commands

| Command | Time |
|---|---|
| `python -m pytest evaluation/tests -q` | ~1.5 min |
| `python -m evaluation.constraint_cases.run_cases` | case report on CP-SAT, ASP, legacy ASP |
| `python -m evaluation.asp_speed_study.version_grid` | every ASP version on the cases, ~2.5 min |
| `python -m evaluation.asp_speed_study.ablation run` then `report` | ~1 h |
| `python -m evaluation.solver_comparison.versus_cpsat run` then `report` | ~45 min |
| `python -m evaluation.benchmark.build` | ~1 min |
| `python -m evaluation.partial_record_testset.build --pool main` | ~14 min |
| `python -m evaluation.cohort.run --pool main --solver cpsat` | see `cohort/run.py` |

`results/` and `cache/` folders are ignored by git (`.gitignore`); rerun the commands to regenerate them.
