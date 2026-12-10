# Synthetic student generator restructuring plan

Dec 9, 2026 · @Q · revised the same day against the code (`pipeline/synthetic/`)

## How this plan is organised

The synthetic data description (Section 4, moving to an appendix per Part H) is rebuilt around two published frameworks: the ODD protocol (Grimm et al. 2020) to describe the generator, and Sargent's verification and validation framework to check it. The generator is a tool for evaluating the course planner, not a contribution, so every part below is judged by one test: does it help the generator serve that purpose?

| Part | What it answers | Framework it follows |
| --- | --- | --- |
| A. Purpose and design questions | What the generator is for, and what it must reproduce | ODD element 1, "Purpose and patterns" |
| B. Design choices | Entities, state, schedule of a term, submodels | ODD elements 2–7 |
| C. Assumption register | Every assumption, its type and its source | ODD "rationale"; Sargent's conceptual model validity |
| D. Design flaws and changes | What is wrong now and what to change | Findings of the earlier review |
| E. Verification and validation | Is the code right; is the model fit for its purpose | Sargent |
| F. Coverage | Do the records include every situation the planner must handle | Sargent's operational validity, for this purpose |
| G. Sensitivity analysis | Which unverifiable assumptions could change the cohort comparison | Revised, much smaller design |
| H. New outline | Main-text summary and results; the generator as an appendix | — |
| I. Checklist | Order of work, decisions, status | — |

Nothing in this plan needs data beyond the 5 real records (`docs/REAL-STUDENT-RECORD.md`). Methods that need real transcripts (calibration, ABC, matching published rates) are left out on purpose.

## Part A. Purpose and design questions

The generator produces realistic, varied and legal student records of CS K23 at HCMUT, so that the course planner can be tested on them. It does not claim to predict real student outcomes.

### Purpose statement (draft text for the thesis)

> The synthetic generator exists to evaluate the course planner. It produces student records that obey the regulations of CS-2023-KHMT, cover the situations a planner must handle, and look plausible to a reader who knows the program. Its parameters are assumptions, not estimates: no real data is available to fit them. Results that depend on simulated grades are therefore illustrations under stated assumptions, not predictions for real students.

### Two uses, two levels of fidelity

Sargent's main point is that a model is valid only for a stated purpose. The generator has two uses, and they need different levels of realism.

| Use | Where in the thesis | What the records must be | What can be claimed |
| --- | --- | --- | --- |
| U1. Test inputs for the solvers | Solver benchmark (new instance set, `docs/Solver benchmark plan.md`), test set of partial records (`evaluation/solver_vs_llm`) | Legal, varied, covering every planning situation | Solver correctness and speed on realistic inputs |
| U2. Cohort illustration | Cohort evaluation (`evaluation/plan_quality`) | Plausible, with the score model's assumptions stated | "Under these assumptions, solver plans compare with the official plan as follows" |

U1 is the main use and the one the current generator already serves well. U2 is where claims must be worded carefully.

### Records, not inputs (decision 2026-12-09)

The generator produces **student records** only: what happened up to a cut (courses, grades, warnings, graduation or withdrawal). **Student inputs** (future requests: skipped terms, deadline, load limit, pinned courses, retakes) are added afterwards by a structured builder with a factor design and a label for every injected request (`evaluation/solver_vs_llm`, the families of `docs/Solver benchmark plan.md`), never drawn at random inside the generator. The planner input of a case = the record's state + trait-derived defaults (major, summer opt-in, interests; `cases.state_input`) + the builder's requests, which override the defaults.

### Design questions

1. What must a record contain for the planner to accept it as input? The state at a cut: passed courses, open failed courses, last finished term, and the traits that give the default inputs (major, summer opt-in, interests). Requests are not part of a record (see above). Part B.
2. Which rules must every record obey? The regulations of QD 285, QD 1260 and the curriculum, including the centralized offering input. Part C (type R).
3. How does a student choose courses each term? The agent. Parts B and C (type B).
4. How are grades produced? The score model. Parts B and C (type S).
5. Which planning situations must the records include? Part F.
6. What is deliberately not modelled? Part C (type X) and the limitations.

### Patterns the records must reproduce

ODD 2020 asks that the patterns used to judge the model be stated before the model is described. With no data, these are qualitative patterns, checked by the validator, by comparison with the real records and by face validity.

| Pattern | Checked by |
| --- | --- |
| P1. Every registration in every record is legal under the regulations and the offering input | Validator (`synthetic.checks pool`) |
| P2. Term loads lie in the range seen in the real records (about 13–22 credits in main semesters) | Anchor comparison |
| P3. Graduation is spread over several durations, most students near the planned 8 main semesters, some later, some withdrawn | Pool summary |
| P4. Failed courses, retakes and warnings all occur, in a minority of students | Pool summary |
| P5. A reader who knows the program finds the records plausible | Face validity (Part E) |

## Part B. Design choices (ODD elements 2–7)

Most of this content already exists in Section 4; the change is to gather it under the ODD headings and add the two missing pieces, a state table and the order of events within a term.

| ODD element | Design choice | Change |
| --- | --- | --- |
| 2. Entities, state, scales | Students (traits + dynamic state) and courses (credits, difficulty b\_c, level, relations, offered terms); time step = one term, main semesters and summers; horizon 12 main semesters | Add the state table below |
| 3. Process overview and scheduling | One pass per term, students independent of each other | Add the order of events (below); say students do not interact, so update order does not matter |
| 4. Design concepts | See the table below | Add the short table |
| 5. Initialization | Traits drawn at entry; semester 1 fixed by the university; English transfer at entry for some students | Keep |
| 6. Input data | Curriculum (offered terms included), regulation.json, official plan; no time series | Keep |
| 7. Submodels | Score model, agent, attrition, transfer credit | One line of rationale per submodel, pointing to the assumption register |

