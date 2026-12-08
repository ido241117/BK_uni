"""Describe benchmark instances: open elective candidates and the S2 lower bounds of the optimized encoding.

    cd pipeline
    python -m evaluation.benchmark.describe              # the realistic tier R2-R3
    python -m evaluation.benchmark.describe R2-khmt      # one instance

First the frozen benchmark file (synthetic.json): candidates kept and discarded, and the mix of the
chosen synthetic cases. Then, per instance,

it grounds ``evaluation/asp_speed_study/versions/optimized.lp`` on the study input (no solving) and reads:
  candidates   plannable courses that belong to an elective group (``plannable/1``, ``in_group/2``, ``elective/1``)
  lb_total     the implied credit bound of the legacy encoding: total credits minus the record's credits
  lb_groups    open compulsory credits plus each elective group's need (Lemma lb of docs/latex/main.tex)
  lb           the S2 lower bound LB = max(lb_groups, lb_total) plus requested retakes
"""
from __future__ import annotations

import sys

import clingo

from evaluation.asp_speed_study.engines import study_input, variant_sources
from evaluation.benchmark.realistic import benchmark


def describe(name: str, fx: dict, sc: dict) -> dict:
    facts, ctx = study_input(fx, sc)
    ctl = clingo.Control(["--warn=none", f"-c t={ctx['t']}", f"-c horizon={ctx['n']}"])
    for src, text in variant_sources("opt")[1]:
        ctl.add("base", [], facts if src == "@facts" else text)
    ctl.ground([("base", [])])

    def ints(sig: str) -> list[int]:
        return [a.symbol.arguments[0].number for a in ctl.symbolic_atoms.by_signature(sig, 1)]

    def names(sig: str, arity: int) -> list[tuple]:
        return [tuple(str(x).strip('"') for x in a.symbol.arguments) for a in ctl.symbolic_atoms.by_signature(sig, arity)]

    elective = {g for (g,) in names("elective", 1)}
    in_elective = {c for g, c in names("in_group", 2) if g in elective}
    plannable = {c for (c,) in names("plannable", 1)}
    return {"instance": name, "candidates": len(plannable & in_elective),
            "lb_total": max(ints("lb_total"), default=None), "lb_groups": max(ints("lb_groups"), default=None),
            "lb": max(ints("lb"), default=None)}


def frozen_summary() -> list[str]:
    import json
    from collections import Counter
    from pathlib import Path
    d = json.loads((Path(__file__).parent / "synthetic.json").read_text(encoding="utf-8"))
    cs = list(d["cases"].values())
    st = d["settings"]
    return [f"Frozen benchmark (synthetic.json, built {st['built']}, pool {st['pool_n']} students seed {st['pool_seed']}, "
            f"{st['candidates_per_k']} candidates per k): pool outcomes {d['pool']}; kept "
            f"{len(cs) + d['kept_not_chosen']} candidates ({len(cs)} chosen, {d['kept_not_chosen']} not chosen), "
            f"discarded {len(d['discarded'])}.",
            "Chosen synthetic cases: " + ", ".join(f"{k} {v}" for k, v in Counter(c["record_type"] for c in cs).most_common())
            + f"; at enrollment (k = 0) {sum(c['k'] == 0 for c in cs)}; a failed course still open "
            f"{sum(bool(c['failed']) for c in cs)}; a skipped term stated {sum(bool(c['skip']) for c in cs)}; summer opt-in "
            f"{sum(c['student_traits']['summer_opt_in'] for c in cs)}; per k: "
            + ", ".join(f"{k} {v}" for k, v in sorted(Counter(c["k"] for c in cs).items())) + ".", ""]


def main(argv=None) -> None:
    want = (argv if argv is not None else sys.argv[1:]) or None
    for line in frozen_summary():
        print(line)
    b = benchmark()
    rows = [describe(n, *b[n]) for n in sorted(b) if (n in want if want else n.startswith("R"))]
    print("| Instance | Open elective candidates | lb_total | lb_groups | LB |")
    print("|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['instance']} | {r['candidates']} | {r['lb_total']} | {r['lb_groups']} | {r['lb']} |")


if __name__ == "__main__":
    main()
