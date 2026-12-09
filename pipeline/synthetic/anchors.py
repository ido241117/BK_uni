"""Anchor check (test-case-construction-plan A2): the synthetic records against the real ones.

    python -m synthetic.anchors --pool main        # writes data/<pool>/anchors.md

The real per-term records (``docs/REAL-STUDENT-RECORD.md``) are yardsticks only: the generator
never reads them (user, 2026-12-03). They serve two uses: this check, and worked examples for the
few-shot prompt ablation (never a scored case).

Compared:
* credits registered in each main semester 1-8 and in summers;
* the main semester of each required course's first attempt (a course first taken in a summer
  counts as the next main semester), for the courses every record places;
* main semesters to graduation, summers used;
* first-attempt scores (plan D8): mean, spread, failed share, the share of hard courses (synthetic
  average strictly below 6.5, i.e. C or lower; 6.5 is C+) and the hardest courses by name, beside the
  10-point scores of the real records. A description, not a test: there are no targets.

A real record lists terms up to 262; terms after the last listed one are unknown, so a record that
has not finished is compared only on the semesters it has.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from synthetic.curriculum import PIPELINE, Curriculum, load_config

_STUDENT = re.compile(r"^#+ Student ", re.M)
_TERM = re.compile(r"^### Term (\d{3})\s*$(.*?)(?=^\s*#|\Z)", re.M | re.S)
_ROW = re.compile(r"^\| *([A-Z]{2}\d{4}) *\| *(\d+) *\|([^|]*)\|([^|]*)\|", re.M)
_SCORE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*-")
DATA = Path(__file__).parent / "data"
HARD_BELOW = 6.5      # C+ starts at 6.5 (grading.json): a course averaging below it is hard (plan D8)


def parse(text: str) -> list[list[tuple[str, list[tuple[str, int, str, str]]]]]:
    """Records -> per record [(term code, [(course, credits, grade, note), ...]), ...] in term order."""
    out = []
    for block in _STUDENT.split(text)[1:]:
        terms = []
        for m in _TERM.finditer(block):
            rows = [(c, int(cr), g.strip(), n.strip()) for c, cr, g, n in _ROW.findall(m.group(2))]
            terms.append((m.group(1), rows))
        out.append(sorted(terms))
    return out


def load(cfg) -> list:
    return parse((PIPELINE / cfg["run"]["real_records"]).read_text(encoding="utf-8"))


def real_rows(cur: Curriculum, records) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(terms: record, term, k, summer, credits), (first attempts: record, course, k)."""
    skip = set(cur.conditions)
    terms, firsts = [], []
    for r, rec in enumerate(records, start=1):
        k, seen = 0, set()
        for code, rows in rec:
            summer = cur.is_summer(code)
            if not summer:
                k += 1
            rows = [x for x in rows if x[0] not in skip]
            terms.append({"record": r, "term": code, "k": k, "summer": summer,
                          "credits": sum(x[1] for x in rows)})
            for course, *_ in rows:
                if course not in seen:
                    seen.add(course)
                    firsts.append({"record": r, "course": course, "k": k + 1 if summer else k})
    return pd.DataFrame(terms), pd.DataFrame(firsts)


