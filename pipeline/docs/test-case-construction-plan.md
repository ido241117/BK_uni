# Plan: building the test cases (manual and synthetic)

This plan produces the 80 students used in `minimal-comparison-plan.md`: 10 for development and 70 for testing (3 difficulty tiers × 20 feasible students, plus 10 infeasible students). It also produces a small set of hand-made cases for testing your checker and encodings.

Tags: **[paper]** = done in a cited paper; **[my judgement]** = my recommendation.

## The main idea

You do not need to categorise students by type. Two steps replace that:

1. **Describe each student by a few structural factors** (completed courses, failed courses, remaining terms, load limit, and so on), the way KnowPlan generated its 1,000 student profiles by varying "completed courses, transfer status, remaining horizon, workload capacity, risk tolerance, and academic interests" ([Cao et al. 2026](https://doi.org/10.48550/arXiv.2608.06530)). [paper]
2. **Let the solvers describe each instance**: feasible or not, optimal number of terms, solve time. Nobody judges difficulty by hand. [my judgement]

Your agent-based model (ABM) supplies realism (plausible transcripts with noise). The factor settings supply coverage, which the ABM alone cannot guarantee because rare situations stay rare. [my judgement]

---

## Part A: hand-made cases (for testing the tools, not the LLM)

Small enough for non-experts. Do this first.

### A1. Constraint unit cases (about 2 per documented constraint)

For each constraint in your documentation, build a tiny catalog (5–8 courses, 2–3 terms) with two plans:

- one plan that satisfies the constraint;
- one plan that breaks only that constraint.

Run each pair through:

- **the Python checker**, which must flag exactly the broken constraint;
- **the ASP and CP-SAT encodings**, which must accept the good plan as feasible (fix the plan as facts or assumptions) and reject the bad one.

Purpose: catch bugs in the checker and the encodings one constraint at a time, before any large run. This mirrors ConstraintBench's use of an independent verifier that "checks every constraint" ([Tso et al. 2026](https://doi.org/10.48550/arXiv.2602.22465)). The unit-case format is my addition. [paper + my judgement]

Effort: if you have 30 constraints, that is about 60 tiny cases. Keep each case as a small JSON file next to the constraint's documentation entry.

### A2. Anchor students (3–5)

Write a few realistic students by hand, based on the real student behaviours you already know (for example, a typical on-track third-year, or a student repeating a course). Use them to:

- check that the ABM produces records that look like these;
- serve as worked examples if you run the few-shot ablation.

They are not part of the scored test set. [my judgement]

---

## Part B: the synthetic pipeline (development and test sets)

### B1. Fix the scope

One program and one catalog year. [my judgement]

### B2. Choose the factors (keep to about 5)

| Factor | Example levels | Precedent |
|---|---|---|
| Progress (completed courses) | early / middle / late | KnowPlan "completed courses" |
| Failed or repeated courses | 0 / 1 / 2+ | My addition |
| Transfer credits | none / some | KnowPlan "transfer status" |
| Remaining terms available | generous / exact / short | KnowPlan "remaining horizon" |
| Load limit per term | part-time / normal / overload | KnowPlan "workload capacity" |
| Preferences (interests) | none / 1–2 stated | KnowPlan "academic interests" |

The difficulty tier variable (remaining required courses or remaining terms) comes from progress. Tiers by instance size follow NLCO ([Jiang et al. 2026](https://doi.org/10.48550/arXiv.2602.02188)), Li et al. (5 / 7 / 10 courses, [Li et al. 2024](https://doi.org/10.48550/arXiv.2412.09666)) and Natural Plan ([Zheng et al. 2024](https://doi.org/10.48550/arXiv.2406.04520)). TravelPlanner instead set tiers by the number of hard constraints per query ([Xie et al. 2024](https://doi.org/10.48550/arXiv.2402.01622)). [paper]

### B3. Sample factor combinations reproducibly

- **Fixed seed, no repeats.** Draw combinations from the full product of factor levels with a fixed random seed and without replacement. ConstraintBench drew its seeds this way, "deterministically via a seeded random number generator (seed=42) … with sampling without replacement". [paper]
- **Pairwise coverage (optional).** Choose the combinations within each tier so that every pair of factor levels appears at least once (pairwise coverage). For five factors with three levels this takes only about a dozen combinations, so a tier of 20 can contain it. Free tools such as Microsoft PICT generate these arrays. This is standard software-testing practice ([Nie & Leung 2011](https://doi.org/10.1145/1883612.1883618), not read in full), not something the LLM benchmarks did. [my judgement]

### B4. Turn each combination into a student record with the ABM

1. Run the ABM up to the student's stage to get a plausible transcript, keeping its noise.
2. Apply the factor settings: inject a failed course, add transfer credits, set the load limit and remaining terms, attach preferences.
3. Save the structured record. It is the single source for the ASP facts, the CP-SAT data and the LLM prompt, as in KnowPlan and NLCO. [paper]

This is the same pattern as NLCO, which built instances by sampling from realistic sources to preserve their characteristics, then adjusted size. [paper]

### B5. Solve and filter

- Solve every record with ASP and CP-SAT under the time limit you will use in the experiment.
- Keep a record only if both solvers:
  - agree it is feasible;
  - agree on the optimal objective;
  - prove optimality within the limit.

ConstraintBench discarded tasks where the solver "cannot prove optimality within the time limit", and NLCO used solvers to confirm that each sampled instance had a feasible solution. Requiring both of your solvers to agree is my addition. [paper + my judgement]

- Log every discard and its reason (infeasible, solvers disagree, timeout). A disagreement is an encoding bug to fix, not just a record to drop. [my judgement]

### B6. Make constraints bind

Randomly generated students often have so much slack that almost any plan works, which makes the test uninformative.

- TravelPlanner faced this with budgets. It "re-calibrate[d] each query's budget using the costs from corresponding human-annotated plans", replacing generous heuristic budgets to reduce the number of feasible plans. [paper]
- Your equivalent: for the "exact" and "short" levels of remaining terms, set the horizon from the solver's minimum number of terms (equal to it, or one more). Do the same for the load limit. [my judgement]

### B7. Record instance features

For each kept record, save:

- remaining required courses;
- solver minimum terms;
- solve time;
- optionally, the number of valid plans up to a cap (clingo can enumerate answer sets).

Use these to describe the test set and to analyse where the LLM fails. Do not use them to hand-pick instances. [my judgement]

### B8. Assign tiers and draw the sets

1. Bin kept records by remaining required courses into low, medium and high, choosing cut points so each bin has enough records.
2. Draw 20 per tier for testing and 10 more (spread across tiers) for development, so the two sets are disjoint.
3. Remove duplicates, as NLCO removed duplicate sets. [paper]

### B9. Infeasible students (10)

1. Take 10 feasible test-pool records not used elsewhere.
2. Apply one known mutation to each:
   - remove the only offering of a required course before the horizon ends;
   - set the load limit below what the remaining courses need;
   - shorten the horizon below the solver minimum.
3. Confirm with both solvers that no plan exists, and record which mutation caused it.

ConstraintBench and NLCO excluded infeasible instances, and ConstraintBench lists infeasibility-creating perturbations as future work. Including them follows the survey's true-negative-rate metric ([Wei et al. 2025](https://doi.org/10.48550/arXiv.2502.11221)). [paper + my judgement]

### B10. Human plausibility review

Check a stratified sample against your documentation with a short checklist ("could a real student at this school have this record?"):

- 4 per tier;
- all 10 infeasible students.

That is 22 records. TravelPlanner's authors reviewed every query and plan; KnowPlan independently double-labelled a stratified subsample. Fix the generator, not individual records, when you find a problem, then regenerate. [paper + my judgement]

### B11. Render the prompts by template

Fill one fixed prompt template from each record. Do not use an LLM to write scenario text: NLCO and ConstraintBench used LLMs to write scenarios, and NLCO then needed an LLM-based checker to confirm that the text still matched the problem, an extra step you can avoid. [paper + my judgement]

### B12. Freeze

- Save the generator code, the RNG seed, the solver versions and time limit, and the final 80 records with a version tag.
- After freezing, never change the test set in response to LLM results. Prompt work uses only the development set (see the comparison plan). [my judgement, following the dev/test separation in [Zhang et al. 2026](https://doi.org/10.48550/arXiv.2605.12896)]

---

## Part C: dataset description for the report

Report:

- a table of factor levels per tier;
- discard counts by reason;
- the distribution of solver minimum terms and solve times per tier;
- how the infeasible cases were made;
- the review result.

This makes the test set itself a documented contribution. [my judgement]

---

## Optional, if time remains

- **Metamorphic variants.** For 10 test students, make two variants each, one with course codes renamed and one with facts reordered. The correct answer is unchanged, so differences in the LLM's results measure its consistency. ConstraintBench plans similar "isomorphic" framing variants as future work; I have not seen published results for planning. [my judgement]

## Further directions (for the report)

- Generate test cases from more programs and catalog years.
- Grow the sets to the 30–50 per tier that tighter confidence intervals need.
- Use instance-space analysis on the recorded features to find gaps ([Smith-Miles & Muñoz 2023](https://doi.org/10.1145/3572895), not read in full).
- Have clingo generate students that hit a target feature profile.

## Rough effort (part-time, my estimate)

| Step | Effort |
|---|---|
| A1 constraint unit cases | 2–3 days, depends on number of constraints |
| A2 anchor students | Half a day |
| B1–B4 factors, sampling, ABM filling | 2–3 days |
| B5–B9 solving, filtering, tightness, tiers, infeasible cases | 2 days |
| B10–B12 review, templates, freeze | 1–2 days |

Most of this overlaps with week 1–2 of the comparison plan.
