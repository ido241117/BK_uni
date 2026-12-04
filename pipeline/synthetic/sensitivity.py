"""Sensitivity of the synthetic records to the model parameters (no solver).

Three analyses, all on the agent records of step 2:

  seeds   Base values, several seeds: how much the pool outcomes move with the random draws alone
          (students, course difficulties, noise). Gives the yardstick for the other two.
  oat     One parameter at a time at its low and its high value, every other at base, same seeds
          as the base runs. Runs with the same seed share the students, the course difficulties
          and the noise draws (common random numbers), so high - low is a paired difference.
  global  A pool made with per-student parameter draws (``run.py --per-student-params``: every
          ranged parameter of [grades], [population] and [agent] drawn per student by Latin
          hypercube). Each student is one sample; standardized regression coefficients (SRC) and
          rank coefficients (SRRC) of each output on all parameters, with the student's ability
          as a control, and bootstrap intervals.

    cd pipeline
    python -m synthetic.sensitivity seeds  --name main --n 300 --seeds 1-10 --workers 8
    python -m synthetic.sensitivity oat    --name main --n 300 --seeds 1-3  --workers 8
    python -m synthetic.sensitivity global --name main --pool sens
    python -m synthetic.sensitivity report --name main

Output: ``synthetic/data/analysis/<name>/`` (runs.csv, global.csv, report.md, figures). seeds and
oat append to runs.csv and skip the runs already in it, so an interrupted run resumes. The
parameter ranges are config.toml's low/high: assumptions, not estimates.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from synthetic.curriculum import Curriculum, load_config, ranges
from synthetic.run import DATA, make_students, read_records, run_records

ON_TIME = 8          # main semesters of the official plan
SECTIONS = ("grades", "population", "agent")

# pool-level metrics (seeds, oat) and per-student outputs (global); label, unit
METRICS = {
    "graduated": ("graduated", "share"),
    "on_time": ("graduated within 8 main semesters", "share"),
    "withdrawn_warnings": ("withdrawn after warnings", "share"),
    "withdrawn_other": ("withdrawn otherwise (duration, suspensions, no registration)", "share"),
    "semesters_graduates": ("main semesters to graduation (graduates)", "semesters"),
    "ever_warned": ("warned at least once", "share"),
    "suspensions": ("suspended main semesters per student", "per student"),
    "first_fail_rate": ("failed first attempts", "share of first attempts"),
    "summers_used": ("summers with courses per student", "per student"),
    "cost_graduates": ("tuition of graduates", "M VND"),
    "cpa_graduates": ("final CPA of graduates", "4-point"),
    "share_drop_hardest": ("main semesters with bundle drop_hardest", "share"),
}
KEY = ["graduated", "on_time", "semesters_graduates", "first_fail_rate", "ever_warned", "cost_graduates"]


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
    df["suspensions"] = sem[sem["event"] == "suspended"].groupby("student").size().reindex(df.index, fill_value=0)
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


# --- runs (seeds, oat) ----------------------------------------------------------------

def with_value(cfg: dict, param: str, value: float) -> dict:
    """A config whose base value of ``param`` is ``value``."""
    cfg = copy.deepcopy(cfg)
    sec = ranges(cfg)[param][0]
    cfg[sec][param]["base"] = value
    return cfg


def _job(job: tuple) -> dict:
    cfg, n, seed, param, level, value = job
    if param != "base":
        cfg = with_value(cfg, param, value)
    cfg["population"]["per_student_params"] = False
    t0 = time.perf_counter()
    students = make_students(cfg, n, seed, Curriculum(cfg))
    o, s, tx = run_records(cfg, students, seed, workers=1)
    return {"seed": seed, "param": param, "level": level, "value": value, "n": n,
            "seconds": round(time.perf_counter() - t0, 1), **pool_metrics(o, s, tx)}


def run_jobs(out: Path, jobs: list[tuple], workers: int) -> pd.DataFrame:
    path = out / "runs.csv"
    done = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["seed", "param", "level", "n"])
    have = {(int(r.seed), r.param, r.level, int(r.n)) for r in done.itertuples()}
    todo = [j for j in jobs if (j[2], j[3], j[4], j[1]) not in have]
    print(f"{len(jobs)} runs, {len(jobs) - len(todo)} already in {path}", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max(1, workers)) as ex:
        for i, row in enumerate(ex.map(_job, todo), 1):
            pd.DataFrame([row]).to_csv(path, mode="a", header=not path.exists(), index=False)
            print(f"  {i}/{len(todo)} seed {row['seed']} {row['param']} {row['level']}: "
                  f"graduated {row['graduated']:.3f}, {row['seconds']} s "
                  f"({time.perf_counter() - t0:.0f} s total)", flush=True)
    return pd.read_csv(path)


def oat_params(cfg: dict) -> dict[str, tuple[str, float, float, float]]:
    return {k: v for k, v in ranges(cfg).items() if v[0] in SECTIONS}


def parse_seeds(text: str) -> list[int]:
    if "-" in text:
        a, b = text.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in text.split(",")]


# --- global ---------------------------------------------------------------------------

def _std(a: np.ndarray) -> np.ndarray:
    sd = a.std(0)
    return (a - a.mean(0)) / np.where(sd == 0, 1, sd)


def _fit(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    Xs, ys = _std(X), _std(y)
    A = np.column_stack([np.ones(len(ys)), Xs])
    coef, *_ = np.linalg.lstsq(A, ys, rcond=None)
    return coef[1:], float(1 - (ys - A @ coef).var() / ys.var())


def _ranks(a: np.ndarray) -> np.ndarray:
    return a.argsort(0).argsort(0).astype(float) if a.ndim == 1 else \
        np.column_stack([_ranks(a[:, j]) for j in range(a.shape[1])])


def global_analysis(pool: Path, n_boot: int = 500, seed: int = 0) -> pd.DataFrame:
    students = pd.read_csv(pool / "students.csv").set_index("id")
    pcols = sorted(c for c in students.columns if c.startswith("p_"))
    if not pcols:
        raise SystemExit(f"{pool} has no per-student parameters; make it with run.py --per-student-params")
    o, s, t = read_records(pool)
    out = student_outputs(o, s, t)
    cols = pcols + ["theta"]
    names = [c[2:] for c in pcols] + ["theta (control)"]
    rng = np.random.default_rng(seed)
    rows = []
    for metric in METRICS:
        d = out[[metric]].join(students[cols]).dropna()
        y = d[metric].to_numpy(float)
        if len(d) < 3 * len(cols) or y.std() == 0:
            continue
        X = d[cols].to_numpy(float)
        src, r2 = _fit(X, y)
        srrc, r2r = _fit(_ranks(X), _ranks(y))
        boot = np.empty((n_boot, len(cols)))
        for b in range(n_boot):
            i = rng.integers(0, len(y), len(y))
            boot[b] = _fit(X[i], y[i])[0] if y[i].std() > 0 else np.nan
        lo, hi = np.nanpercentile(boot, [2.5, 97.5], axis=0)
        rows += [{"output": metric, "param": nm, "src": float(c), "src_lo": float(a), "src_hi": float(z),
                  "srrc": float(r), "r2": r2, "r2_rank": r2r, "n": len(d)}
                 for nm, c, a, z, r in zip(names, src, lo, hi, srrc)]
    return pd.DataFrame(rows)


# --- report ---------------------------------------------------------------------------

def oat_table(runs: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Per (param, metric): mean over seeds of low - base, high - base, high - low, and the
    smallest and largest high - low over the seeds."""
    base = runs[runs["param"] == "base"].set_index(["seed", "n"])
    rows = []
    for p, (sec, b, lo_v, hi_v) in oat_params(cfg).items():
        lo = runs[(runs["param"] == p) & (runs["level"] == "low")].set_index(["seed", "n"])
        hi = runs[(runs["param"] == p) & (runs["level"] == "high")].set_index(["seed", "n"])
        idx = lo.index.intersection(hi.index).intersection(base.index)
        if idx.empty:
            continue
        for m in METRICS:
            d = hi.loc[idx, m] - lo.loc[idx, m]
            rows.append({"param": p, "section": sec, "base": b, "low": lo_v, "high": hi_v, "metric": m,
                         "low_minus_base": float((lo.loc[idx, m] - base.loc[idx, m]).mean()),
                         "high_minus_base": float((hi.loc[idx, m] - base.loc[idx, m]).mean()),
                         "high_minus_low": float(d.mean()), "hl_min": float(d.min()), "hl_max": float(d.max()),
                         "seeds": len(idx)})
    return pd.DataFrame(rows)