def synthetic_rows(cur: Curriculum, s: pd.DataFrame, t: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    s = s[s["event"] == "studied"].copy()
    s["summer"] = s["semester"].astype(str).str.endswith("3")
    terms = s[["student", "semester", "k", "summer", "credits"]]
    t = t[(t["attempt"] == 1) & ~t["transfer"].astype(bool)]
    first = t.merge(terms[["student", "semester", "k", "summer"]], on=["student", "semester"])
    first["k"] = first["k"] + first["summer"].astype(int)
    return terms, first[["student", "course", "k"]]


def real_scores(records) -> pd.DataFrame:
    """(record, course, score, first) for every row with a 10-point score; ``first``: the record's
    first attempt at the course. Rows without a score (Pass, exempted) are left out."""
    rows = []
    for r, rec in enumerate(records, start=1):
        seen = set()
        for _, terms in rec:
            for course, _, grade, _ in terms:
                m = _SCORE.match(grade)
                if m:
                    rows.append({"record": r, "course": course, "score": float(m.group(1)),
                                 "first": course not in seen})
                seen.add(course)
    return pd.DataFrame(rows)


def score_lines(cur: Curriculum, t: pd.DataFrame, records) -> list[str]:
    """The score section of the report (plan D8)."""
    from synthetic.curriculum import FREE_PREFIX
    from synthetic.grades import GRADUATION_PASS_SCORE, PASS_SCORE

    def mark(c):
        return GRADUATION_PASS_SCORE if c in cur.graduation_courses else PASS_SCORE

    def stats(d: pd.DataFrame) -> str:
        failed = (d["score"] < d["course"].map(mark)).mean()
        clipped = d["score"].isin([0.0, 10.0]).mean()
        return (f"{len(d)} first attempts, mean {d['score'].mean():.2f}, sd {d['score'].std():.2f}, "
                f"failed {failed:.1%}, at 0 or 10 {clipped:.1%}")

    syn = t[(t["attempt"] == 1) & t["score"].notna()]
    real = real_scores(records)
    real = real[real["first"]]
    per = syn[~syn["course"].str.startswith(FREE_PREFIX)].groupby("course")["score"].agg(["mean", "count"])
    hard = per[per["mean"] < HARD_BELOW]
    lines = ["## First-attempt scores (description, not a test)", "",
             f"Synthetic: {stats(syn)}.", "",
             f"Real ({real['record'].nunique()} records, rows with a 10-point score): {stats(real)}.", "",
             f"Hard courses (synthetic first-attempt average strictly below {HARD_BELOW}): {len(hard)} of "
             f"{len(per)} courses ({len(hard) / len(per):.0%}); free-elective placeholders left out. "
             "The hardest courses:", "",
             "| Course | Synthetic mean | Synthetic first attempts | Real first-attempt scores (each record) |",
             "|---|---|---|---|"]
    for c, r in per.sort_values("mean").head(max(10, len(hard))).iterrows():
        rs = real[real["course"] == c].sort_values("record")["score"].tolist()
        lines.append(f"| {c} | {r['mean']:.2f} | {int(r['count'])} | {', '.join(f'{x:.1f}' for x in rs) or '-'} |")
    return lines + [""]


def report(cfg, pool: str) -> str:
    from synthetic.run import read_records
    cur = Curriculum(cfg)
    o, s, t = read_records(DATA / pool)
    rt, rf = real_rows(cur, load(cfg))
    st, sf = synthetic_rows(cur, s, t)
    n_rec = rt["record"].nunique()
    lines = [f"# Anchor check: pool `{pool}` ({len(o)} students) against {n_rec} real records", "",
             "Real records are yardsticks, not inputs (synthetic/anchors.py).", ""]

    lines += ["## Credits registered per main semester", "",
              "| Main semester | Real (each record) | Synthetic median [p10, p90] | Synthetic students |",
              "|---|---|---|---|"]
    for k in range(1, 9):
        real = rt[(rt["k"] == k) & ~rt["summer"]].sort_values("record")["credits"].tolist()
        syn = st[(st["k"] == k) & ~st["summer"]]["credits"]
        if syn.empty:
            continue
        lines.append(f"| {k} | {', '.join(map(str, real)) or '-'} | {syn.median():.0f} "
                     f"[{syn.quantile(.1):.0f}, {syn.quantile(.9):.0f}] | {len(syn)} |")
    real_summer = rt[rt["summer"]].groupby("record")["credits"].apply(list).reindex(range(1, n_rec + 1))
    syn_summer = st[st["summer"]]
    lines += ["", f"Summers with courses: real {[len(x) if isinstance(x, list) else 0 for x in real_summer]} "
              f"(credits {[x if isinstance(x, list) else [] for x in real_summer]}); synthetic "
              f"{syn_summer['student'].nunique() / len(o):.0%} of students use a summer, "
              f"{len(syn_summer) / len(o):.2f} summers per student, median {syn_summer['credits'].median():.0f} credits.", ""]

    lines += ["## Main semester of the first attempt (required courses every record places)", "",
              "`in range`: share of synthetic students whose first attempt lies within the real records' "
              "range. Sorted by the gap between the synthetic median and the real mean.", "",
              "| Course | Real (each record) | Synthetic median [p10, p90] | In range | Gap |", "|---|---|---|---|---|"]
    required = {c for g in cur.groups(cur.specializations[0]) if g["kind"] == "required" and not g.get("_free_slots")
                for c in g["members"]} - set(cur.english_courses)
    common = [c for c in sorted(required) if rf[rf["course"] == c]["record"].nunique() == n_rec]
    rows = []
    for c in common:
        real = rf[rf["course"] == c].sort_values("record")["k"].tolist()
        syn = sf[sf["course"] == c]["k"]
        if syn.empty:
            continue
        inr = ((syn >= min(real)) & (syn <= max(real))).mean()
        rows.append((abs(syn.median() - np.mean(real)), c, real, syn, inr))
    for gap, c, real, syn, inr in sorted(rows, key=lambda x: (-x[0], x[1])):
        lines.append(f"| {c} | {', '.join(map(str, real))} | {syn.median():.0f} [{syn.quantile(.1):.0f}, "
                     f"{syn.quantile(.9):.0f}] | {inr:.0%} | {gap:.1f} |")
    lines += ["", f"Mean share in range over {len(rows)} courses: {np.mean([r[4] for r in rows]):.0%}.", ""]

    grad = o[o["status"] == "graduated"]
    records = load(cfg)
    real_main = rt[~rt["summer"]].groupby("record")["k"].max().tolist()
    retakes = [improvement_retakes(rec) for rec in records]
    lines += ["## Duration", "",
              f"Real: main semesters up to the last listed term {real_main}. Synthetic: {len(grad) / len(o):.0%} graduate, "
              f"{(grad['main_semesters'] <= 8).sum() / len(o):.0%} within 8 main semesters, "
              f"{(grad['main_semesters'] <= 7).sum() / len(o):.0%} within 7.", ""]
    lines += ["## Improvement retakes", "",
              f"Real records with a retake of a passed course: {sum(bool(x) for x in retakes)} of {n_rec}; "
              f"per record {[len(x) for x in retakes]} ({retakes}). The generator makes none.", ""]
    lines += score_lines(cur, t, records)
    return "\n".join(lines)


def passed(grade: str) -> bool:
    """'Pass', or a 10-point score of at least PASS_SCORE; 'Fail' or a lower score fails."""
    from synthetic.grades import PASS_SCORE
    if grade.lower().startswith("fail"):
        return False
    m = re.match(r"\s*(\d+(?:\.\d+)?)", grade)
    return m is None or float(m.group(1)) >= PASS_SCORE


def improvement_retakes(rec) -> list[tuple[str, str]]:
    """(term, course) of every attempt at a course the record already passed in an earlier term."""
    done, out = set(), []
    for code, rows in rec:
        out += [(code, c) for c, _, _, _ in rows if c in done]
        done |= {c for c, _, g, _ in rows if passed(g)}
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    a = ap.parse_args(argv)
    text = report(load_config(), a.pool)
    (DATA / a.pool / "anchors.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
