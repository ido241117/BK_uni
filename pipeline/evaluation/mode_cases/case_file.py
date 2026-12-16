"""Shared by tests/test_modes_check.py and tests/test_modes_repair_explain.py: reading evaluation/mode_cases/cases.

A family instance is written as a list: ["family", key] or ["family", key part 1, key part 2], e.g.
["m3", "B", "A"], ["skip", "253"], ["grad", "comp", "Required"], ["grad", "total"].
"""
from __future__ import annotations

import tomllib
from pathlib import Path

CASES = Path(__file__).resolve().parent / "cases"
K = 50  # more than any case has


def key(item: list) -> tuple:
    return (item[0], item[1]) if len(item) == 2 else (item[0], tuple(item[1:]))


def keyset(items: list) -> frozenset:
    return frozenset(key(i) for i in items)


def plan_of(draft: dict) -> dict[str, str]:
    return {c: str(s) for s, cs in draft.items() for c in cs}


def case_file(name: str) -> dict:
    return tomllib.loads((CASES / f"{name}.toml").read_text(encoding="utf-8"))


def names(*modes: str) -> list[str]:
    """The cases that state an answer for one of ``modes``."""
    return [n for n in sorted(p.stem for p in CASES.glob("*.toml")) if set(modes) & set(case_file(n))]