def seed_table(runs: pd.DataFrame) -> pd.DataFrame:
    base = runs[runs["param"] == "base"]
    rows = []
    for n, g in base.groupby("n"):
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


def fig_tornado(oat: pd.DataFrame, seeds: pd.DataFrame, out: Path) -> Path | None:
    if oat.empty:
        return None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 3, figsize=(13, 8.5), constrained_layout=True)
    for ax, m in zip(axes.flat, KEY):
        d = oat[oat["metric"] == m].copy()
        d["size"] = d["high_minus_low"].abs()
        d = d.sort_values("size")
        y = np.arange(len(d))
        ax.barh(y + 0.2, d["low_minus_base"], height=0.4, color="#4C78A8", label="low")
        ax.barh(y - 0.2, d["high_minus_base"], height=0.4, color="#E45756", label="high")
        ax.set_yticks(y, d["param"], fontsize=8)
        ax.axvline(0, color="black", lw=0.8)
        sd = seeds[(seeds["metric"] == m)]["sd"]
        if len(sd) and not pd.isna(sd.iloc[-1]):
            ax.axvspan(-2 * sd.iloc[-1], 2 * sd.iloc[-1], color="gray", alpha=0.15, lw=0, zorder=0)
        ax.set_title(f"{METRICS[m][0]}\n({METRICS[m][1]})", fontsize=9)
        ax.tick_params(axis="x", labelsize=8)
    axes.flat[0].legend(fontsize=8, loc="lower right")
    fig.suptitle("One parameter at a time: change from base (mean over seeds); grey band = 2 sd between seeds at base",
                 fontsize=10)
    path = out / "tornado.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def fig_global(glob: pd.DataFrame, out: Path) -> Path | None:
    if glob.empty:
        return None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 3, figsize=(13, 8.5), constrained_layout=True)
    for ax, m in zip(axes.flat, KEY):
        d = glob[(glob["output"] == m) & (glob["param"] != "theta (control)")]
        if d.empty:
            ax.set_visible(False)
            continue
        d = d.assign(size=d["src"].abs()).sort_values("size")
        y = np.arange(len(d))
        ax.errorbar(d["src"], y, xerr=[d["src"] - d["src_lo"], d["src_hi"] - d["src"]], fmt="o", ms=3,
                    color="#4C78A8", ecolor="#9ecae9", capsize=2)
        ax.set_yticks(y, d["param"], fontsize=8)
        ax.axvline(0, color="black", lw=0.8)
        r2 = d["r2"].iloc[0]
        ax.set_title(f"{METRICS[m][0]}\nSRC, 95% bootstrap; R$^2$ = {r2:.2f} (with ability)", fontsize=9)
        ax.tick_params(axis="x", labelsize=8)
    path = out / "global_src.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def report(out: Path) -> Path:
    cfg = load_config()
    parts = [f"# Sensitivity of the synthetic records\n\nGenerated by `python -m synthetic.sensitivity report`"
             f" from `{out.relative_to(DATA.parent).as_posix()}`. Ranges: `config.toml` low/high (assumptions).\n"]
    runs = pd.read_csv(out / "runs.csv") if (out / "runs.csv").exists() else pd.DataFrame()
    if not runs.empty:
        st = seed_table(runs)
        st.to_csv(out / "seeds.csv", index=False)
        parts += ["## Seed variability (base values)\n",
                  "Between-seed spread of the pool values: students, course difficulties and noise redrawn.\n",
                  _md(st.assign(metric=st["metric"].map(lambda k: METRICS[k][0]))), ""]
        oat = oat_table(runs, cfg)
        if not oat.empty:
            oat.to_csv(out / "oat.csv", index=False)
            sd = st.sort_values("n").groupby("metric")["sd"].last()
            oat["hl_over_2sd"] = oat["high_minus_low"].abs() / (2 * oat["metric"].map(sd))
            parts += ["## One parameter at a time\n",
                      f"Mean over {int(oat['seeds'].max())} seeds of high - low (paired: same seed, same "
                      "students, course difficulties and noise). `hl/2sd`: |high - low| over twice the "
                      "between-seed sd at base; above 1 the parameter moves the pool value more than the "
                      "random draws do.\n"]
            for m in KEY:
                d = oat[oat["metric"] == m].assign(size=lambda x: x["high_minus_low"].abs()) \
                    .sort_values("size", ascending=False)
                d = d[["param", "low", "high", "low_minus_base", "high_minus_base", "high_minus_low",
                       "hl_min", "hl_max", "hl_over_2sd"]]
                parts += [f"### {METRICS[m][0]} ({METRICS[m][1]})\n", _md(d), ""]
            wide = oat.pivot(index="param", columns="metric", values="hl_over_2sd")[KEY]
            parts += ["### Summary: hl/2sd for the key outputs\n", _md(wide.reset_index()), ""]
            if p := fig_tornado(oat, st, out):
                parts.append(f"![tornado]({p.name})\n")
    if (out / "global.csv").exists():
        g = pd.read_csv(out / "global.csv")
        meta = json.loads((out / "global.json").read_text(encoding="utf-8"))
        parts += ["## Global: per-student Latin hypercube\n",
                  f"Pool `{meta['pool']}` (n = {meta['n']}, seed {meta['seed']}). SRC: change of the output "
                  "in SDs per SD of the parameter, all others and ability held fixed (OLS); 95% bootstrap "
                  "interval; SRRC: the same on ranks. R^2 with ability included.\n"]
        for m in KEY:
            d = g[g["output"] == m].assign(size=lambda x: x["src"].abs()).sort_values("size", ascending=False)
            if d.empty:
                continue
            parts += [f"### {METRICS[m][0]} (n = {int(d['n'].iloc[0])}, R^2 = {d['r2'].iloc[0]:.2f}, "
                      f"rank R^2 = {d['r2_rank'].iloc[0]:.2f})\n",
                      _md(d[["param", "src", "src_lo", "src_hi", "srrc"]]), ""]
        if p := fig_global(g, out):
            parts.append(f"![global]({p.name})\n")
    path = out / "report.md"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


