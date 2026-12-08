"""One synthetic student's record, readable: traits, every term's courses and grades, the outcome.

    cd pipeline
    python -m synthetic.show 43                     # student 43 of the benchmark pool -> stdout
    python -m synthetic.show 43 --out s043.md       # -> file
    python -m synthetic.show 7 --n 200 --seed 1     # student 7 of another pool
    python -m synthetic.show 97 --latex             # the term table for docs/latex/main.tex

The record is regenerated with the current ``config.toml`` (steps 1-2 for this student only; draws
are keyed on seed and student, so it is the same record a full pool run gives). Defaults: the pool
of ``evaluation/benchmark/build.py`` (200 students, seed 2026), so the benchmark cases
``*-s043-*`` are cuts of student 43's record.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

POOL_N, POOL_SEED = 200, 2026   # evaluation/benchmark/build.py POOL_N, POOL_SEED


def record_of(sid: int, n: int = POOL_N, seed: int = POOL_SEED):
    """(curriculum, student, outcome, semester rows, transcript rows) of student ``sid``."""
    from synthetic.agent import record
    from synthetic.curriculum import Curriculum, load_config
    from synthetic.plans import load_official
    from synthetic.run import make_students
    from synthetic.simulate import Context
    if not 0 <= sid < n:
        raise SystemExit(f"student {sid} not in a pool of {n}")
    cfg = load_config()
    cur = Curriculum(cfg)
    student = make_students(cfg, n, seed, cur)[sid]
    outcome, sems, txs = record(Context(cfg, cur, seed), student, load_official(cfg))
    return cur, student, outcome, sems, txs


def _name(cur, code: str) -> str:
    from synthetic.curriculum import FREE_PREFIX
    if code.startswith(FREE_PREFIX):
        return "free-elective placeholder, not a real course"
    name = next((c["name"] for c in cur.raw["courses"] if c["code"] == code), "")
    return name.split(" / ")[-1]


def _num(x, nd=2) -> str:
    return "" if x is None or x != x else f"{x:.{nd}f}"   # x != x: NaN


def term_rows(cur, sems: list[dict], txs: list[dict]) -> list[tuple[str, ...]]:
    """(term, k, courses, credits, failed credits, source, term GPA, CPA, warning) per term."""
    from planner.model.facts import is_summer
    by_term: dict[str, list[dict]] = {}
    for t in txs:
        by_term.setdefault(str(t["semester"]), []).append(t)
    rows = []
    if before := by_term.pop(cur.start, []):
        rows.append(("before entry", "0", "; ".join(t["course"] + " T" for t in before), "", "", "transfer", "", "", ""))
    for r in sems:
        term = str(r["semester"])
        cells = []
        for t in by_term.get(term, []):
            if t.get("transfer"):
                cells.append(f"{t['course']} T")
            else:
                mark = "" if t["passed"] else " F"
                retake = f", attempt {t['attempt']}" if t["attempt"] > 1 else ""
                cells.append(f"{t['course']} ({_num(t['score'], 1)}{mark}{retake})")
        if r["event"] != "studied" and not cells:
            cells = [r["event"]]
        k = "" if is_summer(term) or r.get("k") is None or r["k"] != r["k"] else str(int(r["k"]))
        rows.append((term, k, "; ".join(cells) or "-", _num(r.get("credits"), 0), _num(r.get("failed_credits"), 0),
                     r.get("source", ""), _num(r.get("semester_gpa")), _num(r.get("cpa")),
                     (r.get("warning") or "").replace("|", ", ")))
    return rows


def _outcome(out: dict) -> str:
    return (f"{out['status']}" + (f" ({out['reason']})" if out.get("reason") else "")
            + f" after {out['main_semesters']} main semesters and {out['summers_used']} summers; last term "
            f"{out['last_semester']}; {out['credits_passed']} credits passed; CPA {_num(out['cpa'])}; "
            f"{out['warnings']} warnings; tuition {_num(out['cost'], 1)} M VND.")


def render(sid: int, n: int = POOL_N, seed: int = POOL_SEED) -> str:
    cur, st, out, sems, txs = record_of(sid, n, seed)
    L = [f"# Synthetic student {sid} (pool of {n}, seed {seed})", "",
         "| Trait | Value |", "|---|---|",
         f"| Ability theta | {st.theta:.2f} |",
         f"| Specialization | {st.specialization} |",
         f"| Preferred load (main semester) | {st.preferred_load[0]}-{st.preferred_load[1]} credits |",
         f"| Summer user | {'yes, ' + str(st.summer_load) + ' credits per summer' if st.summer_opt_in else 'no'} |",
         f"| Interests | {', '.join(st.interests) or '-'} |",
         f"| English requirement met | "
         f"{'at entrance' if st.english_met == 0 else 'never' if st.english_met is None else f'after main semester {st.english_met}'} |",
         "", "## Terms", "",
         "Term YYS: year 20YY, S = 1, 2 main semesters, 3 summer. k = number of the main semester (a "
         "suspended one counts). Score on the 10-point scale; F = failed; T = transfer credit (English, no score). Source = why "
         "the agent registered these courses (`synthetic/agent.py`). Term GPA and CPA on the 4-point scale; "
         "they and the warnings are computed for main semesters only, not for the term the student graduates in. "
         "\"internship\": the internship registered in the term before is carried out in this summer.", "",
         "| Term | k | Courses (score) | Credits | Failed cr. | Source | Term GPA | CPA | Warning |",
         "|---|---|---|---|---|---|---|---|---|"]
    L += ["| " + " | ".join(row) + " |" for row in term_rows(cur, sems, txs)]
    L += ["", "## Outcome", "", _outcome(out), "", "## Courses", "", "| Code | Name |", "|---|---|"]
    for code in sorted({t["course"] for t in txs}):
        L.append(f"| {code} | {_name(cur, code)} |")
    return "\n".join(L) + "\n"


def render_latex(sid: int, n: int = POOL_N, seed: int = POOL_SEED) -> str:
    """The term table as a LaTeX tabular body (booktabs, 9 columns), for docs/latex/main.tex."""
    cur, _, _, sems, txs = record_of(sid, n, seed)
    esc = lambda x: x.replace("_", r"\_").replace("%", r"\%").replace(">", r"$>$").replace("<", r"$<$")  # noqa: E731
    L = [f"% python -m synthetic.show {sid} --n {n} --seed {seed} --latex",
         r"\textbf{Term} & \textbf{k} & \textbf{Courses (score)} & \textbf{Cr.} & \textbf{Failed} & \textbf{Source} "
         r"& \textbf{GPA} & \textbf{CPA} & \textbf{Warning}\\", r"\midrule"]
    L += [" & ".join(esc(c) for c in row) + r"\\" for row in term_rows(cur, sems, txs)]
    return "\n".join(L) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("student", type=int)
    ap.add_argument("--n", type=int, default=POOL_N)
    ap.add_argument("--seed", type=int, default=POOL_SEED)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--latex", action="store_true", help="the term table as a LaTeX tabular body")
    a = ap.parse_args(argv)
    text = (render_latex if a.latex else render)(a.student, a.n, a.seed)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
        print(f"-> {a.out}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
