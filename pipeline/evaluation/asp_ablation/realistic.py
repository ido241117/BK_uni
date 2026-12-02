"""Realistic tier of the study (cases/PLAN.md R1-R3): instances with no hand answer.

    R1 toy       instances/toy demo request, scenario base
    R2 khmt      HCMUT CS-2023 demo student (instances/hcmut/requests/khmt2023-demo.json)
    R3 syn-<k>   synthetic students of the cohort generator (synthetic/config.toml, seed 2026),
                 each at a cut: the record truncated after `cut` main semesters
                 (evaluation/cohort/solve.py solver_input). Specialization left out (majors are
                 outside the study core).
"""
from __future__ import annotations

import copy
import tomllib
from functools import lru_cache
from pathlib import Path

from planner.model.facts import get_scenario
from planner.model.input import KHMT, TOY, load_fixture

PIPELINE = Path(__file__).resolve().parents[2]
SYN_SEED = 2026
# (student index, finished main semesters): early, middle and late states.
SYN_CASES = ((0, 2), (1, 4), (2, 5), (3, 6), (4, 7))


@lru_cache(maxsize=2)
def _synthetic(n: int = 0):
    from synthetic.curriculum import Curriculum, load_config
    from synthetic.run import make_students
    cfg = load_config()
    with open(PIPELINE / "evaluation" / "cohort" / "config.toml", "rb") as fh:
        cfg.update(tomllib.load(fh))
    cur = Curriculum(cfg)
    return cfg, cur, make_students(cfg, max(n, max(i for i, _ in SYN_CASES) + 1), SYN_SEED, cur)


def _synthetic_cut(student: int, cut: int) -> tuple[dict, dict]:
    """The required courses of the official plan's first `cut` semesters passed; the current
    term is the cut-th main semester. Elective slots of those semesters stay open."""
    from evaluation.cohort.solve import solver_input
    from synthetic.plans import load_official
    cfg, cur, students = _synthetic()
    official = load_official(cfg)["semesters"]
    passed = [c for s in official if s["semester"] <= cut for c in s["required"]]
    fx, sc = solver_input(cur, cfg, students[student], passed=passed, current=cur.main_code(cut))
    fx["student"]["target_specialization"] = None
    return fx, sc


def _benchmark_case(student: int, cut: int, fail: bool) -> tuple[dict, dict]:
    """Student `student` after `cut` main semesters (0 = at enrollment, nothing passed). With
    `fail`, the first required course of semester `cut` is failed instead of passed."""
    from evaluation.cohort.solve import solver_input
    from synthetic.plans import load_official
    cfg, cur, students = _synthetic(BENCH_N)
    official = load_official(cfg)["semesters"]
    passed = [c for s in official if s["semester"] <= cut for c in s["required"]]
    failed = []
    if fail and cut >= 1:
        failed = [next(s for s in official if s["semester"] == cut)["required"][0]]
        passed = [c for c in passed if c not in failed]
    current = cur.main_code(cut) if cut >= 1 else cur.start
    fx, sc = solver_input(cur, cfg, students[student], passed=passed, failed=failed, current=current)
    fx["student"]["target_specialization"] = None
    return fx, sc


BENCH_N = 40


def benchmark() -> dict[str, tuple[dict, dict]]:
    """Part 2 benchmark (optimized ASP vs CP-SAT): the realistic tier plus BENCH_N synthetic
    students; student i is cut after i mod 8 main semesters, every third one (cut >= 1) with
    one failed required course; summers as the student's own opt-in."""
    out = instances()
    for i in range(BENCH_N):
        cut, fail = i % 8, i % 3 == 0 and i % 8 >= 1
        fx, sc = _benchmark_case(i, cut, fail)
        out[f"B-s{i:02d}-cut{cut}{'-fail' if fail else ''}"] = (fx, sc)
    return out


def instances() -> dict[str, tuple[dict, dict]]:
    """name -> (fixture, scenario)."""
    out = {}
    toy = load_fixture(TOY)
    out["R1-toy"] = (toy, get_scenario(toy, "base"))
    khmt = load_fixture(KHMT)
    out["R2-khmt"] = (khmt, get_scenario(khmt, "base"))
    for student, cut in SYN_CASES:
        fx, sc = _synthetic_cut(student, cut)
        out[f"R3-syn{student}-cut{cut}"] = (copy.deepcopy(fx), copy.deepcopy(sc))
    return out
