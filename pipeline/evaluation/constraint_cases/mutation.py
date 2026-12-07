"""Mutation check: do the constraint cases catch broken encodings?

    python -m evaluation.constraint_cases.mutation      # -> results/mutation.md (~10 min)

Each mutant is the new encoding (evaluation/asp_speed_study/versions/engine.lp) or the optimized
encoding (versions/optimized.lp) with one rule broken by a text edit. Every mutant plays every row of
the case suite (run_cases.run_all); a mutant is caught when at least one row fails on it.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from evaluation.asp_speed_study.engines import NEW_EDITS, OPT_EDITS
from evaluation.constraint_cases.run_cases import run_all
from evaluation.constraint_cases.solvers import AspVersion

REPORT = Path(__file__).parent / "results" / "mutation.md"

# name: (encoding, group, what is broken, [(text, replacement)])
MUTANTS: dict[str, tuple[str, str, str, list[tuple[str, str]]]] = {
    "no-prerequisite": ("new", "core rule", "no prerequisite rule",
                        [("viol(m3,(C,K),S) :- take(C,S), plan(S), pre(C,K,_), not pre_ok(C,K,S).", "")]),
    "no-offering": ("new", "core rule", "no offering rule",
                    [("viol(m1,C,S) :- take(C,S), plan(S), not offered(C,S).", "")]),
    "capbound-le": ("opt", "bound O6", "O6 fires when the caps equal LB (K <= B instead of K < B)",
                    [("late(T+1) :- cap_upto(T,K), lb(B), K < B, plan(T+1).",
                      "late(T+1) :- cap_upto(T,K), lb(B), K <= B, plan(T+1).")]),
    "capbound-before": ("opt", "bound O6", "O6 sums the caps of the terms before T only (S < T instead of S <= T)",
                        [("cap_upto(T,K) :- plan(T), not uncapped_upto(T), K = #sum{ M,S : cap(S,M), S <= T }.",
                          "cap_upto(T,K) :- plan(T), not uncapped_upto(T), K = #sum{ M,S : cap(S,M), S < T }.")]),
    "retake-credited": ("opt", "retake", "a retake of a passed course is credited again",
                        [("by(C,S) :- take(C,S), open_c(C).", "by(C,S) :- take(C,S).")]),
    "retake-not-forced": ("opt", "retake", "a requested retake need not be planned",
                          [(":- must_retake(C), not planned(C).", "")]),
    "attempt-from-0": ("opt", "retake", "attempts numbered from 0",
                       [("attempt(C,S,K+1) :- take(C,S), tries(C,K).", "attempt(C,S,K) :- take(C,S), tries(C,K).")]),
    "lb-too-high": ("opt", "retake", "the S2 lower bound one credit too high",
                    [("B = M + R.", "B = M + R + 1.")]),
    "sym-credits": ("opt", "elective class", "electives with different credits treated as interchangeable",
                    [("differ(A,B) :- symc(A), symc(B), A != B, credits(A,X), credits(B,Y), X != Y.\n", "")]),
    "sym-terms": ("opt", "elective class", "electives with different terms treated as interchangeable",
                  [("differ(A,B) :- symc(A), symc(B), A != B, cell(A,S), not cell(B,S).\n"
                    "differ(A,B) :- symc(A), symc(B), A != B, cell(B,S), not cell(A,S).\n", "")]),
    "sym-lock": ("opt", "elective class", "a locked elective treated as interchangeable",
                 [("related(C) :- pin(C,_).  ", "")]),
    "sym-prerequisite": ("opt", "elective class", "an elective in a prerequisite relation treated as interchangeable",
                         [("related(C) :- pre(C,_,_).  related(C) :- co(C,_,_).", "related(C) :- co(C,_,_)."),
                          ("related(A) :- pre(_,_,A).  related(A) :- co(_,_,A).", "related(A) :- co(_,_,A).")]),
    "no-term-minimum": ("opt", "request rule", "no student minimum for a term",
                        [(":- sem_min(S,M), plan(S), late(S+1),\n"
                          "   M > #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }.", "")]),
    "minimum-after-last": ("opt", "request rule", "the student minimum also after the last term",
                           [(":- sem_min(S,M), plan(S), late(S+1),", ":- sem_min(S,M), plan(S),")]),
    "closed-summer-open": ("opt", "request rule", "a summer without student opt-in is open",
                            [("closed(S) :- plan(S), type(S,summer), not allow_summer(S).\n", "")]),
    "frozen-ignored": ("opt", "request rule", "a frozen term is open",
                       [("closed(S) :- plan(S), frozen(S).\n", "")]),
    "frozen-drops-locks": ("opt", "request rule", "a frozen term drops its locked courses",
                           [("open_for(C,S) :- plannable(C), pin(C,S), frozen(S), not skip(S).\n", "")]),
    "failure-without-load": ("opt", "request rule", "an assumed failure takes no load",
                             [("fixed(C,S) :- afail(C,S), plan(S).\n", "")]),
    "retake-in-failed-term": ("opt", "request rule", "a retake allowed in the term of the assumed failure",
                              [("too_early(C,S) :- plannable(C), plan(S), afail(C,F), S <= F.",
                                "too_early(C,S) :- plannable(C), plan(S), afail(C,F), S < F.")]),
    "failure-not-an-attempt": ("opt", "request rule", "an assumed failure does not count as an attempt",
                               [("K = #count{ S : hist(C,S,_) ; S : enrolled(C,S) ; S : afail(C,S) }.",
                                 "K = #count{ S : hist(C,S,_) ; S : enrolled(C,S) }.")]),
}


def register() -> dict[str, str]:
    """Add the mutants to the study's edit tables; name -> variant."""
    out = {}
    for name, (enc, _, desc, edits) in MUTANTS.items():
        key = f"mut-{name}"
        if enc == "new":
            assert len(edits) == 1
            NEW_EDITS[key] = (desc, *edits[0])
        else:
            OPT_EDITS[key] = (desc, edits)
        out[name] = f"{enc}:{key}"
    return out


def main() -> None:
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    variants = register()
    rows = run_all({"new": AspVersion("new"), "opt": AspVersion("opt"),
                    **{n: AspVersion(v) for n, v in variants.items()}})
    base_bad = [r["case"] for r in rows for e in ("new", "opt") if r["engines"][e]["problems"]]
    L = ["# Mutation check of the constraint cases", "",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} by `python -m evaluation.constraint_cases.mutation`. "
         "Do not edit by hand.", "",
         f"Rows: {len(rows)}. Unbroken encodings: rows failing on `new` or `opt`: {len(base_bad)}. "
         "A mutant is caught when at least one row fails on it (`n/a` rows do not count).", "",
         "| Mutant | Encoding | Group | Broken | Rows failed | Rows |", "|---|---|---|---|---|---|"]
    for name, (enc, group, desc, _) in MUTANTS.items():
        bad = sorted({r["case"] for r in rows if r["engines"][name]["problems"]})
        L.append(f"| {name} | {enc} | {group} | {desc} | {len(bad)} | {', '.join(bad) or '-'} |")
    groups = {g for _, g, _, _ in MUTANTS.values()}
    L += ["", "| Group | Mutants | Caught |", "|---|---|---|"]
    for g in sorted(groups):
        names = [n for n, m in MUTANTS.items() if m[1] == g]
        caught = sum(any(r["engines"][n]["problems"] for r in rows) for n in names)
        L.append(f"| {g} | {len(names)} | {caught} |")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
