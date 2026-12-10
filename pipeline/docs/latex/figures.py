"""Figures and numbers of the synthetic-cohort sections of main.tex (reads stored outputs only).

    cd pipeline
    python docs/latex/figures.py

Inputs (written by the commands in docs/latex/NUMBERS.md): synthetic/data/main/,
synthetic/data/analysis/main/seeds.csv, evaluation/results/main/solver-asp_opt/,
evaluation/solver_vs_llm/frozen/testset.json, and the real records (synthetic.anchors.load).

Outputs in docs/latex/figures/: cohort_grad_k.pdf, cohort_paired.pdf, cohort_breakeven.pdf,
cohort_conditions.pdf and cohort_conditions_paired.pdf (conditions A, B and C side by side; B: evaluation/results/main/solver-asp_opt-preferred/,
C: evaluation/results/main-nosummer/solver-asp_opt-preferred/), realism_loads.pdf, realism_scores.pdf, and numbers.md (every number the text quotes from these
inputs that no generated report prints). Condition A: summers on for opted-in students, no
preferred load passed to the solver (``load_mapping = "none"``).
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pipeline/, for a run as a script

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from evaluation.plan_quality.visualize import PLAN_COLOR, mean_ci  # noqa: E402
from synthetic.anchors import load as load_records, real_rows, real_scores, synthetic_rows  # noqa: E402
from synthetic.curriculum import Curriculum  # noqa: E402
from synthetic.run import DATA, load_pool  # noqa: E402

PIPELINE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
POOL = DATA / "main"
RES = PIPELINE / "evaluation/results/main/solver-asp_opt"
TESTSET = PIPELINE / "evaluation/solver_vs_llm/frozen/testset.json"
INK, MUTED, GRID = "#0b0b0b", "#898781", "#e1e0d9"
# solver conditions (main.tex, "Solver conditions"): pool, output label, colour (one hue, three lightnesses)
CONDITIONS = {"A": ("main", "solver-asp_opt", "#1b4f8f"), "B": ("main", "solver-asp_opt-preferred", "#2a78d6"),
              "C": ("main-nosummer", "solver-asp_opt-preferred", "#8db8ec")}
COND_METRICS = (("grad_k", "Graduation semester"), ("cost", "Tuition (M VND)"),
                ("exp_failed_credits", "Expected failed credits"), ("gpa_first", "First-attempt GPA"))
W = 6.3   # inches, text width of main.tex (2 cm margins on A4 is wider; figures are scaled down)


def style() -> None:
    plt.rcParams.update({
        "font.family": "serif", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "pdf.fonttype": 42, "savefig.bbox": "tight",
    })


def save(fig, name: str) -> None:
    fig.savefig(OUT / name)
    plt.close(fig)


def resolve_line(full: dict) -> str:
    """Plans flagged after the first pass, re-solved at the longer limit, and which result was kept."""
    def vec(r):
        return tuple(o["value"] for o in r["objective"])
    re = {k: r for k, r in full.items() if "resolve" in r}
    kept = collections.Counter(r["resolve"]["kept"] for r in re.values())
    pairs = collections.Counter((vec(r["first_pass"]), vec(r["resolve"])) for r in re.values())
    limits = sorted({r["resolve"]["time_limit"] for r in re.values()})
    return (f"{len(re)} flagged of {len(full)}, limit {limits}, kept {dict(kept)}, "
            f"(first-pass vector, re-solve vector): {dict(pairs)}; "
            f"re-solve statuses {dict(collections.Counter(r['resolve']['status'] for r in re.values()))}")


def conditions_section() -> list[str]:
    """Conditions A, B and C side by side: the figure cohort_conditions.pdf and its numbers."""
    have = {}
    lines = ["## Conditions A, B and C", ""]
    for name, (pool, label, _) in CONDITIONS.items():
        res = PIPELINE / "evaluation/results" / pool / label
        if not (res / "summary.json").exists():
            lines.append(f"- condition {name}: no outputs in {res.relative_to(PIPELINE)}")
            continue
        have[name] = {"ev": pd.read_csv(res / "eval_full.csv", keep_default_na=False),
                      "summ": json.loads((res / "summary.json").read_text(encoding="utf-8")),
                      "be": json.loads((res / "breakeven.json").read_text(encoding="utf-8")),
                      "full": json.loads((res / "solver_full.json").read_text(encoding="utf-8"))}
    for name, d in have.items():
        ev, full = d["ev"], d["full"]
        lines.append(f"### Condition {name} (load mapping {d['summ']['solver']['load_mapping']})")
        for plan in ("solver", "official", "record"):
            sub = ev[ev.plan == plan]
            cells = []
            for col in ("grad_k", "cost", "summers", "exp_failed_credits", "warned_semesters", "gpa_first", "load_dev"):
                m, lo, hi, n = mean_ci(sub[col])
                cells.append(f"{col} {m:.2f} [{lo:.2f}, {hi:.2f}]")
            lines.append(f"- {plan} (n {len(sub)}): legal {int(sub.legal.astype(str).eq('True').sum())}; " + "; ".join(cells))
        for key in ("solver_minus_official", "solver_minus_record"):
            p = d["summ"]["full"]["paired"][key]
            lines.append(f"- {key}: " + "; ".join(f"{m} {v['mean']:+.2f} [{v['ci95'][0]:+.2f}, {v['ci95'][1]:+.2f}]"
                                                  for m, v in p.items()))
        first = collections.Counter((r.get("first_pass") or r)["stopped_by"] for r in full.values())
        lines.append(f"- first pass stopped by: {dict(first)}; final statuses: "
                     f"{dict(collections.Counter((r['raw_status'], r['stopped_by']) for r in full.values()))}")
        lines.append(f"- re-solve (step 3r): {resolve_line(full)}")
        sol = ev[ev.plan == "solver"].grad_k.astype(int)
        lines.append(f"- solver graduation semester: {dict(sorted(collections.Counter(sol).items()))}")
        for sc in d["be"]["scans"]:
            ci = sc["ci95"] or [None, None]
            lines.append(f"- break-even {sc['assumption']}{'+' if sc['direction'] > 0 else '-'}: difference at 0 "
                         f"{sc['difference_at_0']:+.3f}; break-even {sc['break_even']}; 95% CI {ci}; "
                         f"bootstrap share without crossing {sc['boot_no_crossing']:.2f}")
        lines.append("")
    if not have:
        return lines
    fig, a1 = plt.subplots(figsize=(W, 2.2))
    ks = sorted({int(k) for d in have.values() for k in d["ev"][d["ev"].plan == "solver"].grad_k})
    width = 0.8 / len(have)
    for i, (name, d) in enumerate(have.items()):
        c = collections.Counter(d["ev"][d["ev"].plan == "solver"].grad_k.astype(int))
        a1.bar(np.array(ks) + (i - (len(have) - 1) / 2) * width, [c.get(k, 0) for k in ks], width,
               label=f"Condition {name}", color=CONDITIONS[name][2])
    a1.axvline(8, color=PLAN_COLOR["official"], lw=0.9, ls="--", label="Official plan (8)")
    a1.set_xticks(ks)
    a1.set_xlabel("Main semester in which the solver plan graduates")
    a1.set_ylabel("Students")
    a1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4)
    save(fig, "cohort_conditions.pdf")
    fig, axes = plt.subplots(1, len(COND_METRICS), figsize=(W, 1.7), sharey=True)
    names = list(have)
    for ax, (metric, title) in zip(axes, COND_METRICS):
        for i, name in enumerate(names):
            v = have[name]["summ"]["full"]["paired"]["solver_minus_official"][metric]
            m, (lo, hi) = v["mean"], v["ci95"]
            ax.errorbar(m, i, xerr=[[m - lo], [hi - m]], fmt="o", ms=3.5, capsize=2, color=CONDITIONS[name][2])
        ax.axvline(0, color=MUTED, lw=0.8)
        ax.set_title(title, loc="left", fontsize=8)
        ax.grid(axis="y", visible=False)
        ax.margins(x=0.25)
    axes[0].set_yticks(range(len(names)))
    axes[0].set_yticklabels([f"Condition {n}" for n in names])
    axes[0].set_ylim(-0.6, len(names) - 0.4)
    axes[0].invert_yaxis()
    fig.supxlabel("Solver − official plan, paired by student (mean, 95% CI)", fontsize=8)
    fig.tight_layout()
    save(fig, "cohort_conditions_paired.pdf")
    return lines


def main() -> None:
    OUT.mkdir(exist_ok=True)
    style()
    cfg, _, _ = load_pool(POOL)
    cur = Curriculum(cfg)
    stu = pd.read_csv(POOL / "students.csv", keep_default_na=False)
    out = pd.read_csv(POOL / "outcomes.csv", keep_default_na=False)
    sem = pd.read_csv(POOL / "semesters.csv", keep_default_na=False)
    tx = pd.read_csv(POOL / "transcripts.csv", keep_default_na=False)
    tx["transfer"] = tx["transfer"].astype(str) == "True"
    tx["passed"] = tx["passed"].astype(str) == "True"
    tx["attempt"] = tx["attempt"].astype(int)
    ev = pd.read_csv(RES / "eval_full.csv", keep_default_na=False)
    summ = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    be = json.loads((RES / "breakeven.json").read_text(encoding="utf-8"))
    full = json.loads((RES / "solver_full.json").read_text(encoding="utf-8"))
    ts = json.loads(TESTSET.read_text(encoding="utf-8"))
    records = load_records(cfg)
    lines = ["# Numbers for main.tex (condition A)", "",
             "Written by `python docs/latex/figures.py` from stored outputs. Do not edit by hand.", ""]

    # --- Figure: graduation semester by plan -------------------------------------------------
    grad = out[out.status == "graduated"]
    counts = {"Agent record (graduates)": collections.Counter(grad.main_semesters.astype(int)),
              "Solver plan": collections.Counter(ev[ev.plan == "solver"].grad_k.astype(int)),
              "Official plan": collections.Counter(ev[ev.plan == "official"].grad_k.astype(int))}
    colors = [PLAN_COLOR["record"], PLAN_COLOR["solver"], PLAN_COLOR["official"]]
    ks = list(range(min(min(c) for c in counts.values()), max(max(c) for c in counts.values()) + 1))
    fig, ax = plt.subplots(figsize=(W, 2.3))
    width = 0.27
    for i, (label, c) in enumerate(counts.items()):
        ax.bar(np.array(ks) + (i - 1) * width, [c.get(k, 0) for k in ks], width, label=label, color=colors[i])
    ax.set_xticks(ks)
    ax.set_xlabel("Main semester in which the plan graduates")
    ax.set_ylabel("Students")
    ax.legend(ncol=1, loc="upper left")
    save(fig, "cohort_grad_k.pdf")
    lines += ["## Graduation semester (students per main semester)", ""]
    for label, c in counts.items():
        lines.append(f"- {label}: " + ", ".join(f"{k}: {c[k]}" for k in sorted(c)))
    lines.append("")

    # --- Figure: paired differences --------------------------------------------------------
    labels = {"grad_k": "Graduation semester", "exp_failed_credits": "Expected failed credits",
              "cost": "Tuition (M VND)", "gpa_first": "First-attempt GPA"}
    comps = [("solver_minus_official", "official", "official"), ("solver_minus_baseline", "baseline", "baseline"),
             ("solver_minus_record", "agent record", "record")]
    fig, axes = plt.subplots(2, 2, figsize=(W, 3.4))
    lines += ["## Paired differences, solver minus other plan (mean [95% bootstrap CI], n)", ""]
    for ax, (metric, title) in zip(axes.flat, labels.items()):
        for j, (key, name, color_key) in enumerate(comps):
            x = summ["full"]["paired"][key][metric]
            m, (lo, hi) = x["mean"], x["ci95"]
            ax.errorbar(m, j, xerr=[[m - lo], [hi - m]], fmt="o", color=PLAN_COLOR[color_key], capsize=2, ms=4)
            lines.append(f"- {metric}, solver - {name}: {m:+.3f} [{lo:+.3f}, {hi:+.3f}], n {x['n']}")
        ax.axvline(0, color=MUTED, lw=0.8)
        ax.set_yticks(range(len(comps)))
        ax.set_yticklabels([f"solver − {c[1]}" for c in comps])
        ax.set_ylim(-0.6, len(comps) - 0.4)
        ax.invert_yaxis()
        ax.set_title(title, loc="left")
        ax.grid(axis="y", visible=False)
    fig.tight_layout()
    save(fig, "cohort_paired.pdf")
    lines.append("")

    # --- Figure: break-even curves ---------------------------------------------------------
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, 2.3))
    lines += ["## Break-even scans (solver minus official expected failed credits)", ""]
    for sc in be["scans"]:
        name = f"{sc['assumption']}{'+' if sc['direction'] > 0 else '-'}"
        ci = sc["ci95"] or [None, None]
        lines.append(f"- {name}: difference at 0 {sc['difference_at_0']:+.3f}; break-even {sc['break_even']}; "
                     f"95% CI {ci}; bootstrap share without crossing {sc['boot_no_crossing']:.2f}; bound {sc['bound']}")
    for ax, assumption, limit, xlabel in ((a1, "workload", 0.02, r"$\beta_L$ (points per credit above 18)"),
                                          (a2, "year", 0.3, r"$\beta_y$ (points per year since enrollment)")):
        pts = []
        for sc in be["scans"]:
            if sc["assumption"] != assumption:
                continue
            pts += [(x, m) for x, m in zip(sc["curve"]["x"], sc["curve"]["mean"]) if abs(x) <= limit + 1e-12]
            if sc["break_even"] is not None:
                lo, hi = sc["ci95"]
                ax.axvspan(lo, hi, color=GRID, alpha=0.8, lw=0)
                ax.axvline(sc["break_even"], color=INK, lw=0.9)
        pts.sort()
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=PLAN_COLOR["solver"], lw=1.6)
        ax.axhline(0, color=MUTED, lw=0.8, ls="--")
        ax.set_xlabel(xlabel)
    a1.set_ylabel("Solver − official\n(expected failed credits)")
    fig.tight_layout()
    save(fig, "cohort_breakeven.pdf")
    lines.append("")

    # --- Figure: credits per main semester, synthetic vs real --------------------------------
    terms_r, _ = real_rows(cur, records)
    terms_s, _ = synthetic_rows(cur, sem, tx)
    rows = []
    for k in range(1, 9):
        r = terms_r[(~terms_r.summer) & (terms_r.k == k)].credits.tolist()
        v = terms_s[(~terms_s.summer) & (terms_s.k == k)].credits.astype(int)
        rows.append((k, r, float(v.median()), float(np.percentile(v, 10)), float(np.percentile(v, 90))))
    fig, ax = plt.subplots(figsize=(W / 2, 2.3))
    ks = [r[0] for r in rows]
    ax.fill_between(ks, [r[3] for r in rows], [r[4] for r in rows], color=GRID, lw=0, label="Synthetic 10th–90th pct.")
    ax.plot(ks, [r[2] for r in rows], color=PLAN_COLOR["solver"], lw=1.6, label="Synthetic median")
    for k, r, *_ in rows:
        ax.scatter([k + (i - (len(r) - 1) / 2) * 0.09 for i in range(len(r))], r, s=9, color=INK, zorder=3,
                   label="Real records" if k == 1 else None)
    ax.set_xticks(ks)
    ax.set_ylim(0, 26)
    ax.set_xlabel("Main semester")
    ax.set_ylabel("Credits registered")
    ax.legend(loc="lower left")
    save(fig, "realism_loads.pdf")

    # --- Figure: first-attempt scores, synthetic vs real -----------------------------------
    first = tx[(tx.attempt == 1) & ~tx.transfer]
    syn = first[first.score.astype(str) != ""].score.astype(float)
    rs = real_scores(records)
    rs = rs[rs["first"]].score.astype(float)
    bins = np.arange(0, 11)
    hs = np.histogram(syn.clip(0, 10), bins=bins)[0] / len(syn)
    hr = np.histogram(rs.clip(0, 10), bins=bins)[0] / len(rs)
    fig, ax = plt.subplots(figsize=(W / 2, 2.3))
    ax.bar(bins[:-1] + 0.5 - 0.2, hs, 0.4, color=PLAN_COLOR["solver"], label=f"Synthetic (n = {len(syn)})")
    ax.bar(bins[:-1] + 0.5 + 0.2, hr, 0.4, color=INK, label=f"Real, 3 records (n = {len(rs)})")
    ax.set_xticks(bins)
    ax.set_xlabel("First-attempt score (10-point scale)")
    ax.set_ylabel("Share of first attempts")
    ax.legend(loc="upper left")
    save(fig, "realism_scores.pdf")
    lines += ["## Realism", "",
              f"- synthetic first attempts {len(syn)}, mean {syn.mean():.2f}; real {len(rs)}, mean {rs.mean():.2f}",
              "- credits per main semester (k: real; synthetic median [p10, p90]): "
              + "; ".join(f"{k}: {r} {m:g} [{p10:g}, {p90:g}]" for k, r, m, p10, p90 in rows), ""]

    # --- Solver plan loads (condition A) ---------------------------------------------------
    stu.index = stu.id.astype(str)
    credit = {}
    for spec in set(stu.specialization) - {""}:
        credit.update(cur.credits(spec))
    main_l, summer_l, n_summers, optin = [], [], collections.Counter(), collections.Counter()
    for sid, r in full.items():
        ms, ss = [], []
        for t, cs in r["plan"].items():
            if cs:
                (ss if cur.is_summer(t) else ms).append(sum(credit[c] for c in cs))
        main_l += ms
        summer_l += ss
        n_summers[len(ss)] += 1
        optin[(str(stu.loc[sid].summer_opt_in), bool(ss))] += 1
    main_l, summer_l = np.array(main_l), np.array(summer_l)
    lines += ["## Solver plan loads (condition A)", "",
              f"- main terms {len(main_l)}: median {np.median(main_l):g}, min {main_l.min()}, max {main_l.max()}, "
              f"share >= 22 credits {np.mean(main_l >= 22):.3f}",
              f"- summers with courses {len(summer_l)}: credits {summer_l.min()} to {summer_l.max()}",
              f"- summers per plan: {dict(sorted(n_summers.items()))}; (summer opt-in, plan uses a summer): {dict(optin)}",
              f"- statuses: {dict(collections.Counter((r['raw_status'], r['stopped_by']) for r in full.values()))}",
              f"- plans with a term above 25 credits (S11 > 0): "
              f"{sum(1 for r in full.values() for o in r['objective'] if o['level'] == 'S11' and o['value'] > 0)}",
              f"- re-solve (step 3r): {resolve_line(full)}", ""]

    # --- Test set (frozen) -----------------------------------------------------------------
    C = ts["cases"]
    st = collections.Counter((c["result"]["cpsat"]["status"], c["result"]["opt"]["status"]) for c in C)
    sec = {s: [c["result"][s]["seconds"] for c in C] for s in ("cpsat", "opt")}
    tiers = {t: (min(c["features"]["remaining_required"] for c in C if c["tier"] == t),
                 max(c["features"]["remaining_required"] for c in C if c["tier"] == t)) for t in ("low", "medium", "high")}
    lines += ["## Test set (frozen)", "",
              f"- settings: {json.dumps({k: ts['settings'][k] for k in ('pool', 'seed', 'n_combos', 'time_limit', 'goals', 'built')})}",
              f"- summary: {json.dumps(ts['summary'])}",
              f"- cases {len(C)} by split {dict(collections.Counter(c['split'] for c in C))}; remaining required per tier {tiers}",
              f"- statuses (CP-SAT, optimized ASP): {dict(st)}",
              f"- CP-SAT seconds median {np.median(sec['cpsat']):.2f}, max {max(sec['cpsat']):.1f}; "
              f"optimized ASP median {np.median(sec['opt']):.2f}",
              f"- goal values differ: {sum(c['result']['cpsat']['value'] != c['result']['opt']['value'] for c in C)}; "
              f"invalid plans: {sum(bool(c['result'][s]['invalid']) for c in C for s in ('cpsat', 'opt'))}",
              f"- infeasible: {len(ts['infeasible'])}, mutations {dict(collections.Counter(i['mutation'] for i in ts['infeasible']))}, "
              f"statuses {dict(collections.Counter((i['result']['cpsat']['status'], i['result']['opt']['status']) for i in ts['infeasible']))}",
              f"- prompt characters: median {int(np.median([len(c['prompt']) for c in C]))}"]
    for c in C:
        a, b = c["result"]["cpsat"], c["result"]["opt"]
        if a["value"] != b["value"]:
            lines.append(f"- values differ in {c['id']}: CP-SAT {a['status']} {a['value']}, optimized ASP {b['status']} {b['value']}")
    spec = stu.set_index("id").specialization.replace("", "(no major)")
    factor = collections.Counter((k, v) for c in C for k, v in c["factors"].items())
    lines += [f"- factor levels over the {len(C)} cases: {dict(sorted(factor.items()))}",
              f"- specializations in the pool: {dict(sorted(collections.Counter(spec).items()))}",
              f"- specializations in the {len(C)} cases: "
              f"{dict(sorted(collections.Counter(spec[int(c['id'][1:4])] for c in C).items()))}", ""]

    lines += conditions_section()
    (OUT / "numbers.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
