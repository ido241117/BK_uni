"""Report tables 1, 3, 4 and figure 2 of docs/Solver benchmark plan.md section 13, from the benchmark JSONL.

    cd pipeline
    python -m evaluation.solver_comparison.benchmark report     # writes them into results/benchmark.md
                                                                # and results/fig_cactus.png, fig_variants.png

Read-only on the results; nothing is run. Ground truth for the modes is the construction labels of the
frozen instance set (``labels`` of families C and F), matched to the ASP keys by the rules in ``EXPECT``
and ``_explain_hit`` / ``_repair_expect`` below.
"""
from __future__ import annotations

import ast
from collections import defaultdict
from pathlib import Path

SOLVERS = ("asp", "cpsat")
COLORS = {"asp": "#257de0", "cpsat": "#f47230"}      # categorical slots 1, 2 (dataviz palette, validated)
STYLES = {"asp": "-", "cpsat": "--"}
NAMES = {"asp": "ASP", "cpsat": "CP-SAT"}
REPORT_FIGS = Path(__file__).resolve().parents[2] / "docs" / "latex" / "figures"


def _pairs(runs: list[dict]) -> dict[tuple, list[dict]]:
    out = defaultdict(list)
    for r in runs:
        if "solver" in r:
            out[(r["family"], r["config"], r["instance"])].append(r)
    return out


def _proven(r: dict) -> bool:
    return r["status"] in ("OPTIMAL", "UNSAT")


# --- table 1 ---------------------------------------------------------------------------------

def instance_lines(gen: list[dict], rerun: list[dict]) -> list[str]:
    """Per family, configuration and solver, counted over (instance, configuration) pairs."""
    g, rr = _pairs(gen), _pairs(rerun)
    L = ["| Family | Config | Solver | Instances | Valid plan, every seed | Proven 60 s, every seed "
         "| Proven 60 s, some seed | Proven by 300 s | Best known reached | Open after 300 s |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    rows = defaultdict(lambda: [0] * 7)
    for key, rs in g.items():
        allr = rs + rr.get(key, [])
        vals = [tuple(r["value"]) for r in allr if r["value"] is not None]
        best = min(vals) if vals else None
        for s in SOLVERS:
            mine = [r for r in rs if r["solver"] == s]
            late = [r for r in rr.get(key, []) if r["solver"] == s]
            if not mine:
                continue
            c = rows[(key[0], key[1], s)]
            by300 = any(map(_proven, mine)) or any(map(_proven, late))
            myvals = [tuple(r["value"]) for r in mine + late if r["value"] is not None]
            c[0] += 1
            c[1] += all(r["value"] is not None and not r["invalid"] for r in mine)
            c[2] += all(map(_proven, mine))
            c[3] += any(map(_proven, mine))
            c[4] += by300
            c[5] += bool(myvals) and min(myvals) == best
            c[6] += not by300
    for (fam, cfg, s), c in sorted(rows.items()):
        L.append(f"| {fam} | {cfg} | {NAMES[s]} | " + " | ".join(map(str, c)) + " |")
    return L


def open_pairs(gen: list[dict], rerun: list[dict]) -> list[tuple]:
    """(instance, configuration) pairs no solver proved, at 60 s or in the 300 s rerun."""
    g, rr = _pairs(gen), _pairs(rerun)
    return sorted((k[2], k[1]) for k, rs in g.items() if not any(map(_proven, rs + rr.get(k, []))))


# --- timing noise -------------------------------------------------------------------------

def timing_lines(gen: list[dict], rerun: list[dict]) -> list[str]:
    """Seed spread of proven runs, and where unproven runs stopped relative to their limit."""
    import statistics as st
    proven = defaultdict(list)
    for r in gen:
        if "solver" in r and r["status"] == "OPTIMAL":
            proven[(r["instance"], r["config"], r["solver"])].append(r["seconds"])
    L = ["| Solver | Pairs proven on all 3 seeds | Seed spread median s | max s | Unproven runs "
         "| ended, s relative to the limit | ended > 0.5 s before the limit |", "|---|---|---|---|---|---|---|"]
    for s in SOLVERS:
        sp = [max(v) - min(v) for (_, _, so), v in proven.items() if so == s and len(v) == 3]
        un = [r for r in gen + rerun if r.get("solver") == s and not _proven(r)]
        early = [r for r in un if r["seconds"] < r["limit"] - 0.5]
        ends = [r["seconds"] - r["limit"] for r in un]
        L.append(f"| {NAMES[s]} | {len(sp)} | {st.median(sp):.2f} | {max(sp):.2f} | {len(un)} "
                 f"| {min(ends):+.1f} to {max(ends):+.1f} | {len(early)} |")
    return L


# --- table 3 ---------------------------------------------------------------------------------

def _depth(r: dict, goals: list[str]) -> int:
    """Goal levels proven: CP-SAT proves stage by stage; clingo proves all levels at once or none."""
    if r["solver"] == "asp":
        return len(goals) if _proven(r) else 0
    return (r.get("size") or {}).get("stages_proven", 0)


def depth_lines(gen: list[dict], rerun: list[dict]) -> list[str]:
    """Deepest goal level proven per (instance, configuration): best seed at 60 s, then with the 300 s rerun."""
    g, rr = _pairs(gen), _pairs(rerun)
    goals = {}
    for key, rs in g.items():
        st = [r["size"]["stage_goals"] for r in rs + rr.get(key, [])
              if r["solver"] == "cpsat" and r.get("size") and r["size"].get("stage_goals")]
        goals[key] = st[0] if st else []
    counts = defaultdict(lambda: defaultdict(int))
    for key, rs in g.items():
        for s in SOLVERS:
            d60 = max((_depth(r, goals[key]) for r in rs if r["solver"] == s), default=0)
            d300 = max([d60] + [_depth(r, goals[key]) for r in rr.get(key, []) if r["solver"] == s])
            name = lambda d: "all" if d and d == len(goals[key]) else (goals[key][d - 1] if d else "none")
            counts[(key[1], s, "60 s")][name(d60)] += 1
            counts[(key[1], s, "300 s")][name(d300)] += 1
    order = {"none": -1, "all": 98}
    for gl in goals.values():
        for i, x in enumerate(gl):
            order.setdefault(x, i)
    L = ["| Config | Solver | Limit | Deepest level proven (all = every level): instances |", "|---|---|---|---|"]
    for (cfg, s, lim), c in sorted(counts.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] != "60 s")):
        cells = ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: order.get(kv[0], 99)))
        L.append(f"| {cfg} | {NAMES[s]} | {lim} | {cells} |")
    return L


