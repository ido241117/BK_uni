"""Figures of the frozen test set (the numbers docs/latex/main.tex quotes).

    cd pipeline
    python -m evaluation.solver_vs_llm.report     # -> frozen/../results/report.md and stdout

Reads ``frozen/testset.json`` and, for the share of students without summers among the cut states,
the pool it was built from (``synthetic/data/<pool>/``, checked against the stored pool hash).
Nothing is solved.
"""
from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path

import numpy as np

from evaluation.solver_vs_llm.factors import LEVELS, _pairs, covers_all_pairs

HERE = Path(__file__).parent
FROZEN = HERE / "frozen" / "testset.json"
REPORT = HERE / "results" / "report.md"


def greedy_count(n: int, seed: int) -> int:
    """How many of the first combinations ``factors.combinations`` picks greedily for pairwise coverage."""
    from itertools import product
    names = sorted(LEVELS)
    full = [dict(zip(names, v)) for v in product(*(LEVELS[k] for k in names))]
    rest = [full[i] for i in np.random.default_rng(seed).permutation(len(full))]
    uncovered = set().union(*(_pairs(c) for c in full))
    k = 0
    while uncovered and k < n:
        best = max(range(len(rest)), key=lambda i: (len(_pairs(rest[i]) & uncovered), -i))
        uncovered -= _pairs(rest.pop(best))
        k += 1
    return k


def summer_users(pool: str, pool_hash: str) -> dict[int, bool]:
    from synthetic.run import DATA
    path = DATA / pool
    got = hashlib.sha256((path / "pool.json").read_bytes()).hexdigest()[:16]
    if got != pool_hash:
        raise SystemExit(f"pool {pool} has hash {got}, the test set was built from {pool_hash}")
    import pandas as pd
    st = pd.read_csv(path / "students.csv")
    return dict(zip(st.id, st.summer_opt_in))


def state_count_without_summers(pool: str, users: dict[int, bool]) -> tuple[int, int]:
    from evaluation.solver_vs_llm.build import state_pool
    from synthetic.curriculum import Curriculum
    from synthetic.run import DATA, load_pool, make_students, read_records
    cfg, n, seed = load_pool(DATA / pool)
    cur = Curriculum(cfg)
    _, sems, tx = read_records(DATA / pool)
    states = state_pool(cur, make_students(cfg, n, seed, cur), sems, tx)
    return len(states), int((~states.student.map(users)).sum())


def report() -> list[str]:
    if not FROZEN.exists():
        raise SystemExit(f"{FROZEN} does not exist (frozen data deleted 2026-12-09): "
                         "run python -m evaluation.solver_vs_llm.build first")
    d = json.loads(FROZEN.read_text(encoding="utf-8"))
    st, sm = d["settings"], d["summary"]
    users = summer_users(st["pool"], st["synthetic_config_sha256"])
    n_states, no_summer_states = state_count_without_summers(st["pool"], users)
    cases = d["cases"]
    test = [c for c in cases if c["split"] == "test"]
    reasons: dict[str, int] = {}
    for x in d["discarded"]:
        reasons[x["reason"]] = reasons.get(x["reason"], 0) + 1
    unproven = [c for c in cases if any(c["result"][k]["status"] != "OPTIMAL" for k in ("cpsat", "opt"))]
    tiers = sorted({c["tier"] for c in cases}, key=["low", "medium", "high"].index)
    rem = {t: [c["features"]["remaining_required"] for c in cases if c["tier"] == t] for t in tiers}
    L = ["# Test set of partial records: figures", "",
         f"Written by `python -m evaluation.solver_vs_llm.report` from `frozen/testset.json` (built "
         f"{st['built']}) and pool `{st['pool']}` (hash {st['synthetic_config_sha256']}, checked). Do not edit by hand.", "",
         f"- Cut states of the pool: {sm['states']} (recomputed: {n_states}).",
         f"- Combinations: {sm['combinations']}; the first {greedy_count(st['n_combos'], st['seed'])} chosen greedily "
         "for pairwise coverage.",
         f"- Kept {sm['kept']}, discarded {sm['discarded']}: " + "; ".join(f"{r}: {k}" for r, k in reasons.items()) + ".",
         f"- Kept cases not proven by both solvers: {len(unproven)}; the solver that did not prove: "
         + ", ".join(f"{k} {v}" for k, v in _count(
             "CP-SAT" if x["result"]["cpsat"]["status"] != "OPTIMAL" else "optimized ASP" for x in unproven).items())
         + f"; reference proven optimal in {sum(x['features']['proven'] for x in unproven)}; "
         f"students without summers among them: {sum(not users[x['state']['student']] for x in unproven)}.",
         f"- Split: test {sm['split']['test']}, development {sm['split']['dev']}, infeasible {sm['split']['infeasible']}; "
         "test cases per tier: " + ", ".join(f"{t} {sum(c['tier'] == t for c in test)}" for t in tiers) + ".",
         f"- The test cases cover every pair of factor levels: {covers_all_pairs([c['factors'] for c in test])}.",
         "- Remaining required courses per tier (test and development cases): "
         + ", ".join(f"{t} {min(v)}-{max(v)}" for t, v in rem.items())
         + f"; tier cuts {st['tier_cuts_remaining_required']}.",
         f"- CP-SAT seconds over the test and development cases: max {max(c['features']['seconds_cpsat'] for c in cases):.1f}.",
         "- Optimized ASP seconds per tier, median (max): "
         + ", ".join(f"{t} {statistics.median(c['features']['seconds_opt'] for c in cases if c['tier'] == t):.2f} "
                     f"({max(c['features']['seconds_opt'] for c in cases if c['tier'] == t):.1f})" for t in tiers) + ".",
         f"- Prompt length: median {statistics.median(len(c['prompt']) for c in cases):.0f} characters "
         f"(min {min(len(c['prompt']) for c in cases)}, max {max(len(c['prompt']) for c in cases)}).",
         f"- Students without summers: {100 * no_summer_states / n_states:.0f}% of the cut states, "
         f"{100 * sum(not users[c['state']['student']] for c in cases) / len(cases):.0f}% of the {len(cases)} "
         "test and development cases.",
         f"- Records in the review sheet (`frozen/review.md`): {_review_rows()}."]
    return L


def _count(it) -> dict:
    out: dict = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return out


def _review_rows() -> int:
    text = (HERE / "frozen" / "review.md").read_text(encoding="utf-8")
    return sum(1 for line in text.splitlines() if line.startswith("| s"))


def main() -> None:
    L = report()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