# --- driver ---------------------------------------------------------------------------

def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("seeds", "oat", "global", "report"))
    ap.add_argument("--name", default="main", help="folder under synthetic/data/analysis/")
    ap.add_argument("--n", type=int, default=300, help="students per run (seeds, oat)")
    ap.add_argument("--seeds", default="1-3", help="e.g. 1-10 or 1,2,5 (seeds, oat)")
    ap.add_argument("--params", default="", help="oat: comma list (default: every ranged parameter)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--pool", help="global: pool under synthetic/data/ made with --per-student-params")
    ap.add_argument("--boot", type=int, default=500, help="global: bootstrap resamples")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = DATA / "analysis" / args.name
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    seeds = parse_seeds(args.seeds)

    if args.what in ("seeds", "oat"):
        jobs = [(cfg, args.n, s, "base", "base", float("nan")) for s in seeds]
        if args.what == "oat":
            params = oat_params(cfg)
            if args.params:
                params = {k: params[k] for k in args.params.split(",")}
            jobs += [(cfg, args.n, s, p, lvl, v) for s in seeds for p, (_, _, lo, hi) in params.items()
                     for lvl, v in (("low", lo), ("high", hi))]
        run_jobs(out, jobs, args.workers)
    elif args.what == "global":
        if not args.pool:
            raise SystemExit("global needs --pool")
        pool = DATA / args.pool
        g = global_analysis(pool, args.boot)
        g.to_csv(out / "global.csv", index=False)
        meta = json.loads((pool / "pool.json").read_text(encoding="utf-8"))
        (out / "global.json").write_text(json.dumps({"pool": args.pool, "n": meta["n"], "seed": meta["seed"]}),
                                         encoding="utf-8")
        print(f"global: {len(g)} rows -> {out / 'global.csv'}")
    print(f"report: {report(out)}")


if __name__ == "__main__":
    main()
