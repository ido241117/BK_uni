# Synthetic student generator restructuring plan

Dec 9, 2026 · @Q

## How this plan is organised

Section 4 is rebuilt around two published frameworks: the ODD protocol (Grimm et al. 2020) to describe the generator, and Sargent's verification and validation framework to check it. The generator is a tool for evaluating the course planner, not a contribution, so every part below is judged by one test: does it help the generator serve that purpose?

| Part | What it answers | Framework it follows |
| --- | --- | --- |
| A. Purpose and design questions | What the generator is for, and what it must reproduce | ODD element 1, "Purpose and patterns" |
| B. Design choices | Entities, state, schedule of a term, submodels | ODD elements 2–7 |
| C. Assumption register | Every assumption, its type and its source | ODD "rationale"; Sargent's conceptual model validity |
| D. Design flaws and changes | What is wrong now and what to change | Findings of the earlier review |
| E. Verification and validation | Is the code right; is the model fit for its purpose | Sargent |
| F. Coverage | Do the records include every situation the planner must handle | Sargent's operational validity, for this purpose |
| G. Sensitivity analysis | Which unverifiable assumptions could change the cohort comparison | Revised, much smaller design |
| H. New outline and checklist | The new Section 4 and the order of work | — |

Nothing in this plan needs data beyond your 3–4 own records. Methods that need real transcripts (calibration, ABC, matching published rates) are left out on purpose.

## Part A. Purpose and design questions

The generator produces realistic, varied and legal student records of CS K23 at HCMUT, so that the course planner can be tested on them. It does not claim to predict real student outcomes.

### Purpose statement (draft text for the thesis)

> The synthetic generator exists to evaluate the course planner. It produces student records that obey the regulations of CS-2023-KHMT, cover the situations a planner must handle, and look plausible to a reader who knows the program. Its parameters are assumptions, not estimates: no real data is available to fit them. Results that depend on simulated grades are therefore illustrations under stated assumptions, not predictions for real students.

### Two uses, two levels of fidelity

Sargent's main point is that a model is valid only for a stated purpose. The generator has two uses, and they need different levels of realism.

| Use | Where in the thesis | What the records must be | What can be claimed |
| --- | --- | --- | --- |
| U1. Test inputs for the solvers | Benchmark (5.4), partial-record test set (5.8) | Legal, varied, covering every planning situation | Solver correctness and speed on realistic inputs |
| U2. Cohort illustration | Cohort evaluation (5.9, 6.4) | Plausible, with the score model's assumptions stated | "Under these assumptions, solver plans compare with the official plan as follows" |

U1 is the main use and the one the current generator already serves well. U2 is where claims must be worded carefully.

### Design questions

Each design question below is answered by one part of the plan.

1. What must a record contain for the planner to accept it as input? The state at a cut: passed courses, open failed courses, enrolled courses, last finished term, skipped terms, and the traits the planner reads (major, summer opt-in, interests). Answered in Part B.
2. Which rules must every record obey? The regulations of QD 285, QD 1260 and the curriculum. Answered in Part C (type R).
3. How does a student choose courses each term? The agent. Answered in Part B and Part C (type B).
4. How are grades produced? The score model. Answered in Part B and Part C (type S).
5. Which planning situations must the records include? Answered in Part F.
6. What is deliberately not modelled? Answered in Part C and the limitations.

### Patterns the records must reproduce

ODD 2020 asks that the patterns used to judge the model be stated before the model is described. With no data, these are qualitative patterns, checked by the validator, by comparison with your own records and by face validity.

| Pattern | Checked by |
| --- | --- |
| P1. Every registration in every record is legal under the regulations | Validator, already run on every pool |
| P2. Term loads lie in the range seen in your own records (about 13–22 credits in main semesters) | Comparison with own records |
| P3. Graduation is spread over several durations, most students near the planned 8 main semesters, some later, some withdrawn | Pool summary |
| P4. Failed courses, retakes, warnings and suspensions all occur, in a minority of students | Pool summary |
| P5. A reader who knows the program finds the records plausible | Face validity (Part E) |

## Part B. Design choices (ODD elements 2–7)

Most of this content already exists in Section 4; the change is to gather it under the ODD headings and add the two missing pieces, a state table and the order of events within a term.

