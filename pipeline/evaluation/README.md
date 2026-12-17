# Evaluation

Everything that checks or measures the planner's solvers. Each folder answers one question.
Run every command from `pipeline/`.

| Folder / file | Question it answers | Input | Output |
|---|---|---|---|
| `validate.py` | Does a plan break a school rule? Written apart from every solver, so a solver bug cannot confirm itself | a plan + the planner input | list of violations |
| `goals.py` | (shared) The goal order S11, S1, S2 that every solver and the scorer use here | | |
| `run_scenarios.py` | What does the planner return on each scenario of a request file? | `--fixture <requests.json>` (none in `instances/hcmut` at present) | printed results |
| `constraint_cases/` | Does each solver get the hand answer on small cases, one rule per case? | `cases/<rule>/*.toml` | `results/report.md` |
| `mode_cases/` | Check: are the violations of a draft right (ASP)? Repair and explain: are the answers right for an input without a plan (ASP's modes; the CP-SAT routine on our model and the branch solver)? | `cases/*.toml`, brute force | `results/report.md`, pytest |
| `instance_set.py` | (shared) The solver benchmark's instance set (docs/Solver benchmark plan.md): generators for families A (realistic), B (requests), C (infeasible), D (variants D1, D2, D4, D5, D6) and F (check drafts), with labels of what was injected; `build` freezes `frozen/instance_set.json`, `load()` rebuilds and hash-checks the fixtures. Built 2026-12-16 under the elective-surplus rule (127 instances) | pool `main`, `solver_vs_llm/frozen/testset.json` (states left out) | `frozen/instance_set.json` |
| `asp_speed_study/` | Which encoding changes make ASP fast? (old vs patched vs new ASP); how fast is explain mode? | `instance_set.py`, `constraint_cases/` | `results/ablation.md`, `results/version_grid.md`, `results/explain_speed.md` |
| `solver_comparison/` | Optimized ASP vs CP-SAT: same optimum? how fast? The ASP planner with every goal vs CP-SAT and legacy ASP: same optimum? The solver benchmark (`benchmark.py`: pilot, generate, single goal, 300 s reruns, modes) | `instance_set.py` | `results/versus_cpsat.md`, `results/all_goals.md`, `results/benchmark.md` |
| `solver_vs_llm/` | Test set for solver vs LLM: partial student records that every solver and the LLM answer (rebuilt 2026-12-16 from pool `main`) | `synthetic/` records | `frozen/testset.json`, `review.md` |
| `plan_quality/` | Over a simulated cohort, how do solver plans from enrollment compare with the agent's record and the official plan? Break-even of the workload and year effects | `synthetic/data/<pool>/` | `results/<pool>/`, `cache/` |
| `tests/` | pytest for all of the above | | |

## Which folder for which kind of test

- **One rule, hand-checked answer** → `constraint_cases/`. Solver-neutral: a solver joins by adding
  an adapter in `constraint_cases/solvers.py`.
- **Violations of a draft; repair and explain of an input without a plan** → `mode_cases/`.
- **Realistic size, no hand answer, speed or agreement** → `instance_set.py` (none at present), run by
  `asp_speed_study/` or `solver_comparison/`.
- **Many realistic partial records with controlled factors** → `solver_vs_llm/`.
- **Whole-career plans against the official plan** → `plan_quality/` (plans from enrollment only; plans
  from partial records are the test set's job).

## Dependencies between folders

```
validate.py, goals.py  <-  every folder
constraint_cases/case_input.py  <-  mode_cases, asp_speed_study, tests
instance_set.py                 <-  asp_speed_study, solver_comparison (no instances at present)
asp_speed_study/engines/        <-  constraint_cases/solvers.py (legacy ASP and the study versions), solver_vs_llm/build.py
```

The ASP planner (`planner/solvers/asp/asp/`: `planner.lp`, `adapter.py`, `driver.py`) is
independent of the study: `constraint_cases` (`Asp`), `mode_cases` and `plan_quality` call it directly.

## Commands

| Command | Time |
|---|---|
| `python -m pytest evaluation/tests -q` | ~1.5 min |
| `python -m evaluation.constraint_cases.run_cases` | case report on CP-SAT, ASP, legacy ASP |
| `python -m evaluation.constraint_cases.run_cases branch` | the same cases on the CP-SAT of branch `cp_sat_solver` (comparison only) |
| `python -m evaluation.mode_cases.run_cases` | the mode cases: check; repair and explain |
| `python -m evaluation.solver_comparison.explain_compare run`, `run-branch`, `report` | repair and explanation on family C; `run-branch` ~2 min |
| `python -m evaluation.asp_speed_study.version_grid` | every ASP version on the cases, ~2.5 min |
| `python -m evaluation.asp_speed_study.ablation run` then `report` (resumes; `run 12`: the first 12 instances only, the state of the results) | up to ~12 h (estimate); 12 instances ~3.5 h |
| `python -m evaluation.solver_comparison.versus_cpsat run` then `report` | ~45 min |
| `python -m evaluation.solver_comparison.all_goals run` then `report`, then `pin` | ~40 min |
| `python -m evaluation.instance_set build` (once; refuses to overwrite the frozen file) | ~30 min (estimate) |
| `python -m evaluation.solver_comparison.benchmark pilot`, then `run generate`, `run single`, `run rerun`, `run modes`, `run branch` (the CP-SAT of branch `cp_sat_solver`), `report` | pilot ~5 min; generate up to ~5 h (plan §10) |
| `python -m evaluation.asp_speed_study.planner_edits run` then `report`; `planner_edits s8` | 65 min (measured 2026-12-17); ~5 min |
| `python -m evaluation.asp_speed_study.explain_edits run` then `report` | ~15 min |
| `python -m evaluation.constraint_cases.mutation` | ~20 min |
| `python -m evaluation.solver_vs_llm.report` | ~10 s |
| `python -m evaluation.asp_speed_study.explain_speed` | ~2 min |
| `python -m evaluation.plan_quality.run --pool main --workers 4` | ~40 min (2026-12-09: every solve stops at the 60 s limit) |
| `python -m evaluation.solver_vs_llm.build --pool main` | ~2 h (2026-12-09; many 30 s time limits) |

`results/` and `cache/` folders are ignored by git (`.gitignore`); rerun the commands to regenerate them.

## Where each result is

Every result below is written by one command and only by it. Committed files are frozen inputs; the
rest is regenerated. The write-up of all results is `docs/latex/main.tex` (sections "Encoding in Answer
Set Programming", "Evaluation" and "Evaluation Results").

| Result | File(s) | Written by | In git |
|---|---|---|---|
| Hand cases on CP-SAT, ASP planner, legacy ASP | `constraint_cases/results/report.md` | `constraint_cases.run_cases` | no |
| Hand cases on the CP-SAT of branch `cp_sat_solver` | `constraint_cases/results/report-cpsat-branch.md` | `constraint_cases.run_cases branch` | no |
| Check; repair and explain on the small cases | `mode_cases/results/report.md` | `mode_cases.run_cases` | no |
| Repair and explanation on family C | `solver_comparison/results/explain_compare.jsonl`, `explain_compare_branch.jsonl`, `explain_compare.md` | `solver_comparison.explain_compare run`, `run-branch`, `report` | no |
| Ablation old / patched / new ASP | `asp_speed_study/results/ablation_runs.json`, `ablation.md` | `asp_speed_study.ablation run`, `report` | no |
| Every study ASP version on the hand cases | `asp_speed_study/results/version_grid.md` | `asp_speed_study.version_grid` | no |
| Explain mode on an infeasible input | `asp_speed_study/results/explain_speed.md` | `asp_speed_study.explain_speed` | no |
| ASP planner with F1 or the S6 guard removed | `asp_speed_study/results/planner_edits_runs.json`, `planner_edits.md` | `asp_speed_study.planner_edits run`, `report` | no |
| ASP planner with the S8 bound removed | `asp_speed_study/results/planner_edits_s8.md` | `asp_speed_study.planner_edits s8` | no |
| Explain mode with F2, F3 or the F5 limits switched off | `asp_speed_study/results/explain_edits_runs.json`, `explain_edits.md` | `asp_speed_study.explain_edits run`, `report` | no |
| Mutation check of the constraint cases | `constraint_cases/results/mutation.md` | `constraint_cases.mutation` | no |
| Figures of the solver-vs-LLM test set (once rebuilt) | `solver_vs_llm/results/report.md` | `solver_vs_llm.report` | no |
| Optimized ASP (study encoding) vs CP-SAT, goals S11, S1, S2 | `solver_comparison/results/versus_cpsat_runs.json`, `versus_cpsat.md` | `solver_comparison.versus_cpsat run`, `report` | no |
| ASP planner with every goal vs CP-SAT and legacy ASP | `solver_comparison/results/all_goals_runs.json`, `all_goals.md` | `solver_comparison.all_goals run`, `report` | no |
| CP-SAT proofs the planner beats, re-checked with the planner's plan locked in | `solver_comparison/results/all_goals_pins.md` | `solver_comparison.all_goals pin` | no |
| Plan quality (`plan_quality/`): solver plans vs official plan, baseline, agent record; break-even scans | `results/main/solver-asp_opt/` (`solver_full.json`, `eval_full.csv`, `summary.json`, `breakeven.json`, `figures/`, `report.md`) | `plan_quality.run --pool main` | no |
| Solver cache of the plan-quality runs | `cache/asp_opt/` (key: solver input and source fingerprint) | `plan_quality.run` | no |
| Solver-vs-LLM test set (none at present; deleted 2026-12-09) | `solver_vs_llm/frozen/testset.json`, `review.md` | `solver_vs_llm.build` | yes, once rebuilt |
| Synthetic pools and the seed variability of the records | `synthetic/data/main/`, `synthetic/data/analysis/main/` | `synthetic.run`, `synthetic.sensitivity` (see `synthetic/README.md`) | no |

The tests (`python -m pytest evaluation/tests planner/tests -q`) print their result and write no file.
