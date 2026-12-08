"""Offering history -> each course's ``offered_terms`` in the HCMUT curricula (H8).

    cd pipeline
    python -m instances.importers.hcmut.offerings            # every instances/hcmut/curricula/*/curriculum.json
    python -m instances.importers.hcmut.offerings --years 24 25

Input: the database snapshot profiling/reports/hcmut/offering-history.json (``python -m
profiling.offerings --pull``; its figures are in offerings.md next to it).

Rule (team, 2026-12-06): only the latest academic years count, by default 2024-25 and 2025-26
(term codes 241-243, 251-253; QD 285 Dieu 6.1: ``YYS`` is part S of academic year 20YY-20YY+1).
- A course offered in that window gets ``offered_terms`` = the term types (1, 2, 3 = summer) it
  ran in there.
- A course with no offering in that window (never recorded, or not since) is assumed offered:
  ``offered_terms`` is left out, which means every term type.
Then the human reviews of instances/hcmut/offering-reviews.json replace the window's answer for
their courses; a review whose recorded ``window`` no longer matches is reported, so a new pull
cannot silently keep an outdated review. ``allowed_terms`` (a rule, e.g. no projects in summer) is
kept as it is; ``offered_in_summer`` is dropped (it is ``3 in offered_terms``).

Summer 243 is used only as an availability assumption under the same safeguards as every other
term (confirmed 2026-12-07): this recent window, missing-history assume-open, persistent human
reviews, named-term/request overrides, and optional ``offering_soft`` treatment. Its large record
count is not treated as proof that every listed class actually ran. See docs/core/CONSTRAINTS.md, H8.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

PIPELINE = Path(__file__).resolve().parents[3]
SNAPSHOT = PIPELINE / "profiling" / "reports" / "hcmut" / "offering-history.json"
CURRICULA = PIPELINE / "instances" / "hcmut" / "curricula"
REVIEWS = PIPELINE / "instances" / "hcmut" / "offering-reviews.json"
YEARS = ("24", "25")


def window_types(terms: list[str], years: tuple[str, ...] = YEARS) -> list[int] | None:
    """Term types a course ran in during ``years`` (two-digit), or None when it did not run there."""
    types = sorted({int(t[-1]) for t in terms if t[:2] in years})
    return types or None


def apply(curriculum: dict[str, Any], history: dict[str, list[str]],
          years: tuple[str, ...] = YEARS, reviews: dict[str, dict] | None = None) -> dict[str, Any]:
    """Set ``offered_terms`` of every course in place; returns counts of what was written and the
    reviewed courses whose recorded window differs from the current one (``stale``)."""
    counts: dict[str, Any] = {"window": 0, "assumed": 0, "reviewed": 0, "stale": []}
    for course in curriculum["courses"]:
        course.pop("offered_in_summer", None)
        types = window_types(history.get(course["id"], []), years)
        review = (reviews or {}).get(course["id"])
        if review is not None:
            if review.get("window") != types:
                counts["stale"].append(course["id"])
            course["offered_terms"] = list(review["offered_terms"])
            counts["reviewed"] += 1
        elif types is None:
            course.pop("offered_terms", None)
            counts["assumed"] += 1
        else:
            course["offered_terms"] = types
            counts["window"] += 1
    return counts


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--years", nargs="+", default=list(YEARS), help="two-digit academic years (default 24 25)")
    args = ap.parse_args(argv)
    history = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["history"]
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8"))["courses"] if REVIEWS.exists() else {}
    for path in sorted(CURRICULA.glob("*/curriculum.json")):
        cur = json.loads(path.read_text(encoding="utf-8"))
        counts = apply(cur, history, tuple(args.years), reviews)
        path.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{path.parent.name}: offered_terms from {'/'.join(args.years)} for {counts['window']} courses, "
              f"{counts['assumed']} assumed offered, {counts['reviewed']} by human review")
        if counts["stale"]:
            print(f"  WARNING: the window changed for reviewed courses {counts['stale']}: check {REVIEWS.name}")


if __name__ == "__main__":
    main()
