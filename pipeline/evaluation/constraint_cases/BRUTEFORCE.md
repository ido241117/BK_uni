# Brute-force scorer

Finds the true best plan of a small case by trying every plan, so the "best plan" check of
the ASP engines is compared with an answer that no solver produced.

How (`bruteforce.py`):

1. Every remaining course goes in every remaining term (the terms listed after the current
   one), or is left out. A case that opens a summer must list that summer in `terms`.
2. A plan is kept only if `evaluation/validate.py` finds no violation, which includes
   completing the degree.
3. Each kept plan is scored with `planner.model.report.objective`: the value of every active
   shared goal, in priority order (the same scorer the solver parity tests use). The smallest
   tuple wins. The study runs it under the study goals S11, S1, S2 (`evaluation/goals.py` `study_goals`).

It reuses those two files and defines no rule or goal of its own. A bug in either of them is
shared with the brute force; the solvers are checked against them, not against a third copy.

Limit: (terms + 1) ^ courses plans, at most 200 000 (7 courses in 4 terms is 78 125).
Bigger cases use the `cpsat` layer instead.

## Layers

Each `[solve]` section of a case lists the layers it is checked with:

| Layer | Check |
|---|---|
| `goals` | The engine proves optimality, and its plan's goal values (rescored with `report.objective`) equal the other engines' |
| `bruteforce` | Those goal values equal the brute-force optimum (this folder) |
| `cpsat` | Those goal values equal CP-SAT's, for cases too big for brute force |

## Which case uses which layer

| Case | Layers |
|---|---|
| `corequisite/03-same-term-allowed` | goals, bruteforce |
| `degree/04-one-elective-enough` | goals, bruteforce |
| `degree/05-completed-not-replanned` | goals, bruteforce |
| `degree/07-failed-must-retake` | goals, bruteforce |
| `degree/08-in-progress-pass-counts` | goals, bruteforce |
| `degree/09-in-progress-fail-delays` | goals, bruteforce |
| `interaction/01-offering-delays-prereq-chain` | goals, bruteforce |
| `interaction/02-milestone-max-load` | goals, bruteforce |
| `interaction/03-summer-offering` | goals, bruteforce |
| `interaction/04-failed-prerequisite` | goals, bruteforce |
| `interaction/05-corequisite-max-load` | goals, bruteforce |
| `interaction/06-elective-min-load` | goals, bruteforce |
| `load/02-max-spreads` | goals, bruteforce |
| `load/04-avoid-light-term` | goals, bruteforce |
| `milestone/02-pushes-later` | goals, bruteforce |
| `offering/02-delays-graduation` | goals, bruteforce |
| `prerequisite/02-delays-graduation` | goals, bruteforce |
| `prerequisite/04-completed-no-delay` | goals, bruteforce |
| `summer/02-open-summer-earlier` | goals, bruteforce |
| `summer/03-pin-unopened-summer-rejected` | goals, bruteforce |
| realistic tier (`../instance_set.py`, none at present; no case file) | cpsat (in `../asp_speed_study/ablation.py`) |

`check` cases (a given plan, valid or not) use no layer: their answer is the verdict itself.