| ODD element | Design choice | Where it is now | Change |
| --- | --- | --- | --- |
| 2. Entities, state, scales | Students (traits + dynamic state) and courses (credits, difficulty b\_c, level, relations); time step = one term, main semesters and summers; horizon 12 main semesters | Traits table; state scattered over 4.3 | Add one state table: accumulated credits, failed-credit balance, GPA/CPA, year level, warning and suspension streaks, English status |
| 3. Process overview and scheduling | One pass per term, students independent of each other | Steps table; agent bullets | Add the ordered list of events in a term (below); say students do not interact, so update order does not matter |
| 4. Design concepts | See the table below | Not stated | Add the short table |
| 5. Initialization | Traits drawn at entry; semester 1 fixed by the university; English transfer at entry for some students | 4.2, 4.3 | Keep |
| 6. Input data | Curriculum, regulation.json, official plan; no time series | 4.3, step 0 | Keep |
| 7. Submodels | Score model, agent, attrition, internship, transfer credit | 4.2, 4.3 | Add one line of rationale per submodel and point to the assumption register |

### Order of events within a term

1. Check the English requirement and apply transfer credit if newly met.
2. If the term is a main semester, list every still-needed course that is legal now.
3. Rank the list and register greedily up to the load cap.
4. Possibly drop the riskiest course.
5. Grade every registered course with the score model.
6. Update credits, GPA and CPA.
7. Apply attrition rules: warning, suspension, withdrawal.
8. Check graduation.
9. If the internship was registered, mark the following summer as internship practice.

This order is a draft from the current text; confirm it against `simulate.py` before writing it in.

### Design concepts

| Concept | In this model |
| --- | --- |
| Basic principles | Grades follow an ability-minus-difficulty model, a linear form of item response theory |
| Emergence | Graduation time, warnings and withdrawal arise from registration, grades and rules |
| Adaptation | Drop rate rises after a failed course or a warning |
| Objectives | The agent registers as much legal, still-needed load as its cap allows |
| Learning | None |
| Prediction and sensing | The agent knows its true fail risk from the score model (unrealistic; see Part D) |
| Interaction | None: no peers, no seat limits, no advisor |
| Stochasticity | Separate random streams per draw type, keyed on seed, student and term; common random numbers across plans |
| Collectives | None |
| Observation | Per-student record; pool summaries; planning cases cut after k main semesters |

## Part C. Assumption register

Every assumption gets a type and a source, so a reader sees at once which parts rest on regulations and which are your guesses. One rule decides the type: the generator should agree with the regulations, but not copy the planner's own choices, because a shared choice cannot be tested by data that already agrees with it.

Types: **R** regulation (cite the article) · **T** team or planner policy · **B** behaviour assumption · **S** score-model assumption · **X** simplification (left out on purpose).

| ID | Assumption | Type | Source | Risk or note |
| --- | --- | --- | --- | --- |
| A1 | Semester 1 holds CO1005, CO1023, MT1003, PH1003 (+ English 1 if needed) | R | University schedule | — |
| A2 | Prerequisites, corequisites, course levels, credit milestones | R | QD 285 Art. 2.1, 15.4, 24; QD 1260 Art. 1.2c | Level gate kept although QD 1260 abolishes it (reviewer decision) |
| A3 | Academic warning and withdrawal conditions | R | QD 285 Art. 37 | Simplified: non-credit conditions of year level omitted |
| A4 | Underload below 11 credits gives a warning, not a suspension | T | Team reading of QD 285 Art. 37.2 | **Shared with the planner**; records never contain the strict-reading states |
| A5 | Degree-completing final semester exempt from underload | T | Team assumption | **Shared with the planner** |
| A6 | Internship registered in semester 6, practice in the following summer | R/T | Official plan; QD 1260 opens it only in summer | Deviation from QD 1260 stated |
| A7 | English certificate converts English 1–4 to transfer credit; graduation requires it | R | Curriculum | Check in code that it blocks graduation (Part D) |
| A8 | No seat limits, sections or timetable clashes | X | — | Every legal course can always be registered |
| A9 | Agent registers every legal, still-needed course up to its load cap, ranked by chain length and level | B | Team design | Optimistic: real students register less |
| A10 | Agent knows its true fail risk | B | Team design | Unrealistic (Part D) |
| A11 | Recommended orders act as prerequisites for the agent; no SP course in semester 2 | B | Adjusted after comparing with own records | Own records shaped this rule, so they are not an independent check |
| A12 | Traits independent of each other (e.g. ability and preferred load) | B | Team design | Simplification |
| A13 | Score = ability − difficulty + noise, linear, clipped to 0–10 | S | Standard additive student–course model | — |
| A14 | A heavier semester does not lower grades | S | Team design | **Key flaw**: decides the cohort result (Part D) |
| A15 | Year effect β\_y = 0 at base | S | Team design | Decides the sign of the solver result (Part G) |
| A16 | No improvement retakes of passed courses | X | — | Your own records have some |
| A17 | Free electives are placeholder courses | X | — | — |
| A18 | One curriculum, one cohort | X | Scope | — |

