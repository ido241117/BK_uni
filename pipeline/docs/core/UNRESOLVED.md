# Unresolved Items

Last reviewed: 2026-12-08.

This list contains only items that still need a decision, source evidence, or human review. Documentation errors with an already-established answer are excluded.

A resolved item is removed from this doc only when one behavior exists across every ASP engine, minimally changed CP-SAT, and evaluation, synthetic, profiling, and instance code—not documentation alone.

## Outstanding review and evidence

| ID | Open item | Required to close |
|---|---|---|
| V1 | **Hand cases.** K6 and K8/K8b/K8c/K8d await reviewer confirmation; H6 has no accepted/rejected hand or solve case (`FEATURES.md:259,264-267`; `CONSTRAINTS.md:39`). | Record the reviewer, decision, expected result, and supporting run for every case. |
| V2 | **Partial-record review.** All 22 plausibility verdicts and notes are blank in `../../evaluation/solver_vs_llm/frozen/review.md`; no LLM comparison has run. The review covers 12 usable test records although the full test split has 60 (`../latex/main.tex:1783-1786`). | Complete the human review, document the 12-of-60 sampling rationale or expand coverage, and report the LLM comparison separately if retained. |
| V3 | **Warning behavior.** The report still asks for confirmation that implementation emits its listed warnings (`../latex/main.tex:676-677`). | Check each warning against implementation output and record the evidence. |
| V4 | **Synthetic targets.** Resolved 2026-12-09 in code (restructuring plan D8): the targets and the pass/fail check are deleted; first-attempt scores are described beside the real records' scores (`synthetic.anchors`). `../latex/main.tex` still describes the old check (Phase 4). | Rewrite the main.tex paragraph in Phase 4. |
| V5 | **Academic support.** Related-work comparisons and simulation/sensitivity methods need stronger sources; the claim that 15–18 credits reflects real student preference has no supporting study (`../latex/main.tex:552,580-594,726,1346-1350,1475-1477`; `README.md:41-45`). | Add focused literature and methodological citations; support the preference claim or describe 15–18 only as a configurable heuristic. |

## Rerun gate

**Lifted by the user on 2026-12-17** for the runs outdated by the elective-surplus rule (cohort evaluation, `planner_edits`, `ablation`). The text below is the earlier decision.

Do **not** rerun the experiments yet: the broader function review comes first. Until then, frozen results remain historical measurements of their recorded code, data, and rule configuration—not evidence for current planner behavior.

After that review, rerun the affected comparisons and evaluations under a recorded current configuration, regenerate dependent report values and `../latex/NUMBERS.md`, and keep any superseded results clearly separated from the new run.
