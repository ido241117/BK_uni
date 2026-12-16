# Encoding map: the CP-SAT planners and the ASP planner

[CONSTRAINTS.md](CONSTRAINTS.md) lists the rules. This file lists how each solver **states** them:
which sets, variables, expressions and rules carry each concept. Each concept has its own section,
with one paragraph per solver:

- **`cpsat`**: this branch's CP-SAT planner, `planner/solvers/cp_sat/cpsat/solver.py` (`_solve`).
  Names are Python names in that function; `model.add(...)` is a hard constraint.
- **ASP**: the ASP planner, `planner/solvers/asp/asp/planner.lp`, with its input facts built by
  `planner/solvers/asp/asp/adapter.py` (`build_facts`). Names are predicates; `viol(F,K,X)` is a
  broken instance of rule family `F`, which generate mode forbids (`:- viol(F,K,X), gen.`).
  The legacy engine (`planner/solvers/asp/asp_set/`) is not covered.
- **`cpsat_main`**: `main`'s original `solve_cpsat.py` (commit `1d4f035`, last changed on `main`
  2026-11-24), kept in `planner/solvers/cp_sat/cpsat_main/solver.py`. It is also the CP-SAT of
  `feature/ui-redesign` and `feature/goi-y-hoc-phan`.
- **`cpsat_branch`**: the CP-SAT of branch `cp_sat_solver` (commit `2688f95`), kept in
  `planner/solvers/cp_sat/cpsat_branch/solver.py`. It splits the model into one function per layer
  (`_quy_dinh_*` school rules, `_ho_so_*` record, `_ngoai_sinh_*` external events, `_yeu_cau_*`
  student requests, `_chien_luoc_*` strategy), sharing the model object `m` (`_MoHinh`).

Each of the three CP-SAT planners runs on its own model files ([cp_sat/README.md](../../planner/solvers/cp_sat/README.md)).
A paragraph that says "same as `cpsat`" means the same code and, in the example, the same values.

Written from the code on 2026-12-15. When code and this file disagree, the code is right; please
report the difference.

## Example input

Every example value comes from `python docs/core/encoding_examples.py`, run from `pipeline/`. The
script runs each solver on one input and prints the solver's own local variables, its CP-SAT model
variables, and the ASP facts and grounded atoms. The input is the KHMT curriculum
(`curriculum_fixture()`) with a small hand-made record and request. It is an illustration, not real
student data:

- calendar `231 ... 283` (18 terms); current term `232`;
- passed in 231: `CO1005, CO1023, LA1003, MT1003, PH1003` (27 credits with the in-progress passes);
- in progress in 232: `CO1007, MT1005, MT1007` assumed passed, `CO1027` assumed failed;
- request: retake `MT1003`; pin `CO2003` in `241`; assumed failure of `LA1005` in `242`;
  `max_credits = 22`; term `242` between 14 and 18 credits; semester target 16 credits in `251`;
  summer `233` opted in; skip `263`; freeze `273`; graduate by `282`; wanted course `CO3005`;
  balanced load.

`cpsat_main` and `cpsat_branch` read `required_count` on every group, so the script adds
`required_count: None`. `cpsat_branch` reads `improve` instead of `retakes`.

The solvers number terms differently. The CP-SAT planners number only the terms to plan; ASP numbers
the whole calendar. In the example, ASP term `S` is CP-SAT term `i = S - 2`:

| Term code | 233 | 241 | 242 | 243 | 251 | 252 | ... | 263 | ... | 273 | 281 | 282 | 283 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CP-SAT `i` | 1 | 2 | 3 | 4 | 5 | 6 | ... | 10 | ... | 13 | 14 | 15 | 16 |
| ASP `S` | 3 | 4 | 5 | 6 | 7 | 8 | ... | 12 | ... | 15 | 16 | 17 | (cut by the deadline) |

## 1. Sets and indices

### Terms to plan

**`cpsat`.** `semesters = plan_semesters(fixture)`: the terms after the current one, numbered
`i = 1..n`.
- Example: `semesters = ['233', '241', '242', '243', '251', '252', ...]` (16 terms)
- Related: `fixture["semesters"] = ['231', ..., '283']` (18 terms), `current_semester = '232'`,
  `n = 16`, `index = {'233': 1, '241': 2, '242': 3, ...}`, `sems = range(1, 17)`

**ASP.** `sem(1..horizon)` and `plan(S) :- sem(S), hist_end(T), S > T`. `hist_end` is the current
term's calendar index (adapter).
- Example: `hist_end(2)`, `sem(1) ... sem(17)`, `plan(3) ... plan(17)` (15 terms)
- Related: adapter `t = 2`, `n = 17` (the deadline `282`, see "Graduate by a deadline"),
  `plan_index = {'233': 3, '241': 4, '242': 5, ...}`

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same code, in `_tap_hop_va_bien`; stored as `m.semesters`, `m.index`, `m.sems`.
Same values.

### Term type

**`cpsat`.** `is_summer(semesters[i-1])`, evaluated where a rule needs it; no stored set. A code
`YYS` with `S = 3` is a summer term.
- Example: `is_summer('233') = True`, `is_summer('241') = False`

**ASP.** `type(S, summer)` / `type(S, regular)`, one fact per calendar term (adapter).
- Example: `type(1,regular). type(2,regular). type(3,summer). type(4,regular).` (17 facts)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** A stored set of summer term numbers, `summer = {i for i in sems if is_summer(...)}`.
- Example: `summer = {1, 4, 7, 10, 13, 16}`

### Courses

**`cpsat`.** `credits`: curriculum courses plus courses a group accepts from elsewhere
(`_candidates`), with their credits.
- Example: `credits = {'CH1003': 3, 'CO1005': 3, 'CO1007': 4, ...}` (94 entries)
- Related: `in_curriculum` (94 codes, including the placeholders `FREE_6_1..3`), `grouped`
  (94 codes: members and accepted courses of every group)

**ASP.** `course(C) :- credits(C,_)`. The adapter writes `credits/2` for every member of every group,
free-elective candidates included (`effective_members`).
- Example: `credits("CH1003",3). credits("CO1005",3). credits("CO1007",4).` (94 facts);
  `course("CH1003")` (94 atoms)
- Related: `in_group(g1,"CH1003").` (138 facts)

**`cpsat_main`.** `credits`: curriculum courses only, no free-elective candidates.
- Example: `credits = {'CH1003': 3, 'CO1005': 3, ...}` (94 entries). Here this equals `cpsat`,
  because all 44 candidates are curriculum courses.

**`cpsat_branch`.** Same as `cpsat`.

### Passed courses (record)

**`cpsat`.** `passed`: `completed`, or `in-progress` with `in_progress_results[c] == "pass"`.
- Example: `passed = {'CO1005', 'CO1007', 'CO1023', 'LA1003', 'MT1003', 'MT1005', 'MT1007', 'PH1003'}`
  (8); `CO1027` (assumed failed) is not in it

**ASP.** `rec(C)`: `hist(C,_,G)` with a pass grade, or `enrolled(C,_)` (pending counts as passed).
The adapter writes `hist(C,T,1)` for a completed course, `hist(C,T,0)` for a failed one, and
`enrolled(C,T)` for an in-progress course assumed passed.
- Example: `hist("CO1005",2,1). hist("CO1027",2,0). enrolled("CO1007",2).`; `rec("CO1005")
  rec("CO1007") ...` (8 atoms)
- Related: `failed_c("CO1027")`

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### Credits already earned