All numeric parameters (score model, drop rates, load preferences) are listed with value, range and the word "assumption" in one table, which replaces the current traits and parameter tables.

## Part D. Design flaws and implementation changes

The most important flaw is in the score model, not the agent: grades do not depend on how heavy a semester is, so a dense solver plan can never be penalised. Changing the agent alone would not fix that.

### Score model

| ID | Flaw | Why it matters | Change | Effort |
| --- | --- | --- | --- | --- |
| D1 | No workload effect (A14) | "Same failure rate, 2 semesters earlier" follows from the model, not from the plans | Add a workload term (formula below) as a ranged parameter; vary it in Part G | Medium |
| D2 | "Study year" in the score is undefined (calendar year or credit-based year level) | The year effect means different things under each reading | Define it in one sentence | Low |
| D3 | Plans scored once, as first attempts; a failure never delays later courses | Underestimates the cost of tight plans whose prerequisite chains break | State as a limitation; a re-planning simulation is future work | Low (text) |

The score with a workload term, where L is the credits registered in that semester:

```latex
\mathit{score} = \operatorname{clip}_{[0,10]}\bigl(\mu + \alpha(\theta_s - b_c) + \beta_y (y-1) + \beta_r [a>1] - \beta_L \max(0,\, L - 18) + \varepsilon\bigr)
```

### Agent

| ID | Flaw | Why it matters | Change | Effort |
| --- | --- | --- | --- | --- |
| D4 | Agent knows its true fail risk (A10) | Drops are better targeted than any real student could manage | Use a perceived risk: true difficulty plus noise; or keep and state it | Low |
| D5 | Generator shares the planner's underload treatment (A4, A5) | Records never contain states the planner's policy would not produce, such as a suspension after underload | Add a generator switch for the strict reading, used only to produce extra coverage cases | Low–medium |
| D6 | English certificate may not block graduation (A7) | 25% "never" meet it, yet graduation is barely affected by the English parameters | Check in code; fix if graduation ignores it | Low |

### Evaluation and reporting

| ID | Flaw | Change | Effort |
| --- | --- | --- | --- |
| D7 | "Never used as input" overstates it: own records shaped two agent rules (A11) | Reword: "not used to fit parameters; used to adjust two agent rules" | Low |
| D8 | "Prior predictive check" compares with targets you chose, and the failed course-mean target was not acted on | Rename it "plausibility check"; adjust the course spread or drop the target | Low |
| D9 | Cohort table comes from the older objective order (S1 first) | Rerun with the current order (S11, S1, S2) | Medium |
| D10 | Test-set filter dropped 19 cases, all students without summers | Rebuild with the planner, or state the bias | Low–medium |
| D11 | Sign error in "What the results say" item 5 (l.1586); 0.19 vs 0.20 (l.1533); R² explanation blames course draws, which are fixed per pool | Correct, or remove with the global analysis (Part G) | Minutes |

## Part E. Verification and validation (Sargent)

Verification is already strong; validation can only be subjective, which Sargent accepts when no real-system data exists, provided the thesis says so and claims no more.

- **Verification:** did we build the model right? Does the code do what we specified?
- **Validation:** did we build the right model? Is it accurate enough for its purpose (Part A)?

| Sargent's category | Question for this generator | Method | Status |
| --- | --- | --- | --- |
| Data validity | Is the curriculum data correct: courses, credits, relations, official plan? | Step 0, `official_plan.py` | Done |
| Conceptual model validity (a) | Are the rules consistent with the regulations? | Assumption register with an article for every type-R row (Part C) | To write |
| Conceptual model validity (b) | Are the behaviour and score assumptions reasonable? | Stated in the register; judged by face validity | To write |
| Verification | Does the code implement the rules as specified? | 71 tests; validator on every registration; reruns give identical records; common random numbers checked | Done |
| Verification: extreme conditions | Does the model behave sensibly at the edges? | Very low ability: never graduates; very high ability: graduates in 7–8 main semesters; load cap 11: takes longer; no summer user ever studies in summer | To add (cheap) |
| Verification: traces | Can one student be followed step by step? | `synthetic.show 97`, the example student | Done |
| Operational validity (a) | Do the records cover every situation the planner must handle? | Coverage table (Part F) | To write |
| Operational validity (b) | How close are synthetic records to real ones? | Side-by-side description with your own records (below) | Partly done |
| Operational validity (c) | Do the records look plausible to people who know the program? | Face validity with 1–2 people (below) | To do |