### State of a student (from `simulate.State`, `regulations.Standing`)

| Variable | Meaning |
| --- | --- |
| passed, failed\_open | Courses passed; courses whose latest attempt failed and that are still owed |
| attempts, best | Attempts per course; best score per course (highest grade counts) |
| shock | The last main semester had a fail or a warning (raises the drop rate) |
| main\_semesters | Main semesters elapsed |
| consecutive\_warnings | Warning streak (withdrawal above 2) |
| English status | Main semester after which the requirement is met, or never |
| Derived each term | Accumulated credits, term GPA, CPA, credit-based year level (CPA thresholds), calendar year (score model) |

### Order of events within a term (checked against `simulate.run_student`)

1. If the English requirement is met by now, the English courses not yet passed become transfer credit; check graduation.
2. The agent chooses the bundle: main semester 1 fixed; otherwise rank the legal still-needed courses and register greedily up to the load cap; possibly drop the riskiest course. A summer user does the same within the summer load.
3. Empty bundle: a summer is skipped; a main semester means withdrawal (no registration, QD 1260 Art. 1.7).
4. Grade every registered course with the score model; update passed, failed, best scores.
5. Check graduation (a graduating term gets no warning).
6. Main semesters only: term GPA, CPA, academic warning; withdrawal after a third consecutive warning or at 12 main semesters.

This is the order after Phase 2. The current code also has a practice-summer step for the internship and a suspension step (both obsolete, D16 and I.1).

### Design concepts

| Concept | In this model |
| --- | --- |
| Basic principles | Grades follow an ability-minus-difficulty model, a linear form of item response theory |
| Emergence | Graduation time, warnings and withdrawal arise from registration, grades and rules |
| Adaptation | Drop rate rises after a failed course or a warning |
| Objectives | The agent registers as much legal, still-needed load as its cap allows |
| Learning | None |
| Prediction and sensing | The agent knows its true fail risk from the score model (A10) |
| Interaction | None: no peers, no seat limits, no advisor |
| Stochasticity | Separate random streams per draw type, keyed on seed, student and term; common random numbers across plans |
| Collectives | None |
| Observation | Per-student record; pool summaries; planning cases cut after k main semesters |

## Part C. Assumption register

Every assumption gets a type and a source, so a reader sees at once which parts rest on regulations and which are our choices. One rule decides the type: the generator should agree with the regulations, but not copy the planner's own choices, because a shared choice cannot be tested by data that already agrees with it.

Types: **R** regulation (cite the article) · **T** team or planner policy · **B** behaviour assumption · **S** score-model assumption · **X** simplification (left out on purpose).

| ID | Assumption | Type | Source | Risk or note |
| --- | --- | --- | --- | --- |
| A1 | Semester 1 holds CO1005, CO1023, MT1003, PH1003 (+ English 1 if needed) | R | University schedule | — |
| A2 | Prerequisites, corequisites, course levels, credit milestones, offered terms | R | QD 285 Art. 2.1, 15.4, 24; QD 1260 Art. 1.2c; offering input (`offered_terms`) | Level gate kept although QD 1260 abolishes it (reviewer decision) |
| A3 | Academic warning and withdrawal conditions | R | QD 285 Art. 37 | Simplified: non-credit conditions of year level omitted |
| A4 | A main semester under 11 credits is labelled `below_minimum`; it is neither an academic warning nor a suspension | T | Team reading of QD 285 Art. 37.2 (the text forces a suspension) | **Shared with the planner**; records never contain a suspension |
| A5 | No suspension and no leave: a record registers in every main semester until graduation or withdrawal | X | QD 285 Art. 37.2 suspends only for underload (soft, A4) or discipline (out of scope); approved leave (QD 285 Art. 32.1) is a student request, so it belongs to the inputs, not the records | Decided 2026-12-09 (I.1) |
| A6 | The internship is a normal course: the same offering (CO3335: terms 1 and 2), prerequisites and credit milestone (65%) as any course; no practice summer, no placement window | R | Curriculum, offering input, QD 1260 Art. 1.2c | Decided 2026-12-09 (D16). Still special only in grading: `project_mu` and the 5.5 pass mark (A13) |
| A7 | English 1–4 are passed as courses or as transfer credit once the requirement is met; the certificate (`ENG_GC`) itself is not modelled | X | **Design rule** (decision 2026-12-09): left out for simplicity; milestones and other requirements already block graduation | A student who never meets the requirement still graduates |
| A8 | No seat limits, sections or timetable clashes | X | — | Every legal, offered course can always be registered |
| A9 | Agent registers every legal, still-needed course up to its load cap, ranked by chain length and level | B | Team design | Optimistic: real students register less |
| A10 | Agent knows its true fail risk | B | Team design, kept for simplicity (I.4) | Unrealistic: drops better targeted than real ones; failed attempts may be slightly underestimated |
| A11 | Recommended orders act as prerequisites for the agent; no SP course in semester 2 | B | Adjusted after comparing with the real records | The real records shaped this rule, so they are not an independent check for it |
| A12 | Traits independent of each other (e.g. ability and preferred load) | B | Team design | Simplification |
| A13 | Score = ability − difficulty + noise, linear, clipped to 0–10 | S | Standard additive student–course model | — |
| A14 | A heavier semester lowers grades only through β\_L (D1), 0 at base | S | Team design | Decides the cohort result (Part G) |
| A15 | Year effect β\_y = 0 at base; "year" is the calendar year since enrollment | S | Team design | Decides the sign of the solver result (Part G) |
| A16 | No improvement retakes of passed courses | X | User decision 2026-12-03 | 3 of the 5 real records have some |
| A17 | Free electives are placeholder courses | X | — | — |
| A18 | One curriculum, one cohort | X | Scope | — |
| A19 | Every student declares a major, except a share `p_no_major` who take the fall-back specialization | B | Team design (D12) | — |