# --- table 4 ---------------------------------------------------------------------------------

def _keys(found) -> list[tuple]:
    """Check stores [family, str(arg)]; explain and repair store str((family, arg))."""
    out = []
    for k in found:
        if isinstance(k, list) and len(k) == 2:
            fam, arg = k
            try:
                arg = ast.literal_eval(arg)
            except (ValueError, SyntaxError):
                pass
            out.append((fam, arg))
        else:
            out.append(ast.literal_eval(k))
    return out


def _edit_key(e: dict):
    """The ASP key a draft edit must produce in check mode (None: not representable in ASP)."""
    kind = e["edit"]
    if kind == "before_prerequisite":
        return lambda k: k == ("m3", (e["course"], e["prerequisite"]))
    if kind == "exceed_cap":
        return lambda k: k[0] == "cap" and str(k[1]) == e["to"]   # term parsed as int
    if kind == "retake_passed":
        return lambda k: k == ("p4", e["course"])
    if kind == "drop_compulsory":
        return lambda k: k[0] == "grad" and isinstance(k[1], tuple) and k[1][0] == "comp"
    return None


def _cause_hit(cause: dict, keys: list[tuple]) -> bool:
    """Does one explanation (or correction set) name the injected cause?"""
    c = cause["cause"]
    if c == "deadline_before_minimum":    # the calendar ends at the deadline: a graduation requirement is unmet
        return any(k[0] == "grad" for k in keys)
    if c == "load_cap_too_low":
        return any(k[0] == "cap" for k in keys)
    if c == "course_not_offered":
        return ("m1", cause["course"]) in keys
    if c == "pin_before_prerequisite":
        return any(k[0] == "pin" and k[1][0] == cause["course"] for k in keys)
    raise ValueError(c)


def _causes(labels: dict) -> list[dict]:
    return labels["causes"] if labels["cause"] == "two_causes" else [labels]


def _repairable(cause: dict) -> bool:
    """Repair gives up student decisions only (planner.lp ``soft``): a cap or a pin. A deadline is the
    end of the ASP calendar and an offering is a hard rule, so neither has a correction set."""
    return cause["cause"] in ("load_cap_too_low", "pin_before_prerequisite")


