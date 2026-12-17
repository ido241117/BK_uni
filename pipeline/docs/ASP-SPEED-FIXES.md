# ASP planner: speed problems and their fixes

Status 2026-12-04: implemented, not committed. Two speed problems of the ASP planner
(`planner/solvers/asp/asp/planner.lp`, `planner/solvers/asp/asp/driver.py`), their causes, the
fixes, and their measurements. Citation keys refer to `docs/latex/references.bib`.

All numbers were measured on this machine with one clasp thread. Explain measurements use the KHMT
demo student `R2-khmt` made infeasible with `graduate_by` = the first planned regular term.
Every explanation reported was re-verified outside the driver with 60 s checks: unsatisfiable,
and satisfiable with any one instance removed.

## Summary

| Problem | Cause | Fix | Result |
|---|---|---|---|
| P1. 3 of 47 benchmark instances not proven optimal in 30 s (generate) | The capacity bound O6 counts a closed summer with its full load cap | F1. A term's capacity is at most the credits that can be placed there | 9 unproven runs -> 3; same optima; no slowdown; 1 instance still unproven |
| P2a. Explain stalls on single checks | The implied bounds of generate are off in explain mode, so search must prove counting arguments | F2. A capacity bound that reads the rule switches | The stalling check: no answer in 20 s -> 0.01 s |
| P2b. Explain needs one solve per rule instance to shrink, and some checks stay hard | clasp's unsat cores are not reduced; hard counting checks remain | F3. Switches only for instances some plan can break; F5. time limits | 3 explanations: > 300 s -> 24.1 s |

## Background: how the modes work

`planner.lp` writes every rule as a family of instances: `viol(F,K,X)` says instance `(F,K)` is
broken, `on(F,K)` says it is enforced. In generate mode every instance is on. In repair mode the
school's rules are on and the student's decisions are switches. In explain mode every instance
is a switch, `#external enf(F,K)`. An *explanation* is a minimal set of instances that no plan
satisfies together: a minimal unsatisfiable subset (MUS). The driver enumerates explanations
with MARCO [`marco`]: it takes a largest unexplored set of instances (a *seed*); if no plan
satisfies it, it shrinks it to a MUS by deleting one instance at a time; if a plan satisfies it,
it grows it to a maximal satisfiable set. Explanations and repairs are dual [`reiter`,
`liffiton08`].

The speed-ups of generate mode (O1-O6, `docs/latex/main.tex`, the optimized encoding section)
assume their rules are always on. In explain mode any rule may be off, so `planner.lp` turns them
off there; that is correct, but it also removes the reasoning that made the problems easy.

## F1: the capacity bound in generate mode

**Problem.** On the 47 benchmark instances (seeds 1-3, `--rand-freq=0.01`, 30 s, goals S1, S2,
S11), 3 instances (`B-s016-cut3`, `B-s136-cut3-several_fails`, `B-s043-cut5-warned`) timed out in
every run without F1. The best plan (S1 = 6) was found but not proven.

**Cause in this historical measurement.** O6 proves "some course must come after term T" when
the load caps of the terms up to T sum to less than LB, the credits the plan needs. At the time,
the planner's adapter passed an internship summer exception; the study left it out. A summer the
student did not open was therefore *usable* for the internship, so O6 counted it with its full
summer cap and the bound was too weak to fire. That placement exception has since been removed;
the closed-term capacity rule below remains valid.

**Fix** (`planner.lp`, next to O6):

```prolog
ocap(S,M) :- gen, usable(S), type(S,Ty), load_max(Ty,M0),
             M = #min{ M0 ; X : load_cap(S,X) ; Y : closed_cr(S,Y) }.
closed_cr(S,Y) :- gen, usable(S), closed(S),
                  Y = #sum{ Cr,C : cell(C,S), credits(C,Cr) ; Cr,f,C : fixed(C,S), credits(C,Cr) }.
```

**Why it is sound.** In generate mode a course can only be taken in a cell (`{ take(C,S) :
cell(C,S) } 1`), so a closed term's load is at most the credits of its cells plus its fixed
(assumed-failure) attempts. The bound only drops values no plan can reach.

