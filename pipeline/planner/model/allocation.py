"""Whole-course allocation of credited courses to curriculum groups.

Normalized free-elective groups have native placeholder slots in ``members`` and
additional origin/outside candidates in ``_free_candidates``.  A course may be
allocated to at most one group; fractional excess credits never move between
groups.
"""
from __future__ import annotations

from typing import Any, Iterator


def effective_members(group: dict[str, Any]) -> tuple[str, ...]:
    """Return native members plus free-elective allocation candidates, without duplicates."""
    return tuple(dict.fromkeys([*group["members"], *(group.get("_free_candidates") or [])]))


def _sat_subsets(
    group: dict[str, Any],
    candidates: list[str],
    credits: dict[str, int],
) -> Iterator[tuple[str, ...]]:
    """Yield minimal subsets satisfying one group's credit/count minima.

    Extra courses need not be allocated: leaving one unallocated is always an
    option.  ``max_count`` therefore only bounds the origin allocation and does
    not prevent other courses from being considered by a later free group.
    """
    need_credits = group.get("required_credits") or 0
    need_count = group.get("required_count") or 0
    max_count = group.get("max_count")

    def visit(start: int, chosen: tuple[str, ...], earned: int) -> Iterator[tuple[str, ...]]:
        count = len(chosen)
        if earned >= need_credits and count >= need_count:
            yield chosen
            return
        if max_count is not None and count >= max_count:
            return
        left = candidates[start:]
        if count + len(left) < need_count:
            return
        if earned + sum(credits[c] for c in left) < need_credits:
            return
        for i in range(start, len(candidates)):
            course = candidates[i]
            yield from visit(i + 1, (*chosen, course), earned + credits[course])

    yield from visit(0, (), 0)


def allocate_groups(
    fixture: dict[str, Any],
    credited: set[str],
    *,
    require_compulsory: bool = True,
) -> dict[str, int] | None:
    """Return a course -> zero-based group-index witness, or ``None`` if impossible.

    Compulsory courses are fixed to their groups.  Elective groups are assigned
    one at a time with backtracking over whole-course subsets.  The smallest
    remaining candidate pool is handled first, which keeps ordinary KHMT-sized
    instances small while retaining sound behavior for nonuniform credits.
    """
    credits = {row["code"]: row["credits"] for row in fixture["courses"]}
    groups = fixture["course_groups"]
    allocation: dict[str, int] = {}
    for k, group in enumerate(groups):
        if group["kind"] != "required":
            continue
        if require_compulsory and any(course not in credited for course in group["members"]):
            return None
        for course in group["members"]:
            allocation[course] = k

    electives = [k for k, group in enumerate(groups) if group["kind"] == "elective"]

    def search(left: tuple[int, ...]) -> bool:
        if not left:
            return True

        def candidates_for(k: int) -> list[str]:
            return [c for c in effective_members(groups[k]) if c in credited and c not in allocation]

        k = min(left, key=lambda j: (len(candidates_for(j)), j))
        for subset in _sat_subsets(groups[k], candidates_for(k), credits):
            allocation.update({course: k for course in subset})
            rest = tuple(j for j in left if j != k)
            if search(rest):
                return True
            for course in subset:
                del allocation[course]
        return False

    return allocation if search(tuple(electives)) else None
