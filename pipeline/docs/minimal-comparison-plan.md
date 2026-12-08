# Plan: a first ASP vs CP-SAT vs LLM comparison on free hardware

**Goal.** Produce one honest, reportable comparison of your ASP planner, your CP-SAT planner and one small open-weight LLM on the same synthetic students, and set up the directions you propose as further work. The aim is a sound protocol, not a strong LLM result.

**Research question.** On synthetic students from one program, how often does a small open-weight LLM given only the rule documentation produce a feasible and optimal multi-term plan, compared with exact ASP and CP-SAT planners, and how does this change as the student's remaining workload grows?

Tags: **[paper]** = done or found in a cited paper; **[my judgement]** = my recommendation; **[calc]** = a number I computed.

---

## 0. Hardware and model

### Where to run

| Option | What it gives | Use it for |
|---|---|---|
| Your 8 GB GPU | A 9B model at Q4 leaves roughly 8K tokens of context ([setup guide](https://insiderllm.com/guides/qwen-3-5-9b-setup-guide/)) | Development and the pilot only; too little room for a long prompt plus a reasoning trace |
| Colab free T4 | ~15 GB usable VRAM, sessions up to ~12 h, not guaranteed, files in `/content` lost at session end ([Colab FAQ](https://research.google.com/colaboratory/faq.html); [McCormick 2024](https://mccormickml.com/2024/04/23/colab-gpus-features-and-pricing/)) | Main LLM runs; save every output to Google Drive as you go |
| Kaggle (alternative) | About 30 GPU-hours/week, up to 12 h per session, 2×T4 ([AIMultiple](https://aimultiple.com/free-cloud-gpu)) | A backup if Colab is unavailable |

ASP (clingo) and CP-SAT need no GPU; run them on any laptop.

### Model: Qwen3-8B, 4-bit (Q4_K_M GGUF), thinking mode on

**Why this model:**

- It has a thinking mode, Apache-2.0 licence, and 32K native context ([model card](https://huggingface.co/Qwen/Qwen3-8B); [Yang et al. 2025](https://doi.org/10.48550/arXiv.2505.09388), not read in full).
- Reasoning variants beat chat variants in direct combinatorial solving ([Jiang et al. 2026](https://doi.org/10.48550/arXiv.2602.02188), NLCO). [paper]
- It is one of the open models studied in "The Format Tax" ([Lee et al. 2026](https://doi.org/10.48550/arXiv.2604.03616)), so you know its weak spot: qwen3-8b had the largest accuracy loss when asked for structured output (−9.9 pp on average), and thinking or two-step formatting recovered most of it. [paper]
- Its family is in published combinatorial benchmarks: Qwen3-14B reached 70.4% feasibility on NLCO's small tier and 48.9% on its large tier, which gives a reference point. [paper]

**Settings, from the model card:**

- Temperature 0.6, top-p 0.95, top-k 20, min-p 0.
- No greedy decoding. This overrides the temperature-0, single-run practice of ConstraintBench and NLCO, which used other models.
- Run with llama.cpp or Ollama.
- Record the exact model file, quantisation, engine version and settings.

**Not chosen for the core:** newer small models such as Qwen 3.5 9B exist, but the papers above did not evaluate them. Swapping in a newer model is a further direction (section 8). [my judgement]

---

## 1. Instances (synthetic, from your agent-based model)

### Scope

One program and one catalog year. [my judgement]

### Test set (200 students; fallback 70)

- **Three difficulty tiers × 60 feasible students** (fallback: 20 per tier if the pilot shows runs are too slow). The tiers are set by one variable, remaining required courses or remaining terms (for example low / medium / high). Three tiers along one size variable follow TravelPlanner, NLCO, Li et al. and Natural Plan ([Xie et al. 2024](https://doi.org/10.48550/arXiv.2402.01622); [Jiang et al. 2026](https://doi.org/10.48550/arXiv.2602.02188); [Li et al. 2024](https://doi.org/10.48550/arXiv.2412.09666); [Zheng et al. 2024](https://doi.org/10.48550/arXiv.2406.04520)). [paper]
- **20 infeasible students** (fallback 10), made by removing a needed offering or tightening a limit, with the solvers confirming that no plan exists. Scored with true- and false-negative rates as in your survey ([Wei et al. 2025](https://doi.org/10.48550/arXiv.2502.11221)). The combinatorial-optimisation benchmarks excluded infeasible instances, so including them is my addition.

### Development set (10 different students)

Use these only to write the prompt and fix settings; never report them. A separate development set is what the radiotherapy study used for its prompt work ([Zhang et al. 2026](https://doi.org/10.48550/arXiv.2605.12896)). [paper]

### One record per student

Keep a structured record (transcript, remaining requirements, offerings, load limits, preferences). Generate the ASP facts, the CP-SAT data and the LLM prompt from it by script, and score against it ([Cao et al. 2026](https://doi.org/10.48550/arXiv.2608.06530), KnowPlan; NLCO; [Tso et al. 2026](https://doi.org/10.48550/arXiv.2602.22465), ConstraintBench). [paper]

### Why 20 per tier [calc]

At 60 instances per tier the 95% interval on a feasibility rate is about ±8 to ±12 percentage points (±14 to ±20 at the 20-instance fallback). That is wide, but enough for the large differences previous studies found. ConstraintBench judged 20 per domain "sufficient to identify the large effects … but insufficient for fine-grained analysis". [paper]

---

## 2. Solvers (ASP and CP-SAT)

- Run each once per instance with a fixed time limit (for example 60 s, the limit KnowPlan used). Record solve time, objective value and whether optimality was proven. A run that does not finish with a proven answer counts as a failure (KnowPlan rule). [paper]
- If your objective has several ordered parts (for example terms first, then load), record each part (KnowPlan's lexicographic objectives). [paper]
- Record solver versions, seeds and thread counts. [my judgement]
- **Cross-check:** ASP and CP-SAT must agree on feasibility and on the optimal objective for every instance; investigate any disagreement before running the LLM. [my judgement; no paper here did this]

---

## 3. Checker (Python, independent of both solvers)

Write it from your constraint documentation, not by translating the ASP code, so an encoding bug cannot hide (KnowPlan's argument). [paper]

Steps, following ConstraintBench's verifier: [paper]

1. Parse the final JSON. A parse failure means infeasible; unknown course codes or terms are flagged.
2. Run one function per hard constraint, each returning pass/fail and a short message.
3. Recompute the objective from the plan; never use the LLM's own number.
4. Compute the gap to the solver optimum.

Test the checker before use: every solver plan must pass, and about 20 hand-broken plans must each fail the intended constraint. [my judgement]

---

## 4. The LLM prompt

### Contents

- **Rules:** your constraint documentation, as a numbered plain-language list. No ASP or CP-SAT code; direct-solution benchmarks never give the model the solver's model (NLCO, ConstraintBench). [paper]
- **Data:** the student's transcript and the course offerings as compact tables or JSON with stable course codes. [my judgement; evidence on input format is thin, see [He et al. 2024](https://doi.org/10.48550/arXiv.2411.10541)]
- **Identifiers:** instruct the model to use the exact course codes and invent none. NLCO's prompts include such a line; ConstraintBench found made-up identifiers to be a major failure mode. [paper]
- **Objective:** state it in plain words, in the same order of priority as the solvers.
- **Output:** let the model reason freely (thinking mode), then end with one JSON block, for example `{"plan": {"2027-1": ["CS201", ...], ...}, "infeasible": false}`. Reasoning before formatting avoids most of the format loss ([Tam et al. 2024](https://doi.org/10.18653/v1/2024.emnlp-industry.91); [Lee et al. 2026](https://doi.org/10.48550/arXiv.2604.03616)); NLCO asked for reasoning then JSON. [paper]
- **Infeasible cases:** tell the model to set `"infeasible": true` if no plan can satisfy all rules.
- **No constrained decoding** in the core run, so invalid course codes stay measurable. Constrained decoding is a further direction ([Nguyen et al. 2026](https://doi.org/10.48550/arXiv.2610.35328)). [my judgement]

### Freeze the prompt

Develop it on the 10 development students only, then freeze it. Record roughly how many hours went into it. LLM benchmarks usually use a fixed prompt; comparing tuned with untuned methods is considered unfair in optimisation benchmarking ([Bartz-Beielstein et al. 2020](https://doi.org/10.48550/arXiv.2007.03488), §7.5). [paper]

---

## 5. Running the LLM

- **Zero-shot, one run per instance on all 200, plus two extra runs on a fixed subset of 30** at the model-card settings: about 260 runs, close to the 210 runs of the original 70 × 3 design. More students buy more precision than more runs per student; the repeats on the subset still estimate run-to-run variation, which matters because greedy decoding is ruled out. [my judgement]
- **Output limit:** set 16K new tokens and count truncated outputs separately. Token exhaustion caused 18 of ConstraintBench's 22 errors, and in NLCO 12.6% of failures were instances left unsolved under the token limit. [paper]
- **Pilot first:** 5 development students × 1 run. Measure tokens and minutes per run, then compute the total time: about 260 runs × minutes per run. If it does not fit, fall back to 20 students per tier plus 10 infeasible, and say so in the report. Do not guess the speed; measure it on the T4. [my judgement]

---

## 6. Optional ablation: zero-shot vs few-shot vs "varied" examples

Run only if time remains after the core.

### What the evidence says [paper]

- Natural Plan used 5 worked examples as its default ([Zheng et al. 2024](https://doi.org/10.48550/arXiv.2406.04520)).
- Easy-to-hard examples (easier than the test task) generally beat hard-to-easy ones, though GPT-4 and Gemini 1.5 Flash reversed this on the harder settings.
- Adding many examples helped only a long-context model: Gemini 1.5 Pro went from 2.7% (1 shot) to 39.9% (800 shots) on Trip Planning, while GPT-4 and Gemini 1.5 Flash peaked at 20 shots and then declined.
- These results are for large API models, not 8B models. TravelPlanner, ConstraintBench and NLCO all evaluated without examples.

### Design [my judgement]

- Medium tier only (20 students × 3 runs).
- 0-shot vs 2-shot, where each example is a different, easier student solved by your solver.
- Each example costs several thousand tokens of the 32K context, which is why it is limited to 2.
- This is a secondary result. The main result is solver vs LLM.

---

## 7. Metrics and analysis

| Metric | Definition | Source |
|---|---|---|
| Parse rate | Share of runs with a parseable final JSON | ConstraintBench; NLCO; survey |
| Feasibility | Zero hard-constraint violations; no partial credit | ConstraintBench; NLCO; TravelPlanner; KnowPlan |
| Micro / macro pass rate | Share of individual checks passed; share of plans passing every constraint of a category | TravelPlanner |
| Per-constraint failures | Count of each violated constraint | ConstraintBench; NLCO |
| Optimal rate | Feasible and within 0.1% of the solver optimum (also report 1% and 5%) | ConstraintBench |
| Optimality gap | (f − f*)/\|f*\| over feasible plans | ConstraintBench; NLCO |
| Infeasibility detection | Correctly reports "infeasible" (TNR); wrongly reports it on a feasible student (FNR) | Survey (Wei et al. 2025) |
| Cost | Output tokens and minutes per run; solver seconds | NLCO; KnowPlan |

### How to report

- Use all instances as the denominator. [paper]
- For the LLM, give the mean feasibility over the 3 runs, plus "feasible in at least 1 of 3" and "feasible in all 3". [my judgement]
- Give 95% Wilson intervals per tier. [my judgement]
- Use paired per-instance tests (McNemar on the LLM's majority-of-3 outcome vs each solver), as in Lee et al. 2026. [paper]
- **Caveat [calc]:** if the solvers are feasible on every instance, McNemar becomes significant only once the LLM fails at least 6 instances. With 60 instances per tier, power is about 0.99 when the LLM is 80% feasible and about 0.56 when it is 90% feasible; with the 20-instance fallback it drops to about 0.6 at 70% and 0.2 at 80%. Lead with the intervals, not the p-values.

### Framing

Present the results as "Qwen3-8B (Q4) under this protocol", not "LLMs". [my judgement]

---

## 8. What to propose as further work

Each item builds on the core setup:

1. **Larger or newer models** on paid or shared GPUs, to see how much of the gap is model size. NLCO found smaller models much weaker.
2. **LLM proposes, ASP checks:** your ASP checker returns violations to the model for up to N rounds (LLM-Modulo). On TravelPlanner and Natural Plan this raised GPT-4o from 8.3% to 23.9% and from 56.1% to 83.3% ([Gundawar et al. 2024](https://doi.org/10.48550/arXiv.2411.14484)).
3. **LLM writes the ASP or MiniZinc model** from the documentation, then the solver plans ([Ishay et al. 2023](https://doi.org/10.24963/kr.2023/37), not read in full; [Michailidis et al. 2025](https://doi.org/10.3233/faia250890), not read in full). NLCO found that asking for solver code instead of direct answers raised accuracy substantially.
4. **Constrained decoding** of the final JSON to valid course codes ([Nguyen et al. 2026](https://doi.org/10.48550/arXiv.2610.35328)).
5. **Broader test design:** covering arrays over student factors, solver-computed instance features, and metamorphic variants such as renamed courses or reordered facts (my earlier proposal; sources not read in full).
6. **Human or advisor ratings** of how well plans meet free-text preferences, kept separate from hard-constraint scores (survey on when human evaluation is needed).

---

## Rough schedule (part-time, my estimate)

| Week | Work |
|---|---|
| 1 | Record format, instance generator, run ASP and CP-SAT, cross-check |
| 2 | Checker plus its tests; prompt on the development set; pilot on the T4; freeze |
| 3 | 210 LLM runs across Colab sessions, saving to Drive |
| 4 | Metrics, tables, write-up; ablation if time allows |

## Deliverables

- One results table: planner × tier × metric.
- One per-constraint failure table for the LLM.
- One figure: feasibility with 95% intervals by tier for all three planners.
- A short protocol section listing the model file, settings, prompt-development hours, solver time limit and versions.