**Measured** (47 instances x 3 seeds, 30 s, without vs with F1, benchmark of 2026-12-04;
`python -m evaluation.asp_speed_study.planner_edits run` then `report`; that benchmark is deleted. On family A, run
2026-12-17, F1 changes no proof and no optimum: 42 of 141 runs unproven with and without it, `results/planner_edits.md`):

| | Without F1 | With F1 |
|---|---|---|
| Instances with a different optimum | | 0 |
| Unproven runs | 9 (the 3 instances above, every seed) | 3 (`B-s043-cut5-warned`, every seed) |
| `B-s016-cut3`, `B-s136-cut3-several_fails` | 30 s, not proven | 0.07-0.08 s (median over seeds), proven |
| Median time ratio with/without (per instance and seed) | | 1.00 |

Apart from these, only one instance's median time changes by more than 0.02 s (0.06 s with F1,
0.08 s without). `B-s043-cut5-warned` (a warned
student cut after 5 terms) is not proven with F1 either; the optimum is found at once. No further
bound was added for it (decision of 2026-12-04: no implied bound per stalling check).

## F2: a switch-aware capacity bound in explain mode

**Problem.** In explain mode on R2-khmt (344 rule instances), MARCO's second seed is all
instances but one of the first explanation. With the compulsory-group instance off and every
other instance on, the check gave no answer in 20 s. Whether the required credits fit into the
two terms before the deadline is a counting argument; search alone did not settle it, because
explain mode has none of the implied bounds (LB, O6).

**Fix** (`planner.lp`, after the graduation requirements):

```prolog
ub_all(U) :- nogen, U = #sum{ Cr,C : plannable(C), credits(C,Cr) }.
:- nogen, on(grad,total), total_req(K), rec_cr(H), ub_all(U),
   #sum{ M,S : plan(S), type(S,Ty), load_max(Ty,M), on(wl,S) ;
         U,S : plan(S), not on(wl,S) } < K - H.
```

**Why it is sound.** If `on(grad,total)`, the counted credits reach `K`; at most `H` of them are
already in the record, so the planned credits are at least `K - H`. Each term holds at most its
cap when `on(wl,S)`, and never more than every plannable credit. So any plan obeying the enforced
instances satisfies the constraint, whatever is switched off.

**Measured.** The stalling check: no answer in 20 s -> UNSAT in 0.01 s. 2 explanations: > 300 s
-> 3.4 s (464 solves). An earlier measurement of the same change on a scratch copy gave 27.7 s;
the difference was not explained. 3 explanations still took > 300 s (see F5).

## F3: switches only for instances some plan can break

**Problem.** Every rule instance is a switch in explain mode, so every seed and every deletion
shrink has one entry per instance. Of the 344 instances on R2-khmt, most were per-course
instances that no plan can break, for example the offering instance of a course offered in every
remaining term.

**Fix** (`planner.lp`, `key/2`). A key, and so a switch, exists only where some plan can break
the instance:

| Family | Key only when |
|---|---|
| `m1` offering | the course is not offered in some planned term |
| `nb` not before | some planned term is too early |
| `m2` milestone | the record does not already meet the threshold |
| `m3`, `m4` prerequisite, corequisite clause | no passed course meets the clause |
| `skip` closed term | the term is skipped or a closed summer |
| `p4` passed course planned again | the course is not a requested retake |
| `surplus` | the course is open and not compulsory (a planned compulsory course always counts) |

**Why it is sound.** An instance no plan can break never appears in a conflict, so leaving it
unswitched (and unenforced) changes no set of explanations or repairs; check mode reports
violations directly and does not read keys.

**Measured** (R2-khmt): 344 -> 219 keys; 2 explanations 3.4 s -> 1.2 s (464 -> 255 solves), the
same sets.

## F5: time limits on explain

**Problem.** After F2 and F3, the third seed on R2-khmt (`grad,(comp,g1)` and `wl,9` off, every
other instance on) gave no answer in 30 s under each clasp configuration tried (auto, trendy,
handy, crafty, jumpy). With a term's load rule off, F2 counts that term as able to hold every
plannable credit, so the bound cannot help there.