def mode_lines(modes: list[dict], instances: dict) -> list[str]:
    by = {(r["instance"], r["mode"]): r for r in modes if "mode" in r}
    L = ["Check (family F drafts): a draft is correct when every edit's key is found and nothing else "
         "(the unmet total that comes with a dropped compulsory course allowed).", "",
         "| Edits | Drafts | Checked | Correct | Not checkable |", "|---|---|---|---|---|"]
    rows = defaultdict(lambda: [0, 0, 0, []])
    for iid, inst in sorted(instances.items()):
        if inst.family != "F" or (iid, "check") not in by:
            continue
        r, edits = by[(iid, "check")], inst.labels["edits"]
        c = rows[len(edits)]
        c[0] += 1
        if "error" in r:
            c[3].append(iid.split("-")[0])
            continue
        c[1] += 1
        keys = _keys(r["found"])
        tests = [_edit_key(e) for e in edits]
        allowed = lambda k: any(t(k) for t in tests if t) or (
            k == ("grad", "total") and any(e["edit"] == "drop_compulsory" for e in edits))
        c[2] += all(t and any(t(k) for k in keys) for t in tests) and all(map(allowed, keys))
    for n, (d, ch, ok, bad) in sorted(rows.items()):
        L.append(f"| {n} | {d} | {ch} | {ok} | {len(bad)} ({', '.join(bad)}) |" if bad else f"| {n} | {d} | {ch} | {ok} | 0 |")
    L += ["", "Explain and repair (family C, ground truth = the injected cause; repair is expected to return "
          "no set when a cause is not a student decision).", "",
          "| Cause | Inputs | Explain: some set | Explain: names every cause | Explain: complete "
          "| Repair: expected sets | Repair: correct | Repair: cut by 60 s |", "|---|---|---|---|---|---|---|---|"]
    rows = defaultdict(lambda: [0] * 7)
    for iid, inst in sorted(instances.items()):
        if inst.family != "C" or (iid, "explain") not in by:
            continue
        ex, rp, causes = by[(iid, "explain")], by.get((iid, "repair")), _causes(inst.labels)
        mus = [_keys(m) for m in ex.get("found") or []]
        c = rows[inst.labels["cause"]]
        c[0] += 1
        c[1] += bool(mus)
        c[2] += all(any(_cause_hit(x, m) for m in mus) for x in causes)
        c[3] += bool((ex.get("explain_status") or {}).get("complete"))
        expect = all(map(_repairable, causes))
        c[4] += expect
        if rp is not None:
            sets = [_keys(s) for s in rp.get("found") or []]
            done = (rp.get("repair_status") or {}).get("complete", False)
            c[5] += (bool(sets) and all(any(_cause_hit(x, s) for x in causes) for s in sets)) if expect \
                else (done and not sets)
            c[6] += not done
    for cause, c in sorted(rows.items()):
        L.append(f"| {cause} | " + " | ".join(map(str, c)) + " |")
    return L


# --- figure 2 --------------------------------------------------------------------------------

def figures(gen: list[dict], out: Path) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": "#e5e5e5", "grid.linewidth": 0.6})
    runs = [r for r in gen if "solver" in r]
    fams, cfgs = sorted({r["family"] for r in runs}), ("core", "full")
    fig, axes = plt.subplots(len(cfgs), len(fams), figsize=(7.2, 4.6), sharex=True, sharey="col")
    for i, cfg in enumerate(cfgs):
        for j, fam in enumerate(fams):
            ax = axes[i][j]
            for s in SOLVERS:
                rs = [r for r in runs if r["family"] == fam and r["config"] == cfg and r["solver"] == s]
                t = sorted(r["seconds"] for r in rs if _proven(r))
                ax.step([0] + t, range(len(t) + 1), where="post", color=COLORS[s], ls=STYLES[s], lw=2,
                        label=f"{NAMES[s]} ({len(t)}/{len(rs)})")
                ax.axhline(len(rs), color="#9c9c9c", lw=0.8, ls=":")
            ax.set_title(f"{fam}, {cfg}", fontsize=9)
            ax.set_xscale("symlog", linthresh=1)
            ax.set_xlim(0, 60)
            ax.legend(frameon=False, fontsize=7, loc="lower right")
            if i == len(cfgs) - 1:
                ax.set_xlabel("seconds")
            if j == 0:
                ax.set_ylabel("runs proven")
    fig.tight_layout()
    p1 = out / "fig_cactus.png"
    fig.savefig(p1, dpi=200)
    fig.savefig(p1.with_suffix(".pdf"))
    fig.savefig(REPORT_FIGS / p1.with_suffix(".pdf").name)   # the report includes this copy
    plt.close(fig)

    d = [r for r in runs if r["family"] == "D"]
    variants = sorted({r["variant"] for r in d})
    fig, axes = plt.subplots(1, len(cfgs), figsize=(7.2, 2.6), sharey=True)
    w = 0.38
    for ax, cfg in zip(axes, cfgs):
        for k, s in enumerate(SOLVERS):
            xs, ys, ns = [], [], []
            for v, var in enumerate(variants):
                rs = [r for r in d if r["variant"] == var and r["config"] == cfg and r["solver"] == s]
                xs.append(v + (k - 0.5) * (w + 0.02))
                ys.append(sum(map(_proven, rs)))
                ns.append(len(rs))
            bars = ax.bar(xs, ys, w, color=COLORS[s], label=NAMES[s], edgecolor="white", linewidth=1)
            for b, y, n in zip(bars, ys, ns):
                ax.text(b.get_x() + b.get_width() / 2, y + 0.2, f"{y}/{n}", ha="center", fontsize=7)
        ax.set_xticks(range(len(variants)), variants)
        ax.set_title(f"family D, {cfg}: runs proven at 60 s", fontsize=9)
        ax.grid(axis="x", visible=False)
        ax.legend(frameon=False, fontsize=7)
    axes[0].set_ylabel("runs proven")
    fig.tight_layout()
    p2 = out / "fig_variants.png"
    fig.savefig(p2, dpi=200)
    fig.savefig(p2.with_suffix(".pdf"))
    fig.savefig(REPORT_FIGS / p2.with_suffix(".pdf").name)   # the report includes this copy
    plt.close(fig)
    return [p1, p2]
