"""Seed variability of the synthetic records (no solver; plan Part G, decision I.2).

Base values, several seeds: how much the pool outcomes move with the random draws alone (students,
course difficulties, noise). The one-parameter-at-a-time and global analyses were deleted (I.2):
they describe the generator, not the planner; the assumptions that can change the solver-versus-
official comparison are scanned for their break-even instead (``evaluation/plan_quality/breakeven.py``).

    cd pipeline
    python -m synthetic.sensitivity seeds  --name main --n 300 --seeds 1-10 --workers 8
    python -m synthetic.sensitivity report --name main
    python -m synthetic.sensitivity seeds  --name main-nosummer --no-summer   # condition C's pool

Output: ``synthetic/data/analysis/<name>/`` (runs.csv, seeds.csv, report.md). ``seeds`` appends to
runs.csv and skips the runs already in it, so an interrupted run resumes.
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from synthetic.curriculum import Curriculum, load_config
from synthetic.run import DATA, make_students, no_summer, run_records

ON_TIME = 8          # main semesters of the official plan

# pool-level metrics; label, unit
METRICS = {
    "graduated": ("graduated", "share"),
    "on_time": ("graduated within 8 main semesters", "share"),
    "withdrawn_warnings": ("withdrawn after warnings", "share"),
    "withdrawn_other": ("withdrawn otherwise (duration, no registration)", "share"),
    "semesters_graduates": ("main semesters to graduation (graduates)", "semesters"),
    "ever_warned": ("warned at least once", "share"),
    "first_fail_rate": ("failed first attempts", "share of first attempts"),
    "summers_used": ("summers with courses per student", "per student"),
    "cost_graduates": ("tuition of graduates", "M VND"),
    "cpa_graduates": ("final CPA of graduates", "4-point"),
    "share_drop_hardest": ("main semesters with bundle drop_hardest", "share"),
}


# --- outputs -----------------------------------------------------------------------

def student_outputs(o: pd.DataFrame, s: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """One row per student; NaN where an output does not apply (e.g. cost of a non-graduate)."""
    o = o.set_index("student")
    grad = o["status"] == "graduated"
    wd = o["status"] == "withdrawn"
    warned = o["reason"].fillna("").str.startswith("warned")
    df = pd.DataFrame(index=o.index)
    df["graduated"] = grad.astype(float)
    df["on_time"] = (grad & (o["main_semesters"] <= ON_TIME)).astype(float)
    df["withdrawn_warnings"] = (wd & warned).astype(float)
    df["withdrawn_other"] = (wd & ~warned).astype(float)
    df["semesters_graduates"] = o["main_semesters"].where(grad).astype(float)
    df["ever_warned"] = (o["warnings"] > 0).astype(float)
    sem = s.copy()
    sem["semester"] = sem["semester"].astype(str)
    first = t[t["attempt"] == 1]
    df["first_fail_rate"] = (~first["passed"].astype(bool)).groupby(first["student"]).mean().reindex(df.index)
    df["summers_used"] = o["summers_used"].astype(float)
    df["cost_graduates"] = o["cost"].where(grad).astype(float)
    df["cpa_graduates"] = o["cpa"].where(grad).astype(float)
    main = sem[(sem["event"] == "studied") & ~sem["semester"].str.endswith("3")]
    df["share_drop_hardest"] = (main["source"] == "drop_hardest").groupby(main["student"]).mean().reindex(df.index)
    return df


def pool_metrics(o: pd.DataFrame, s: pd.DataFrame, t: pd.DataFrame) -> dict[str, float]:
    """Pool-level values. Shares over students, except the attempt and bundle shares, which pool
    all first attempts (main semesters) of the pool."""
    d = student_outputs(o, s, t)
    m = {k: float(d[k].mean()) for k in METRICS}
    first = t[t["attempt"] == 1]
    m["first_fail_rate"] = float((~first["passed"].astype(bool)).mean())
    sem = s[(s["event"] == "studied") & ~s["semester"].astype(str).str.endswith("3")]
    m["share_drop_hardest"] = float((sem["source"] == "drop_hardest").mean())
    return m


# --- runs ----------------------------------------------------------------

def _job(job: tuple) -> dict:
    cfg, n, seed = job
    t0 = time.perf_counter()
    students = make_students(cfg, n, seed, Curriculum(cfg))
    o, s, tx = run_records(cfg, students, seed, workers=1)
    return {"seed": seed, "n": n, "seconds": round(time.perf_counter() - t0, 1), **pool_metrics(o, s, tx)}


def run_jobs(out: Path, jobs: list[tuple], workers: int) -> pd.DataFrame:
    path = out / "runs.csv"
    done = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["seed", "n"])
    have = {(int(r.seed), int(r.n)) for r in done.itertuples()}
    todo = [j for j in jobs if (j[2], j[1]) not in have]
    print(f"{len(jobs)} runs, {len(jobs) - len(todo)} already in {path}", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max(1, workers)) as ex:
        for i, row in enumerate(ex.map(_job, todo), 1):
            pd.DataFrame([row]).to_csv(path, mode="a", header=not path.exists(), index=False)
            print(f"  {i}/{len(todo)} seed {row['seed']}: "
                  f"graduated {row['graduated']:.3f}, {row['seconds']} s "
                  f"({time.perf_counter() - t0:.0f} s total)", flush=True)
    return pd.read_csv(path)


def parse_seeds(text: str) -> list[int]:
    if "-" in text:
        a, b = text.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in text.split(",")]


# --- report ---------------------------------------------------------------------------

def seed_table(runs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for n, g in runs.groupby("n"):
        for m in METRICS:
            v = g[m]
            rows.append({"metric": m, "n": int(n), "seeds": len(v), "mean": v.mean(), "sd": v.std(ddof=1),
                         "min": v.min(), "max": v.max()})
    return pd.DataFrame(rows)


def _fmt(x, digits=3):
    return "" if pd.isna(x) else f"{x:.{digits}f}"


def _md(df: pd.DataFrame, digits=3) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        lines.append("| " + " | ".join(_fmt(v, digits) if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(lines)


def report(out: Path) -> Path:
    parts = ["# Seed variability of the synthetic records\n\nGenerated by `python -m synthetic.sensitivity report`"
             f" from `{out.relative_to(DATA.parent).as_posix()}`. Base values; students, course difficulties and "
             "noise redrawn with each seed.\n"]
    runs = pd.read_csv(out / "runs.csv") if (out / "runs.csv").exists() else pd.DataFrame()
    if not runs.empty:
        st = seed_table(runs)
        st.to_csv(out / "seeds.csv", index=False)
        parts += [_md(st.assign(metric=st["metric"].map(lambda k: METRICS[k][0]))), ""]
    path = out / "report.md"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


# --- driver ---------------------------------------------------------------------------

def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("seeds", "report"))
    ap.add_argument("--name", default="main", help="folder under synthetic/data/analysis/")
    ap.add_argument("--n", type=int, default=300, help="students per run")
    ap.add_argument("--seeds", default="1-10", help="e.g. 1-10 or 1,2,5")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-summer", action="store_true", help="p_summer = 0, as synthetic.run --no-summer")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = DATA / "analysis" / args.name
    out.mkdir(parents=True, exist_ok=True)
    if args.what == "seeds":
        cfg = no_summer(load_config()) if args.no_summer else load_config()
        run_jobs(out, [(cfg, args.n, s) for s in parse_seeds(args.seeds)], args.workers)
    print(f"report: {report(out)}")


if __name__ == "__main__":
    main()
