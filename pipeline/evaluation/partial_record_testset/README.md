# Test set of partial student records

Part B of `docs/test-case-construction-plan.md`, built from the synthetic records
(`synthetic/`, plan-free agent). Each case is a **partial student record**: a record cut
after k finished main semesters plus the settings the student states. It is the single source of
the CP-SAT data, the ASP facts and the LLM prompt, so every solver answers the same question.
Design and the comparison with the old pipeline: `synthetic/REDESIGN.md`.

```
cd pipeline
python -m synthetic.run --pool main --n 200 --seed 1 --workers 4     # records (steps 1-2)
python -m evaluation.partial_record_testset.build --pool main                       # about 14 min
python -m pytest evaluation/tests/test_testset.py -q
```

Output, frozen: `frozen/testset.json` (settings, seeds, solver versions, every case with its state,
planner scenario, both solvers' results, features, tier, split and prompt; the infeasible cases with
their mutation; every discard with its reason) and `frozen/review.md` (the 22 records to check by hand).

| File | Role |
|---|---|
| `factors.py` | Factors and levels; seeded combinations with pairwise coverage |
| `build.py` | Steps 3-11: state pool, cases, solve and filter, binding, features, tiers, infeasible mutations, freeze |
| `prompt.py` | The fixed prompt template, filled from the planner input |

## Factors

| Factor | Levels | Kind | Planner input |
|---|---|---|---|
| progress | early (k = 1-2), middle (3-4), late (5-7) | natural (selected from the records) | the state |
| fails | 0, 1, 2+ open failed courses | natural | the state |
| transfer | none, English 1-4 transferred | natural | the state |
| horizon | none, exact (= solver minimum), plus1 (one main semester more) | set | `graduate_by` |
| load | light (14), preferred (student's maximum), heavy (25) | set | `max_credits` |
| interests | none, stated (the student's 1-3 tags) | set | `interests` |

120 combinations: the first 12 cover every pair of levels (greedy), the rest follow a seeded order
without repeats. Each combination takes a matching cut state of a different student. Natural
factors are selected, never injected: every progress × fails cell of the 200-student pool has at
least 35 states.

## Filter, binding, tiers

- Both CP-SAT and the optimized ASP encoding solve each case (goals S1, S2, S11, one thread, 30 s),
  with the internship's summer exception on for both (CP-SAT and the validator always have it; without
  it the ASP solved a different problem and disagreed on one pilot case). A case is kept only if both
  prove the same optimum and the validator accepts both plans.
- Horizon exact/plus1: `graduate_by` is set from the solver's graduation term and the case is solved
  again. With S1 first, a deadline at or after the minimum does not change the optimum; it removes
  later-finishing plans, which an LLM must avoid.
- Tiers: tertiles of remaining required courses (cuts 7 and 15): low 0-7 (0: only electives left),
  medium 8-15, high 16-29.
  20 per tier for test, 10 for development spread over tiers, disjoint.
- Infeasible: 10 unused kept cases, one mutation each, confirmed UNSAT by both solvers: deadline one
  term before the minimum (4), load cap too low for the deadline (3), a remaining required course not
  offered in any term up to the deadline (3).

## Build of 2026-12-03, rebuilt with the plan-free agent (pool `main`, 200 students, seed 1)

| Item | Result |
|---|---|
| Cut states | 1261 |
| Combinations | 120: 99 kept, 21 discarded |
| Discards | 19 "not proven", all by the optimized ASP (CP-SAT optimal); 2 with no matching state of an unused student; no disagreement, no validator rejection |
| Split | 60 test (20 per tier), 10 dev, 10 infeasible (4 deadline, 3 load cap, 3 not offered) |
| Pairwise coverage | Every pair of factor levels appears among the 60 test cases |
| Solve times (kept) | CP-SAT at most 7.0 s; optimized ASP median 0.06-0.12 s per tier, at most 4.7 s |
| Prompt | About 3.5k characters per case |

The morning build (plan follower on the combined plan) is replaced: 92 kept, 28 discarded.

**Known bias.** All 19 proof failures are students who do not use summers. For them the only summer
course is the internship (its summer exception), and the optimized ASP finds the optimum at once but
cannot prove it (120 s did not help on a pilot case): its graduation-term bound apparently ignores
an internship in a closed summer. Non-summer students are 51% of the cut states but 25 of the 70 test and
dev cases (36%). Fix: a bound in the ASP encoding that accounts for the exception, then rebuild.

**Not done.** B10 review: `frozen/review.md` lists the 22 records but the check is manual. The number
of valid plans (B7, optional) is not counted.
