# ASP planner

Last updated: 2026-12-16

The solver behind `python -m Planner.cli --solver clingo`. Copied from branch `research-pipeline`,
commit `db756bf`, with imports and data paths changed to fit this folder. The elective rules below were
copied later (2026-12-16) from that branch's working tree.

| File | Role |
|---|---|
| `planner.lp` | The encoding. One file, four modes: generate, check, repair, explain |
| `adapter.py` | Planner input to facts; `solve` (best plan), `feasible` (is there any plan) |
| `driver.py` | Python access to check, repair and explain. Not connected to the CLI or the web |
| `run.py` | One web request: same JSON in and out as the CP-SAT path in `cp_sat/run.py` |
| `model/` | The rules this solver follows, normalization, reports |
| `model/allocation.py`, `model/surplus.py` | Which elective courses count, and the warnings about the others |
| `validate.py` | Independent check of a plan against those rules |
| `policy.py` | Tuition tiers, used only when the input has `policy.tuition` |

Data: `data/grading-policy.json` (GPA), `mybk-code-aliases.json`.

## Rules that differ from CP-SAT

CP-SAT follows `cp_sat/facts.py`; this solver follows `asp/model/facts.py`. They are separate on
purpose, so the two solvers can return different plans for the same request.

| Topic | ASP | CP-SAT |
|---|---|---|
| Pinned course | Every school rule still applies; an illegal pin gives UNSAT and names the rules it breaks | With `rules.pins_absolute`, the pin is kept and the broken rule becomes a warning |
| "Học trước" (`prior`) | Hard prerequisite | Ignored |
| Internship in a summer | Needs the student's summer opt-in | Always allowed |
| Credit milestone of graduation courses | Credits through the same term, the course itself excluded | Credits before the term |
| School maximum (25, summer 12) | Soft goal S11 | Hard |
| Target credits above the student's own maximum | The maximum wins | The target wins |
| Last term below the minimum load | No warning | Warning |
| Elective group | Only `required_credits` counts; `required_count` is ignored, so a group with only a count requires nothing | Both are used |
| Electives beyond a group's minimum | See "Elective groups" below | Passed, pinned and wanted ones all accumulate credits, also when no group needs them |
| Required 0-credit course | A condition, never planned | Planned like any course |
| `student.retakes` | Planned again | Ignored (the web pins a passed course to retake it, which both support) |

## Elective groups (QĐ 285, art. 20.1)

A group has a credit minimum and no maximum. `model/allocation.py` is the one definition; the encoding,
the validator and the reports follow it.

- A course beyond the minimum counts in another group that accepts it and still needs credits. Otherwise it
  is unused: it adds load to its term, but no accumulated credits (levels, milestones) and no GPA.
- The solver plans an unused course only when the student asked for it (pin, wanted, retake, free choice).
- Passed and requested courses count before courses the solver picks.
- `surplus_transferable` (default true) and `surplus_to` (group names, default every free block) say where a
  group's surplus may go. The web does not send them yet, so every group passes its surplus to the free
  electives there. In the 2023 Computer Science curriculum only the specialized electives should.
- `student.block_overrides` is always applied; a choice the curriculum does not allow gives a warning.

## Free-elective slot

The slot itself is the same in CP-SAT; how surplus courses reduce it differs as described above.

The free credits a student still needs are planned as 1-credit units in one term and returned as one slot
(`FREE_<k>`). They split over terms only when no plan exists otherwise. Courses in `student.free_choices`
(any course with credits, except required or passed ones) are planned as themselves and leave the slot
that much smaller; a curriculum elective chosen this way no longer counts for its own group. Passed, pinned or
wanted electives beyond what their group needs also reduce the slot, if that group passes its surplus on.
`pool_course_credits` is not used for planning.

## Goals

Default order: S11, S1, S6, S4, S7, S2, S8, S5, S10, then RT, FEE, LO. ST (the student's credit
targets) comes first when set. R1 (keep the previous plan) is active when the request has a previous
plan; it takes its rank from `preferences.order`, or comes right after S11 when the order does not list it.

- RT (retake early), FEE (tuition) and LO (lower levels first) exist only here.
- R1 is this solver's version of CP-SAT's S3: `run.py` reads S3 in a request's order as R1, at the same rank.
- S9 exists only in CP-SAT.
- The web sends no tuition policy, so FEE has no effect there and the report has no fees.