### Comparison with your own records

With 3–4 records written by the authors themselves, this is a description, not a statistical test. Show, for each real record and for the synthetic pool: term loads, semester of first attempt for the required courses, number of main semesters and summers used. State plainly that the records are the authors' own and that they shaped two agent rules (A11).

### Face validity with 1–2 people

1. Prepare 3–4 real records and 6–8 synthetic ones in the same format, with names and IDs removed and the order shuffled.
2. Ask each reviewer, a lecturer if possible, to mark anything that looks implausible and say why.
3. Ask them to guess which records are real.
4. Optionally, show 3–5 solver plans and ask whether a student could follow them.
5. Report the comments and the guesses as qualitative evidence. Two reviewers cannot support a statistical claim.

### What moves out of validation

Parameter recovery shows that the score model could be fitted from transcripts if they existed. It does not show the model is realistic, so it moves to the appendix as a check of the fitting procedure, or is dropped.

### The statement of limits

Without real-system data, operational validity is judged subjectively, and Sargent notes that high confidence cannot then be obtained. The thesis should say this in one sentence and limit its claims to U1 and to conditional statements for U2.

## Part F. Coverage of planning situations

Coverage is the most direct evidence that the generator serves its purpose: the records must include every situation the planner is built to handle. Most situations are already covered; a few are covered only by the hand-made constraint and mode cases, and the thesis should say so.

| Situation the planner must handle | Covered by synthetic records? | Count or note | Otherwise covered by |
| --- | --- | --- | --- |
| Enrollment (no record yet) | Yes | 5 benchmark cases | — |
| Clean record, mid-degree | Yes | 14 benchmark cases | — |
| One failed attempt | Yes | 13 benchmark cases | — |
| Several failed attempts | Yes | 6 benchmark cases | — |
| Academic warning | Yes | 7 benchmark cases | — |
| Failed course still open | Yes | 17 benchmark cases | — |
| Skipped term stated | Yes | 6 benchmark cases | — |
| Summer opt-in vs none | Yes | 22 of 45 opted in | — |
| Early, middle, late progress | Yes | Test-set factor, pairwise covered | — |
| English transfer vs none | Yes | Test-set factor | — |
| Deadline, load limit, interests set | Yes | Test-set set factors | — |
| Infeasible request | Yes | 10 mutated test-set cases | Mode cases |
| Every declared major | Partly | Majors drawn uniformly; count per major not reported | Report the count |
| No declared major | No | Every synthetic student declares one | KHMT demo instance |
| Suspended semester | Rare | 10 suspensions in pool `main` | D5 strict-reading switch |
| Requested retake, improvement retake | No | Not generated (A16) | Constraint cases |
| Assumed failure, frozen term | No | Not in the benchmark | Constraint and mode cases |

In the thesis this table replaces the scattered counts in 5.4 and 5.8. The counts come from the current benchmark and test set; recount them if either is rebuilt.

## Part G. Revised sensitivity analysis

The sensitivity analysis shrinks from about four pages to one or two, and asks a single question: which assumptions we cannot check could change the comparison between solver plans and the official plan? Analyses that only describe the generator move to the appendix or are deleted.

### What stays, what goes

| Current part | Decision | Reason |
| --- | --- | --- |
| Seed variability (10 seeds) | Keep, one short paragraph or small table | Shows how much one pool varies between random draws |
| One parameter at a time (14 parameters × 6 outputs) | Appendix or delete | Describes the generator, not the planner |
| Global regression (Latin hypercube, SRC) | Appendix or delete | Describes the generator; its R² and yes/no-outcome issues invite questions with little benefit |
| Solver part | Replace with the grid below | The only part about the planner |

If the one-at-a-time table or the global regression stays in the appendix, fix the errors listed in D11.

### The new core: a two-assumption grid

Only two assumptions can change the solver-versus-official result: the year effect β\_y and the new workload effect β\_L (D1).

