"""Step 6 checks on a stored pool.

    python -m synthetic.checks pool --pool base

* every registration of every record is legal (``evaluation.validate``, replayed from the
  record's own states, offering input included); transfer credits (English) are part of the
  state, not registrations;
* graduation status agrees with the validator's completeness check;
* first-attempt scores in step 4 equal the record's scores (common random numbers);
* rerunning step 2 for the first students gives identical records.

The scores are described beside the real records' scores by ``synthetic.anchors`` (plan D8; no
pass/fail targets). Whether a solver reproduces its stored plans is
``evaluation.plan_quality.run --resolve m``.
"""

from __future__ import annotations

import argparse
import json

from synthetic.curriculum import FREE_PREFIX, Curriculum


def record_problems(cur: Curriculum, students, outcomes, transcripts) -> list[str]:
    """Replay every registration through the validator with the record's own state."""
    from synthetic.plans import to_slots
    problems = []
    by_id = {s.id: s for s in students}
    status = outcomes.set_index("student")["status"]
    for sid, g in transcripts.groupby("student"):
        st = by_id[sid]
        spec, passed, failed, current = st.specialization, set(), set(), cur.start
        for sem, rows in g.groupby("semester", sort=True):
            # A transfer is dated with the last finished term: it follows that term's registrations.
            moved = set(rows.loc[rows["transfer"], "course"])
            rows = rows[~rows["transfer"]]
            if rows.empty:
                passed |= moved
                failed -= moved
                continue
            opt_in = cur.summers_from(cur.start) if st.summer_opt_in else []
            reg = list(to_slots(cur, spec, {sem: list(rows["course"])}, passed)[sem])
            errs = cur.registration_errors(spec, passed, failed, current, sem, reg, opt_in)
            problems += [f"student {sid} {sem}: {e}" for e in errs]
            for r in rows.itertuples():
                if r.passed:
                    passed.add(r.course)
                    failed.discard(r.course)
                elif not r.course.startswith(FREE_PREFIX):
                    failed.add(r.course)
            passed |= moved
            failed -= moved
            current = sem
        if cur.graduated(spec, passed) != (status[sid] == "graduated"):
            problems.append(f"student {sid}: graduation status disagrees with the validator")
    return problems


def crn_problems(ctx, students, transcripts) -> list[str]:
    """Step 4 first-attempt scores must equal the record's first attempts (same term load)."""
    problems = []
    by_id = {s.id: s for s in students}
    for sid, g in transcripts.groupby("student"):
        graded = g[~g["transfer"].astype(bool)]
        load = graded.groupby("semester")["credits"].sum().to_dict()
        for r in graded[graded["attempt"] == 1].itertuples():
            if ctx.score(by_id[sid], r.course, r.semester, 1, load=int(load[r.semester])) != r.score:
                problems.append(f"student {sid} {r.course}: score differs")
    return problems


def _roundtrip(df):
    """Through CSV, as the pool files are read (``run.read_records``)."""
    import io
    import pandas as pd
    return pd.read_csv(io.StringIO(df.to_csv(index=False)),
                       dtype={"semester": str, "last_semester": str})


def pool_checks(pool: str, n_rerun: int = 10) -> dict:
    from synthetic.run import DATA, load_pool, make_students, read_records, run_records
    from synthetic.simulate import Context
    path = DATA / pool
    cfg, n, seed = load_pool(path)
    cur = Curriculum(cfg)
    students = make_students(cfg, n, seed, cur)
    o, s, tx = read_records(path)
    res = {"record_problems": record_problems(cur, students, o, tx)[:20],
           "crn_problems": crn_problems(Context(cfg, cur, seed), students, tx)[:20]}
    o2, _, tx2 = run_records(cfg, students[:n_rerun], seed)
    res["records_reproducible"] = bool(
        _roundtrip(o2).equals(o[o["student"] < n_rerun].reset_index(drop=True))
        and _roundtrip(tx2).equals(tx[tx["student"] < n_rerun].reset_index(drop=True)))
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["pool"])
    ap.add_argument("--pool", required=True)
    ap.add_argument("--rerun", type=int, default=10)
    args = ap.parse_args()
    print(json.dumps(pool_checks(args.pool, args.rerun), indent=2))


if __name__ == "__main__":
    main()
