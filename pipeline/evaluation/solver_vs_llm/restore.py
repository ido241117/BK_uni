"""Restore the planner input of every frozen case of ``frozen/testset.json``, without rebuilding.

    from evaluation.solver_vs_llm.restore import load_cases
    for case in load_cases():           # 70 feasible (60 test, 10 dev) + 10 infeasible
        case.id, case.split, case.fixture, case.scenario, case.prompt

    python -m evaluation.solver_vs_llm.restore [case id]     # print one case's LLM prompt (default: the first)

The frozen file stores each case's state (passed, failed, transferred, current term) and its exact
scenario, not the fixture. The fixture is rebuilt from the state and the source pool
(``synthetic/data/<pool>``), exactly as ``build.prompt_of`` did when the set was frozen; the stored
scenario is used verbatim. The pool's configuration hash must equal the one recorded in the frozen
settings, otherwise restoration stops (a changed pool is a different test set, never a silent rebuild).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

FROZEN = Path(__file__).parent / "frozen" / "testset.json"


class RestoreError(RuntimeError):
    pass


@dataclass(frozen=True)
class Case:
    id: str
    split: str                      # "test" | "dev" | "infeasible"
    tier: str
    fixture: dict[str, Any]
    scenario: dict[str, Any]
    prompt: str                     # the LLM prompt stored in the frozen file
    reference: dict[str, Any] = field(default_factory=dict)   # frozen solver results of the case
    summer_user: bool = False


def frozen_sha256(path: Path = FROZEN) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=2)
def _context(pool: str, expected_hash: str):
    from synthetic.curriculum import Curriculum
    from synthetic.run import DATA, load_pool, make_students
    path = DATA / pool
    got = hashlib.sha256((path / "pool.json").read_bytes()).hexdigest()[:16]
    if got != expected_hash:
        raise RestoreError(f"pool {pool!r} hash {got} != frozen {expected_hash}: not the pool the set was built from")
    cfg, n, seed = load_pool(path)
    cur = Curriculum(cfg)
    by_id = {s.id: s for s in make_students(cfg, n, seed, cur)}
    return cur, by_id


def load_cases(path: Path = FROZEN) -> list[Case]:
    from evaluation.solver_vs_llm.build import scenario_of
    data = json.loads(path.read_text(encoding="utf-8"))
    st = data["settings"]
    cur, by_id = _context(st["pool"], st["synthetic_config_sha256"])

    def make(cid, split, tier, row, scenario, prompt, result):
        fx, _ = scenario_of(cur, by_id[row["student"]], row, {"load": "preferred", "interests": "stated"})
        return Case(cid, split, tier, fx, scenario, prompt, result,
                    bool(scenario.get("summer_opt_in")))

    out = [make(c["id"], c["split"], c["tier"], c["state"], c["scenario"], c["prompt"], c["result"])
           for c in data["cases"]]
    out += [make(m["id"], "infeasible", m["tier"], m["fixture_state"], m["scenario"], m["prompt"], m["result"])
            for m in data["infeasible"]]
    ids = [c.id for c in out]
    if len(set(ids)) != len(ids):
        raise RestoreError("duplicate case ids in the frozen file")
    return out


def main() -> None:
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.loads(FROZEN.read_text(encoding="utf-8"))
    prompts = {c["id"]: c["prompt"] for c in data["cases"] + data["infeasible"]}
    case = sys.argv[1] if len(sys.argv) > 1 else next(iter(prompts))
    if case not in prompts:
        raise SystemExit(f"no case {case!r}; cases: {' '.join(prompts)}")
    print(f"# case {case}\n\n{prompts[case]}")


if __name__ == "__main__":
    main()
