# ASP planners

Two clingo planners, kept side by side so they can be compared.

| Folder | What it is | Used by |
|---|---|---|
| `asp/` | The ASP planner: `planner.lp` (one encoding, modes generate, check, repair, explain), `adapter.py` (input to facts, `solve`), `driver.py` (explain mode). Import path `planner.solvers.asp.asp`. | Registry (`asp`), CLI (`--solver clingo`), evaluation, tests, report. |
| `asp_set/` | The legacy ASP engine (set-form rules, `core/*.lp`, `adapter.py`, `policy.py`); its own [README](asp_set/README.md) and [ADAPTER.md](asp_set/ADAPTER.md). Import path `planner.solvers.asp.asp_set`. | Comparison only: ASP versions against the old one (`evaluation/asp_speed_study`, tests that compare engines). |

Production code, the registry, the CLI and general tools use `asp/`. Do not use `asp_set/` except to
compare ASP versions with it.

Before 2026-12-15 the two folders were `planner/solvers/asp_opt/` (now `asp/asp/`) and
`planner/solvers/asp/` (now `asp/asp_set/`).