All numeric parameters (score model, drop rates, load preferences) are listed with value, range and the word "assumption" in one table, which replaces the current traits and parameter tables.

## Part D. Design flaws and implementation changes

The most important flaw is in the score model, not the agent: grades do not depend on how heavy a semester is, so a dense solver plan can never be penalised. Changing the agent alone would not fix that.

### Score model

| ID | Flaw | Why it matters | Change | Status |
| --- | --- | --- | --- | --- |
| D1 | No workload effect (A14) | "Same failure rate, 2 semesters earlier" follows from the model, not from the plans | Add a workload term as a ranged parameter, base 0; vary it in Part G | Approved |
| D2 | "Study year" in the score is undefined | Two notions exist in the code: the score uses the calendar year since enrollment (`Context.year`), the CPA thresholds use the credit-based year level | State both in one sentence each | Text |
| D3 | Plans scored once, as first attempts; a failure never delays later courses | Underestimates the cost of tight plans whose prerequisite chains break | State as a limitation; the replay option exists but is not the main evaluation | Text |

The score with a workload term, where L is the credits registered in that semester:

```latex
\mathit{score} = \operatorname{clip}_{[0,10]}\bigl(\mu + \alpha(\theta_s - b_c) + \beta_y (y-1) + \beta_r [a>1] - \beta_L \max(0,\, L - 18) + \varepsilon\bigr)
```

The term changes `grades.expected_score`, `grades.fail_probability`, the agent's drop risk (which then needs the bundle's load) and the re-scoring in `evaluation/plan_quality/evaluate.py`. Decided (I.5): the threshold is 18 for every student, so a semester of 19 credits or more is heavy (the top of `preferred_load` [15, 18] in `regulation.json`); the agent's drop risk includes the term, since the agent knows its true risk (I.4).

### Agent and population

| ID | Flaw | Why it matters | Change | Status |
| --- | --- | --- | --- | --- |
| D4 | Agent knows its true fail risk (A10) | Drops are better targeted than any real student could manage | Keep and state it as a limitation | Decided (I.4) |
| D5 | Generator shares the planner's underload treatment (A4) | Records never contain a suspension after underload | Was: a strict-reading switch | Dropped (I.1): stated as a limitation |
| D6 | English certificate does not block graduation (A7) | Confirmed in code: `ENG_GC` is a condition course and conditions are dropped from the program | Keep; document as a design rule | **Resolved** (design rule) |
| D12 | Every student declares a major | The fall-back specialization (no declared major) never appears | Add `p_no_major` | Approved |

### Offering

| ID | Flaw | Change | Status |
| --- | --- | --- | --- |
| D13 | Stored pools predate the offering input (pool `main` 39 registrations in a term where the course is not offered, `sens-free` 239) | Regenerate after the code changes (README section 9) | Approved, run needs a yes |
| D14 | One local offering choice remains: an elective slot of the official or baseline plan with no offered member takes the most preferred member anyway (`plans._spec_from_slots`), and the validator reports it | Raise an error instead (unreachable with the current data) | Decided (I.6) |

### Internship (D16, decided 2026-12-09: obsolete special rules)

| Leftover | Where | Change |
| --- | --- | --- |
| Practice summer: the summer after the internship holds nothing (event `internship`) | `simulate.py`, `checks.record_problems`, `cases.skip_after`, `show.py` legend, README, DESIGN B1/B6, AGENT-MODEL | Remove |
| Placement window: only a main semester followed by a summer, within semesters 1–8; `force_internship`; the `all_left` retry | `plans.internship_allowed`, `plans.due`, `agent.py`; used by the replay in `evaluation/plan_quality/evaluate.py` | Remove; the offering input decides |
| Summer bundles leave the internship out | `agent.py` (free and official modes) | Remove (offering already excludes summer) |
| Ranked right after failed courses ("its window comes once a year") | `agent.py`, both modes | Remove: ranked as an ordinary required course (I.8) |
| Official and baseline plans: "carried out in the summer after" | `config.toml [baseline]` comment, DESIGN B1 | Remove the wording |
| `cases.skip_after` | With the practice summer and the suspension gone it returns nothing | Delete; cases carry no skipped terms (requests come from the builder) |

### Evaluation and reporting

| ID | Flaw | Change | Status |
| --- | --- | --- | --- |
| D7 | "Never used as input" overstates it: the real records shaped two agent rules (A11) | Reword: "not used to fit parameters; used to adjust two agent rules" | Text |
| D8 | "Prior predictive check" compares with targets nobody can justify (`[targets]`, added 2026-11-27 without a source: course means 5.8–7.2, score sd 1.4–2.2, fail rate 5–20%, clipped ≤ 3%), and the failed course-mean target was not acted on | Replace pass/fail targets by a descriptive report: share of courses whose synthetic average is **below 6.5** (a hard course: the average student gets C or lower; 6.5 itself is C+, so not hard), the hardest courses by name, score mean and sd, share of failed first attempts; set beside the 10-point scores of the real records, as a description. Delete `[targets]` and the pass/fail logic | Decided 2026-12-09 |
| D9 | Cohort table comes from the older objective order (S1 first) | Rerun with the current order (S11, S1, S2) after regeneration | Run |
| D10 | The test set's frozen data was deleted on 2026-12-09 | Rebuild `evaluation/solver_vs_llm` from the new pool | Run |
| D11 | Sign error in "What the results say" item 5; 0.19 vs 0.20; R² explanation blames course draws, which are fixed per pool | Correct, or remove with the global analysis (Part G) | Text |
| D15 | A degree-completing final semester under 11 credits still gets `below_minimum`, while the planner exempts it from `low_credits` (team, 28/11/2026) | Suppress the label in that semester | Decided (I.7) |

