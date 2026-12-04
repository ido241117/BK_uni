"""Step 3: planning cases from the records (solver-independent).

    .venv/Scripts/python -m synthetic.cases --pool base --per-k 8 --seed 2026

A *case* is a record cut after ``k`` finished main semesters (k = 0: at enrollment), the
state a student would bring to the planner then:

* ``passed``: courses passed by the cut, transfer credits included (English, README section 3);
* ``failed``: courses failed and not passed since (they must be retaken);
* ``current``: the last finished term (``semester_before_start`` at enrollment);
* ``skip``: terms after the cut the student states as skipped (``skip_after``): the summer
  right after the cut when the record spends it on the internship, and the next main
  semester when the record is suspended in it.

The student's traits give the rest of the planner input (``state_input``): specialization,
summer opt-in (every summer after the cut), interests.

``select_cases`` draws cases reproducibly: per k, students still enrolled after k main
semesters, round-robin over the record types (clean, one fail, several fails, warned) so
the rare types are not left out, each student at most once. Output
``data/<pool>/cases.csv``. Which cases a benchmark keeps (both solvers prove the same
optimum) is decided by the benchmark builder, ``evaluation/benchmark/build.py``.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from synthetic.curriculum import FREE_PREFIX, Curriculum
from synthetic.plans import entrance_passed

_STREAM_CASES = 8
RECORD_TYPES = ("clean", "one_fail", "several_fails", "warned")


def main_rows(cur: Curriculum, sem_rows: pd.DataFrame) -> pd.DataFrame:
    return sem_rows[~sem_rows["semester"].map(cur.is_summer)].sort_values("semester")


def cut_state(cur: Curriculum, tx: pd.DataFrame, sem_rows: pd.DataFrame, current: str) -> dict:
    """State and record type of a record truncated after term ``current``."""
    t = tx[tx["semester"] <= current].sort_values(["semester", "course"])
    passed, failed = set(), set()
    for r in t.itertuples():
        if r.passed:
            passed.add(r.course)
            failed.discard(r.course)
        elif not r.course.startswith(FREE_PREFIX) and r.course not in passed:
            failed.add(r.course)
    s = sem_rows[sem_rows["semester"] <= current]
    warned = bool(s.get("warning", pd.Series(dtype=object)).fillna("").astype(bool).any())
    fails = int((~t["passed"]).sum())
    kind = "warned" if warned else "clean" if fails == 0 else "one_fail" if fails == 1 else "several_fails"
    return {"passed": "|".join(sorted(passed)), "failed": "|".join(sorted(failed)), "record_type": kind,
            "failed_attempts": fails}


def skip_after(cur: Curriculum, sem_rows: pd.DataFrame, current: str) -> list[str]:
    """Terms after the cut the student states as skipped: the summer right after it when the
    record spends it on the internship, and the next main semester when it is a suspension."""
    events = dict(zip(sem_rows["semester"], sem_rows["event"]))
    skip = []
    nxt = cur.next_term(current)
    if nxt is not None and cur.is_summer(nxt) and events.get(nxt) == "internship":
        skip.append(nxt)
    later = [s for s in cur.semesters if s > current and not cur.is_summer(s)]
    if later and events.get(later[0]) == "suspended":
        skip.append(later[0])
    return skip


def split(cell) -> list[str]:
    """'a|b' cell (CSV) -> list; empty or NaN -> []."""
    return [x for x in cell.split("|") if x] if isinstance(cell, str) else []


def state_input(cur: Curriculum, student, passed=None, failed=(), current=None, skip=(),
                max_credits=None) -> tuple[dict, dict]:
    """Planner input (fixture, scenario) of a student in a state. ``passed=None``: the
    enrollment state (transfer credits at entrance included)."""
    current = current or cur.start
    if passed is None:
        passed = entrance_passed(cur, student)
    opt_in = cur.summers_from(current) if student.summer_opt_in else None
    fx = cur.state_fixture(student.specialization, passed, failed, current)
    return fx, cur.scenario(opt_in, student.interests, max_credits, skip)


def enrollment_case(cur: Curriculum, student) -> dict:
    return {"passed": "|".join(entrance_passed(cur, student)), "failed": "", "record_type": "enrollment",
            "failed_attempts": 0}


def select_cases(cur: Curriculum, students, semesters: pd.DataFrame, transcripts: pd.DataFrame,
                 per_k: dict[int, int], seed: int, exclude=()) -> pd.DataFrame:
    """``per_k`` {k: number of cases}. Each student at most once (and none in ``exclude``)."""
    by_student = {sid: g for sid, g in semesters.groupby("student")}
    tx_by = {sid: g for sid, g in transcripts.groupby("student")}
    used = set(exclude)
    rows = []
    for k, want in sorted(per_k.items()):
        pools: dict[str, list] = {}
        for s in students:
            g = by_student.get(s.id)
            if g is None or s.id in used:
                continue
            if k == 0:
                pools.setdefault("enrollment", []).append((s.id, cur.start, enrollment_case(cur, s)))
                continue
            mains = main_rows(cur, g)
            if len(mains) < k:
                continue
            current = mains["semester"].iloc[k - 1]
            if g["semester"].max() <= current:            # left the program (or graduated) by then
                continue
            st = cut_state(cur, tx_by.get(s.id, transcripts.iloc[0:0]), g, current)
            pools.setdefault(st["record_type"], []).append((s.id, current, st))
        rng = np.random.default_rng([seed, _STREAM_CASES, k])
        queues = []
        for kind in ("enrollment",) + RECORD_TYPES:
            items = pools.get(kind, [])
            queues.append([items[i] for i in rng.permutation(len(items))])
        picked = 0
        while picked < want and any(queues):
            for q in queues:
                while q and q[0][0] in used:
                    q.pop(0)
                if q and picked < want:
                    sid, current, st = q.pop(0)
                    used.add(sid)
                    skip = [] if k == 0 else skip_after(cur, by_student[sid], current)
                    rows.append({"case": f"s{sid:03d}-cut{k}", "student": sid, "k": k, "current": current,
                                 "skip": "|".join(skip), **st})
                    picked += 1
    return pd.DataFrame(rows)


def main(argv=None) -> None:
    from synthetic.run import DATA, load_pool, make_students, read_records
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--per-k", type=int, default=8, help="cases per k = 0..7")
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    path = DATA / args.pool
    cfg, n, seed = load_pool(path)
    cur = Curriculum(cfg)
    students = make_students(cfg, n, seed, cur)
    _, sems, tx = read_records(path)
    cases = select_cases(cur, students, sems, tx, {k: args.per_k for k in range(8)}, args.seed)
    cases.to_csv(path / "cases.csv", index=False)
    print(f"{len(cases)} cases -> {path / 'cases.csv'}")
    print(cases.groupby(["k", "record_type"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