**Fix** (`driver.py`): `explanations(k, max_iter=200, check_limit=5.0, time_limit=60.0)`.

- Each check stops after `check_limit` seconds, the call after `time_limit`.
- A check without an answer counts as satisfiable. An unknown seed is skipped (blocked as if it
  were satisfiable); an unknown shrink step keeps the instance. Every returned set is therefore
  still unsatisfiable, but may not be minimal.
- `explain_status["unverified"]` lists the returned sets whose minimality could not be verified;
  `explain_status["complete"]` is false when any limit was hit.
- A set whose shrink the call's deadline cuts off is dropped, not returned.
- The defaults 5 s and 60 s are a choice, not a measured target.

**Measured** (R2-khmt, F1-F3 and F5):

| Explanations | Time | Solves | Checks timed out | Re-verified |
|---|---|---|---|---|
| 1 | 1.3 s | 220 | 0 | minimal |
| 2 | 7.3 s | 439 | 1 | both minimal (1 flagged unverified) |
| 3 | 24.1 s | 660 | 4 | all minimal (1 flagged unverified) |
| 5 | 52.7 s | 1096 | 9 | 4 minimal, 1 unknown at 60 s (3 flagged unverified) |

The flag is conservative: a set is flagged when a 5 s check timed out, even if a longer check
confirms it. Edge cases: `time_limit=3` returned 1 explanation in 4.1 s (grounding and the seed
computation are not under the limit); `check_limit=0.01` returned 3 explanations of size 3 in
3.9 s; a feasible input returns no explanation, complete.

**Pitfall.** A check must leave the switches free (`assign_external(None)`) and set them through
assumptions. With the default value (false), assuming a switch true makes clasp report UNSAT at
once even on a feasible input (measured: the feasible KHMT input, all rules on: UNSAT with
defaults, SAT with free switches). The driver does this; scripts that test checks must too.

## Tried and not adopted

- **QuickXplain** [`junker2004quickxplain`] as the shrink step (key order, unknown counted as
  consistent, then a deletion pass). R2-khmt, 1 explanation: 40.5 s with 8 checks timed out,
  against 1.3 s with deletion; for 2 explanations the 60 s deadline ran out with a 218-instance
  unverified set. QuickXplain tests large sets first, and the hard checks are on large sets.
- **A sharper switch-aware bound**: in a term whose load rule is off, count only the credits of
  courses that may legally go there under the enforced instances. It settled the stalling third
  seed at once, but 3 explanations still did not finish in 300 s. Closing hard checks one bound
  at a time does not end; time limits (F5) were chosen instead (decision 2026-12-04).

## Regression checks on the final state

- 144/144 constraint-case rows on CP-SAT, ASP and legacy ASP
  (`python -m evaluation.constraint_cases.run_cases`).
- 608 tests in `evaluation/tests` and `planner/tests`, including the mode tests.
- Generate on 47 instances x 3 seeds (deleted benchmark of 2026-12-04; on family A, run 2026-12-17, 33 of 47,
  `evaluation/asp_speed_study/results/planner_edits.md`): 46 of
  47 instances proven in every seed, median 0.06 s per run; `B-s043-cut5-warned` unproven (F1 above)
  (F2, F3 and F5 do not touch generate mode).

## Open

- Write the fixes up in `docs/latex/main.tex`: F1 in the optimized encoding section (O6), F2 and
  F3 in the encoding, F5 in "Enumerating explanations".
- Explain is measured only on R2-khmt.
- MARCO's order of explanations changed with these fixes (same sets); no caller relies on it.

## Known limits

- The graduation deadline is the planning horizon, not a switchable rule, so repair cannot
  suggest dropping it (the CLI's re-solve explanation covers that case).
- Check mode reports a draft with a condition course, a course twice, a term past the deadline
  or a course outside the curriculum as unrepresentable, not as a named rule.
- Every solve in the planner carries a fixed cost of about 5 ms for parsing the modes' rules
  (measured: grounding an empty instance takes 8.8 ms with `optimized.lp`, 13.8 ms with
  `planner.lp`).