## Part E. Verification and validation (Sargent)

Verification is already strong; validation can only be subjective, which Sargent accepts when no real-system data exists, provided the thesis says so and claims no more.

| Sargent's category | Question for this generator | Method | Status |
| --- | --- | --- | --- |
| Data validity | Is the curriculum data correct: courses, credits, relations, offered terms, official plan? | Step 0, `official_plan.py`, offering reviews | Done |
| Conceptual model validity (a) | Are the rules consistent with the regulations? | Assumption register with an article for every type-R row (Part C) | To write |
| Conceptual model validity (b) | Are the behaviour and score assumptions reasonable? | Stated in the register; judged by face validity | To write |
| Verification | Does the code implement the rules as specified? | Unit tests (63 test functions on 2026-12-09); validator on every registration; reruns give identical records; common random numbers checked | Done; rerun after changes |
| Verification: extreme conditions | Does the model behave sensibly at the edges? | Very low ability: never graduates; very high ability: graduates in 7–8 main semesters; load cap 11: takes longer; no summer user ever studies in summer | To add |
| Verification: traces | Can one student be followed step by step? | `synthetic.show 97`, the example student | Done |
| Operational validity (a) | Do the records cover every situation the planner must handle? | Coverage table (Part F) | To write |
| Operational validity (b) | How close are synthetic records to real ones? | Side-by-side description with the 5 real records | Rerun after regeneration |
| Operational validity (c) | Do the records look plausible to people who know the program? | Face validity with 1–2 people | To do |

### Comparison with the real records

With 5 records, this is a description, not a statistical test. Show, for each real record and for the synthetic pool: term loads, semester of first attempt for the required courses, number of main semesters and summers used. State plainly that the records shaped two agent rules (A11).

### Face validity with 1–2 people

1. Prepare the 5 real records and 6–8 synthetic ones in the same format, with names and IDs removed and the order shuffled.
2. Ask each reviewer, a lecturer if possible, to mark anything that looks implausible and say why.
3. Ask them to guess which records are real.
4. Optionally, show 3–5 solver plans and ask whether a student could follow them.
5. Report the comments and the guesses as qualitative evidence. Two reviewers cannot support a statistical claim.

### Parameter recovery (proposal, decision I.3)

Parameter recovery shows that the score model could be fitted from transcripts if they existed. It does not show the model is realistic, and no transcripts will be fitted in this project. Proposal: drop `recovery.py`, its test and its README row, and replace its one verification use (scores are drawn as specified) by a direct unit test: the mean and standard deviation of many draws match the formula.

### The statement of limits

Without real-system data, operational validity is judged subjectively, and Sargent notes that high confidence cannot then be obtained. The thesis should say this in one sentence and limit its claims to U1 and to conditional statements for U2.

## Part F. Coverage of planning situations

Coverage is the most direct evidence that the pipeline serves its purpose: records and inputs together must include every situation the planner is built to handle. Record situations come from the generator; request situations come from the input builder (Part A). The counts must come from the new instance set and the rebuilt test set; the old counts came from the deleted benchmark.

| Situation the planner must handle | Records (generator) | Inputs (builder) | Otherwise covered by |
| --- | --- | --- | --- |
| Enrollment (no record yet) | Yes (cut k = 0) | — | — |
| Clean record, mid-degree | Yes | — | — |
| One failed attempt | Yes | — | — |
| Several failed attempts | Yes | — | — |
| Academic warning | Yes | — | — |
| Failed course still open | Yes | — | — |
| Early, middle, late progress | Yes (natural factor) | — | — |
| English transfer vs none | Yes (natural factor) | — | — |
| Every declared major | Yes; report the count per major | — | — |
| No declared major | After D12 | — | — |
| Summer opt-in vs none | Trait default | Set factor | — |
| Interests | Trait default | Set factor | — |
| Deadline, load limit | — | Set factors | — |
| Skipped main semester | — | To add (factor; planner rule HS: two consecutive warn, at most 4 leave terms) | Constraint and mode cases |
| Infeasible request | — | Mutated cases | Mode cases |
| Requested retake, improvement retake | No (A16) | To add | Constraint cases |
| Assumed failure, frozen term | — | To add | Constraint and mode cases |

In the thesis this table replaces the scattered counts in the benchmark and test-set sections.

## Part G. Revised sensitivity analysis (proposal, decision I.2)

The sensitivity analysis shrinks from about four pages to one or two, and asks a single question: which assumptions we cannot check could change the comparison between solver plans and the official plan?

| Current part | Proposal | Reason |
| --- | --- | --- |
| Seed variability (10 seeds) | Keep, one short paragraph or small table | Shows how much one pool varies between random draws |
| One parameter at a time (14 parameters × 6 outputs) | Delete (code, data, text) | Describes the generator, not the planner; would need a 35-minute rerun after regeneration |
| Global regression (Latin hypercube, SRC) | Delete (code, data, text) | Describes the generator; its R² and yes/no-outcome issues invite questions with little benefit |
| Solver part | Replace with the break-even scan below | The only part about the planner |