**`cpsat`.** `base_acc` = credits of the `passed` courses that count in a group (`counts[c]`, a constant or
a 0/1 variable; missing = always counts). Planned credits: `earned[i]`, the sum of `credit_of[c,i]`.
- Example: `base_acc = 27`, `counts = {}`

**ASP.** `rec_cr(H)` = sum of `credits` over `rec(C)`; the milestone and level rules subtract
`idle_rec(C,Cr)`, the passed courses that count in no group. Planned credits: `acc(C,S)`.
- Example: `rec_cr(27)`, no `idle_rec` atom

**`cpsat_main`.** Credits of `passed` (in `credits`, so in the curriculum).
- Example: `base_acc = 27`

**`cpsat_branch`.** Same as `cpsat_main`. Example: `m.base_acc = 27`.

### Open courses (not passed)

**`cpsat`.** `open_courses = [c for c in credits if c not in passed]`.
- Example: `['CH1003', 'CO1027', 'CO2001', 'CO2003', 'CO2007', 'CO2011', ...]` (86)

**ASP.** `open_c(C) :- course(C), not rec(C)`.
- Example: `open_c("CH1003") open_c("CO1027") open_c("CO2001")` (86 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### Requested retake of a passed course

**`cpsat`.** `improve = retake_requests(scenario) ∩ passed`. A pinned passed course is added to
`retakes` first (`with_pinned_retakes`).
- Example: `improve = ['MT1003']`

**ASP.** `rtk(C) :- must_retake(C), rec(C)`.
- Example: `must_retake("MT1003")`, `rtk("MT1003")`, `rtk_cr(4)` (its credits)

**`cpsat_main`.** No request field. A pin on a passed course under `rules.pins_absolute` becomes a
fixed list `retakes` of (course, term): load only, no variable.
- Example: `retakes = []` (the example's `retakes` field is not read)

**`cpsat_branch`.** `improv` = (`improvements(scenario)` ∪ pinned courses) ∩ `passed`; scenario field
`improve`.
- Example: `m.improv = ['MT1003']`

### Courses that may be planned

**`cpsat`.** `open_courses + improve`: the keys of `x`.
- Example: 86 + 1 = 87 courses, so `x` has 87 × 16 = 1392 keys

**ASP.** `plannable(C)`: `open_c` or `rtk`. In repair, check and explain, every course (`nogen`).
- Example: `plannable("CH1003") plannable("CO1027")` (87 atoms)

**`cpsat_main`.** `open_courses` only.
- Example: `x` has 86 × 16 = 1376 keys

**`cpsat_branch`.** `planned = open_courses + improv`.
- Example: `m.planned` (87 courses), `m.x` (1392 keys)

### Pinned terms

**`cpsat`.** `pins = {c: index[s]}` for pinned plannable courses. Used only by "Frozen term" and the
OH goal; the pin rule itself reads `scenario["locked"]`. Every school rule applies to a pin.
- Example: `pins = {'CO2003': 2}`

**ASP.** `pin(C,S)` (adapter).
- Example: `pin("CO2003",4)`

**`cpsat_main`.** `pins`: pinned open courses, without a pin in the assumed failure's term. Under
`rules.pins_absolute`, `free(c,i)` is False on a pinned cell, so school rules skip it.
- Example: `pins = {'CO2003': 2}`, `absolute = False`

**`cpsat_branch`.** Pins without a pin in the assumed failure's term; every rule applies
(`pins_absolute` removed).
- Example: `m.pins = {'CO2003': 2}`

### Compulsory courses

**`cpsat`.** `compulsory` = members of `kind == "required"` groups.
- Example: `compulsory = {'CH1003', 'CO1005', 'CO1007', ...}` (34)

**ASP.** `comp(C) :- compulsory(G), in_group(G,C)`.
- Example: `compulsory(g1)`, `comp("CH1003") comp("CO1005")` (34 atoms)

**`cpsat_main`.** No set: each `kind == "required"` group is handled inside the group loop.

**`cpsat_branch`.** Handled inside `_quy_dinh_nhom`, as in `cpsat_main`.

### Elective groups

**`cpsat`.** `elective_groups = [(k, g) ...]` with `k` the position in `course_groups` (from 0, the
compulsory group is 0); `pool[k]` = the courses that may count in group `k` (members and accepted).
- Example: `elective_groups = [(1, 'Tự chọn nhóm A (học kỳ 5)'), ..., (5, 'Tự chọn tự do (o trong)')]`,
  `pool[1] = ['CO3101', 'CO3103', 'CO3105', 'CO3119', 'CO3127']`

**ASP.** `elective(G)`, `in_group(G,C)`, `min_credits(G,K)`; `guest(G,C)` marks a course accepted from
elsewhere, `slots(G)` a block with free-elective slots, `small_slot(C)` a remainder slot. Groups are
named `g1, g2, ...` from 1, so ASP `g(k+1)` is `cpsat` group `k`.
- Example: `elective(g2) ... elective(g6)`, `min_credits(g4,15)`, `slots(g6)`, `in_group(g6,"FREE_6_1")`

**`cpsat_main`.** One loop over `course_groups`. Root `listed` elective groups with
`required_credits` give `excess_{k}` surplus variables; a `_free_slots` group takes the surplus when
there is exactly one; `required_count` is enforced (a course count).
- Example: `excess_vars = [excess_0, excess_1, excess_2, excess_3]`; the free group is
  `{'kind': 'required', 'members': ['FREE_6_1', 'FREE_6_2', 'FREE_6_3'], '_free_slots': True}`

**`cpsat_branch`.** Fast path `_nhom_duong_nhanh` (`surplus_{k}`) or general path (`alloc[c,k]`);
both enforce `required_count`.
- Example: fast path, `surplus_0 ... surplus_3` (one per origin group, since no group is capped now)

## 2. Decision variables and derived quantities

### Course c in term i

**`cpsat`.** `x[c, i]`: a Boolean, one per plannable course and term.
- Example: `x['CH1003', 1]` (model name `x_CH1003_1`), ..., `x['MT1003', 16]` (1392 variables)

**ASP.** `take(C,S)` from the choice `{ take(C,S) : cell(C,S) } 1 :- plannable(C), not chk`.
- Example: `take("CH1003",3) take("CH1003",4) take("CH1003",5) take("CH1003",7)` (906 atoms; no
  `take("CH1003",6)`: term 6 = `243` is a closed summer)

**`cpsat_main`.** Same as `cpsat`, over open courses only (1376 variables).

**`cpsat_branch`.** Same as `cpsat`: `m.x` (1392 variables).

### Where a course may go

**`cpsat`.** A variable for every term; an illegal term is closed by a `model.add(... == 0)`
constraint (offering, closed summer, level by cohort year, deadline, skipped and frozen terms, retake
before the assumed failure). The variable stays in the model; it is not pruned when the model is built.
- Example: `x['CH1003', 4]` exists although term 4 (`243`) is a closed summer; the example model has
  1392 `x` variables, none with a fixed domain, and 732 single-variable `== 0` constraints

**ASP.** `cell(C,S)`: statically pruned by offering, level, closed terms, assumed failure and a
prerequisite reachability test (`slot0`, `cell0`, `could_before`, `met`), speed-up O1.
- Example: `cell("CH1003",3) cell("CH1003",4) cell("CH1003",5) cell("CH1003",7)` (906 atoms);
  `slot0` 924, `cell0` 921 atoms before the last pruning steps

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### At most one planned attempt (P1)

**`cpsat`.** `taken[c] = sum_i x[c,i]`; `taken[c] <= 1` for open courses, `taken[c] == 1` for `improve`.
- Example: `taken['CH1003'] = x_CH1003_1 + ... + x_CH1003_16`

**ASP.** The choice bound `... } 1` (O2).
- Example: at most one of `take("CH1003",3) ... take("CH1003",17)`

**`cpsat_main`.** Same as `cpsat`, open courses only.

**`cpsat_branch`.** Same as `cpsat` (`_chien_luoc_p1_mot_lan`).

### Course planned

**`cpsat`.** `taken[c]` (0/1 expression).
- Example: `taken['CO2003']`

**ASP.** `planned(C) :- take(C,_)`.
- Example: `planned("CH1003") planned("CO1027")` (87 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### Course done at the end

**`cpsat`.** `done(c)`: 1 if passed, else `taken[c]`.
- Example: `done('CO1005') = 1`, `done('CH1003') = taken['CH1003']`

**ASP.** `done(C)`: `rec(C)` or `planned(C)`.
- Example: `done("CO1005")` (a fact), `done("CH1003")` (decided by the search) (94 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### Planned before term i

**`cpsat`.** `before(c, i) = sum_{j<i} x[c,j]` (`inclusive=True`: `j <= i`).
- Example: `before('CO1027', 3) = x_CO1027_1 + x_CO1027_2`

**ASP.** `by(C,S)`: credited by `S` (cumulative over `take` of an open course).
- Example: `by("CH1003",3) by("CH1003",4)` (1252 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### Assumed failure (a fixed attempt)

**`cpsat`.** `fails[c] = f`; `attempt(c,i) = x[c,i] + [fails[c] == i]`; `on_attempt(...)` makes a rule
bind the failed attempt too.
- Example: `fails = {'LA1005': 3}`, `attempt('LA1005', 3) = x_LA1005_3 + 1`

**ASP.** `afail(C,F)` → `fixed(C,S)`; `att(C,S)` = `take` or `fixed`; the rules range over `att`.
- Example: `afail("LA1005",5)`, `fixed("LA1005",5)`, `att("CH1003",3)` (907 atoms: 906 `take`
  cells + 1 fixed)

**`cpsat_main`.** `fails` adds load in term `f` and forbids `x` for `i <= f`; no other rule binds the
failed attempt.
- Example: `fails = {'LA1005': 3}`, `retake_load = {3: 2, ...}`

**`cpsat_branch`.** Same as `cpsat_main`.
- Example: `m.fails = {'LA1005': 3}`, `m.fail_load = {3: 2, ...}`

### Attempt number

**`cpsat`.** Not modelled; the assumed failures go to `make_result(attempts=...)` as `failed_attempts`.

**ASP.** `tries(C,K)`, `attempt(C,S,K+1)`.
- Example: `tries("CH1003",0)`, `tries("CO1027",1)`, `attempt("CH1003",3,1)` (906 atoms)

**`cpsat_main`.** Not modelled.

**`cpsat_branch`.** Not modelled.

### Load of term i

**`cpsat`.** `load[i]` = credits of `x` in open courses + `improve_load[i]` + `fail_load[i]`.
- Example: `load[3] = 3·x_CH1003_3 + 3·x_CO1027_3 + ... + 4·x_MT1003_3 + 2` (the `+ 2` is the
  assumed failure of `LA1005`)
- Related: `fail_load = {3: 2, others 0}`, `improve_load[i] = 4·x_MT1003_i`

**ASP.** No load variable. Each load rule repeats the aggregate
`#sum{ Cr : take(C,S) ; Cr : fixed(C,S) }`. `take` is the choice; `fixed(C,S)` is the assumed failure
(`afail`), an attempt the scenario places in `S`, so it is not a choice: it adds load and no credits.
The student's cap and minimum (`viol(cap)`, `viol(smin)`) and S11 (`short`, `excess`) use the aggregate
directly. The goals S5, S8, ST and FEE use `ge(S,V)`, true when the load of `S` is at least `V`, for
`V = 1..search_max(S)`. A `#minimize` only counts atoms, so a load is written as the number of its true
thresholds: S5's `heavy(V)` holds when some term reaches `V`, so the count of `heavy` atoms is the
heaviest load; ST's `st(S,o,X-W)` and `st(S,u,V)` count the credits above and below the target. S7 uses
its own `sge(S,V)` over summer credits without internships.
- Example: `fixed("LA1005",5)`, `fixed_cr(5,2)`; `ge(3,1) ge(3,2) ...` (238 atoms)

**`cpsat_main`.** Credits of `x` + `retake_load[i]` (assumed failures and pinned passed retakes).
- Example: `retake_load = {3: 2, ...}`

**`cpsat_branch`.** `m.load[i]` = `m.acc_load[i]` + improvement load + `m.fail_load[i]`.

### Load that adds no credits

**`cpsat`.** `no_credit[i] = fail_load[i] + improve_load[i]`.
- Example: `no_credit[3] = 4·x_MT1003_3 + 2`

**ASP.** `by/2` only counts `take` of `open_c`; `fixed` and `rtk` never enter `by`.

**`cpsat_main`.** `retake_load` is left out of the credits earned.

**`cpsat_branch`.** `m.acc_load[i]`: credits of open courses only.

### Credits earned before term i

**`cpsat`.** `acc_before(i) = base_acc + sum_{j<i} (load[j] - no_credit[j])`.
- Example: `acc_before(1) = 27`

**ASP.** `rec_cr(H) + #sum{ Cr : by(D,S-1) }`.
- Example: `rec_cr(27)`

**`cpsat_main`.** Same idea, `base_acc + earned load of earlier terms`.

**`cpsat_branch`.** Same idea, with `m.acc_load`.

### Term used

**`cpsat`.** `used[i]`: any planned course or fixed attempt in `i`.
- Example: `used_1 ... used_16`

**ASP.** `late(S)`: a course in `S` **or later** (`late(S) :- late(S+1)`).
- Example: `late(3) ... late(17)` (15 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`: `m.used`.

### Some later term used

**`cpsat`.** `used_after[i]` = max of `used[j]`, `j > i`.
- Example: `used_after_1 ... used_after_15` (none for the last term)

**ASP.** `late(S+1)`.

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`: `m.used_after`.

### Last used term

**`cpsat`.** `last >= i * used[i]`.
- Example: `last` with domain `0..16`

**ASP.** S1 counts the `late(S)` atoms; repair, check and explain use `grad(S)`, `fin(T)`, `last(T)`.

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

## 3. Hard rules

### Compulsory courses done

**`cpsat`.** `done(c) == 1` for every member of a required group.
- Example: `done('CH1003') == 1`, i.e. `taken['CH1003'] == 1`; `done('CO1005') == 1` holds already

**ASP.** `fmiss((comp,G))` → `viol(grad,...)`.
- Example: `fmiss((comp,g1))`, `viol(grad,(comp,g1),0)`

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### Elective groups: minimum and allocation

The rules are 1–4 in `planner/model/allocation.py`; "prior" means passed or requested, "new" neither.

**`cpsat`.** Fast path `_exact_counts`: when every group's courses have equal credits, only whole groups
move to the one free block, and the prior courses fit, each group gets exactly the number of
courses it needs. Otherwise `alloc_{c}_{k}` Booleans: `sum == counts[c]` for a prior course, `== done(c)`
for a new one; `sum credits*alloc >= required_credits`; no allocated course redundant (rule 1); the two
"prior first" constraints (rule 3); the slot constraints (rule 4).
- Example: fast path. `sum done == 1` over each of groups A, B and D, `sum done >= 5` over group C, and
  `done('FREE_6_1') + done('FREE_6_2') + done('FREE_6_3') + (sum of C − 5) == 3`

**ASP.** `eta(C,G)` choice (at most one group per done course); `fmiss((cr,G))` when `min_credits` is
not reached; a headless constraint per rule 1, 3 and 4 over `has/2`, `has_new/2`, `idle/1`, `slots/1`.
- Example: `eta("CO3011",g4) eta("CO3011",g6)`, `min_credits(g4,15)`, `fmiss((cr,g4))`

**`cpsat_main`.** `sum credits*done >= required_credits` per group; `excess_k` passed to the free group.
- Example: `3·done('FREE_6_1') + 3·done('FREE_6_2') + 3·done('FREE_6_3') + excess_0 + ... + excess_3 >= 9`

**`cpsat_branch`.** Fast path (`surplus_k`) or general path (`alloc[c,k]`); also `required_count` and
`max_credits`, which no input sets any more.
- Example: fast path, `surplus_0 ... surplus_3`

`cpsat_main` and `cpsat_branch` are comparison copies and keep the rules of their own branches: the surplus
of every group may reach the free group, and neither asks for remainder slots or a request.

### Total program credits

**`cpsat`.** Not stated; implied by the group rules.

**ASP.** `total_req(K)` (adapter: compulsory credits + elective minima); `fmiss(total)`.
- Example: `total_req(128)`, `viol(grad,total,0)`

**`cpsat_main`.** Not stated.

**`cpsat_branch`.** Not stated.

### Declared specialization minimum

**`cpsat`.** Not stated: `normalize` narrows the parent group to the chosen child's members.
- Example: not in the example input (no `target_specialization`)

**ASP.** `declared(H)`, `major_min(K)`, `major_list(H,C)`; `fmiss((major,H))`.
- Example: not in the example input

**`cpsat_main`.** Not stated.

**`cpsat_branch`.** Not stated.

### A planned elective that counts nowhere needs a request

**`cpsat`.** Fast path: implied, every group is filled exactly. General path: `sum alloc == taken` for a
new course. A new course in no group is fixed to 0.

**ASP.** `viol(surplus,C,0) :- planned(C), new(C), not counted(C)`.
- Example: `viol(surplus,"CO3011",0) viol(surplus,"CO3013",0)` (60 atoms); `asked("CO2003") asked("CO3005")
  asked("MT1003")`

**`cpsat_main`.** No.

**`cpsat_branch`.** General path only: `taken[c] <= sum alloc[c,·]` for open non-compulsory courses.

### Prerequisite (M3)

**`cpsat`.** `attempt(c,i) <= before(r,i)` for each term; skipped when `r` is passed.
- Example: `attempt('CO3005', i) <= before('CO1027', i)` for `i = 1..16`; `CO2001`'s prerequisite
  `CO1005` is passed, so it gives no constraint

**ASP.** `pre(C,K,A)`; `pre_ok`; `viol(m3,(C,K),S)`; also pruned into `cell`.
- Example: `pre("CO3005",r7,"CO1027")`, `pre("CO2001",r1,"CO1005")` with `pre_rec("CO2001",r1)`
  (met by the record), `viol(m3,("CO2001",r1),3)` (100 atoms)

**`cpsat_main`.** `x[c,i] <= before(r,i)`, only where `free(c,i)`; the failed attempt is not bound.

**`cpsat_branch`.** `x[c,i] <= before(r,i)`; the failed attempt is not bound.

### Corequisite (M4)

**`cpsat`.** `attempt(c,i) <= before(r,i,inclusive=True)`.
- Example: `attempt('CO4029', i) <= before('CO3335', i, inclusive=True)`

**ASP.** `co(C,K,A)`; `co_ok`; `viol(m4,(C,K),S)`.
- Example: `co("CO4029",r18,"CO3335")`, `viol(m4,("CO4029",r18),4)` (10 atoms)

**`cpsat_main`.** `x[c,i] <= before(r,i,inclusive=True)`, only where `free(c,i)`.

**`cpsat_branch`.** `x[c,i] <= before(r,i,inclusive=True)`.

### `prior` relation

**`cpsat`.** Turned into a prerequisite by `normalize`.

**ASP.** Treated as a prerequisite (`normalize`).

**`cpsat_main`.** Ignored.

**`cpsat_branch`.** Ignored (`facts.IGNORED_RELATIONS`).

### Offering (H8)

**`cpsat`.** `attempt(c,i) == 0` when `not is_offered(...)`; `facts.is_offered` decides every term
type: report > record > term types. The offering history in regular terms is inside `is_offered`
(`offered_types`); its soft form is the OH goal.
- Example: bound over every `x` key, `(c, i) = ('CH1003', 1) ... ('MT1003', 16)`

**ASP.** `offer(C,S)` from term types, `offer_x(C,S,true/false)` for the exceptions (both from
`is_offered`, adapter) → `offered(C,S)`; pruned into `cell`; `viol(m1,C,S)` outside generate.
- Example: `offer("CH1003",1) offer("CH1003",2) ...` (1509 facts), `offered("CH1003",3)`

**`cpsat_main`.** `not-offered` records and `scenario.not_offered` → `x == 0`; a student's `offered`
report does not override a record. Offering history in regular terms: no hard rule; OH soft goal only
under `rules.offering_soft`.
- Example: `blocked = []` (no not-offered record in KHMT)

**`cpsat_branch`.** `_quy_dinh_mo_mon`: a `not-offered` record is always hard; `offering_history` hard
unless `offering_soft`; `confirmed` records and reports override the history. Not offered by the
student: `_ngoai_sinh_khong_mo`, `x == 0`.

### Summer only when opted in (H14)

**`cpsat`.** `attempt(c,i) == 0` when `not summer_allowed(...)`; applies to every course, internships
included.
- Example: summers `i = 4, 7, 10, 13, 16` closed; `i = 1` (`233`) open

**ASP.** `allow_summer(S)`; `closed_summer(S)` → `closed(S)`; `viol(skip,S,0)` outside generate.
- Example: `allow_summer(3)`, `closed_summer(6) closed_summer(9) closed_summer(12) closed_summer(15)`

**`cpsat_main`.** Internships (`rules.summer_courses`) always allowed; others need `summer_opt_in` and
`summer_history` (waived by `offering_soft` or an `offered` report); `summer_excluded` hard.
- Example: `internships = []` (KHMT sets no `rules.summer_courses`)

**`cpsat_branch`.** Internships always allowed; others need opt-in and `summer_history`;
`summer_excluded` soft under `offering_soft`.

### Course level by cohort year (H11)

**`cpsat`.** `attempt(c,i) == 0` when `semester_year < required_year`; used only without
`year_by_credits`.
- Example: not used (KHMT has `year_by_credits`)

**ASP.** `not_before(C,J)` (adapter) → `too_early(C,S)`; `viol(nb,C,S)` outside generate.
- Example: no `not_before` facts

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat` (`_quy_dinh_cap_do`).

### Course level by credits (year_by_credits)

**`cpsat`.** `on_attempt(acc_before(i) >= threshold)`.
- Example: `thresholds = [28, 56, 84]`; for `CO2001` (level 2): `acc_before(i) >= 28` when
  `x_CO2001_i`

**ASP.** `need_before(C,Q)` (adapter) → `viol(m2,C,S)`.
- Example: `need_before("CO2001",28)` (67 facts), `viol(m2,"CO2001",3)`

**`cpsat_main`.** `acc_before(i) >= threshold` on `x[c,i]`.

**`cpsat_branch`.** Same as `cpsat_main`.

### Graduation-course milestone (H12)

**`cpsat`.** `on_attempt(acc_before(i) + load[i] - no_credit[i] - own >= need)`: through the term, the
course's own credits excluded, on every attempt (retakes and failed attempts too).
- Example: needs `CO3335: 84, CO4029: 90, CO4337: 106`

**ASP.** `need_upto(C,Q)`, `own_rec(C,X)` → `viol(m2,C,S)`.
- Example: `need_upto("CO3335",84) need_upto("CO4029",90) need_upto("CO4337",106)`,
  `own_rec("CO1005",3)`

**`cpsat_main`.** `acc_before(i) >= need` on `x[g,i]`: credits before the term only; open courses only.

**`cpsat_branch`.** `acc_before(i) + acc_load[i] - credits[g] >= need`: through the term; open courses
only; only on `x[g,i]`.

### Retake only after the assumed failure

**`cpsat`.** `x[c,i] == 0` for `i <= fails[c]`.
- Example: `x['LA1005', 1] == x['LA1005', 2] == x['LA1005', 3] == 0`

**ASP.** `afail_early(C,S)`, removed from `cell0`; `viol(afl,C,S)` outside generate.
- Example: `afail_early("LA1005",3) afail_early("LA1005",4) afail_early("LA1005",5)`

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat` (`_ho_so_gia_dinh_rot`).

### Assumed failure itself legal

**`cpsat`.** The rules above use `attempt` / `on_attempt`, so they bind it.
- Example: `attempt('LA1005', 3)` is checked against offering, prerequisites, level and milestones

**ASP.** `:- gen, fixed(C,S), not slot0(C,S)`; the `att` rules.
- Example: `fixed("LA1005",5)` must be a `slot0` cell

**`cpsat_main`.** Not checked.

**`cpsat_branch`.** Not checked.

### Passed course not replanned unless asked (P4)

**`cpsat`.** By construction: passed courses have no `x` unless in `improve`.
- Example: no `x['MT1005', i]`; `x['MT1003', i]` exists (retake)

**ASP.** By construction in generate (`plannable`); `viol(p4,C,S)` outside generate.
- Example: no `plannable("MT1005")`

**`cpsat_main`.** By construction.

**`cpsat_branch`.** By construction.

### Requested retake planned

**`cpsat`.** `taken[c] == 1` (passed: in `improve`; failed: open course).
- Example: `taken['MT1003'] == 1`

**ASP.** `viol(rtk,C,0) :- must_retake(C), not planned(C)`.
- Example: `viol(rtk,"MT1003",0)`

**`cpsat_main`.** No request field.

**`cpsat_branch`.** `_yeu_cau_hoc_cai_thien`, on `m.improv`.

### Pin (lock)

**`cpsat`.** `attempt(c,i) == 1`; a pin that is not plannable: `add_bool_or([])` (no plan). A pin in
the assumed failure's term is met by the failed attempt.
- Example: `attempt('CO2003', 2) == 1`

**ASP.** `pin(C,S)`; `viol(pin,(C,S),0) :- pin(C,S), not att(C,S)`.
- Example: `pin("CO2003",4)`, `viol(pin,("CO2003",4),0)`

**`cpsat_main`.** `x == 1`; under `rules.pins_absolute`, `free(c,i)` exempts the pinned cell from
school rules and raises the cap to fit it; a pin in the failure's term is skipped.

**`cpsat_branch`.** `x == 1` (`_yeu_cau_ghim`); every rule applies; a pin in the failure's term is
skipped.

### Skipped term empty (HS)

**`cpsat`.** `attempt(c,i) == 0` for `i` in `skipped`.
- Example: `skipped = {10}` (`263`)

**ASP.** `skip(S)` → `closed(S)`; `viol(skip,S,0)` outside generate.
- Example: `skip(12)`, `closed(12)`

**`cpsat_main`.** Same as `cpsat`. Example: `skipped = {10}`.

**`cpsat_branch`.** Same as `cpsat` (`_yeu_cau_nghi_khoa_ky`).

### Frozen term holds only pins (HF)

**`cpsat`.** `attempt(c,i) == 0` for `i` in `frozen` unless pinned there.
- Example: `frozen = {13}` (`273`)

**ASP.** `frozen(S)` → `closed(S)`, re-opened for pins by `open_for`; `viol(frz,S,0)` outside generate.
- Example: `frozen(15)`, `closed(15)`

**`cpsat_main`.** Same as `cpsat`. Example: `frozen = {13}`.

**`cpsat_branch`.** Same as `cpsat` (`_yeu_cau_nghi_khoa_ky`).

### Graduate by a deadline (H10)

**`cpsat`.** `attempt(c,i) == 0` for `i > deadline`, with `deadline = index[graduate_by]`.
- Example: `index['282'] = 15`, so `attempt(c, 16) == 0` for every course

**ASP.** The calendar is cut: `horizon` = the deadline's index (adapter `n`).
- Example: `n = 17`, so `sem(1..17)`; term `283` does not exist

**`cpsat_main`.** Same as `cpsat`. Example: `deadline = 15`.

**`cpsat_branch`.** Same as `cpsat` (`_yeu_cau_han`).

### Student's per-term maximum (HM)

**`cpsat`.** `load[i] <= hi` (from `credit_limits`); a semester target never raises it.
- Example: `limits = {'233': (0, 22), '241': (0, 22), '242': (14, 18), ...}`, so `load[3] <= 18`

**ASP.** `load_cap(S,M)`; `viol(cap,S,0)`; `target/2` never changes it.
- Example: `load_cap(3,22) load_cap(4,22) load_cap(5,18)`, `viol(cap,5,0)`

**`cpsat_main`.** Hard, `min` with the school cap; raised to `target + 2` by a semester target and to
the pinned load under `pins_absolute`.
- Example: `limits = {'233': (0, 12), '241': (0, 22), '242': (14, 18), '243': (0, 12), ...}` (the
  school's summer cap 12 is in the hard limit)

**`cpsat_branch`.** Hard; `hi = max(hi, target + 2)` when the term has a semester target.
- Example: `m.caps = {1: 22, 2: 22, 3: 18, ...}`; term 5 has target 16, so its cap stays 22

### Student's per-term minimum

**`cpsat`.** `load[i] >= lo` in every term.
- Example: `load[3] >= 14`

**ASP.** `sem_min(S,M)`; `viol(smin,S,0)`.
- Example: `sem_min(5,14)`, `viol(smin,5,0)`

**`cpsat_main`.** Hard only in terms before the last used one (`only_enforce_if(used_after[i])`); 0 in
summer.

**`cpsat_branch`.** Hard in every term.

### School per-term maximum (25 regular / 12 summer)

**`cpsat`.** Soft: part of S11 (`school_excess_i`).
- Example: `school_excess_1 ... school_excess_16`

**ASP.** Soft: part of S11 (`excess(S,V)`).
- Example: `formal_max(regular,25) formal_max(summer,12)`, `excess(3,1)` (238 atoms)

**`cpsat_main`.** Hard: part of `credit_limits`.
- Example: `limits['233'] = (0, 12)`

**`cpsat_branch`.** Soft: its own goal `SM` (`school_excess`), ranked first (after ST).
- Example: `school_excess_1 ... school_excess_16`

## 4. Soft goals

Every solver ranks the goals lexicographically. **`cpsat`** solves one stage per goal: it minimizes the
stage's expression, then fixes it as an upper bound (`model.add(expr <= value)`) and hints the next
stage with the full solution; the stages share one deadline. **ASP** puts every goal in one `#minimize`
with priority `@P`, where `goal(g,P)` comes from the adapter (`active_goals`); clingo optimizes the
priorities lexicographically in one search. **`cpsat_main`** uses one weighted sum,
`weight_k = prod (ub_j + 1)` of the lower goals, in one solve. **`cpsat_branch`** (`_chang_muc_tieu`)
splits the weighted sum into a new stage when a weight would pass `OBJECTIVE_LIMIT = 2**50`; `_giai`
solves the stages in order, each later stage gets at least 1 s.

### Goal order

**`cpsat`.** `facts.goal_order`; default S11, S1, S6, S4, S7, S2, S8, S5, S10 (`recommendations_first`:
S6, S11, ...; ST in front when targets are set; R1 after S11 when revising).
- Example: stage goals `['ST', 'S11', 'S1', 'S6', 'S4', 'S7', 'S2', 'S8', 'S5', 'S10']`

**ASP.** The same order, as `goal(g,P)` facts, plus the goals only ASP has.
- Example: `goal(st,14) goal(s11,13) goal(s1,12) goal(s6,11) goal(s4,10) goal(s7,9) goal(s2,8)
  goal(s8,7) goal(s5,6) goal(s10,5) goal(rt,4) goal(fee,3) goal(lo,2) goal(ta,1)`

**`cpsat_main`.** `DEFAULT_ORDER` = S1, S6, S4, S9, S7, S2, S11, S8, S5, S3, S10 (OH before S2 under
`offering_soft`; ST first with targets).
- Example: the product of every goal's `ub + 1`, the last value of `weight`, is
  `171709425893629782900`

**`cpsat_branch`.** `DEFAULT_ORDER` = S1, S6, S4, S9, S7, S2, S11, S8, S5, S3, S10, S12, with `SM`
first (S8 and S11 forced after S2; ST before SM).

### Goals implemented

**`cpsat`.** ST, OH, S1, S2, S4, S5, S6, S7, S8, S10, S11, R1; others are reported by `CAPABILITIES`.

**ASP.** The `cpsat` goals plus RT, LO, TA, FEE.

**`cpsat_main`.** ST, OH, S1, S2, S3 (plan revision), S4, S5, S6, S7, S8, S9 (specialized courses in
summer), S10, S11.

**`cpsat_branch`.** As `cpsat_main` + `SM`, `S12` (teaching-plan term). Its S3 is ASP's R1.

### S11 school reference load

**`cpsat`.** `deficits`: `deficit_i >= base_min - load[i]` in regular terms with `used_after`, plus
`school_excess_i >= load[i] - school_credit_limit` in every term.
- Example: `base_min = 11`; `deficit_2, deficit_3, deficit_5, ...` (10), `school_excess_1 ...
  school_excess_16`

**ASP.** `short(S,V)` (below `formal_min`, when `late(S+1)`) and `excess(S,V)` (above `formal_max`),
one atom per missing or excess credit.
- Example: `formal_min(regular,11)`, `short(4,1) short(4,2)` (97 atoms), `excess(3,1)` (238 atoms)

**`cpsat_main`.** `deficit_i` below the school minimum in regular terms before the last.
- Example: `deficit_2, deficit_3, deficit_5, ...` (10); no excess variables

**`cpsat_branch`.** `deficit_i` only (the excess is `SM`).

### S1 graduate early

**`cpsat`.** `last`.

**ASP.** One unit per `late(S)` atom; implied bound O6 (`ocap`, `cap_upto`).
- Example: `late(3) ... late(17)`; `cap_upto(3,22) cap_upto(4,44) cap_upto(5,62)`

**`cpsat_main`.** `last`.

**`cpsat_branch`.** `last`.

### S2 total planned credits

**`cpsat`.** `total_credits = sum credits*taken` over open courses.

**ASP.** `s2_over(V)`: one unit per credit above the lower bound `lb(B)` (O4).
- Example: `lb(105)`, `s2_over(106) s2_over(107)` (135 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### S5 balanced load

**`cpsat`.** `max_load >= load[i]`.
- Example: `max_load` with domain `0..22`

**ASP.** `heavy(V) :- ge(S,V)`.
- Example: `heavy(1) heavy(2) heavy(3)` (22 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### S8 preferred regular band

**`cpsat`.** `over_i >= load[i] - hi_pref`; `under_i >= lo_pref - load[i]` if `used_after[i]`.
- Example: `band = (15, 18)`; `over_2, under_2, over_3, under_3, ...` (10 + 10)

**ASP.** `s8(S,o,·)`, `s8(S,u,·)` through `ge/2`, `late(S+1)`.
- Example: `band(15,18)`, `s8(4,o,1)` (169 atoms)

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### ST semester targets

**`cpsat`.** `target_dev_i >= |load[i] - want|`.
- Example: `targets = {5: 16}`, `target_dev_5`

**ASP.** `st(S,o,·)`, `st(S,u,·)` through `ge/2`.
- Example: `target(7,16)`, `st(7,o,1)` (22 atoms)

**`cpsat_main`.** Same as `cpsat`. Example: `target_dev_5`.

**`cpsat_branch`.** Same as `cpsat`. Example: `m.targets = {5: 16}`.

### S7 summer band

**`cpsat`.** `s_over`, `s_under` on `s_load` (non-internship), `studied` flag.
- Example: `(s_lo, s_hi) = (6, 9)`; `s_over_1, s_under_1, summer_used_1, ...` (6 summers)

**ASP.** `sge(S,V)`, `s7(S,o/u,·)`.
- Example: `sband(6,9)`, `sge(3,1)`, `s7(3,o,1)` (19 atoms)

**`cpsat_main`.** Same as `cpsat`; its `s_over_i` domain follows its summer cap. Example: `s_over_1`
has domain `0..12` (`cpsat`: `0..22`).

**`cpsat_branch`.** Same as `cpsat`.

### S10 summer credits

**`cpsat`.** `summer_load` (non-internship).
- Example: `internships = {'CO3335'}`

**ASP.** `#minimize{ Cr : take(C,S), type(S,summer), not internship(C) }`.
- Example: `internship("CO3335")`

**`cpsat_main`.** Same as `cpsat`, with internships from `rules.summer_courses`. Example:
`internships = []`.

**`cpsat_branch`.** Same as `cpsat_main`.

### S4 wanted courses

**`cpsat`.** `sum (1 - done(c))` over `wanted`.
- Example: `wanted = ['CO3005']`

**ASP.** `#minimize{ 1 : wanted(C), not done(C) }`.
- Example: `wanted("CO3005")`

**`cpsat_main`.** Same as `cpsat`.

**`cpsat_branch`.** Same as `cpsat`.

### S6 recommended order

**`cpsat`.** `kn_{c}_{r}` Booleans: `broken >= x[c,i] - before(r,i)`.
- Example: `kn_CO2003_CO1027, kn_CO3001_CO1027, kn_CO3015_CO3001, ...` (13)

**ASP.** `kn(C,A)` from `rcm(C,A)`.
- Example: `rcm("CO2003","CO1027")`, `kn("CO2003","CO1027")` (13 atoms)

**`cpsat_main`.** Same as `cpsat` (13 variables).

**`cpsat_branch`.** Same as `cpsat` (13 variables).

### R1 plan revision

**`cpsat`.** `sum (1 - x[c,i])` over the previous plan's pairs.
- Example: not in the example input (no previous plan)

**ASP.** `#minimize{ 1 : prev(C,S), not take(C,S) }`.

**`cpsat_main`.** As `cpsat`, named S3.

**`cpsat_branch`.** As `cpsat`, named S3.

### OH offering history

**`cpsat`.** `off_history`: `x[c,i]` in terms outside `offered_terms`, under `offering_soft`.
- Example: `off_history = []` (KHMT does not set `offering_soft`)

**ASP.** `oh(C,S)` (adapter).
- Example: no `oh` facts

**`cpsat_main`.** Under `rules.offering_soft` only. Example: `off_history = []`.

**`cpsat_branch`.** Under `offering_soft` only.

### Goals only one solver has

**`cpsat`.** None.

**ASP.** RT, LO, TA, FEE: `must_rt`, `low_c`, `score`, `fee_tier`.
- Example: `must_rt("CO1027") must_rt("MT1003")`, `low_c("CH1003")` (32 facts),
  `fee_tier(regular,1,1,6,7563,0,0)` (6 facts)

**`cpsat_main`.** S9 (specialized courses in summer).

**`cpsat_branch`.** S9, S12 (teaching-plan term), SM (school maximum).

## 5. Machinery only some solvers have

### Modes

**`cpsat`.** Generate only; checking a plan is done by locking its cells
(`evaluation/constraint_cases/solvers.CpSat.check`).

**ASP.** `mode(generate/check/repair/explain)`; `viol`, `key(F,K)`, `on(F,K)`, `#external enf(F,K)`,
`relaxed(F,K)`.
- Example: `mode(generate)`, `gen`; `viol` families in the example: `cap, grad, m2, m3, m4,
  pin, rtk, smin, surplus` (889 atoms)

**`cpsat_main`.** Generate only.

**`cpsat_branch`.** Generate only.

### Symmetry breaking

**`cpsat`.** None.

**ASP.** O5: interchangeable electives in name order (`symc`, `same`, `next`, `take_by`).
- Example: `symc("FREE_6_1")`, `same("FREE_6_1","FREE_6_2")`, `next("FREE_6_1","FREE_6_2")
  next("IM1013","IM1023")`, `take_by("FREE_6_1",3)` (105 atoms)

**`cpsat_main`.** None.

**`cpsat_branch`.** None.

### Implied bounds

**`cpsat`.** Finite domains for auxiliary variables (`caps`, `total_possible`).
- Example: `total_possible = 265`, `caps = {1: 22, 2: 22, 3: 18, ...}`

**ASP.** `lb(B)`, `ub(U)`, `ocap`, `cap_upto`, the S8 capacity constraint, the capacity bound `ub_all`.
- Example: `lb(105)`, `ub(240)`, `ocap(3,22) ocap(4,22) ocap(5,18)`, `cap_upto(3,22)`

**`cpsat_main`.** `caps`. Example: `caps = {1: 12, 2: 22, 3: 18, 4: 12, ...}`.

**`cpsat_branch`.** `m.caps`. Example: `{1: 22, 2: 22, 3: 18, ...}`.

### Draft repair

**`cpsat`.** None.

**ASP.** `draft(C,S)`, `dcell`, `viol(draft,...)`, `diff(C,S)`.
- Example: not in generate mode

**`cpsat_main`.** None.

**`cpsat_branch`.** None.

### Timing and search report

**`cpsat`.** `Clock` callback: `first_plan_s`, `best_plan_s`, `proof_s`; `solver_details`.
- Example: `solver_details = {'variables': 1508, 'constraints': 4439, 'stage_goals': [...],
  'stages_proven': 2, ...}` (10 s limit)

**ASP.** In `adapter.run_generate` (`model_s`, grounding time).

**`cpsat_main`.** None.

**`cpsat_branch`.** None.

### Interface

**`cpsat`.** `solve_cpsat(fixture, scenario, previous_plan, time_limit, linearization_level, seed,
strict)`; timing and capability warnings.

**ASP.** `adapter.solve`; modes generate, check, repair, explain.

**`cpsat_main`.** `solve_cpsat(fixture, scenario, previous_plan, time_limit, linearization_level)`.

**`cpsat_branch`.** Same as `cpsat_main`.

## 6. Differences seen while writing this map

These come from reading the code. None has been tested.

1. **The total requirement and the specialization minimum** are explicit families in ASP
   (`fmiss(total)`, `fmiss((major,H))`) and only implied by the group constraints in `cpsat`. Whether
   the implication always holds (for example a `major_min` larger than what the narrowed group
   demands) has not been checked.

## 7. Measured results

`cpsat` passes the 123 solve rows of `evaluation/constraint_cases`.

On 2026-12-14, a session harness (not in the repository) ran `cpsat_branch` on the 107 solve rows the
suite had then. It mapped `retakes` to `improve`, added `required_count: None` to each group, and used the
goal order SM, S11, S1, S2. 104 rows matched the case answers. The 3 failures are `assumed_fail/04`, `05` and
`06`: the failed attempt was not checked against offering or prerequisites. Three probes of that run
also broke a rule that the ASP planner keeps (the first two now have constraint cases, next section):
- a passed graduation course pinned for a retake before its milestone;
- an assumed failure of a graduation course before its milestone;
- a semester target above the student's cap.

The `required_count` behaviour is untested: the constraint cases have no course-count field.

`cpsat_main` has only been checked against `main`'s own solver on `main`'s 6 fixture scenarios
(identical results). It has not been run on the constraint cases, whose input format (`retakes`,
credit-only groups, courses accepted from other groups) it does not read.

## 8. `cpsat_branch`: notable differences and shortcomings

These are read from `planner/solvers/cp_sat/cpsat_branch/solver.py`, its own `LECH_REPORT` list (the
deviations the branch records itself) and the probes below. "Measured" marks a probe that was run.

### Elective allocation: `_nhom_duong_nhanh` (fast path)

`_quy_dinh_nhom` first enforces the compulsory courses. It then calls `_nhom_duong_nhanh`. The fast path
applies when there is at most one free-elective group and every origin group (an elective group that is
not the free one) has one credit value per course. Otherwise it returns `False` and the general path
(`alloc[c,k]`) runs. The branch also reads `max_credits` on a group (a cap on its passed and planned
credits); inputs no longer set it, since elective groups have no maximum (2026-12-16).

For each origin group with credit value `per` and minimum `required_credits`:
1. `need = max(ceil(required_credits / per), required_count)`, the number of whole courses it needs;
2. `have = sum credits*done(c)` over its members, passed or planned;
3. `have >= need*per`;
4. if a free group exists, `surplus_k <= have - need*per`: the credits beyond the whole courses the group
   keeps.

The free group then needs `sum credits*done` over its slots (`FREE_6_1..3`) and its candidates outside
the origin groups, plus `sum surplus_k`, to reach its `required_credits`.

Measured on the example input: the fast path runs. The origin groups are A (min 1, 5 courses of
1 credit), B (min 1, 3 of 1), C (min 15, 44 of 3) and D (min 3, 5 of 3). They share no course, and none
holds a compulsory course. Each gets a surplus variable, `surplus_0` to `surplus_3`; the index counts
origin groups only, while `cpsat` uses the position in `course_groups`.

How it differs from `cpsat`'s fast path:
- Surplus of A, B and D reaches the free group: the branch ignores `surplus_transferable`. `cpsat` moves
  only C's.
- `cpsat` fills every group with exactly the courses it needs, so an elective that counts nowhere is never
  planned unrequested. The branch only sets minima (`LECH_REPORT` item 3); its general path does require
  each planned elective to count (`taken[c] <= sum alloc[c,·]`).
- The branch always fills the free block with 3-credit slots; `cpsat` closes a gap of 1 or 2 credits with a
  remainder slot.
- The branch also enforces `required_count`, a course count. The project rules make elective groups
  credit-only; KHMT has no course count, so this has no effect here. Untested.
- Neither fast path would stop a course in two origin groups from counting in both, but this cannot
  arise: `validate_input` rejects an input where a course belongs to two groups.

### The assumed failure is not checked

`_ho_so_gia_dinh_rot` forbids `x[c,i]` for `i <= f`, the term of the failure, and adds the failure's
credits to `fail_load[f]`. Every term rule (offering, closed summer, level, prerequisite, deadline,
skipped and frozen terms, milestones) is written over `x` only, so the failed attempt itself is never
checked. `cpsat` writes the same rules over `attempt(c,i) = x[c,i] + [fails[c] == i]`.

Measured (example input with `LA1005`'s assumed failure moved; 10 s limit each):

| Failure term | `cpsat` | `cpsat_branch` |
|---|---|---|
| `242` (the example) | SAT_NOT_PROVEN_OPTIMAL | SAT_NOT_PROVEN_OPTIMAL |
| `263` (skipped term) | UNSAT | SAT_NOT_PROVEN_OPTIMAL |
| `243` (closed summer) | UNSAT | SAT_NOT_PROVEN_OPTIMAL |
| `273` (frozen term) | UNSAT | UNSAT |

The `273` row does not separate the two: the branch is infeasible there for another reason (not
investigated). The constraint cases `assumed_fail/04`, `05` and `06` fail for the same cause (next subsection).

The failure earns no credits, which is correct. `acc_load[i]` sums the credits of open courses' `x`
only; `fail_load` enters the load `m.load[i]`, never `acc_load`, so `acc_before` and the milestones do
not count it. The later retake is an `x` of an open course, so it earns the credits.

### Constraint cases `cpsat_branch` fails

All three are solve rows in `evaluation/constraint_cases/cases/assumed_fail/` on the base `two-chain`:
two compulsory courses `A` and `B` of 3 credits each, nothing studied, current term `252`. The future
terms are `261`, `262`, `271` and `272`; summers are closed and a regular term holds at most 6 credits.
Each case is solved under the goals S11, S1, S2 (the branch adds SM first). The expected answer is
checked by brute force over every plan.

Rerun on 2026-12-15 with a scratch harness (not in the repository). It mirrors the `CpSat` adapter
in `evaluation/constraint_cases/solvers.py` and maps the input as section 7 describes. Case `03`
(the failure loads its term) and the "without" rows of `04`–`06` pass on both solvers.

**`assumed_fail/04-failure-where-not-offered`.** Input: `A` is assumed failed in `261`, and `A` is
not offered in `261`.
- Expected: no valid plan. A course cannot be failed in a term where it does not run (decision
  2026-12-12). Brute force finds 0 valid plans; `cpsat` returns UNSAT.
- `cpsat_branch`: OPTIMAL, graduation `262`, S1 = 2, S2 = 6, plan `262: A, B`.
- Why: `_quy_dinh_mo_mon` closes `x['A', 261]`, but the failure is not an `x`. It only enters
  `fail_load[261]`, so nothing checks the offering of `261` for it.
- Validator: `A (assumed failure): khong mo ky 261`.

**`assumed_fail/05-failure-before-prerequisite`.** Input: `B` needs `A`; `B` is assumed failed in
`261`.
- Expected: no valid plan. `261` is the first future term and `A` has no attempt in the record, so
  `B` cannot be taken, and so cannot be failed, in `261`. Brute force finds 0 valid plans; `cpsat`
  returns UNSAT.
- `cpsat_branch`: OPTIMAL, graduation `262`, S1 = 2, S2 = 6, plan `261: A`, `262: B`.
- Why: `_quy_dinh_quan_he` writes `x[B,i] <= before(A,i)`, which binds only the planned retake of `B`
  in `262` (and `A` in `261` satisfies it). The failed attempt in `261` has no such constraint.
- Validator: `B (assumed failure): chua dat tien quyet A`.

**`assumed_fail/06-prerequisite-planned-before-failure`.** Input: `B` needs `A`; `B` is assumed
failed in `262`.
- Expected: graduation `271`, S2 = 6, `B` on attempt 2. `A` must be credited before the failed `B`
  in `262`, so `A` is in `261` and `B` passes in `271`. Brute force: 1 of 2 valid plans is optimal;
  `cpsat` returns it.
- `cpsat_branch`: OPTIMAL, graduation `271`, S1 = 3, S2 = 6, the same goal values, but plan
  `262: A`, `271: B`. `A` sits in the same term as the failed `B`, so the failed attempt was taken
  without its prerequisite.
- Why: as in `05`. Only the retake in `271` is bound, and `A` in `262` satisfies it.
- Validator: `B (assumed failure): chua dat tien quyet A`. The goal values match, so only the
  validator catches this case.

The check row `assumed_fail/07` (a plan with the failure before its prerequisite must be rejected)
was not run: the harness has no `check` adapter for the branch, and the 104/107 count in section 7
covers solve rows only. The other 104 rows were not rerun on 2026-12-15.

**`assumed_fail/08` and `09`** (added 2026-12-15, same harness). `B` is assumed failed in `261` and has
corequisite `A`; `T` is assumed failed in `261` and has a milestone that needs `A`. Expected: `A` in `261`,
the retake in `262`. `cpsat_branch` puts `A` in `262` in both, so the failed attempt lacks its corequisite or
its milestone; the goal values match and only the validator catches it. Same cause as `05`.

### `cpsat_branch` skips prerequisites and milestones for a retake of a passed course

When a passed course is planned again (a requested retake or a pin), `cpsat_branch` checks its offering
and load, but not its prerequisites, corequisites or its own credit milestone. `cpsat` checks them.

Cause: `_quy_dinh_quan_he` and `_quy_dinh_moc_tin_chi` skip any course not in `m.taken`, which holds only
courses not yet passed; the retakes are in `m.improv`. In `cpsat`, `taken` includes `improve`.

This rarely matters. The course was passed, so its prerequisites and normally its milestone were met then,
and earned credits are not lost, so they still hold at the retake. The probe in section 7 used a record that
cannot normally occur: a graduation course passed before its milestone was met.

The exception is a course taken in the same term and failed, because corequisites and milestones also
count the courses of the same term. Constraint cases `retake/09` (corequisite) and `retake/10` (milestone)
cover it. In both, `A` was failed in the term of the passed course, runs again from `262`, and the passed
course does not run in `262`. Expected (brute force, `cpsat`, ASP): `A` in `262`, the retake in `271`.
`cpsat_branch` (scratch harness, 2026-12-15, not in the repository) puts the retake in `261`, before `A`, and
finishes in `262`; the validator rejects that plan.

### Load rules

- A semester target raises the student's own cap: `hi = max(hi, target + 2)` (`_quy_dinh_tai_ky`,
  `LECH_REPORT` item 1). `cpsat` keeps the cap; a probe in section 7 showed the branch exceed it.
- The school maximum (25 regular, 12 summer) is a separate goal SM ranked first; `cpsat` counts it inside
  S11 (`LECH_REPORT` item 4).

### `prior` relation

The branch's own `model/facts.py` lists `prior` in `IGNORED_RELATIONS`, so a `prior` relation is dropped
(`LECH_REPORT` item 2). `cpsat` and ASP treat it as a prerequisite through the shared `normalize`.

### Input format

The branch reads `improve` where this branch reads `retakes`, and `required_count` on every group
(section 7 and the example script map both).
