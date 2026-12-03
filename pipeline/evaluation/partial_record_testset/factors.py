"""Factors of a test case (Part B step B2) and their sampling (B3).

Natural factors are read from a cut record; set factors are written into the planner input.

| Factor | Levels | Kind | Planner input |
|---|---|---|---|
| progress | early (k = 1-2), middle (3-4), late (5-7) | natural | (the state) |
| fails | 0, 1, 2+ open failed courses | natural | (the state) |
| transfer | none, english (English 1-4 transferred by the cut) | natural | (the state) |
| horizon | none, exact (= the solver minimum), plus1 (one main semester more) | set | ``graduate_by`` |
| load | light (14), preferred (the student's maximum), heavy (25) | set | ``max_credits`` |
| interests | none, stated (the student's 1-3 tags) | set | ``interests`` |

``combinations`` draws combinations from the full product with a fixed seed and without repeats,
first greedily until every pair of levels of two factors appears (pairwise coverage), then in the
seeded order.
"""

from __future__ import annotations

from itertools import combinations as pairs_of, product

import numpy as np

LEVELS: dict[str, tuple[str, ...]] = {
    "progress": ("early", "middle", "late"),
    "fails": ("0", "1", "2+"),
    "transfer": ("none", "english"),
    "horizon": ("none", "exact", "plus1"),
    "load": ("light", "preferred", "heavy"),
    "interests": ("none", "stated"),
}
NATURAL = ("progress", "fails", "transfer")
LOAD_CREDITS = {"light": 14, "heavy": 25}
PROGRESS_K = {"early": (1, 2), "middle": (3, 4), "late": (5, 6, 7)}


def progress_level(k: int) -> str:
    return next(level for level, ks in PROGRESS_K.items() if k in ks)


def fails_level(n: int) -> str:
    return "0" if n == 0 else "1" if n == 1 else "2+"


def _pairs(combo: dict[str, str]) -> set:
    return {((a, combo[a]), (b, combo[b])) for a, b in pairs_of(sorted(combo), 2)}


def combinations(n: int, seed: int, levels: dict[str, tuple[str, ...]] = LEVELS) -> list[dict[str, str]]:
    """``n`` distinct combinations: pairwise coverage first (greedy), then seeded order."""
    names = sorted(levels)
    full = [dict(zip(names, values)) for values in product(*(levels[k] for k in names))]
    order = [full[i] for i in np.random.default_rng(seed).permutation(len(full))]
    uncovered = set().union(*(_pairs(c) for c in full))
    chosen: list[dict[str, str]] = []
    rest = list(order)
    while uncovered and len(chosen) < n:
        best = max(range(len(rest)), key=lambda i: (len(_pairs(rest[i]) & uncovered), -i))
        uncovered -= _pairs(rest[best])
        chosen.append(rest.pop(best))
    chosen += rest[: n - len(chosen)]
    return chosen


def covers_all_pairs(combos: list[dict[str, str]], levels: dict[str, tuple[str, ...]] = LEVELS) -> bool:
    names = sorted(levels)
    need = {((a, x), (b, y)) for a, b in pairs_of(names, 2) for x in levels[a] for y in levels[b]}
    return need <= set().union(*(_pairs(c) for c in combos))
