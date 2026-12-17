"""Score the LLM answers of the Colab run against the frozen test set, with no model call.

    cd pipeline
    python -m evaluation.solver_vs_llm.score_llm results/llm/heldout.jsonl     # paths under evaluation/solver_vs_llm/
    -> results/llm/<name>.score.json and <name>.score.md

Every answer goes through the solver itself (``planner.solvers.llm.adapter.solve`` with a replay
transport, so the prompt is re-rendered and must hash to the one the model saw), then is judged again
here: the validator on the candidate, and (S11, S1, S2) recomputed by ``planner.model.report.objective``,
never taken from the model. Labels (``docs/llm-solver-construction-plan.md`` 9.4):

- ``valid``: the candidate passes the validator; ``reference_optimal``: valid and its vector equals the
  frozen reference vector; ``diff``: component-wise difference to the reference, and the first goal that differs;
- infeasible cases: ``correct_claim`` when the model claims no plan;
- alarms (stop and look, never counted as success): a valid plan on a case both solvers proved
  infeasible; a vector better than a proven reference; a prompt hash that does not match.

Rates carry 95% Wilson intervals. The primary analysis is replicate 0 (60 feasible + 10 infeasible);
the repeats (replicates 0-2 of the 30-case subset; the local CPU run has 0-1) are reported apart, over
the cases that have the most replicates present.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from evaluation.constraint_cases.case_input import RULE_PATTERNS
from evaluation.goals import study_goals
from evaluation.solver_vs_llm.llm_trials import repeat_subset
from evaluation.solver_vs_llm.restore import load_cases
from evaluation.validate import validate_plan
from planner.model.normalize import normalize
from planner.model.report import objective
from planner.solvers.llm.adapter import PROMPT_VERSION, solve
from planner.solvers.llm.prompt import render
from planner.solvers.llm.transport import Completion, prompt_sha256

HERE = Path(__file__).parent
GOALS = ("S11", "S1", "S2")
EXTRA_PATTERNS = {"unknown_code": r"^unknown (course|term) |ma mon khong ton tai"}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def category(message: str) -> str:
    for name, pat in {**EXTRA_PATTERNS, **RULE_PATTERNS}.items():
        if re.search(pat, message):
            return name
    return "uncategorized"


class _Replay:
    def __init__(self, completion: Completion):
        self.completion = completion

    def complete(self, prompt, seed):
        return self.completion


def read_records(paths) -> dict[str, dict]:
    """trial_id -> the first record with an answer (transport failures are retried, so skipped)."""
    out: dict[str, dict] = {}
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            r = json.loads(line) if line.strip() else {}
            if "completion" in r and not r["completion"].get("error") and r["trial_id"] not in out:
                out[r["trial_id"]] = r
    return out


def score_trial(case, rec: dict) -> dict:
    fx, sc = case.fixture, case.scenario
    alarms = []
    version = rec.get("prompt_version") or PROMPT_VERSION
    try:
        expected_hash = prompt_sha256(render(fx, sc, version))
    except ValueError:
        expected_hash = None
    if expected_hash != rec["prompt_sha256"]:
        alarms.append("prompt hash differs from the re-rendered prompt")
    with study_goals():
        r = solve(fx, sc, _Replay(Completion(**rec["completion"])), rec["seed"])
        d = r["solver_details"]
        row = {"trial_id": rec["trial_id"], "case_id": case.id, "split": case.split, "tier": case.tier,
               "summer_user": case.summer_user, "replicate": rec["replicate"], "outcome": d["outcome"],
               "completion_tokens": rec["completion"].get("completion_tokens"),
               "seconds": rec["completion"].get("seconds"), "reason": d.get("reason"),
               "violations": [], "categories": []}
        cand = d.get("candidate")
        if cand is not None:                       # judged again, not copied from the adapter
            violations = validate_plan(fx, sc, cand) or d["violations"]
            row["violations"] = violations
            row["categories"] = sorted({category(v) for v in violations})
        row["valid"] = d["outcome"] == "valid_plan"
        if row["valid"]:
            plan = {c: s["semester_code"] for s in cand for c in s["courses"]}
            row["value"] = list(objective(normalize(fx, sc), sc, plan))
            if len(row["value"]) != len(GOALS):
                alarms.append(f"objective has {len(row['value'])} components")
    ref = case.reference
    if case.split == "infeasible":
        row["correct_claim"] = d["outcome"] == "infeasible_claim"
        if row["valid"]:
            alarms.append("valid plan on a case both solvers proved infeasible")
    else:
        rv = ref[ref["reference"]]["value"]
        row["reference"] = rv
        row["false_claim"] = d["outcome"] == "infeasible_claim"
        row["reference_optimal"] = row["valid"] and row["value"] == rv
        if row["valid"]:
            row["diff"] = [a - b for a, b in zip(row["value"], rv)]
            first = next((g for g, x in zip(GOALS, row["diff"]) if x != 0), None)
            row["first_diff"] = first
            if ref.get("proven") and tuple(row["value"]) < tuple(rv):
                alarms.append("better than a proven reference")
    row["alarms"] = alarms
    return row


def rates(rows: list[dict]) -> dict:
    n = len(rows)

    def rate(key_fn):
        k = sum(1 for r in rows if key_fn(r))
        lo, hi = wilson(k, n)
        return {"k": k, "n": n, "rate": k / n if n else math.nan, "ci95": [lo, hi]}
    out = {"completed": rate(lambda r: r["outcome"] not in ("token_limit", "transport_error")),
           "parsed": rate(lambda r: r["outcome"] not in ("token_limit", "transport_error", "parse_error")),
           "schema_ok": rate(lambda r: r["outcome"] in ("valid_plan", "invalid_plan", "infeasible_claim")),
           "valid": rate(lambda r: r["valid"])}
    if rows and rows[0]["split"] == "infeasible":
        out["correct_claim"] = rate(lambda r: r["correct_claim"])
    else:
        out["reference_optimal"] = rate(lambda r: r.get("reference_optimal"))
        out["false_claim"] = rate(lambda r: r.get("false_claim"))
    return out


def summarize(rows: list[dict], cases) -> dict:
    primary = [r for r in rows if r["replicate"] == 0 and r["split"] in ("test", "infeasible")]
    feas = [r for r in primary if r["split"] == "test"]
    inf = [r for r in primary if r["split"] == "infeasible"]
    subset = set(repeat_subset(cases))
    rep = [r for r in rows if r["case_id"] in subset and r["split"] == "test"]
    by_case = defaultdict(list)
    for r in rep:
        by_case[r["case_id"]].append(r)
    n_rep = max((len(rs) for rs in by_case.values()), default=0)
    full = {c: rs for c, rs in by_case.items() if len(rs) == n_rep and n_rep >= 2}
    cats = defaultdict(int)
    for r in primary:
        for c in r["categories"]:
            cats[c] += 1
    tokens = sorted(r["completion_tokens"] for r in rows if r["completion_tokens"] is not None)
    secs = sorted(r["seconds"] for r in rows if r["seconds"] is not None)
    med = lambda xs: xs[len(xs) // 2] if xs else None  # noqa: E731
    return {
        "trials": len(rows), "alarms": [(r["trial_id"], a) for r in rows for a in r["alarms"]],
        "primary_feasible": rates(feas),
        "by_tier": {t: rates([r for r in feas if r["tier"] == t]) for t in ("low", "medium", "high")},
        "by_summer_use": {str(s): rates([r for r in feas if r["summer_user"] == s]) for s in (True, False)},
        "infeasible": rates(inf),
        "first_diff": {g: sum(1 for r in feas if r.get("first_diff") == g) for g in GOALS},
        "violation_categories_primary": dict(sorted(cats.items(), key=lambda kv: -kv[1])),
        "repeats": {"samples_per_case": n_rep, "cases": len(full),
                    "valid_mean": (sum(r["valid"] for rs in full.values() for r in rs) / (n_rep * len(full))) if full else None,
                    "valid_any": sum(any(r["valid"] for r in rs) for rs in full.values()),
                    "valid_all": sum(all(r["valid"] for r in rs) for rs in full.values()),
                    "ref_opt_any": sum(any(r["reference_optimal"] for r in rs) for rs in full.values()),
                    "ref_opt_all": sum(all(r["reference_optimal"] for r in rs) for rs in full.values())},
        "completion_tokens_median": med(tokens), "seconds_median": med(secs),
        "seconds_total": round(sum(secs), 1) if secs else None,
    }


def markdown(s: dict, rows: list[dict]) -> str:
    def line(name, rs):
        cells = []
        for key in ("completed", "parsed", "valid", "reference_optimal", "correct_claim", "false_claim"):
            if key in rs:
                x = rs[key]
                cells.append(f"{key} {x['k']}/{x['n']} [{x['ci95'][0]:.2f}, {x['ci95'][1]:.2f}]")
        return f"| {name} | " + "; ".join(cells) + " |"
    out = ["| Group | Rates (k/n [95% Wilson]) |", "|---|---|", line("feasible, primary", s["primary_feasible"])]
    out += [line(f"tier {t}", r) for t, r in s["by_tier"].items()]
    out += [line(f"summer user {u}", r) for u, r in s["by_summer_use"].items()]
    out += [line("infeasible", s["infeasible"])]
    out += ["", f"Trials scored: {s['trials']}. Alarms: {len(s['alarms'])}.",
            f"First goal that differs (valid, not reference-optimal): {s['first_diff']}.",
            f"Violation categories (primary): {s['violation_categories_primary']}.",
            f"Repeats: {s['repeats']}.",
            f"Median completion tokens {s['completion_tokens_median']}, median seconds {s['seconds_median']}, "
            f"total seconds {s['seconds_total']}."]
    out += ["", "| Trial | Split | Tier | Summer | Outcome | Tokens | Seconds | Violations | Categories | Claim reason |",
            "|---|---|---|---|---|---:|---:|---:|---|---|"]
    out += [f"| {r['trial_id']} | {r['split']} | {r['tier']} | {r['summer_user']} | {r['outcome']} | "
            f"{r['completion_tokens']} | {r['seconds']} | {len(r['violations'])} | {', '.join(r['categories'])} | "
            f"{(r.get('reason') or '').replace('|', '/')} |" for r in rows]
    return "\n".join(out) + "\n"


def score(paths) -> tuple[list[dict], dict]:
    cases = load_cases()
    by_id = {c.id: c for c in cases}
    recs = read_records(paths)
    rows = [score_trial(by_id[r["case_id"]], r) for r in recs.values()]
    return rows, summarize(rows, cases)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+", type=Path, help="results JSONL, relative to evaluation/solver_vs_llm/")
    a = ap.parse_args(argv)
    paths = [p if p.is_absolute() else HERE / p for p in a.results]
    rows, summary = score(paths)
    stem = paths[0].with_suffix("")
    stem.with_suffix(".score.json").write_text(json.dumps({"summary": summary, "trials": rows}, indent=1),
                                               encoding="utf-8")
    md = markdown(summary, rows)
    stem.with_suffix(".score.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
