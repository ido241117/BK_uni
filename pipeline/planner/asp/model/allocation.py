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


def over_cap(group: dict[str, Any], done: set[str], credits: dict[str, int]) -> int:
    """Credits of a capped group's members in ``done`` (passed or planned) above its cap.

    A group with ``max_credits`` (min = max) may not be exceeded: taking more of its courses
    breaks the regulation, whether in the record or in the plan. It is not surplus, so its
    members are never free-elective candidates (``normalize``). 0 for an uncapped group.
    """
    cap = group.get("max_credits")
    if cap is None:
        return 0
    return max(0, sum(credits.get(c, 0) for c in group["members"] if c in done) - cap)


def _sat_subsets(
    group: dict[str, Any],
    candidates: list[str],
    credits: dict[str, int],
) -> Iterator[tuple[str, ...]]:
    """Yield minimal subsets reaching one group's credit minimum within its credit cap.

    Extra courses need not be allocated: leaving one unallocated is always an
    option, so a later free group may still consider them.
    """
    need_credits = group.get("required_credits") or 0
    cap = group.get("max_credits")

    def visit(start: int, chosen: tuple[str, ...], earned: int) -> Iterator[tuple[str, ...]]:
        if earned >= need_credits:
            if cap is None or earned <= cap:
                yield chosen
            return
        if earned + sum(credits[c] for c in candidates[start:]) < need_credits:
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


def free_credits(fixture: dict[str, Any], done: set[str]) -> int:
    """Credits the free-elective slot would hold if the student had chosen no course for it.

    ``done``: passed and planned courses. The chosen courses are left out, then the fewest 1-credit
    units that still let every group be met are counted (more units never hurt, so the search stops at
    the first failure).
    """
    need = fixture.get("_free_need", 0)
    units = [f"FREE_{j}" for j in range(need)]
    chosen = {c for g in fixture["course_groups"] if g.get("_free_chosen") for c in g["members"]}
    candidates = [c for g in fixture["course_groups"] if g.get("_free_slots") and not g.get("_free_extra")
                  for c in g.get("_free_candidates") or [] if c not in chosen]
    groups = [g for g in fixture["course_groups"] if not g.get("_free_slots") and not g.get("_free_chosen")]
    open_fixture = {
        "courses": [*fixture["courses"], *({"code": u, "credits": 1} for u in units)],
        "course_groups": [*groups, {"name": "free", "kind": "elective", "required_credits": need,
                                    "members": units, "_free_candidates": candidates}],
    }
    real = {c for c in done if not c.startswith("FREE_")} - chosen
    left = need
    while left and allocate_groups(open_fixture, real | set(units[:left - 1]), require_compulsory=False) is not None:
        left -= 1
    return left
