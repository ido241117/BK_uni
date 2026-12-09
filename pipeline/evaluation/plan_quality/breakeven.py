"""Step 5: break-even scans of the workload effect and the year effect (plan Part G).

No new simulation or solve. The stored solver plans (``solver_full.json``) and every student's
official plan are re-scored with the expected failed credits of step 4 (first attempts, analytic,
``evaluate.first_attempt_grades``: sum of credits x fail probability) while one assumption moves:

* ``workload_effect`` (beta_L, points per credit above ``workload_threshold``), scanned upward from
  0 with ``year_effect`` = 0;
* ``year_effect`` (beta_y, points per calendar year since enrollment), scanned both ways from 0 with
  ``workload_effect`` = 0 (with this formula a negative value means later years are harder).

The result is the value at which the mean solver-minus-official difference changes sign, found on
a grid of ``GRID`` points and refined by linear interpolation, with a percentile bootstrap interval
over students. A scan stops at the bound where the penalty spans the whole 10-point scale in the
most extreme term of any plan (beyond it scores are pinned at 0); no sign change before the bound
is reported as such (``None``; in the bootstrap as "beyond the bound").
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from synthetic.plans import canonical, elective_order, entrance_passed, official_spec, slot_credits, spec_plan

GRID = 4001
SCALE = 10.0          # width of the score scale: the scan bound


def course_rows(ctx, students, official: dict, solver_full: dict) -> pd.DataFrame:
    """One row per (student, plan, course) of the solver and official plans: credits, base expected
    score (both effects 0), years since enrollment, credits above the threshold, pass mark."""
    import synthetic.grades as G
    cur = ctx.cur
    p, _, diff = ctx.params(None)       # the same parameters for every student
    p0 = {**p, "year_effect": 0.0, "workload_effect": 0.0}
    rows = []
    for s in students:
        res = solver_full.get(str(s.id))
        if not res or not res.get("plan"):
            continue
        entry = set(entrance_passed(cur, s))
        order = elective_order(cur, s, ctx.seed)
        plans = {"solver": canonical(res["plan"]),
                 "official": {t: [c for c in cs if c not in entry]
                              for t, cs in spec_plan(cur, official_spec(cur, official, order)).items()}}
        for name, plan in plans.items():
            for sem in sorted(plan):
                cr = slot_credits(cur, s.specialization, plan[sem])
                load = sum(cr.values())
                year = ctx.year(sem)
                for c in plan[sem]:
                    b = ctx.difficulty(c, p, diff)
                    rows.append({"student": s.id, "plan": name, "credits": cr[c],
                                 "e0": G.expected_score(p0, s.theta, b, year, 1, load),
                                 "years": year - 1, "excess": max(0, load - p["workload_threshold"]),
                                 "pass_score": ctx.pass_score(c)})
    return pd.DataFrame(rows)


def _phi(x: np.ndarray) -> np.ndarray:
    from scipy.special import ndtr
    return ndtr(x)


def differences(rows: pd.DataFrame, which: str, grid: np.ndarray, noise_sd: float) -> tuple[np.ndarray, np.ndarray]:
    """(students, matrix students x grid) of solver minus official expected failed credits, with
    ``which`` = "workload" (penalty grid * excess) or "year" (grid * years) added to the score."""
    students = np.array(sorted(rows["student"].unique()))
    index = {s: i for i, s in enumerate(students)}
    out = np.zeros((len(students), len(grid)))
    shift = -rows["excess"].to_numpy(float) if which == "workload" else rows["years"].to_numpy(float)
    z = (rows["pass_score"].to_numpy(float)[:, None]
         - (rows["e0"].to_numpy(float)[:, None] + shift[:, None] * grid[None, :])) / noise_sd
    contrib = rows["credits"].to_numpy(float)[:, None] * _phi(z)
    sign = np.where(rows["plan"].to_numpy() == "solver", 1.0, -1.0)[:, None]
    np.add.at(out, rows["student"].map(index).to_numpy(), sign * contrib)
    return students, out


def first_crossing(grid: np.ndarray, mean: np.ndarray) -> float | None:
    """First grid value (linear interpolation) where ``mean`` changes sign relative to ``mean[0]``
    (moving away from grid[0]); None when it never does. ``mean[0] == 0`` counts as 0."""
    if mean[0] == 0:
        return float(grid[0])
    flip = np.nonzero(np.sign(mean) != np.sign(mean[0]))[0]
    if not len(flip):
        return None
    j = flip[0]
    x0, x1, y0, y1 = grid[j - 1], grid[j], mean[j - 1], mean[j]
    return float(x0 + (x1 - x0) * y0 / (y0 - y1)) if y1 != y0 else float(x1)


def _quantile(values: list[float], q: float) -> float:
    """Lower empirical quantile; ``inf`` (no crossing before the bound) sorts last."""
    v = sorted(values)
    return v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))]


def scan(rows: pd.DataFrame, which: str, direction: int, bound: float, noise_sd: float,
         n_boot: int, seed: int = 0) -> dict:
    grid = direction * np.linspace(0.0, bound, GRID)
    students, d = differences(rows, which, grid, noise_sd)
    mean = d.mean(axis=0)
    point = first_crossing(grid, mean)
    rng = np.random.default_rng(seed)
    boot = []
    n = len(students)
    for _ in range(n_boot):
        w = np.bincount(rng.integers(0, n, n), minlength=n) / n     # resample students
        x = first_crossing(grid, w @ d)
        boot.append(math.inf if x is None else abs(x))
    lo, hi = _quantile(boot, 0.025), _quantile(boot, 0.975)
    signed = lambda v: None if math.isinf(v) else direction * v   # noqa: E731
    ci = [signed(lo), signed(hi)] if direction > 0 else [signed(hi), signed(lo)]
    return {"assumption": which, "direction": direction, "bound": direction * bound, "students": n,
            "difference_at_0": float(mean[0]), "break_even": point,
            "ci95": ci, "boot_no_crossing": float(np.mean(np.isinf(boot))),
            "step": float(bound / (GRID - 1)),
            "curve": {"x": grid[:: (GRID - 1) // 200].tolist(), "mean": mean[:: (GRID - 1) // 200].tolist()}}


def analyze(ctx, students, official: dict, solver_full: dict, n_boot: int) -> dict:
    rows = course_rows(ctx, students, official, solver_full)
    if rows.empty:
        return {"scans": [], "note": "no solver plans"}
    noise_sd = ctx.grades["noise_sd"]
    scans = []
    max_excess = float(rows["excess"].max())
    if max_excess > 0:
        scans.append(scan(rows, "workload", +1, SCALE / max_excess, noise_sd, n_boot))
    max_years = float(rows["years"].max())
    if max_years > 0:
        for direction in (+1, -1):
            scans.append(scan(rows, "year", direction, SCALE / max_years, noise_sd, n_boot))
    note = "" if max_excess > 0 else "no plan has a term above the workload threshold: beta_L cannot matter"
    return {"scans": scans, "note": note, "max_excess": max_excess, "max_years": max_years,
            "threshold": ctx.grades["workload_threshold"]}


def meaning(s: dict, threshold: int) -> str:
    """One plain sentence for a scan result."""
    if s["break_even"] is None:
        return (f"no sign change up to {abs(s['bound']):.3g}: the solver-minus-official difference keeps its "
                f"sign ({s['difference_at_0']:+.3f} credits at 0) wherever scores are not pinned at 0")
    x = s["break_even"]
    better = "better" if s["difference_at_0"] < 0 else "worse"
    if s["assumption"] == "workload":
        return (f"solver plans stop being {better} than the official plan only if each credit above {threshold} "
                f"costs more than {x:.3f} points per course (a {threshold + 4}-credit term: {4 * x:.2f} points)")
    way = "later years easier" if x > 0 else "later years harder"
    return (f"solver plans stop being {better} than the official plan only if scores change by more than "
            f"{abs(x):.3f} points per year since enrollment ({way})")


def markdown(result: dict) -> str:
    lines = ["| Assumption scanned | Other held at | Direction | Difference at 0 | Break-even | 95% interval | "
             "Bootstrap without crossing | Meaning |", "|---|---|---|---|---|---|---|---|"]
    fmt = lambda v: "beyond bound" if v is None else f"{v:.3f}"   # noqa: E731
    for s in result.get("scans", []):
        name, other = ("beta_L", "beta_y = 0") if s["assumption"] == "workload" else ("beta_y", "beta_L = 0")
        lines.append(f"| {name} | {other} | {'+' if s['direction'] > 0 else '-'} | {s['difference_at_0']:+.3f} | "
                     f"{fmt(s['break_even'])} | [{fmt(s['ci95'][0])}, {fmt(s['ci95'][1])}] | "
                     f"{s['boot_no_crossing']:.0%} | {meaning(s, result['threshold'])} |")
    if result.get("note"):
        lines += ["", result["note"]]
    return "\n".join(lines)
