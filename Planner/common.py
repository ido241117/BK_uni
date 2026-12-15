"""Pieces both solvers use: the input error and the free-elective slot."""

from __future__ import annotations

from typing import Any


class FixtureError(ValueError):
    """Du lieu dau vao sai hoac dung tinh nang chua ho tro."""


def free_units(k: int, credits: int) -> list[str]:
    """Free-elective credits left in group ``k`` as 1-credit units: any chosen course subtracts exactly.

    The solvers keep the units in one term (``_free_split`` lifts that when no plan exists otherwise)
    and :func:`merge_free_units` shows them as one slot. Names are padded so name order = unit order.
    """
    return [f"FREE_{k}_{j:02d}" for j in range(1, credits + 1)]


def merge_free_units(courses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One term's course rows with the units of each free group merged into one slot row."""
    out: list[dict[str, Any]] = []
    slots: dict[str, dict[str, Any]] = {}
    for row in courses:
        if not row["code"].startswith("FREE_"):
            out.append(row)
            continue
        code = row["code"].rsplit("_", 1)[0]
        if code in slots:
            slots[code]["credits"] += row["credits"]
        else:
            slots[code] = {**row, "code": code}
            out.append(slots[code])
    return out


def take_free_choices(fx: dict[str, Any], completed: set[str]) -> list[str]:
    """Courses the student chose for the free slot (``student.free_choices``), any course of the catalogue.

    A curriculum elective chosen this way leaves its own group: it counts as a free elective. A
    required, passed or 0-credit course cannot fill the slot and is ignored.
    """
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    required = {c for g in fx["course_groups"] if g["kind"] == "required" for c in g["members"]}
    chosen = sorted({c for c in fx["student"].get("free_choices") or []
                     if credits.get(c) and c not in required and c not in completed
                     and c not in (fx.get("conditions") or [])})
    for g in fx["course_groups"]:
        g["members"] = [c for c in g["members"] if c not in chosen]
    return chosen
