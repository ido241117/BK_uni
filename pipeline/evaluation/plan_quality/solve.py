"""Step 3: solve once per case with the configured solver, cached on disk by solver input.

3a: one full plan per student from enrollment. (Plans from records cut after k semesters are
built and solved by ``evaluation/solver_vs_llm``.)

Solver-agnostic: the solver is ``[solver] name`` (``planner/solvers/registry.py``: ``asp``, ``cpsat`` or
a plugged-in ``module:factory``). What the solver sees from a student (DESIGN.md B2):
specialization, summer opt-in, interests and the enrollment state (transfer credits count as
passed). The preferred load is passed only with ``load_mapping = "max_credits"`` (one cap for every
term) or ``"preferred"`` (the agent's own caps, solver conditions B and C).

Cache: ``evaluation/cache/<solver>/<sha256>.json``, the key hashing the fixture, the scenario,
the solver settings and the solver's fingerprint (its source files).
"""

from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


from synthetic.agent import semester1
from synthetic.cases import state_input
from synthetic.curriculum import Curriculum
from synthetic.plans import entrance_passed, load_official
from synthetic.simulate import State
from planner.solvers.registry import common_result, get_solver, solver_name, solver_settings, upgrade

CACHE_ROOT = Path(__file__).resolve().parents[1] / "cache"
LOAD_MAPPINGS = ("none", "max_credits", "preferred")


# --- solver input and cache ---------------------------------------------------------

_OFFICIAL: dict[str, dict] = {}


def official_plan(cfg) -> dict:
    """``plans.load_official``, loaded once per plan file."""
    key = cfg["run"]["official_plan"]
    if key not in _OFFICIAL:
        _OFFICIAL[key] = load_official(cfg)
    return _OFFICIAL[key]


def solver_input(cur: Curriculum, cfg, student) -> tuple[dict, dict]:
    """``synthetic.cases.state_input`` at enrollment (transfer credits at entrance included), plus
    the preferred load per ``[solver] load_mapping``:

    * ``"none"``: no student cap (condition A); the school's 11-25 range is the soft goal S11.
    * ``"max_credits"``: the preferred maximum caps every term.
    * ``"preferred"``: what the agent registers under (``synthetic/agent.py``). Main semester 1 is
      the agent's own (set by the university, ``agent.semester1``): frozen, with exactly its courses
      pinned. Every later main semester is capped at the preferred maximum, every summer the
      student opted into at the summer load (other summers stay closed). Hard limits, as
      ``semester_limits``.
    """
    mapping = cfg["solver"]["load_mapping"]
    if mapping not in LOAD_MAPPINGS:
        raise ValueError(f"unknown load_mapping {mapping!r}")
    if mapping != "preferred":
        max_credits = student.preferred_load[1] if mapping == "max_credits" else None
        return state_input(cur, student, max_credits=max_credits)
    fx, sc = state_input(cur, student)
    first = cur.main_code(1)
    start = State(current=cur.start, passed=set(entrance_passed(cur, student)))
    sem1 = semester1(cur, official_plan(cfg), start, student, first)
    sc["frozen_semesters"] = [first]
    sc["locked"] = [{"course_code": c, "semester_code": first} for c in sem1]
    limits = {}
    for sem in cur.semesters[1:]:
        if cur.is_summer(sem):
            if student.summer_opt_in:
                limits[sem] = {"max": int(student.summer_load)}
        elif sem != first:
            limits[sem] = {"max": int(student.preferred_load[1])}
    sc["semester_limits"] = limits
    return fx, sc


def cache_key(fx: dict, sc: dict, settings: dict, engine: str) -> str:
    blob = json.dumps({"fixture": fx, "scenario": sc, "settings": settings, "engine": engine},
                      sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def solve_case(job) -> tuple[str, dict, bool]:
    """(key, common result, cache hit). Runs in a worker process."""
    name, key, fx, sc, settings, cache = job
    adapter = get_solver(name)
    path = Path(cache) / f"{key}.json"
    if path.exists():
        return key, upgrade(json.loads(path.read_text(encoding="utf-8")), adapter.name), True
    t = time.perf_counter()
    r = adapter.solve(fx, sc, settings)
    out = common_result(r, time.perf_counter() - t, adapter.stopped_by(r, settings), adapter.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return key, out, False


def solve_all(cases: dict, cfg, workers: int = 1, log=print) -> dict:
    """``cases`` {case_id: (fixture, scenario)} -> {case_id: common result + key}."""
    name = solver_name(cfg)
    adapter = get_solver(name)
    settings, engine = solver_settings(cfg), adapter.fingerprint()
    cache = str(CACHE_ROOT / adapter.name)
    keys = {cid: cache_key(fx, sc, settings, engine) for cid, (fx, sc) in cases.items()}
    jobs, seen = [], set()
    for cid, (fx, sc) in cases.items():
        if keys[cid] not in seen:          # identical inputs are solved once
            seen.add(keys[cid])
            jobs.append((name, keys[cid], fx, sc, settings, cache))
    results, hits, t0 = {}, 0, time.perf_counter()
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            for i, (key, res, hit) in enumerate(ex.map(solve_case, jobs), start=1):
                results[key], hits = res, hits + hit
                _progress(log, i, len(jobs), hits, t0)
    else:
        for i, job in enumerate(jobs, start=1):
            key, res, hit = solve_case(job)
            results[key], hits = res, hits + hit
            _progress(log, i, len(jobs), hits, t0)
    return {cid: {**results[k], "key": k} for cid, k in keys.items()}


def _progress(log, i, n, hits, t0):
    if log and (i == n or i % 10 == 0):
        log(f"solved {i}/{n} ({hits} from cache, {time.perf_counter() - t0:.0f} s)")
