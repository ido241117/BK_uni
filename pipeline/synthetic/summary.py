"""Summary figures of a pool (the numbers docs/latex/main.tex quotes for pool `main`).

    cd pipeline
    python -m synthetic.summary --pool main          # -> synthetic/data/main/summary.md

Reads only the pool files (students.csv, outcomes.csv, semesters.csv, transcripts.csv) and, for the
model figure of the internship, config.toml. Definitions are printed next to each figure.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd

from synthetic.curriculum import Curriculum, base_values
from synthetic.grades import GRADUATION_PASS_SCORE
from synthetic.run import DATA, load_pool, read_records


def _pct(x: float, nd: int = 1) -> str:
    return f"{100 * x:.{nd}f}%"


def internship_fail_share(cfg) -> float:
    """P(first attempt at the internship fails) over all students, theta ~ N(0, 1), year effect 0:
    score = project_mu + a*theta + eps, so P(a*theta + eps < pass - project_mu)."""
    g = base_values(cfg["grades"])
    sd = math.sqrt(g["discrimination"] ** 2 + g["noise_sd"] ** 2)
    z = (GRADUATION_PASS_SCORE - g["project_mu"]) / sd
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def summarize(pool: str) -> list[str]:
    path = DATA / pool
    cfg, n, seed = load_pool(path)
    cur = Curriculum(cfg)
    st = pd.read_csv(path / "students.csv")
    out, sem, tx = read_records(path)
    out = out.merge(st[["id", "theta", "summer_opt_in", "english_met"]], left_on="student", right_on="id")
    grad = out[out.status == "graduated"]
    wd = out[out.status == "withdrawn"]
    main = sem[~sem.semester.map(cur.is_summer)]
    studied_main = main[main.event == "studied"]
    graded = tx[tx.score.notna()]
    first = graded[graded.attempt == 1]
    proj_first = first[first.course.isin(cur.projects)]
    intern = graded[graded.course.isin(cur.internships)]
    terc = pd.qcut(out.theta, 3, labels=["low", "middle", "high"])
    tercile = dict(zip(out.student, terc))
    drop_all = studied_main.assign(t=studied_main.student.map(tercile))
    drops = drop_all[drop_all.k >= 2]
    drop_share = [(drop_all[drop_all.t == t].source == "drop_hardest").mean() for t in ("low", "middle", "high")]
    users = out[out.summer_opt_in]
    summer_rows = sem[sem.semester.map(cur.is_summer) & (sem.event == "studied") & (sem.credits > 0)]
    per_user = summer_rows.groupby("student").size().reindex(users.student, fill_value=0)
    # credits passed (transfer included) at the end of main semester 6, for students who studied it
    passed = tx[tx.passed].sort_values("semester").drop_duplicates(["student", "course"])
    end6 = studied_main[studied_main.k == 6][["student", "semester"]]
    cr6 = [passed[(passed.student == s) & (passed.semester <= t)].credits.sum() for s, t in end6.itertuples(index=False)]
    transfer = tx[tx.transfer.fillna(False).astype(bool)]
    dist = grad.main_semesters.value_counts().sort_index()
    L = [f"# Pool `{pool}`: summary ({n} students, seed {seed})", "",
         f"Written by `python -m synthetic.summary --pool {pool}` from the pool files. Do not edit by hand.", "",
         "## Outcomes", "",
         f"- Graduated {len(grad)}, withdrawn {len(wd)} ("
         + ", ".join(f"{r}: {c}" for r, c in wd.reason.value_counts().items()) + ").",
         f"- No declared major (fall-back specialization): {int(st.specialization.isna().sum())} students.",
         f"- Main semesters of graduates: {dist.index.min()} to {dist.index.max()} ("
         + ", ".join(f"{k}: {v}" for k, v in dist.items()) + ").",
         f"- Graduated within 8 main semesters: {_pct((grad.main_semesters <= 8).sum() / n, 0)} of all students; "
         f"within 7: {_pct((grad.main_semesters <= 7).sum() / n, 0)}.",
         f"- Within 8, by ability: theta >= 0 {_pct(((out.theta >= 0) & (out.status == 'graduated') & (out.main_semesters <= 8)).sum() / (out.theta >= 0).sum(), 0)}, "
         f"theta < 0 {_pct(((out.theta < 0) & (out.status == 'graduated') & (out.main_semesters <= 8)).sum() / (out.theta < 0).sum(), 0)}.",
         "- Graduated by ability tercile (low, middle, high): "
         + ", ".join(_pct(v, 0) for v in (out.status == "graduated").groupby(terc, observed=True).mean()) + ".",
         f"- Ever warned: {_pct((out.warnings > 0).mean())} of the students.", "",
         "## Attempts", "",
         f"- First attempts failed: {_pct(1 - first.passed.mean())} of {len(first)} graded first attempts.",
         f"- Project courses (`[run] project_courses` and the internship): {_pct(1 - proj_first.passed.mean())} of "
         f"{len(proj_first)} first attempts fail.",
         f"- Internship attempts: {len(intern)}, failed {int((~intern.passed).sum())}.",
         f"- Model: a first attempt at the internship fails for {_pct(internship_fail_share(cfg))} of all students "
         "(theta ~ N(0, 1), year effect 0, `project_mu`, pass mark `grades.GRADUATION_PASS_SCORE`).", "",
         "## Agent", "",
         f"- Main semesters from semester 2 on with a dropped course (source `drop_hardest`): "
         f"{_pct((drops.source == 'drop_hardest').mean())}.",
         f"- All studied main semesters with a dropped course: {_pct((drop_all.source == 'drop_hardest').mean())}; "
         "by ability tercile (low, middle, high): " + ", ".join(_pct(v) for v in drop_share) + ".",
         (f"- Summer users: {len(users)}; summers studied per user {per_user.mean():.2f}; credits of a studied summer "
          f"{int(summer_rows.credits.min())} to {int(summer_rows.credits.max())}." if len(summer_rows)
          else "- Summer users: 0 (no summer study in this pool)."),
         f"- Credits passed (transfer included) after 6 main semesters: median {np.median(cr6):.0f} "
         f"({len(cr6)} students who studied main semester 6).",
         f"- English transfer credit: {transfer.student.nunique()} students, {int((out.english_met == 0).sum())} "
         "of them at entrance."]
    return L


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    a = ap.parse_args(argv)
    text = "\n".join(summarize(a.pool)) + "\n"
    target = DATA / a.pool / "summary.md"
    target.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
