# Student agent model

**Status (2026-12-03, second revision):** the agent follows **no plan** (`agent.py`, `[agent] mode =
"free"`). Each main semester it ranks the courses it may legally take and registers them in that
order. Decisions behind it (user, 2026-12-03):
- The real per-term records (`docs/REAL-STUDENT-RECORD.md`) are **anchor students**
  (`docs/test-case-construction-plan.md` A2). They are used to check the output and as few-shot
  examples, never as generator input. The check is `anchors.py`.
- The official plan is a recommendation only. The student does not follow it. The university does
  set semester 1.
- English 1 goes into semester 1 only when the English requirement is not met at entrance.
- No SP course is taken in main semester 2.
- The curriculum's "recommended" relations act as prerequisites for the agent.
- The drop chance grows with the course's fail risk.
- No improvement retakes.

Earlier agents, kept as history in §7:
- the utility agent (23/11/2026 to 2026-12-03);
- the plan follower on a plan mixed from the official plan and the real records (2026-12-03, morning).
  It was dropped because it fed the anchors into the generator.

The plan follower is still available, on the official plan only, as `mode = "official"`.

## 1. What the agent is for

The agent produces the student records of step 2. Its one job is to make a record realistic up to
any cut: which courses are passed or failed by semester k, at plausible loads, with summers used the
way real students use them. The records are cut into partial student records that every solver gets
as the same input (`evaluation/partial_record_testset`, `evaluation/cohort`). No solver runs inside the agent.

## 2. Student traits

Each trait is drawn once per student (`population.py`), each kind of draw on its own random stream.

| Trait | Distribution | Used for |
|---|---|---|
| Ability θ | N(0, 1) | Grades; fail risk in the drop rule |
| Specialization | Uniform over CNDL, CNPM, MMANM, TTNT, XLA | Group-C electives; planner input |
| Interests | 1-3 tags, weighted by the specialization's group-C courses | Elective order; planner input |
| Load cap | Preferred load `[max−3, max]`, max ~ N(18, 1.5) rounded, clipped to [14, 22] | Most credits registered in a main semester; planner input |
| Summer user | Bernoulli(`p_summer` = 0.5) | Registers courses in summers; planner input (summer opt-in) |
| Summer load | Uniform on {2, ..., 6} credits | Most credits registered in a summer |
| Taste | One N(0, 1) draw per (student, course), times `rank_noise` | The course ranking |
| English requirement | `README.md` section 4 | Transfer credit; English 1 in semester 1 |

The traits are independent of each other and of ability.

## 3. The decision each term

| Term | Courses registered | Source |
|---|---|---|
| Main semester 1 | Set by the university: CO1005, CO1023, MT1003, PH1003 (14 credits), plus LA1003 when the English requirement is not met at entrance (16) | `semester1` |
| Main semester k | Every still-needed course that is legal now, ranked (below), registered greedily within the load cap (at most 25) | `ranked` |
| ... deviation | The riskiest course is dropped with probability `min(1, p · risk / 0.15)`, if the rest is legal and still reaches 11 credits | `drop_hardest` |
| ... nothing legal | Retried with the internship allowed in any term | `all_left` |
| Summer, summer user | Failed courses, then the other ranked courses legal in that summer (internship excluded), within the summer load | `summer` |
| Summer, others | Nothing | – |

**Still needed:**
- required courses not yet passed (PE and military are graduation conditions, never registered);
- for each elective group not yet complete, its members in the student's preference order (more tags
  shared with the interests first). Only as many legal members as the group still needs are kept;
- the open free-elective slots.

**Legal now:** offered this term, prerequisites passed, corequisites met, course level and credit
thresholds met, internship window (below). The agent adds three rules of its own:
- A course is not taken while a still-needed required course that the curriculum advises before it is
  open. This uses the "recommended" relations as prerequisites, e.g. SP1031 → SP1033 → SP1035 →
  SP1039 → SP1037, MT1003 → MT1005.
- Main semester 2 holds no SP course (`closed_in_semester2`), so SP courses start in year 2.
- The internship window is set by the plans (below).

The validator and the solvers do not enforce the advised order or the semester-2 rule: they shape
the records only.

**Ranking:**
1. Failed courses.
2. The internship, when its window is open.
3. Required courses.
4. Electives and free electives.

Within 3 and 4, courses are ordered by `chain − level + rank_noise · taste`:
- `chain` is the length of the longest chain of courses that need this one (prerequisite,
  corequisite, recommended), so blocking courses come first (SP1031: 4, LA1003: 3, CO3335: 2);
