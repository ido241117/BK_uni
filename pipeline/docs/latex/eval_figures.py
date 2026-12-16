"""Tables and figures of the correctness cases (Q1) and of the benchmark instances (appendix) of main.tex.
Reads stored outputs only; prints every number it writes.

    cd pipeline
    python docs/latex/eval_figures.py

Inputs: evaluation/constraint_cases/results/report.md and mutation.md (written by
``python -m evaluation.constraint_cases.run_cases`` and ``python -m evaluation.constraint_cases.mutation``),
evaluation/frozen/instance_set.json (``python -m evaluation.instance_set build``).

Outputs in docs/latex/figures/: tab_constraint_families.tex (rows of the table "Constraint cases by constraint
family"), fig_mutation.pdf, tab_instance_families.tex (rows of the table "Benchmark instances"),
fig_instances.pdf, and eval_numbers.md (the printed numbers).
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pipeline/, for a run as a script

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from docs.latex.figures import INK, MUTED, OUT, W, save, style  # noqa: E402

PIPELINE = Path(__file__).resolve().parents[2]
CASES = PIPELINE / "evaluation/constraint_cases/results"
INSTANCES = PIPELINE / "evaluation/frozen/instance_set.json"
GROUP_COLOR = {"core rule": "#1b4f8f", "bound O6": "#2a78d6", "retake": "#5b9be0",
               "elective class": "#8db8ec", "request rule": "#b9d3f2", "surplus": "#dfeaf9"}
PROGRESS = ("early", "middle", "late")
FAILS = ("0", "1", "2+")
FAMILY_NAME = {"A": "unmodified cut states", "B": "requests", "C": "infeasible", "D": "controlled variants", "F": "check drafts"}


def table_rows(path: Path, header: str) -> list[list[str]]:
    """Cells of the markdown table whose header line starts with ``header``."""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith(header))
    out = []
    for l in lines[start + 2:]:
        if not l.startswith("|"):
            break
        out.append([c.strip() for c in l.strip().strip("|").split("|")])
    return out


def constraint_families() -> tuple[list[tuple], list[str]]:
    """Per constraint family: cases, check, solve, rows, brute-force rows, passed rows."""
    fam = collections.OrderedDict()
    current = None
    for c in table_rows(CASES / "report.md", "| Case |"):
        case, kind, bf, result = c[0], c[1], c[4], c[8]
        if not case.startswith("↳"):
            current = case.split("/")[0]
            f = fam.setdefault(current, collections.Counter())
            f["cases"] += 1
            f[kind] += 1
        f = fam[current]
        f["rows"] += 1
        f["bf"] += bf != "not used"
        f["pass"] += result == "pass"
    rows = [(name, f["cases"], f["check"], f["solve"], f["rows"], f["bf"], f["pass"]) for name, f in fam.items()]
    tot = tuple(sum(r[i] for r in rows) for i in range(1, 7))
    tex = [f"\\texttt{{{n.replace('_', '\\_')}}} & {a} & {b} & {c} & {d} & {e} & {g}\\\\" for n, a, b, c, d, e, g in rows]
    tex += ["\\midrule", "all & " + " & ".join(str(x) for x in tot) + "\\\\"]
    tex = ["\\begin{tabular}{@{}lrrrrrr@{}}", "\\toprule",
           "\\textbf{Constraint family} & \\textbf{Cases} & \\textbf{Check} & \\textbf{Solve} & \\textbf{Rows} & "
           "\\textbf{Brute force} & \\textbf{Passed}\\\\", "\\midrule"] + tex + ["\\bottomrule", "\\end{tabular}"]
    (OUT / "tab_constraint_families.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    lines = ["## Constraint cases by constraint family (`constraint_cases/results/report.md`)", "",
             "family, cases, check, solve, rows, brute-force rows, passed rows"]
    lines += [", ".join(str(x) for x in r) for r in rows] + ["all, " + ", ".join(str(x) for x in tot),
                                                             f"families: {len(rows)}", ""]
    return rows, lines


def mutation() -> list[str]:
    rows = table_rows(CASES / "mutation.md", "| Mutant |")
    total = re.search(r"^Rows: (\d+)", (CASES / "mutation.md").read_text(encoding="utf-8"), re.M).group(1)
    data = [(r[0], r[2], int(r[4])) for r in rows]
    fig, ax = plt.subplots(figsize=(W, 3.2))
    y = list(range(len(data)))[::-1]
    ax.barh(y, [d[2] for d in data], color=[GROUP_COLOR[d[1]] for d in data], height=0.7)
    for yi, d in zip(y, data):
        ax.text(d[2] + 0.2, yi, str(d[2]), va="center", fontsize=7, color=INK)
    ax.set_yticks(y, [d[0] for d in data], fontsize=7)
    ax.set_xlabel(f"constraint-case rows that fail on the broken encoding (of {total})")
    ax.grid(axis="y", visible=False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in GROUP_COLOR.values()]
    # the groups of mutation.md, named with the report's term ("constraint", not "rule")
    labels = [g.replace("rule", "constraint") for g in GROUP_COLOR]
    ax.legend(handles, labels, loc="lower right", title="broken constraint", title_fontsize=7.5)
    save(fig, "fig_mutation.pdf")
    caught = sum(1 for d in data if d[2] > 0)
    lines = ["## Mutation check (`constraint_cases/results/mutation.md`)", "",
             f"mutants: {len(data)}; caught (at least one row fails): {caught}; rows failed min {min(d[2] for d in data)}, "
             f"max {max(d[2] for d in data)}"]
    lines += [f"{n} ({g}): {k}" for n, g, k in data] + [""]
    return lines


def instances() -> list[str]:
    I = json.loads(INSTANCES.read_text(encoding="utf-8"))["instances"]
    fam = collections.defaultdict(list)
    for x in I:
        fam[x["family"]].append(x)
    cnt = lambda xs: collections.Counter(xs)  # noqa: E731
    desc = {}
    a = fam["A"]
    desc["A"] = ("progress early/middle/late: " + "/".join(str(cnt(x["labels"]["progress"] for x in a)[p]) for p in PROGRESS)
                 + "; open failed courses 0/1/2+: " + "/".join(str(cnt(x["labels"]["fails"] for x in a)[f]) for f in FAILS))
    b = fam["B"]
    kinds = cnt(r["kind"] for x in b for r in x["labels"]["requests"])
    desc["B"] = ("requests 0/1--2/3+: " + "/".join(str(cnt(x["labels"]["level"] for x in b)[l]) for l in ("0", "1-2", "3+"))
                 + "; " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in kinds.most_common()))
    c = cnt(x["labels"]["cause"] for x in fam["C"])
    desc["C"] = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in c.items())
    d = fam["D"]
    desc["D"] = (", ".join(f"{k} {v}" for k, v in sorted(cnt(x["variant"] for x in d).items()))
                 + f"; {len({x['id'].split('-')[1] for x in d})} students")
    f = fam["F"]
    edits = cnt(e["edit"] for x in f for e in x["labels"]["edits"])
    desc["F"] = ("edits 1/2/3: " + "/".join(str(cnt(len(x["labels"]["edits"]) for x in f)[n]) for n in (1, 2, 3))
                 + "; " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in edits.most_common()))
    order = ("A", "B", "C", "D", "F")
    ks = {k: cnt(x["state"]["k"] for x in fam[k]) for k in order}
    kmax = max(max(c) for c in ks.values())
    tex = [f"{k} & {FAMILY_NAME[k]} & {len(fam[k])} & "
           + " & ".join(str(ks[k][j]) for j in range(1, kmax + 1)) + f" & {desc[k]}\\\\" for k in order]
    tex += ["\\midrule", f"all & & {len(I)} & " + " & ".join(str(sum(ks[k][j] for k in order)) for j in range(1, kmax + 1))
            + " & \\\\"]
    head = ["\\begin{tabular}{@{}llr" + "r" * kmax + ">{\\raggedright\\arraybackslash}p{5.2cm}@{}}", "\\toprule",
            f"& & & \\multicolumn{{{kmax}}}{{c}}{{\\textbf{{main semesters finished ($k$)}}}} & \\\\",
            f"\\cmidrule(lr){{4-{3 + kmax}}}",
            "\\textbf{Family} & \\textbf{Name} & \\textbf{Instances} & "
            + " & ".join(f"\\textbf{{{j}}}" for j in range(1, kmax + 1)) + " & \\textbf{Construction}\\\\", "\\midrule"]
    tex = head + tex + ["\\bottomrule", "\\end{tabular}"]
    (OUT / "tab_instance_families.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(W, 2.4), gridspec_kw={"width_ratios": [1, 1.6]})
    grid = [[sum(1 for x in a if x["labels"]["progress"] == p and x["labels"]["fails"] == fl) for fl in FAILS]
            for p in PROGRESS]
    ax1.imshow(grid, cmap="Blues", vmin=0, vmax=max(max(r) for r in grid) * 1.6)
    for i, r in enumerate(grid):
        for j, v in enumerate(r):
            ax1.text(j, i, str(v), ha="center", va="center", fontsize=8, color=INK)
    ax1.set_xticks(range(3), FAILS)
    ax1.set_yticks(range(3), PROGRESS)
    ax1.set_xlabel("open failed courses")
    ax1.set_title("family A: instances per cell", fontsize=8.5)
    ax1.grid(False)
    bottom = [0] * len(order)
    shades = ["#e7eef8", "#c6d9f1", "#9dbfe8", "#6f9fdb", "#4380cb", "#2a62ab", "#1b4f8f"]
    for j in range(1, kmax + 1):
        vals = [ks[k][j] for k in order]
        ax2.bar(order, vals, bottom=bottom, color=shades[j - 1], label=str(j), edgecolor="white", linewidth=0.4)
        bottom = [b + v for b, v in zip(bottom, vals)]
    for i, k in enumerate(order):
        ax2.text(i, bottom[i] + 0.8, str(bottom[i]), ha="center", fontsize=7.5, color=INK)
    ax2.set_ylabel("instances")
    ax2.set_title("instances by family and main semesters finished ($k$)", fontsize=8.5)
    ax2.legend(title="$k$", ncol=1, bbox_to_anchor=(1.0, 1.0), loc="upper left", title_fontsize=7.5)
    ax2.grid(axis="x", visible=False)
    ax2.set_ylim(0, max(bottom) * 1.15)
    for s in ("left", "bottom"):
        ax2.spines[s].set_color(MUTED)
    save(fig, "fig_instances.pdf")

    lines = ["## Benchmark instances (`evaluation/frozen/instance_set.json`)", "", f"total: {len(I)}"]
    for k in order:
        lines.append(f"{k} ({FAMILY_NAME[k]}): {len(fam[k])}; {desc[k]}; k 1..{kmax}: "
                     + ", ".join(str(ks[k][j]) for j in range(1, kmax + 1)))
    lines.append("A grid (rows early/middle/late, columns 0/1/2+): " + "; ".join(" ".join(map(str, r)) for r in grid))
    return lines + [""]


def main() -> None:
    style()
    _, lines = constraint_families()
    lines += mutation() + instances()
    text = "\n".join(["# Numbers of eval_figures.py (generated, do not edit)", ""] + lines)
    (OUT / "eval_numbers.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