Deleting rather than moving to the appendix: an appendix table still has to be regenerated and defended after every generator change.

### The new core: a break-even scan (decided 2026-12-09)

Only two assumptions can change the solver-versus-official result: the year effect β\_y and the workload effect β\_L (D1). Neither has data behind it, so no range is chosen in advance; the result is the value at which the conclusion flips.

1. Fix the plans: the solver plans (after the rerun in D9) and the official plans for every student of the pool.
2. Re-score them with common random numbers while scanning β\_L upward from 0 in small steps (points per credit above 18), at β\_y = 0, until the solver-minus-official difference in expected failed credits changes sign. No new solver runs are needed; only the grading changes.
3. Report the break-even β\_L with a bootstrap interval over students, and what it means in plain terms (e.g. "solver plans lose their advantage only if a 22-credit semester costs more than X points per course").
4. Do the same for β\_y at β\_L = 0 (with the formula used here, a negative β\_y means later years are harder).
5. The scan stops when the sign changes, or at a bound where the penalty is no longer meaningful (scores pushed to 0); if no sign change occurs before that bound, report that instead.

The break-even is the useful result because it needs no true value: a reader can judge whether it is realistic. Keep the sign wording of β\_y consistent everywhere; the current item 5 of "What the results say" has it reversed.

### Result table (to fill)

| Assumption scanned | Other held at | Break-even value | Interval | Meaning in plain terms |
| --- | --- | --- | --- | --- |
| β\_L | β\_y = 0 |  |  |  |
| β\_y | β\_L = 0 |  |  |  |

### Not done

A second cohort run with the official-plan agent (`[agent] mode = "official"`): the thesis uses one agent model. The mode stays in the code and is made consistent with the new agent model (Phase 2).

## Part H. New outline: main text and appendix (decided 2026-12-10)

The generator exists only to produce the evaluation's records, so its description moves to an appendix. The main text keeps what a reader needs to judge the results: where the records come from, the assumptions that can change a conclusion, and the break-even scans (they test the cohort result, not the generator).

**Main text, Evaluation**

