"""Whole-course allocation of credited courses to curriculum groups (QD 285, art. 20.1).

An elective group has a credit minimum and no maximum. A course beyond it is surplus: it counts in
another group that accepts it, or it is unused (recorded only: no accumulated credits, no GPA).
``group["_candidates"]`` (``normalize``) holds the courses a group accepts besides its ``members``.

An allocation gives each elective course to at most one group, as a whole, such that
  1. every group reaches its required credits, and no allocated course is redundant (without it
     the group would still reach them);
  2. a course that is neither passed nor requested (``new``) is never unused;
  3. passed and requested courses come first: a new course does not count in a group while one of
     them with at least its credits could take its place (it is unused, or it counts in another
     group although this is its own);
  4. in a block filled by slots, a new course never overshoots the required credits: the slots can
     fill any gap exactly, with at most one remainder slot (smaller than a full slot).
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, Iterator


def effective_members(group: dict[str, Any]) -> tuple[str, ...]:
    """Own members plus the courses the group accepts from elsewhere, without duplicates."""
    return tuple(dict.fromkeys([*group["members"], *(group.get("_candidates") or [])]))


def compulsory_courses(fixture: dict[str, Any]) -> set[str]:
    """Members of required groups. A free choice of the student must be planned too, but it counts
    through the free electives like any other elective, so it is not one of them."""
    return {c for g in fixture["course_groups"] if g["kind"] == "required" and not g.get("_choices")
            for c in g["members"]}


def small_slots(group: dict[str, Any]) -> set[str]:
    """Remainder slots of a free-elective block."""
    return set(group.get("_small_slots") or [])


def allocations(
    fixture: dict[str, Any],
    credited: set[str],
    prior: set[str],
    *,
    strict: bool = True,
    same: Callable[[str], Any] | None = None,
) -> Iterator[dict[str, int]]:
    """Every allocation {course: group index} of the ``credited`` courses.

    ``prior``: the passed and the requested courses. ``strict=False`` checks rule 1 only. Courses
    of equal ``same(course)`` value, credits and groups are interchangeable to the caller: only one
    of the allocations that differ by swapping them is returned. Required groups are not checked.
    """
    credits = {row["code"]: row["credits"] for row in fixture["courses"]}
    groups = fixture["course_groups"]
    compulsory = compulsory_courses(fixture)
    electives = [k for k, g in enumerate(groups) if g["kind"] == "elective"]
    eligible = {k: [c for c in effective_members(groups[k]) if c in credited and c not in compulsory]
                for k in electives}
    homes: dict[str, frozenset[int]] = {}
    for k in electives:
        for c in eligible[k]:
            homes[c] = homes.get(c, frozenset()) | {k}
    own = {c: k for k in electives for c in groups[k]["members"]}
    kind_of = {c: (credits[c], c in prior, tuple(sorted(homes[c])), own.get(c),
                   any(c in small_slots(groups[k]) for k in homes[c]),
                   same(c) if same else None) for c in homes}
    if strict and any(c not in homes and c not in prior and c not in compulsory for c in credited):
        return
    order = sorted(electives, key=lambda k: (len(eligible[k]), k))
    chosen: dict[str, int] = {}

    def subsets(k: int) -> Iterator[tuple[str, ...]]:
        need = groups[k]["required_credits"] or 0
        pool = sorted((c for c in eligible[k] if c not in chosen), key=lambda c: (repr(kind_of[c]), c))
        left = [0] * (len(pool) + 1)
        for i in range(len(pool) - 1, -1, -1):
            left[i] = left[i + 1] + credits[pool[i]]

        def visit(start: int, taken: tuple[str, ...], earned: int) -> Iterator[tuple[str, ...]]:
            if earned >= need:
                if all(earned - credits[c] < need for c in taken):
                    yield taken
                return
            if earned + left[start] < need:
                return
            skipped = None
            for i in range(start, len(pool)):
                if kind_of[pool[i]] == skipped:
                    continue
                skipped = kind_of[pool[i]]
                yield from visit(i + 1, (*taken, pool[i]), earned + credits[pool[i]])

        yield from visit(0, (), 0)

    def priority(k: int, taken: Iterable[str]) -> bool:
        """Rules 3 (second half) and 4 of group ``k``, or rule 1 alone when not strict."""
        if not strict:
            return True
        taken = list(taken)
        new = [c for c in taken if c not in prior]
        if new and groups[k].get("_free_slots"):
            small = small_slots(groups[k])
            if sum(credits[c] for c in taken) > (groups[k]["required_credits"] or 0) \
                    or sum(c in small for c in taken) > 1:
                return False
        return True

    def final_ok() -> bool:
        if not strict:
            return True
        lowest: dict[int, int] = {}   # smallest new course of each group
        for c, k in chosen.items():
            if c not in prior:
                lowest[k] = min(credits[c], lowest.get(k, credits[c]))
        for c in homes:
            k = chosen.get(c)
            if c not in prior:
                if k is None:
                    return False
            elif k is None:
                if any(j in lowest and credits[c] >= lowest[j] for j in homes[c]):
                    return False
            elif own.get(c, k) != k and credits[c] >= lowest.get(own[c], credits[c] + 1):
                return False
        return True

    def search(i: int) -> Iterator[dict[str, int]]:
        if i == len(order):
            if final_ok():
                yield dict(chosen)
            return
        k = order[i]
        for subset in subsets(k):
            if not priority(k, subset):
                continue
            chosen.update({c: k for c in subset})
            yield from search(i + 1)
            for c in subset:
                del chosen[c]

    yield from search(0)


def allocate_groups(fixture: dict[str, Any], credited: set[str], *,
                    require_compulsory: bool = True) -> dict[str, int] | None:
    """An allocation of the credited courses that completes every group (rule 1), compulsory
    courses included, or ``None`` if there is none."""
    allocation: dict[str, int] = {}
    for k, group in enumerate(fixture["course_groups"]):
        if group["kind"] != "required" or group.get("_choices"):
            continue
        if require_compulsory and any(course not in credited for course in group["members"]):
            return None
        allocation.update({course: k for course in group["members"]})
    found = next(allocations(fixture, credited, set(), strict=False), None)
    return None if found is None else {**allocation, **found}
