"""The LLM trials of the frozen test set (``docs/llm-solver-construction-plan.md`` 9.2-9.3), fixed
before any answer is seen.

| Group | Cases | Replicates | Trials |
|---|---|---|---|
| dev | the 10 dev cases (prompt work, smoke test, 5-case pilot) | 0 | 10 |
| held-out primary | 60 test + 10 infeasible | 0 | 70 |
| held-out repeats | 30 test cases, 10 per tier | 1, 2 | 60 |

The repeat subset and the pilot cases are ordered by a hash of the case id, never by results. The seed
of a trial is a hash of the prompt version, the case id and the replicate, so execution order cannot
change it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from planner.solvers.llm.adapter import PROMPT_VERSION

REPEATS_PER_TIER = 10
PILOT = 5


def _h(*parts) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()


def seed_of(case_id: str, replicate: int, version: str = PROMPT_VERSION) -> int:
    return int(_h(version, case_id, replicate)[:8], 16) % 2**31


@dataclass(frozen=True)
class Trial:
    trial_id: str
    case_id: str
    group: str          # "dev" | "primary" | "repeat"
    replicate: int
    seed: int


def repeat_subset(cases) -> list[str]:
    """10 test cases per tier, the first by hash order."""
    out = []
    for tier in ("low", "medium", "high"):
        ids = sorted((c.id for c in cases if c.split == "test" and c.tier == tier), key=lambda i: _h("repeat", i))
        if len(ids) < REPEATS_PER_TIER:
            raise ValueError(f"tier {tier}: {len(ids)} test cases < {REPEATS_PER_TIER}")
        out += ids[:REPEATS_PER_TIER]
    return out


def pilot_cases(cases) -> list[str]:
    return sorted((c.id for c in cases if c.split == "dev"), key=lambda i: _h("pilot", i))[:PILOT]


def trials(cases) -> list[Trial]:
    def t(cid, group, rep):
        return Trial(f"{cid}#r{rep}", cid, group, rep, seed_of(cid, rep))
    out = [t(c.id, "dev", 0) for c in cases if c.split == "dev"]
    out += [t(c.id, "primary", 0) for c in cases if c.split in ("test", "infeasible")]
    out += [t(cid, "repeat", r) for cid in repeat_subset(cases) for r in (1, 2)]
    return out
