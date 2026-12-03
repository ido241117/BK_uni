"""Every ASP version of the study on the constraint cases (evaluation/constraint_cases): does each
version still give the hand answer? Writes results/version_grid.md.

    python -m evaluation.asp_speed_study.version_grid       # ~2.5 min

Versions: old, old with each patch alone / cumulative / all but one (engines.PATCHES), new and its
edits, and the optimized encoding with each optimization removed (engines.OPT_EDITS).
"""
from __future__ import annotations

from pathlib import Path

from evaluation.asp_speed_study.engines import OPT_EDITS, PATCH_ORDER
from evaluation.constraint_cases.run_cases import run_all, write_report
from evaluation.constraint_cases.solvers import AspVersion

REPORT = Path(__file__).parent / "results" / "version_grid.md"
ALL = "+".join(PATCH_ORDER)
# Versions in the per-case table, then every version of the ablation (results/ablation.md).
MAIN = {"Old": "old", "Patched (all)": f"patched:{ALL}", "New": "new"}
VARIANTS = (["old"] + [f"patched:{p}" for p in PATCH_ORDER]
            + [f"patched:{'+'.join(PATCH_ORDER[:k])}" for k in range(2, len(PATCH_ORDER))]
            + [f"patched:{ALL}"]
            + [f"patched:{'+'.join(q for q in PATCH_ORDER if q != p)}" for p in PATCH_ORDER]
            + ["new", "new:noenf", "new:sym"])
VARIANTS = list(dict.fromkeys(VARIANTS))  # the 5-patch prefix is also 'all patches - grad'
# Part 2: the optimized encoding and its versions with one optimization removed.
OPTIMIZED = ["opt"] + [f"opt:{e}" for e in OPT_EDITS]
NOTE = ("Version names: `engines/__init__.py` PATCHES (old + the listed patches); `new:noenf` is new "
        "without the enf/2 switches; `opt` is `versions/optimized.lp` and `opt:<x>` "
        "the same with optimization x removed (OPT_EDITS).")


if __name__ == "__main__":
    versions = VARIANTS + OPTIMIZED
    rows = run_all({v: AspVersion(v) for v in versions})
    write_report(rows, REPORT, title="ASP versions on the constraint cases", main=MAIN, notes=[NOTE],
                 command="python -m evaluation.asp_speed_study.version_grid")
    failed = sum(any(e["problems"] for e in r["engines"].values()) for r in rows)
    print(f"{len(rows)} rows, {len(versions)} versions, {failed} rows with a failure. Report: {REPORT}")