- `level` is the first digit of the code.

**Internship window** (`plans.internship_allowed`): within semesters 1-8, only a main semester
followed by a summer, in which it is carried out (that summer holds no course). Past semester 8, as
the last course, or when nothing else can be registered, it is allowed in any term.

**Drop rule:**
- `risk` is the student's probability of failing the course under the score model. It depends on the
  course difficulty, ability, the year and the retake bonus.
- `p` is `p_drop` = 0.05, or `p_drop_shock` = 0.25 after a main semester with a fail or a warning.
- A course with a 15% fail risk is dropped at the base rate. A risk of 30% doubles the chance.
- On pool `main`: drops in 32% of the main semesters of the weakest third of students, 4.5% of the
  middle third, 0.2% of the strongest; 12% overall.

The draws are keyed on (seed, student[, term]), so a rerun makes the same choices. The score model
grades the registered courses and the attrition rules apply (`README.md` section 3).

## 4. Parameters

| Parameter | Base (range) | Meaning |
|---|---|---|
| `rank_noise` | 1.0 (0-2) | sd of the taste term in the ranking; 0 makes every student rank alike |
| `p_drop` | 0.05 (0-0.2) | Drop chance at a 15% fail risk |
| `p_drop_shock` | 0.25 (0-0.5) | Same, after a main semester with a fail or a warning |
| `drop_risk_ref` | 0.15 (fixed) | The fail risk at which the drop chance equals `p`; 0.10 before (user: lower the rate) |
| `p_summer` | 0.5 (0.25-0.75) | Share of summer users |
| Summer load | U{2..6} | Credits a summer user takes in a summer |

All of these are placeholders. Four records cannot estimate a rate.

## 5. Anchor check (`anchors.py`, pool `main`, 200 students, seed 1)

Written to `data/main/anchors.md`. The generator does not read the records, so the comparison is a
real test.
- **First attempts:** on average 77% of the synthetic first attempts fall within the 4 records' range,
  over the 30 required courses every record places. SP1007 is the largest gap: median semester 3,
  real 3-7.
- **Credits per main semester 2-7:** median 15-18, real 13-19.
- **Duration:** 61% of all students graduate within 8 main semesters (91% of those with θ ≥ 0) and
  28% within 7. All 4 records are on track for 8 semesters or fewer, one for 7.
- **Semester 1:** 16 credits for the students without the English transfer. The 4 real records all
  had the transfer, so 14.

## 6. What the agent does not do

- No improvement retakes (user, 2026-12-03), though two real records have them.
- No cost reasoning. Fees are computed for the cohort evaluation but do not steer choices.
- No voluntary leave, dropping out by choice, or skipped terms by choice. Withdrawal comes only from
  the rules.
- It does not look ahead beyond the current term.

## 7. History

**Plan follower on a combined plan (2026-12-03, morning).** Each course's semester was drawn from
the official plan and the 4 real records. The agent registered failed courses, then the internship,
then overdue courses, then the semester's courses, filled to 11 credits, and dropped its hardest
course at a flat rate. It was withdrawn because it made the anchor check circular. Kept with the
official plan only as `mode = "official"`. Its pilot (200 students, seed 1, before the project and
semester-2 changes) gave:
- first attempts in the anchor range: 80%;
- within 8 semesters: 40%;
- within 7: none.

The plan-free pilot of the same seed gave 68% in range, 53% within 8 semesters and 22% within 7, also
before those changes. One more fix came from that pilot: before the advised order, the whole SP
series was taken in semesters 2-3.

**Internship priority** (kept). Without it, in the plan follower, overdue courses filled the cap in
semester 6, the internship missed its yearly window, and the specialized project and thesis moved
to semester 9.

**Utility agent (23/11/2026 to 2026-12-03).** Each term the agent scored candidate bundles (`plan`,
`drop_hardest`, `plus_one`, `catch_up`, `all_left`; in summer `nothing`/`retakes`, later `ahead`) by
`U = −w_load|cr − mid|/3 − w_cost·κ·fee/fee_ref − w_risk(1 + g·shock)E[failed]/3 + w_prog·e·cr/3 + Gumbel`
and took the highest. It was replaced for two reasons:
- The five weights were guesses that could not be measured, yet set the outcomes: `drop_hardest` in
  about a quarter of the terms, and 21.5% within 8 semesters against 4 of 4 real records.
- The load term measured summers against the main-semester load, so a summer option filled summers
  to the 12-credit cap.