1. Fix the plans: the solver plans (after the rerun in D9) and the official plans for every student of the pool.
2. Re-score them in each cell of a 3 × 3 grid, β\_y ∈ {−0.3, 0, +0.3} and β\_L ∈ {0, 0.1, 0.2} points per credit above 18, with common random numbers. No new solver runs are needed; only the grading changes.
3. Compute the solver-minus-official difference in expected failed credits per cell, with a bootstrap interval over students.
4. Find the break-even β\_L at which the difference turns positive, for each β\_y.

The β\_L values are assumptions: at 0.2 points per credit, a 25-credit semester lowers every score by 1.4 points. The break-even is the useful result because it needs no true value: a reader can judge whether it is realistic.

### Result table (to fill)

| β\_y \\ β\_L | 0 | 0.1 | 0.2 | Break-even β\_L |
| --- | --- | --- | --- | --- |
| −0.3 (later years harder) |  |  |  |  |
| 0 |  |  |  |  |
| +0.3 (later years easier) |  |  |  |  |

With the formula used here, a negative β\_y means later years are harder. Keep this wording consistent everywhere; the current item 5 of "What the results say" has it reversed.

### Optional, low effort

Run the cohort comparison with both agent modes, plan-free and official-plan following, as a structural check: does the conclusion depend on how students behave?

### New outline of the sensitivity subsection

1. Question: which unverifiable assumptions could change the comparison?
2. Design: the β\_y × β\_L grid, re-scoring fixed plans with common random numbers.
3. Results: the grid table and the break-even values; seed variability in one sentence.
4. Limitations: the ranges are assumptions; plans are scored as first attempts, so failures never delay later courses (D3).

## Part H. New Section 4 outline and work checklist

The new Section 4 follows the order of this plan; details of the generator move to an appendix so the main text stays short.

### New outline

1. **4.1 Purpose and patterns** — purpose statement, the two uses, patterns P1–P5 (Part A)
2. **4.2 Model description** — short ODD summary: entities and state, order of events in a term, submodels (Part B)
3. **4.3 Assumptions** — the assumption register and the parameter table (Part C)
4. **4.4 Verification and validation** — Sargent's categories, comparison with own records, face validity (Part E)
5. **4.5 Coverage of planning situations** — the coverage table (Part F)
6. **4.6 Sensitivity of the cohort comparison** — the β\_y × β\_L grid (Part G)
7. **4.7 Limitations** — one paragraph, including Sargent's statement of limits
8. **Appendix** — full ODD description, example student, parameter recovery, and, if kept, the one-at-a-time and global analyses

### Work checklist, in order of effort

Text only (hours):

- [ ] Fix the sign error, the 0.19/0.20 mismatch and the R² sentence (D11)
- [ ] Reword "never used as input" (D7) and rename the prior predictive check (D8)
- [ ] Define "study year" in the score model (D2)
- [ ] Write the purpose statement and patterns (Part A)
- [ ] Write the assumption register with regulation articles (Part C)
- [ ] Write the coverage table, adding the count per major (Part F)
- [ ] State the limitations: no workload effect yet, first-attempt scoring, subjective validation (D3)

Code checks (a day):

- [ ] Confirm the order of events in a term against `simulate.py` (Part B)
- [ ] Check that the English certificate blocks graduation (D6)
- [ ] Add the extreme-condition tests (Part E)

Analyses (days):

- [ ] Add the workload term β\_L to the score model (D1)
- [ ] Rerun the cohort with the current objective order (D9)
- [ ] Re-score the plans on the β\_y × β\_L grid and report break-even values (Part G)
- [ ] Optional: perceived fail risk for the agent (D4), strict-reading switch (D5), test-set rebuild (D10)

People (a week, mostly waiting):

- [ ] Face validity: real and synthetic records to 1–2 reviewers (Part E)

### Sources

- Grimm, V. et al. (2020). [The ODD protocol for describing agent-based and other simulation models: a second update](https://jasss.soc.surrey.ac.uk/23/2/7.html). *JASSS* 23(2):7.
- Sargent, R. G. Verification and validation of simulation models. Winter Simulation Conference tutorial, updated in many editions; also *Journal of Simulation* 7(1), 2013.
- Glasserman, P. and Yao, D. D. (1992). Some guidelines and guarantees for common random numbers. *Management Science* 38(6). Cited for the common-random-numbers design, which needs no change.
