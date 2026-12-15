# ASP planner

Last updated: 2026-12-15

The solver behind `python -m planner.cli --solver clingo`. Copied from branch `research-pipeline`,
commit `db756bf`, with imports and data paths changed to fit this folder.

| File | Role |
|---|---|
| `planner.lp` | The encoding. One file, four modes: generate, check, repair, explain |
| `adapter.py` | Planner input to facts; `solve` (best plan), `feasible` (is there any plan) |
| `driver.py` | Python access to check, repair and explain. Not connected to the CLI or the web |
| `run.py` | One web request: same JSON in and out as the CP-SAT path in `planner/cli.py` |
| `model/` | The rules this solver follows, normalization, reports |
| `validate.py` | Independent check of a plan against those rules |
| `policy.py` | Tuition tiers, used only when the input has `policy.tuition` |

Data: `planner/data/grading-policy.json` (GPA), `mybk-code-aliases.json`.

## Rules that differ from CP-SAT

CP-SAT follows `planner/facts.py`; this solver follows `asp/model/facts.py`. They are separate on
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
| Required 0-credit course | A condition, never planned | Planned like any course |
| `student.retakes` | Planned again | Ignored (the web pins a passed course to retake it, which both support) |

## Free-elective slot (same in CP-SAT)

The free credits a student still needs are planned as 1-credit units in one term and returned as one slot
(`FREE_<k>`). They split over terms only when no plan exists otherwise. Courses in `student.free_choices`
(any course with credits, except required or passed ones) are planned as themselves and leave the slot
that much smaller; a curriculum elective chosen this way no longer counts for its own group. Pinned or
wanted electives beyond what their group needs also reduce the slot. Electives the solver adds itself do not.
`pool_course_credits` is not used for planning.

## Goals

Default order: S11, S1, S6, S4, S7, S2, S8, S5, S10, then RT, FEE, LO. ST (the student's credit
targets) comes first when set. R1 (keep the previous plan) is active when the request has a previous
plan; it takes its rank from `preferences.order`, or comes right after S11 when the order does not list it.

- RT (retake early), FEE (tuition) and LO (lower levels first) exist only here.
- R1 is this solver's version of CP-SAT's S3: `run.py` reads S3 in a request's order as R1, at the same rank.
- S9 exists only in CP-SAT.
- The web sends no tuition policy, so FEE has no effect there and the report has no fees.
