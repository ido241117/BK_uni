"""Read the exact values behind the report's evaluation figures, for the charts on the slides.

Run from anywhere: python charts/extract_charts.py [path to BK_uni/Latex]
Needs PyMuPDF. BK_uni is only read. The values come from the vector graphics of the figures:
positions are converted with the axis ticks, so nothing is read off by eye.
Writes one file for each curve of "runs proven within a given time", and prints the other values.
"""

import re
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
SOURCE = Path(sys.argv[1] if len(sys.argv) > 1 else "D:/U/DACN/Implementation/BK_uni/Latex") / "image/evaluation"

# Panels of the figure, left to right and top to bottom: name, highest labelled tick, expected totals
PANELS = [("A-core", 100, 99, 135), ("B-core", 80, 72, 84), ("D-core", 60, 30, 57),
          ("A-full", 100, 75, 116), ("B-full", 80, 63, 75), ("D-full", 60, 15, 39)]
TIME_LIMIT = 60


def load(name: str) -> tuple[list[dict], list[tuple]]:
    with pymupdf.open(SOURCE / name) as doc:
        return doc[0].get_drawings(), doc[0].get_text("words")


def scale(p0: float, v0: float, p1: float, v1: float):
    return lambda p: v0 + (p - p0) * (v1 - v0) / (p1 - p0)


def runs_proven() -> None:
    drawings, _ = load("fig_cactus.pdf")
    frames = [i for i, d in enumerate(drawings) if d["fill"] == (1, 1, 1)][1:]
    for (name, top, *totals), start, end in zip(PANELS, frames, [*frames[1:], len(drawings)]):
        panel = drawings[start:end]
        box = panel[0]["rect"]
        grid = [d["rect"] for d in panel if d["type"] == "s" and d["color"] and min(d["color"]) > 0.85]
        # Vertical grid lines: left edge, 1 s and 10 s. Horizontal ones: 0 up to the highest tick.
        xs = sorted(r.x0 for r in grid if r.width < 0.1 and r.x0 > box.x0 + 1)
        ys = sorted(r.y0 for r in grid if r.height < 0.1)
        log_time = scale(xs[0], 0, xs[1], 1)
        runs = scale(ys[-1], 0, ys[0], top)
        curves = [d for d in panel if len(d["items"]) > 12]
        for solver, curve, total in zip(("asp", "cpsat"), curves, totals):
            points = [curve["items"][0][1]] + [item[2] for item in curve["items"]]
            steps: dict[int, float] = {}
            for p in points:
                n = round(runs(p.y))
                steps.setdefault(n, 10 ** log_time(p.x))
            # Runs that finish at almost the same time are one step in the figure, so a count can be missing
            times = [t for _, t in sorted(steps.items())]
            if max(steps) != total or times != sorted(times):
                raise SystemExit(f"{name} {solver}: {max(steps)} runs, the report says {total}")
            rows = [f"{t:.4f} {n}" for n, t in sorted(steps.items())]
            # The curve stays flat from the last proof to the time limit
            rows.append(f"{max(TIME_LIMIT, times[-1]):.4f} {total}")
            (HERE / f"proven-{name}-{solver}.dat").write_text("seconds runs\n" + "\n".join(rows) + "\n",
                                                              encoding="utf-8", newline="\n")
            print(f"{name:7} {solver:6} {total:3} runs, first after {times[1]:.3f} s, last after {steps[total]:.1f} s")


def broken_encodings() -> None:
    drawings, words = load("fig_mutation.pdf")
    names = {round((w[1] + w[3]) / 2): w[4] for w in words if re.fullmatch(r"[a-z]+-[a-z0-9-]+", w[4]) and w[2] < 90}
    ticks = [d["rect"].x0 for d in drawings if d["fill"] == (0, 0, 0) and d["rect"].y0 > 184 and d["rect"].width < 0.1]
    rows = scale(min(ticks), 0, max(ticks), 20)
    bars = [d for d in drawings if d["type"] == "f" and d["fill"] != (1, 1, 1)]
    for bar in bars:
        r = bar["rect"]
        name = next(n for y, n in names.items() if abs(y - (r.y0 + r.y1) / 2) < 2)
        print(f"{name:24} {rows(r.x1):5.1f} rows, colour {tuple(round(c, 2) for c in bar['fill'])}")


def cohort_differences() -> None:
    drawings, _ = load("cohort_conditions_paired.pdf")
    metrics = [("Graduation semester", -2, 0), ("Tuition", -10, 0), ("Failed credits", -0.4, 0), ("First GPA", 0, 0.02)]
    frames = [i for i, d in enumerate(drawings) if d["fill"] == (1, 1, 1)][1:]
    for (metric, low, high), start, end in zip(metrics, frames, [*frames[1:], len(drawings)]):
        panel = drawings[start:end]
        grid = sorted(d["rect"].x0 for d in panel if d["type"] == "s" and min(d["color"]) > 0.8)
        value = scale(grid[0], low, grid[-1], high)
        lines = [d["rect"] for d in panel if d["type"] == "s" and d["rect"].height < 0.1 and d["rect"].width < 60]
        dots = [d["rect"] for d in panel if len(d["items"]) == 8]
        for condition, line, dot in zip("ABC", lines, dots):
            print(f"{metric:20} {condition}: {value((dot.x0 + dot.x1) / 2):7.3f} [{value(line.x0):7.3f}, {value(line.x1):7.3f}]")


if __name__ == "__main__":
    runs_proven()
    broken_encodings()
    cohort_differences()
