"""Phan bo nguyen mon cho cac khoi (10/12, theo report Quynh: ham phan bo eta).

Khoi tu chon tu do sau ``normalize`` co o trong ``FREE_`` trong ``members`` va ung vien them
(mon du cua khoi tu chon goc, mon ngoai CTDT) trong ``_free_candidates``. Moi mon lap toi da mot
khoi; khong tach le tin chi giua cac khoi (4 mon x 4 TC cho nhom can 15 khong du ra 1 TC).
Lay tu ``planner/model/allocation.py`` nhanh research-pipeline, them ``required_count`` cua Pods.
"""
from __future__ import annotations

from typing import Any, Iterator


def effective_members(group: dict[str, Any]) -> tuple[str, ...]:
    """Mon cua khoi cong ung vien tu chon tu do, khong trung."""
    return tuple(dict.fromkeys([*group["members"], *(group.get("_free_candidates") or [])]))


def over_cap(group: dict[str, Any], done: set[str], credits: dict[str, int]) -> int:
    """TC vuot tran cua khoi co tran (``max_credits``); 0 neu khoi khong co tran.

    Hoc qua tran la vi pham quy dinh, khong phai phan du, nen mon khoi co tran khong la ung vien tu do.
    """
    cap = group.get("max_credits")
    if cap is None:
        return 0
    return max(0, sum(credits.get(c, 0) for c in group["members"] if c in done) - cap)


def _sat_subsets(group: dict[str, Any], candidates: list[str], credits: dict[str, int]) -> Iterator[tuple[str, ...]]:
    """Cac tap toi thieu dat nguong TC (va so mon) cua mot khoi, khong vuot tran."""
    need_credits = group.get("required_credits") or 0
    need_count = group.get("required_count") or 0
    cap = group.get("max_credits")

    def visit(start: int, chosen: tuple[str, ...], earned: int) -> Iterator[tuple[str, ...]]:
        if earned >= need_credits and len(chosen) >= need_count:
            if cap is None or earned <= cap:
                yield chosen
            return
        if start >= len(candidates):
            return
        if earned + sum(credits[c] for c in candidates[start:]) < need_credits:
            return
        for i in range(start, len(candidates)):
            course = candidates[i]
            yield from visit(i + 1, (*chosen, course), earned + credits[course])

    yield from visit(0, (), 0)


def allocate_groups(fixture: dict[str, Any], credited: set[str]) -> dict[str, int] | None:
    """Tra ve {mon: chi so khoi} lam chung cu, hoac None neu khong phan bo duoc."""
    credits = {row["code"]: row["credits"] for row in fixture["courses"]}
    groups = fixture["course_groups"]
    allocation: dict[str, int] = {}
    for k, group in enumerate(groups):
        if group["kind"] != "required":
            continue
        if any(course not in credited for course in group["members"]):
            return None
        for course in group["members"]:
            allocation[course] = k

    electives = [k for k, group in enumerate(groups) if group["kind"] == "elective"]

    def candidates_for(k: int) -> list[str]:
        return [c for c in effective_members(groups[k]) if c in credited and c not in allocation]

    def search(left: tuple[int, ...]) -> bool:
        if not left:
            return True
        k = min(left, key=lambda j: (len(candidates_for(j)), j))
        for subset in _sat_subsets(groups[k], candidates_for(k), credits):
            allocation.update({course: k for course in subset})
            if search(tuple(j for j in left if j != k)):
                return True
            for course in subset:
                del allocation[course]
        return False

    return allocation if search(tuple(electives)) else None