1. **The synthetic cohort** (about one page): purpose, how the records are built (one paragraph), the assumptions that drive the conclusions (β\_L = 0; synthetic scores harsher than the real records; the solver's graduation semester assumes no failures; summers and preferred load differ between solver conditions A, B, C), pointer to the appendix
2. The test-set and cohort setups stay where they are and cite the appendix for detail

**Main text, Results**

3. **Cohort results** for conditions A, B, C (see "Solver conditions" in Part I), with figures: graduation semester by plan, paired differences with intervals
4. **Break-even scans** of β\_L and β\_y (Part G), with curves
5. **Realism against the real records**: credits per main semester and the first-attempt score distribution, one figure and one sentence each

**Appendix: the synthetic data generator**

6. **Purpose and patterns**: purpose statement, the two uses, patterns P1–P5 (Part A)
7. **Model description**: ODD (Grimm et al. 2020): entities and state, order of events in a term, submodels (Part B)
8. **Assumptions**: the assumption register and the parameter table (Part C)
9. **Verification and validation**: Sargent's categories, comparison with the real records, face validity (Part E)
10. **Coverage of planning situations**: the coverage table (Part F)
11. **Seed variability**: the 10 × 300 table
12. **Limitations**: one paragraph, including Sargent's statement of limits
13. **The example student**

Check outside this plan: whether the faculty template or the supervisor allows method detail in an appendix.

## Part I. Checklist

Every run below needs an explicit yes before it starts; a pilot comes before every full run.

### Phase 0. Cleanup (done 2026-12-09, uncommitted)

- [x] Dead code: `run_student`'s unused `registrable` argument and the chain behind it (`agent.free_registrable`, `plans.registrable`, the second value of `agent.make_policy`); an unused local in `Curriculum.__init__`
- [x] Stale config: the empty `[rules]` section; the `[baseline]` comment that the internship "fills the next term"
- [x] Broken paths: `docs/CONSTRAINTS.md` → `docs/core/CONSTRAINTS.md` (`grades.py`, README)
- [x] Obsolete docs: `synthetic/REPORT.md` deleted (dated status log of deleted benchmark, renamed test set, nonexistent `evaluation/cohort`); `DESIGN.md` rewritten to the current state (history paragraphs, the `fills_next` and solver-measurement history, the removed cut mix, the test-set and "changes made" sections removed; section ids B1–B6 kept, `evaluation/plan_quality` cites them)
- [x] README: benchmark and frozen-data rows and guidelines removed; false final-semester exemption removed; English certificate stated as a design rule (D6); stale suspension count moved to the stale-data note
- [x] Legacy benchmark labels: `show.py` "former benchmark pool" → "example pool"; README `show` command
- [x] `AGENT-MODEL.md`: dated status label; "four records" → five; anchor figures marked as measured against 4 records on the old pool

### Phase 1. Decisions (yours)

- [x] **I.1 Suspension and leave** (decided 2026-12-09): neither is modelled in records (A5); skipped terms are builder requests. D5 dropped
- [x] **I.2 Sensitivity** (decided 2026-12-09): keep seeds and the break-even scan (replaces the β grid); delete one-at-a-time and global (code, `data/analysis/free/`, text)
- [x] **I.3 Parameter recovery** (decided 2026-12-09): drop it; add the direct score-distribution test
- [x] **I.4 Fail risk the agent sees (D4)** (decided 2026-12-09): keep the true risk for simplicity and state it as a limitation (A10): real students cannot know their exact risk, so drops in the records are better targeted than real ones and failed attempts may be slightly underestimated; the old sensitivity found the drop rates barely move graduation or timing (measured on the old pools)
- [x] **I.5 Workload term details (D1)** (decided 2026-12-09): fixed threshold for everyone, heavy = 19 credits or more (`max(0, L - 18)`, top of `preferred_load` [15, 18] in `regulation.json`); the agent's fail-risk estimate includes the penalty, because it knows its true risk (I.4)
- [x] **I.6 Unfillable elective slot (D14)** (decided 2026-12-09: error instead of fallback). Unreachable with the current data (checked 2026-12-09: every slot term has offered members; per major at least 6 offered in term 1 and 7 in term 2, against 2 group-C slots in semester 7 and 3 in semester 8). Recommendation: replace the silent fallback by an error, so no local offering choice remains
- [x] **I.7 D15** (decided 2026-12-09): suppress `below_minimum` in a degree-completing semester, as the planner does
- [x] **I.8 Internship priority** (decided 2026-12-09): ranked as an ordinary required course; its chain value (2) already puts it early, and the "once a year" reason is gone (offered in terms 1 and 2)
- [x] **D16 Internship** (decided 2026-12-09): a normal course under the offering input; practice summer and placement window obsolete

### Phase 2. Code (done 2026-12-09)

- [x] Remove suspension code: `Standing.suspended_next`, `serve_suspension`, the suspension counter and reason, the `under_min_load` argument, the `suspended` branch of `simulate.py`, the suspension metrics of `summary.py`, `sensitivity.py`, `show.py` and their tests
- [x] Remove the internship leftovers (D16) in the generator and in the replay of `evaluation/plan_quality/evaluate.py`; delete `cases.skip_after` (and the `skip` column of `evaluation/solver_vs_llm/build.py`)
- [x] Invariant test: every record has a studied row in each main semester until it ends (no gaps)
- [x] Workload term β\_L (D1), base 0, in `grades.py`, the agent's drop risk (per I.5) and `evaluation/plan_quality/evaluate.py`. Config entry `workload_effect = 0.0` **without a range** (deviation: Part G scans it instead of using a range)
- [x] `p_no_major` and the fall-back specialization (D12): `p_no_major` = 1/6 (assumption: the fall-back as a sixth choice, as likely as each major)
- [x] Extreme-condition tests (Part E). A load cap of 11 can end in withdrawal at 12 semesters (prerequisite chains leave terms far below the cap); the test accepts "longer or not finished"
- [x] Offering fallback (D14), per I.6
- [x] D15, per I.7
- [x] D8: descriptive score section in `anchors.py`; `[targets]` and `checks predictive` deleted
- [x] Delete recovery and the one-at-a-time and global analyses (per I.2, I.3), with `per_student_params`, the Latin hypercube and `plan_quality/sensitivity.py`; score-distribution test added; break-even scan = `evaluation/plan_quality/breakeven.py` (step 5)
- [x] `[agent] mode = "official"` made consistent (no internship window or summer exclusion, internship ordinary, workload-aware drop risk through the shared `risks`, offering input, no suspension)
- [x] Update README, DESIGN, AGENT-MODEL, `docs/ATTRITION.md`, `evaluation/plan_quality/EVALUATION.md`
- [x] **Found and fixed (not in the plan):** (1) since commit bb9868b (2026-12-08) `Context.score` graded with the unscaled course effect (sd 1.0 instead of `difficulty_sd` 0.5) and without `project_mu` for project courses; (2) the free agent kept registering free-elective placeholders all degree long (median 12.5 passed per student in a 20-student pilot; 3 needed), because it read the free-slot codes of the planner input (options, listed whatever is passed) as still owed. The solvers count passed free electives correctly. Both have regression tests
- [x] Kept, not in the plan's wording: the `all_left` retry now only relaxes the advised order (an advised-first course not offered this term would otherwise withdraw the student)

### Phase 3. Runs (done 2026-12-09; results in `synthetic/README.md` section 5)

- [x] `pytest synthetic/tests` and `evaluation/tests/test_plan_quality.py` (87 pass)
- [x] `synthetic.official_plan`
- [x] Pilot pool (n 20) and `checks pool`: no record problem, in particular no offering problem (D13)
- [x] Pool `main` (n 200, seed 1), `summary`, `anchors`; seeds analysis. Old data moved to `*.pre-restructure`; `sens-free` (pool and results) left in place, stale
- [x] Cohort evaluation with the current objective order (D9): every asp_opt solve stops at the 60 s limit (FEASIBLE, legal); reported as not proven optimal
- [x] Break-even scans of β\_L and β\_y (Part G)
- [x] Rebuild the `solver_vs_llm` test set (D10)
- [ ] The new solver instance set (`docs/Solver benchmark plan.md`): no builder exists (`evaluation/instance_set.py` is a stub)

### Input builder (separate from the generator)

- [ ] Add request factors: skipped main semester (within rule HS), requested retake, assumed failure, frozen term; every injected request labelled

### Solver conditions (decided 2026-12-10)

| | Summers | Preferred load given to the solver | Agent pool | Solver output |
| --- | --- | --- | --- | --- |
| **A** | on for opted-in students | none (`load_mapping = "none"`) | `main` | current results, `solver-asp_opt` |
| **B** | on for opted-in students | main semester 1: the agent's own (frozen, its courses pinned); later main terms: the student's preferred maximum; each summer: the student's summer load | `main` (same records as A) | `solver-asp_opt-preferred` |
| **C** | off for everyone (`p_summer = 0`) | main semester 1: the agent's own; later main terms: the student's preferred maximum | new pool `main-nosummer` | `solver-asp_opt-preferred` (in its pool) |

- A is reported as "summers on, no preferred load": the solver fills terms up to the school maximum, so it graduates much earlier.
- C is the fair comparison with the official plan, which has no summers.
- No circularity: in B and C the solver has the agent's own load cap, so load metrics against the record (`load_dev`, `in_band`) are not compared; against the official plan they stay.
- The `solver_vs_llm` test set stays frozen (pool `main`, summers on); it does not depend on A, B, C.
- **Time limit, the same rule for A, B and C (decided 2026-12-10, option 1):** 60 s per student (1 thread, 4 at a time, as A was run); then every plan with S11 > 0 or S2 > 0 is re-solved at 240 s and the better of the two plans by the goal order (S11, S1, S2) is kept, so a re-solve never makes a plan worse. A gets the re-solve pass too (6 of its 200 stored plans are flagged, all S11 = 1, MMANM, no summers); its results change only if a re-solve finds a better plan.
  - Why: the first pass equals A's settings, and one rule for all three keeps the conditions comparable; 240 s for everyone would need A rerun at 240 s (about 10 h in total) to stay comparable. Plain 60 s would keep plans like pilot student 10's (227 credits at 60 s, normal at 240 s), so B would graduate later because of search failures, not the condition.
  - Limits, stated in the report: no plan is proven optimal (all of A stopped at 60 s); the flag does not catch a plan that graduates one semester later than possible (S1 too high).
- No solver change: regular caps through `max_credits` or `semester_limits`, summer caps through `semester_limits` on summer terms, in `evaluation/plan_quality/solve.py` `solver_input`.

### Phase 4a. Text now, condition A (`docs/latex/main.tex`, `docs/latex/NUMBERS.md`) (done 2026-12-10, not compiled)

- [x] Data and figure script in the repo: `docs/latex/figures.py` writes `docs/latex/figures/*.pdf` and `figures/numbers.md` from the stored outputs (no runs); every number mapped in `NUMBERS.md`
- [x] Synthetic data moved to Appendix A per Part H (purpose and patterns, ODD, assumption register, Sargent V&V, coverage, pool and seeds, limitations, example student); the cohort summary is the Evaluation subsection "Synthetic Students"
- [x] Grimm et al. 2020 (doi 10.18564/jasss.4259) and Sargent 2013 (doi 10.1057/jos.2012.20) checked against their journal records and added to `references.bib`
- [x] Evaluation and results: condition A numbers and figures (graduation semester by plan, paired differences, break-even curves, realism: loads and scores; seeds in the appendix), with the caveats (no preferred load so terms are packed; graduation semester assumes no failures; summer loads differ; β\_L = 0); solver conditions and break-even method in "Cohort Evaluation"
- [x] Suspension, the internship practice summer and placement window, the OAT and global analyses, recovery and the predictive check removed with the old Section 6; the reason for no suspension stated (A4, A5, attrition paragraph)
- [x] Record/input split stated (Appendix A.1); the test set section points to it through the coverage table
- [x] Test-set section updated to the rebuilt set (`evaluation/solver_vs_llm`, keep rule, tiers 0-9 / 10-20 / 21-30)
- [x] D2 (two notions of year), D3 (scored once, stated as an assumption), D7 (records shaped two agent rules), D11 (removed with the global analysis)
- [x] Example student 97 regenerated with the current code (`synthetic.show 97`)
- [ ] Compile `main.tex` and check the figures and tables in the PDF (needs a yes)
- [ ] Left as is: the benchmark, speed and solver-comparison sections (no current source until the new instance set exists)

### Phase 5. Code for conditions B and C (Phase 2 again) (done 2026-12-10)

- [x] `solver_input` (`evaluation/plan_quality/solve.py`): `load_mapping = "preferred"` gives `semester_limits`: the preferred maximum in every main semester but the first, the summer load in every opted-in summer (other summers stay closed)
- [x] Main semester 1 equals the agent's (user, 2026-12-10, after the pilot): `agent.semester1` is shared; the solver gets that semester frozen with exactly its courses pinned. Test: the pinned courses equal the record's semester 1 for 15 students; pool records still reproduce (`checks pool --pool pilot-nosummer`)
- [x] Pool option `synthetic.run --no-summer` (`p_summer = 0`, stored in `pool.json`); every other draw keeps its stream, so `main-nosummer` has the students of `main` without summer use; pool `main` stays reproducible
- [x] `evaluation.plan_quality.run --load-mapping`; a mapping other than the configured one writes to `solver-<label>-<mapping>/` unless `--label` is given, so condition A's outputs stay
- [x] Load deviation left out of solver minus record when the mapping is not `"none"` (`summarize_full`, the paired figure); `summary.json` records the mapping
- [x] Tests (`evaluation/tests/test_plan_quality.py`, 6 new, run 2026-12-10: pass): the caps per term, semester 1 equal to the record's, an unknown mapping refused, the output label, record load metrics left out, the no-summer pool (same traits, no summer study)
- [x] Docs: DESIGN B2 (decided), `config.toml` comment, `EVALUATION.md` 1.2 and 1.5, README section 9 commands
- [x] Pilot 2026-12-10 (before the semester-1 change): B 10 students, C 7 students: all valid, complete, within caps; 1 of 10 in B a poor plan at 60 s (student 10: 227 credits), normal at 240 s
- [x] Tested with the fixed semester 1: Phase 6 re-pilot (2026-12-10), below

### Phase 6. Runs for conditions B and C (Phase 3 again)

Each run needs a yes; each pilot is inspected and reported before the next step.

- [x] `pytest synthetic/tests` and `evaluation/tests/test_plan_quality.py` (2026-12-10: 92 passed, before the semester-1 change)
- [x] Solver pilot B, pool `main`, 10 students (4 lowest preferred maximums, 3 smallest summer loads, 3 others): all valid, complete, within caps; graduation 6-9 main semesters (A: 4-6, record: 7-11); every solve stopped at 60 s; student 10 (no major) a poor plan at 60 s, normal at 240 s
- [x] Pilot pool `pilot-nosummer` (n 20, seed 1, `--no-summer`): `checks pool` clean; `p_summer = 0` stored; no summer study; traits equal to the first 20 of `main`
- [x] Solver pilot C, `pilot-nosummer`, 7 students: all valid, complete, within caps, no summer terms; graduation 6-9
- [x] Re-pilot B and C with main semester 1 fixed to the agent's (same students, 2026-12-10): all 17 valid, complete, within caps, semester 1 equal to the record's. Every solve now proven optimal (B 0.2-39 s, C 0.2-0.8 s; first pilot: all stopped at 60 s), so nothing is flagged for re-solve; student 10's poor plan is gone (graduation 12 -> 7). Graduation B 6-9 (first pilot 6-12), C 7-9 (first pilot 6-9); semester-1 load now 14-16 credits (first pilot, free: 17-36)
- [x] Rerun the two test files after the semester-1 change (2026-12-10: `synthetic/tests` and `test_plan_quality.py` 94 passed; full `planner/tests evaluation/tests` 948 passed, 11 skipped by design)
- [x] Time limit decided (2026-12-10): option 1 for A, B and C, see "Solver conditions" above
- [x] Implement the re-solve pass (flag S11 > 0 or S2 > 0, 240 s, keep the better plan by the goal order; both results recorded) with a test (2026-12-10: step `3r` of `evaluation.plan_quality.run`, `solve.resolve_pass`, `[solver] resolve_time_limit = 240`; it reads the stored `solver_full.json`, so A's 200 first-pass plans are not re-solved; test `test_resolve_pass_keeps_the_better_plan_and_records_both`)
- [x] Apply step 3r to A's 6 flagged plans (2026-12-10, `--pool main --steps 3r,4,5,viz`, 9 min): all 6 went from (S11, S1, S2) = (1, 8, 0) to (0, 8, 0), still unproven at 240 s, all kept; the other 194 unchanged; summary means shift slightly, no paired difference changes sign
- [ ] Optional, in the re-pilot: the same students at 60 s and 240 s, to measure how often 240 s improves S1 (the part the flag cannot see)
- [x] Delete pool `pilot-nosummer` (2026-12-10)
- [x] Pool `main-nosummer`: n 200, seed 1, `--no-summer` (2026-12-10, 21 s): 156 graduated, 44 withdrawn (pool `main`: 160, 40); `checks pool` clean (records valid, CRN, reproducible); `summary` (fixed: a pool without summer study no longer stops it), `anchors`; seeds analysis `sensitivity seeds --name main-nosummer --no-summer` (new option, 10 seeds x 300): graduated 0.842 (main 0.852), within 8 main semesters 0.500 (main 0.610), main semesters to graduation 8.46 (main 8.12), tuition of graduates 112.9 M VND (main 115.1), summers used 0
- [x] Condition B: cohort evaluation (`--pool main --load-mapping preferred`) and break-even scans (2026-12-10, ~20 min): 200 valid, complete; first pass 194 proven, 6 stopped at 60 s with S2 6 or 9, re-solved at 240 s to S2 = 0, proven, kept; all 200 proven; graduation 7.22 (official 8), break-even beta_L 0.083, beta_y 0.131
- [x] Condition C: the same on `main-nosummer` (2026-12-10): 200 valid, complete; first pass 193 proven, 7 re-solved (S2 9 -> 0), all 200 proven; graduation 7.53, break-even beta_L 0.093, beta_y 0.264

### Phase 4b. Text after the runs

- [x] `docs/latex/figures.py`: read the B and C outputs; A, B and C side by side (`cohort_conditions.pdf`: graduation semester; `cohort_conditions_paired.pdf`: paired differences; break-even values in `numbers.md` and the table)
- [x] `main.tex` results: Section "Conditions B and C" (`sec:res-conditions`), Table "Conditions", Figure "Conditions"; discussion item 4 updated
- [x] Cohort section and Appendix A: conditions paragraph (time rule, pool `main-nosummer`); Appendix A pool paragraph, checks, seeds columns "No summers"
- [x] `NUMBERS.md`: every new number mapped to its command
- [ ] Compile `main.tex` and check figures and tables in the PDF (needs a yes)

### Phase 7. People

- [ ] Face validity: real and synthetic records to 1–2 reviewers (Part E)

### Sources

- Grimm, V. et al. (2020). [The ODD protocol for describing agent-based and other simulation models: a second update](https://jasss.soc.surrey.ac.uk/23/2/7.html). *JASSS* 23(2):7.
- Sargent, R. G. Verification and validation of simulation models. Winter Simulation Conference tutorial, updated in many editions; also *Journal of Simulation* 7(1), 2013.
- Glasserman, P. and Yao, D. D. (1992). Some guidelines and guarantees for common random numbers. *Management Science* 38(6). Cited for the common-random-numbers design, which needs no change.
