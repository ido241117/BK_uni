# ASP ablation study

Which changes make an ASP encoding of the planner fast, measured on the same input:

| Version | Code |
|---|---|
| old | `planner/solvers/asp/core/` (production engine, unchanged) |
| patched | old with patches applied as text replacements (`engines/__init__.py` PATCHES) |
| new | `planner/solvers/asp_opt/engine.lp`, read through `engines/bridge.lp` |
| optimized | `planner/solvers/asp_opt/optimized.lp` (part 2), read through the same bridge |

Every version reads the facts of the old adapter (`planner/solvers/asp/adapter.build_program`),
so they all see the same data. Study scope: the shared core rules, goals S1, S2, S11, no
`summer_course/1` facts (decisions in `cases/PLAN.md` and the write-up in `docs/main.tex`,
section "Optimizing the ASP encoding").

## Run (from `pipeline/`)

| Command | Output | Time |
|---|---|---|
| `python -m evaluation.asp_ablation.run_cases` | `results/report.md`: the 59 cases on every version | ~1 min |
| `python -m evaluation.asp_ablation.ablation run` then `... report` | `results/ablation_runs.json`, `results/ablation.md` | ~1 h (4 processes) |
| `python -m evaluation.asp_ablation.versus_cpsat run` then `... report` | `results/versus_cpsat_runs.json`, `results/versus_cpsat.md` | ~45 min (4 processes) |

Set `PYTHONPATH` to `pipeline/` if the module is not found. `results/` is ignored by git (`evaluation/.gitignore`): rerun the commands to regenerate it.

## Files

| File | Role |
|---|---|
| `cases/` | one TOML case per claim; `cases/PLAN.md` is the index |
| `bruteforce/` | the brute-force optimum of the small cases (`bruteforce/README.md`) |
| `engines/` | runs any version on the adapter facts; patches; the bridge to the new vocabulary |
| `realistic.py` | the realistic tier (toy, HCMUT demo, synthetic students) and the part 2 benchmark |
| `run_cases.py` | case runner and `results/report.md` |
| `ablation.py` | performance of every version on the realistic tier, against CP-SAT |
| `versus_cpsat.py` | the optimized encoding against CP-SAT on the benchmark |
