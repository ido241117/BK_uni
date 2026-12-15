"""Instance set of the solver benchmark (docs/Solver benchmark plan.md, sections 3-4): build, freeze, load.

    cd pipeline
    python -m evaluation.instance_set build            # -> evaluation/frozen/instance_set.json (~35 min: 2037 s on 2026-12-10)

    from evaluation.instance_set import load, instances, benchmark, family
    for inst in load():                    # every frozen instance, fixtures rebuilt and hash-checked
        inst.id, inst.family, inst.fixture, inst.scenario, inst.labels

Families (each instance carries labels of what was injected):

A  realistic       cut states of pool ``main`` stratified by progress x open failed courses (9 cells),
                   the test set's states (``solver_vs_llm/frozen/testset.json``) left out
B  requests        realistic states with 0, 1-2 or 3+ requests (pin, ban as ``not_offered`` pairs,
                   deadline, cap, requested retake, assumed failure, frozen term, closed summer, skipped
                   main semester); no budget (CP-SAT has no tuition cap); a draw that CP-SAT proves
                   infeasible is redrawn (logged)
C  infeasible      one or two known causes: deadline before the proven minimum, a load cap too low for
                   the deadline (counting bound), a required course not offered up to the deadline, a pin
                   before an unpassed prerequisite, two independent causes; confirmed when CP-SAT proves no
                   plan and the ASP planner returns none (its UNSAT or TIMEOUT recorded, never selecting)
D  variants        the real KHMT input with one documented change (D1, D2, D4, D5, D6; D3 cannot be
                   expressed, see ``VARIANTS``), each stored as a diff against the unchanged input
F  check drafts    an optimal plan with labelled edits; the known violations are the validator's messages,
                   each traced to one edit

Construction solves (CP-SAT, ``CONSTRUCTION_LIMIT``) give the base plan or minimum a generator needs
(B, C, D4, F). They come before the freeze, never select instances by solver speed, and are stored with
each instance. The frozen file stores states and scenarios, not fixtures: fixtures are rebuilt from the
pool, the variant edit applied, and their sha256 compared with the frozen one (a mismatch stops loading).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

import numpy as np

FROZEN = Path(__file__).parent / "frozen" / "instance_set.json"
TESTSET = Path(__file__).parent / "solver_vs_llm" / "frozen" / "testset.json"
POOL = "main"
SEED = 2027
CONSTRUCTION_LIMIT = 60.0
COUNTS = {"A": 47, "B": 30, "C": 20, "D_students": 4, "F": 10}
CELLS = [(p, f) for p in ("early", "middle", "late") for f in ("0", "1", "2+")]
REQUEST_KINDS = ("pin", "ban", "deadline", "cap", "retake", "assumed_failure", "frozen_term", "closed_summer",
                 "skipped_semester")
CAUSES = ("deadline_before_minimum", "load_cap_too_low", "course_not_offered", "pin_before_prerequisite",
          "two_causes")
VARIANTS = {
    "D1": "The specialized electives of group C (44 courses) are duplicated under new codes (letter X after the "
          "faculty prefix, e.g. CO3001 -> COX3001), with the same credits, groups, offering terms and own prerequisites",
    "D2": "Group C electives run only in alternate regular semesters (H10 offering records `not-offered` in every "
          "second regular term of the horizon, alternating by course)",
    "D4": "The horizon is shortened to the smallest feasible graduation term (2 students) or one regular semester "
          "later (2 students), through `graduate_by`",
    "D5": "The student's cap is set to 14 credits (`max_credits`)",
    "D6": "The graduation-course milestones (group d: internship, specialized project, thesis) are raised by 5%",
}
NOT_BUILT = {"D3": "a compound prerequisite (A and B) or (C and D) cannot be expressed: course_relations, both "
                   "solvers and the validator know only conjunctive prerequisites (report, Skaggs paragraph)"}
F_PLAN = (("before_prerequisite",), ("exceed_cap",), ("drop_compulsory",), ("after_graduation",),
          ("retake_passed",), ("before_prerequisite", "drop_compulsory"), ("exceed_cap", "retake_passed"),
          ("after_graduation", "retake_passed"), ("before_prerequisite", "exceed_cap", "retake_passed"),
          ("drop_compulsory", "after_graduation", "retake_passed"))
F_MESSAGES = {"before_prerequisite": ("chua dat tien quyet",), "exceed_cap": ("vuot toi da",),
              "drop_compulsory": ("thieu mon bat buoc",), "after_graduation": ("xep sau han tot nghiep",),
              "retake_passed": ("da dat nhung van xep lai",)}
GENERATE_FAMILIES = ("A", "B", "D")


class NoInstanceSet(RuntimeError):
    pass


class RestoreError(RuntimeError):
    pass


# --- pool context -----------------------------------------------------------------------

@lru_cache(maxsize=1)
def _context(pool: str = POOL):
    from synthetic.curriculum import Curriculum
    from synthetic.run import DATA, load_pool, make_students, read_records
    path = DATA / pool
    cfg, n, seed = load_pool(path)
    cur = Curriculum(cfg)
    students = make_students(cfg, n, seed, cur)
    _, sems, tx = read_records(path)
    pool_hash = hashlib.sha256((path / "pool.json").read_bytes()).hexdigest()[:16]
    return cur, {s.id: s for s in students}, students, sems, tx, pool_hash


def base_input(row: dict) -> tuple[dict, dict]:
    """Planner input of a cut state as in the test set: the student's preferred maximum, interests stated."""
    from evaluation.solver_vs_llm.build import scenario_of
    cur, by_id, *_ = _context()
    return scenario_of(cur, by_id[row["student"]], row, {"load": "preferred", "interests": "stated"})


def fixture_sha(fx: dict) -> str:
    return hashlib.sha256(json.dumps(fx, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _terms(fx: dict) -> list[str]:
    from planner.model.facts import plan_semesters
    return plan_semesters(fx)


def _main(t: str) -> bool:
    return not t.endswith("3")


def _usable(sc: dict, t: str) -> bool:
    return _main(t) or t in (sc.get("summer_opt_in") or [])


# --- construction solve -------------------------------------------------------------------

def construct(fx: dict, sc: dict, limit: float = CONSTRUCTION_LIMIT) -> dict:
    """CP-SAT under goals S11, S1, S2: status, goal vector, plan, graduation term, validator messages."""
    from evaluation.goals import study_goals
    from evaluation.validate import validate_plan
    from planner.model.report import objective
    from planner.model.result import plan_map
    from planner.solvers.cp_sat.cpsat.solver import solve_cpsat
    t0 = time.perf_counter()
    with study_goals():
        r = solve_cpsat(fx, sc, time_limit=limit)
        plan = plan_map(r) if r["semesters"] else None
        value = list(objective(fx, sc, plan)) if plan else None
    rows = [s for s in r["semesters"] if s["courses"]] if plan else []
    return {"status": r["status"], "seconds": round(time.perf_counter() - t0, 2), "value": value, "plan": plan,
            "graduation": max(s["semester_code"] for s in rows) if rows else None,
            "invalid": validate_plan(fx, sc, r["semesters"]) if plan else []}


def confirm_infeasible(fx: dict, sc: dict, limit: float = CONSTRUCTION_LIMIT) -> dict:
    """Both solvers on an infeasible candidate. Confirmed when CP-SAT proves it infeasible and the ASP
    planner returns no plan; the ASP status (UNSAT or TIMEOUT) is recorded but never selects (ASP times out
    on the counting causes that CP-SAT proves in about a second, 2026-12-10). A plan from either solver is a
    construction error or a solver disagreement and stops the build."""
    from evaluation.solver_vs_llm.build import solve_both
    res = solve_both(fx, sc, limit)
    if res["opt"]["value"] is not None and res["cpsat"]["status"] == "UNSAT":
        raise RuntimeError(f"solvers disagree on an infeasible candidate: {res}")
    res["confirmed"] = res["cpsat"]["status"] == "UNSAT" and res["opt"]["value"] is None
    return res


# --- states ---------------------------------------------------------------------------------

def states():
    """Every cut state of the pool, the test set's states removed."""
    from evaluation.solver_vs_llm.build import state_pool
    cur, _, students, sems, tx, _ = _context()
    st = state_pool(cur, students, sems, tx)
    test = json.loads(TESTSET.read_text(encoding="utf-8"))
    used = {(c["state"]["student"], c["state"]["k"]) for c in test["cases"]}
    used |= {(m["fixture_state"]["student"], m["fixture_state"]["k"]) for m in test["infeasible"]}
    keep = ~st.apply(lambda r: (r["student"], r["k"]) in used, axis=1)
    return st[keep].reset_index(drop=True), len(used)


class StateDraw:
    """Seeded draws of unused states: each state once over the whole set, each student once per family."""

    def __init__(self, st, seed: int):
        self.st, self.rng, self.used = st, np.random.default_rng(seed), set()

    def queue(self, family: str, cell: tuple[str, str] | None = None):
        m = self.st if cell is None else self.st[(self.st["progress"] == cell[0]) & (self.st["fails"] == cell[1])]
        seen: set[int] = set()
        for i in self.rng.permutation(len(m)):
            row = m.iloc[int(i)].to_dict()
            key = (row["student"], row["k"])
            if key in self.used or row["student"] in seen:
                continue
            seen.add(row["student"])
            yield row

    def take(self, row: dict, family_students: set) -> None:
        self.used.add((row["student"], row["k"]))
        family_students.add(row["student"])


def _record(iid: str, family: str, row: dict, fx: dict, sc: dict, labels: dict, construction=None,
            variant: str | None = None) -> dict:
    return {"id": iid, "family": family, "variant": variant, "state": row, "scenario": sc, "labels": labels,
            "fixture_sha256": fixture_sha(fx), "construction": _slim(construction)}


def _slim(c):
    if c is None:
        return None
    if "cpsat" in c:                      # confirm_infeasible
        return {k: {"status": c[k]["status"], "seconds": c[k]["seconds"]} for k in ("cpsat", "opt")}
    return {k: c[k] for k in ("status", "seconds", "value", "graduation")}


# --- family A -------------------------------------------------------------------------------

def family_a(draw: StateDraw, log: list) -> list[dict]:
    n = COUNTS["A"]
    per = {cell: n // len(CELLS) for cell in CELLS}
    for cell in CELLS[: n - sum(per.values())]:
        per[cell] += 1
    out, students = [], set()
    short = 0
    for cell in CELLS:
        got = 0
        for row in draw.queue("A", cell):
            if got >= per[cell]:
                break
            if row["student"] in students:
                continue
            draw.take(row, students)
            fx, sc = base_input(row)
            out.append(_record(f"A{len(out) + 1:02d}-s{row['student']:03d}-k{row['k']}", "A", row, fx, sc,
                               {"progress": row["progress"], "fails": row["fails"]}))
            got += 1
        short += per[cell] - got
        if got < per[cell]:
            log.append({"family": "A", "cell": cell, "reason": f"only {got} of {per[cell]} states"})
    if short:                                    # fill from any cell, seeded
        for row in draw.queue("A"):
            if short == 0:
                break
            if row["student"] in students:
                continue
            draw.take(row, students)
            fx, sc = base_input(row)
            out.append(_record(f"A{len(out) + 1:02d}-s{row['student']:03d}-k{row['k']}", "A", row, fx, sc,
                               {"progress": row["progress"], "fails": row["fails"], "filled": True}))
            short -= 1
    return out


# --- family B -------------------------------------------------------------------------------

def _completed(fx: dict) -> list[str]:
    in_cur = {c["course_code"] for c in fx["curriculum_courses"]}
    cond = set(fx.get("conditions") or [])
    return sorted(s["course_code"] for s in fx["student"]["student_courses"]
                  if s["status"] == "completed" and s["course_code"] in in_cur and s["course_code"] not in cond)


def make_request(kind: str, fx: dict, sc: dict, base: dict, rng, taken: dict) -> dict | None:
    """One request of ``kind`` derived from the base plan; ``taken`` holds courses and terms already used
    by earlier requests of the instance. Returns the scenario fields to merge, or None if not applicable."""
    from planner.model.normalize import normalize
    from planner.model.student_requests import pin_rule_breaks
    plan = base["plan"]
    terms = _terms(fx)
    items = sorted(plan.items(), key=lambda x: (x[1], x[0]))
    in_cur = {c["course_code"] for c in fx["curriculum_courses"]}      # real courses, not elective slots
    free = [(c, t) for c, t in items if c not in taken["courses"] and c in in_cur]
    pick = lambda xs: xs[int(rng.integers(len(xs)))] if xs else None  # noqa: E731
    base_terms = sorted({t for _, t in items})
    if kind == "pin":
        nfx = normalize(fx, sc)
        cand = []
        for c, t in free:
            for t2 in terms:
                if t2 > t and _usable(sc, t2) and t2 <= base["graduation"] and t2 not in taken["terms"] \
                        and not pin_rule_breaks(nfx, sc, plan, c, t2):
                    cand.append((c, t2))
        got = pick(cand)
        if got:
            taken["courses"].add(got[0])
            taken["terms"].add(got[1])
            return {"locked": [{"course_code": got[0], "semester_code": got[1]}]}
    elif kind == "ban":
        got = pick(free)
        if got:
            taken["courses"].add(got[0])
            required = set(_required_open(fx, sc))
            when = [t for t in terms if t >= got[1]] if got[0] not in required and rng.random() < 0.5 else [got[1]]
            return {"not_offered": [{"course_code": got[0], "semester_code": t} for t in when]}
    elif kind == "deadline":
        later = [t for t in terms if t > base["graduation"] and _main(t)]
        g = base["graduation"] if rng.random() < 0.5 or not later else later[0]
        return {"graduate_by": g}
    elif kind == "cap":
        m = sc.get("max_credits") or 25
        return {"max_credits": max(12, m - 2)}
    elif kind == "retake":
        got = pick([c for c in _completed(fx) if c not in taken["courses"]])
        if got:
            taken["courses"].add(got)
            return {"retakes": [got]}
    elif kind == "assumed_failure":
        got = pick(free)
        if got:
            taken["courses"].add(got[0])
            return {"assumed_fail": [{"course_code": got[0], "semester_code": got[1]}]}
    elif kind in ("frozen_term", "skipped_semester"):
        got = pick([t for t in base_terms if _main(t) and t not in taken["terms"]])
        if got:
            taken["terms"].add(got)
            return {"frozen_semesters" if kind == "frozen_term" else "skip_semesters": [got]}
    elif kind == "closed_summer":
        opted = list(sc.get("summer_opt_in") or [])
        used = [t for t in opted if t in base_terms] or opted
        got = pick([t for t in used if t not in taken["terms"]])
        if got:
            taken["terms"].add(got)
            return {"summer_opt_in": [t for t in opted if t != got]}
    return None


def _merge(sc: dict, extra: dict) -> dict:
    out = copy.deepcopy(sc)
    for k, v in extra.items():
        if k in ("locked", "not_offered", "assumed_fail", "retakes", "frozen_semesters", "skip_semesters"):
            out[k] = list(out.get(k) or []) + list(v)
        else:
            out[k] = v
    return out


def family_b(draw: StateDraw, log: list, rng) -> list[dict]:
    from planner.model.facts import FixtureError
    n = COUNTS["B"]
    sizes = [0] * (n // 3) + [1, 2] * (n // 6) + [3, 4] * (n // 6)
    sizes += [1] * (n - len(sizes))
    cycle: list[str] = []
    out, students = [], set()
    queue = draw.queue("B")
    for size in sizes:
        for row in queue:
            if row["student"] in students:
                continue
            fx, sc0 = base_input(row)
            base = construct(fx, sc0) if size else None
            if size and (base["plan"] is None or base["invalid"]):
                log.append({"family": "B", "student": row["student"], "k": row["k"],
                            "reason": f"no valid base plan ({base['status']})"})
                continue
            done = None
            for attempt in range(5):
                kinds, na, taken, sc, extras = [], set(), {"courses": set(), "terms": set()}, sc0, []
                while len(kinds) < size:
                    if not cycle:
                        cycle = [REQUEST_KINDS[i] for i in rng.permutation(len(REQUEST_KINDS))]
                    ok = [x for x in cycle if x not in kinds and x not in na]
                    k = ok[0] if ok else next((x for x in REQUEST_KINDS if x not in kinds and x not in na), None)
                    if k is None:
                        break
                    extra = make_request(k, fx, sc, base, rng, taken)
                    if extra is None:
                        na.add(k)
                        log.append({"family": "B", "student": row["student"], "reason": f"request {k} not applicable"})
                        continue
                    if k in cycle:
                        cycle.remove(k)
                    sc = _merge(sc, extra)
                    kinds.append(k)
                    extras.append({"kind": k, "fields": extra})
                if len(kinds) < size:
                    break
                try:
                    check = construct(fx, sc) if size else None
                except FixtureError as e:
                    log.append({"family": "B", "student": row["student"], "k": row["k"], "attempt": attempt,
                                "reason": f"requests {kinds} refused by the input check ({e}), redrawn"})
                    continue
                if size and check["status"] == "UNSAT":
                    log.append({"family": "B", "student": row["student"], "k": row["k"], "attempt": attempt,
                                "reason": f"requests {kinds} infeasible (CP-SAT UNSAT), redrawn"})
                    continue
                done = (sc, kinds, extras, check)
                break
            if done is None:
                continue
            sc, kinds, extras, check = done
            draw.take(row, students)
            out.append(_record(f"B{len(out) + 1:02d}-s{row['student']:03d}-k{row['k']}", "B", row, fx, sc,
                               {"n_requests": len(kinds), "level": "0" if not kinds else "1-2" if len(kinds) <= 2
                                else "3+", "requests": extras,
                                "base": _slim(base) if base else None}, check))
            print(f"  B {len(out)}/{n}: {kinds} -> {check['status'] if check else '-'}", flush=True)
            break
    return out


# --- family C -------------------------------------------------------------------------------

def _required_open(fx: dict, sc: dict) -> list[str]:
    from planner.model.normalize import normalize
    nfx = normalize(fx, sc)
    done = {s["course_code"] for s in fx["student"]["student_courses"] if s["status"] == "completed"}
    return sorted({c for g in nfx["course_groups"] if g["kind"] == "required" and not g.get("_free_slots")
                   for c in g["members"]} - done)


def _earned_lower_bound(fx: dict, sc: dict) -> int:
    """Credits still to take, a lower bound: program total minus the credits the record already counts."""
    from planner.model.normalize import normalize
    nfx = normalize(fx, sc)
    credits = {c["code"]: c["credits"] for c in nfx["courses"]}
    in_cur = {c["course_code"] for c in nfx["curriculum_courses"]}
    done = {s["course_code"] for s in nfx["student"]["student_courses"] if s["status"] == "completed"}
    earned = sum(credits.get(c, 0) for c in done if c in in_cur) + nfx.get("_free_outside_credits", 0)
    return max(0, nfx.get("_total_credits", 128) - earned)


def cause_candidates(cause: str, fx: dict, sc: dict, base: dict) -> list[tuple[dict, dict]]:
    """[(scenario fields, label)] for one cause, in a fixed order."""
    from planner.model.normalize import normalize
    from planner.model.student_requests import pin_rule_breaks
    terms, g = _terms(fx), base["graduation"]
    out = []
    if cause == "deadline_before_minimum" and base["status"] == "OPTIMAL":
        i = terms.index(g)
        if i >= 1:
            out.append(({"graduate_by": terms[i - 1]}, {"cause": cause, "graduate_by": terms[i - 1],
                                                        "proven_minimum": g}))
    elif cause == "load_cap_too_low":
        need = _earned_lower_bound(fx, sc)
        upto = [t for t in terms if t <= g and _usable(sc, t)]
        summer_max = (fx.get("rules") or {}).get("summer_credits_max", 12)
        for cap in range((sc.get("max_credits") or 25) - 1, 5, -1):
            capacity = sum(cap if _main(t) else min(cap, summer_max) for t in upto)
            if capacity < need:
                out.append(({"graduate_by": g, "max_credits": cap},
                            {"cause": cause, "graduate_by": g, "max_credits": cap, "capacity": capacity,
                             "credits_needed_at_least": need}))
                break
    elif cause == "course_not_offered":
        upto = [t for t in terms if t <= g]
        for c in _required_open(fx, sc):
            out.append(({"graduate_by": g, "not_offered": [{"course_code": c, "semester_code": t} for t in upto]},
                        {"cause": cause, "course": c, "graduate_by": g}))
    elif cause == "pin_before_prerequisite":
        nfx = normalize(fx, sc)
        done = {s["course_code"] for s in fx["student"]["student_courses"] if s["status"] == "completed"}
        for rel in nfx["course_relations"]:
            c, p = rel["course_code"], rel["related_course_code"]
            if rel["type"] != "prerequisite" or c in done or p in done:
                continue
            for t in terms:
                if not _usable(sc, t):
                    continue
                br = pin_rule_breaks(nfx, sc, {}, c, t)
                if br and all("tiên quyết" in b for b in br) and not any(_usable(sc, s) and s < t
                                                                           for s in terms if s < t and
                                                                           _offered(nfx, sc, p, s)):
                    out.append(({"locked": [{"course_code": c, "semester_code": t}]},
                                {"cause": cause, "course": c, "prerequisite": p, "term": t}))
                    break
    return out


def _offered(fx: dict, sc: dict, c: str, t: str) -> bool:
    from planner.model.facts import is_offered
    return is_offered(fx, sc, c, t)


def family_c(draw: StateDraw, log: list) -> list[dict]:
    per = COUNTS["C"] // len(CAUSES)
    out, students = [], set()
    queue = draw.queue("C")
    for cause in CAUSES:
        got = 0
        for row in queue:
            if got >= per:
                break
            if row["student"] in students:
                continue
            fx, sc0 = base_input(row)
            base = construct(fx, sc0)
            if base["plan"] is None or base["invalid"]:
                log.append({"family": "C", "student": row["student"], "reason": f"no valid base plan ({base['status']})"})
                continue
            if cause == "two_causes":
                a = cause_candidates("course_not_offered", fx, sc0, base)
                b = cause_candidates("pin_before_prerequisite", fx, sc0, base)
                cands = [(_merge(x[0], y[0]), {"cause": cause, "causes": [x[1], y[1]]}) for y in b[:1] for x in a
                         if x[1]["course"] not in (y[1]["course"], y[1]["prerequisite"])][:3]
            else:
                cands = cause_candidates(cause, fx, sc0, base)[:3]
            if not cands:
                log.append({"family": "C", "student": row["student"], "k": row["k"], "reason": f"{cause}: no candidate"})
                continue
            for fields, label in cands:
                sc = _merge(sc0, fields)
                res = confirm_infeasible(fx, sc)
                if res["confirmed"]:
                    draw.take(row, students)
                    label["base"] = _slim(base)
                    out.append(_record(f"C{len(out) + 1:02d}-{cause}-s{row['student']:03d}", "C", row, fx, sc, label, res))
                    got += 1
                    print(f"  C {len(out)}/{COUNTS['C']}: {cause}", flush=True)
                    break
                log.append({"family": "C", "student": row["student"], "k": row["k"], "cause": cause,
                            "reason": f"not confirmed (CP-SAT {res['cpsat']['status']}, ASP {res['opt']['status']})"})
        if got < per:
            log.append({"family": "C", "cause": cause, "reason": f"only {got} of {per}"})
    return out


# --- family D -------------------------------------------------------------------------------

def _group_c(fx: dict) -> dict:
    return next(g for g in fx["course_groups"] if g["kind"] == "elective" and g.get("min_courses") == 5
                and not g.get("parent"))


def _dup_code(code: str) -> str:
    i = next(j for j, ch in enumerate(code) if ch.isdigit())
    return code[:i] + "X" + code[i:]


def variant_d1(fx: dict) -> dict:
    fx = copy.deepcopy(fx)
    members = list(_group_c(fx)["members"])
    new = {c: _dup_code(c) for c in members}
    assert not set(new.values()) & {c["code"] for c in fx["courses"]}
    fx["courses"] += [{**c, "code": new[c["code"]]} for c in fx["courses"] if c["code"] in new]
    fx["curriculum_courses"] += [{**c, "course_code": new[c["course_code"]]} for c in fx["curriculum_courses"]
                                 if c["course_code"] in new]
    fx["course_relations"] += [{**r, "course_code": new[r["course_code"]]} for r in fx["course_relations"]
                               if r["course_code"] in new and r["type"] in ("prerequisite", "corequisite")]
    for g in fx["course_groups"]:
        if any(c in new for c in g["members"]):
            g["members"] = list(g["members"]) + [new[c] for c in g["members"] if c in new]
    fx["offering_history"].update({new[c]: v for c, v in list(fx["offering_history"].items()) if c in new})
    fx["summer_excluded"] = list(fx["summer_excluded"]) + [new[c] for c in fx["summer_excluded"] if c in new]
    return fx


def variant_d2(fx: dict) -> dict:
    fx = copy.deepcopy(fx)
    terms = [t for t in _terms(fx) if _main(t)]
    for i, c in enumerate(sorted(_group_c(fx)["members"])):
        types = set(fx["offering_history"].get(c) or ["1", "2", "3"])
        open_terms = [t for t in terms if t[-1] in types]
        fx["offerings"]["records"] += [{"course_code": c, "semester_code": t, "status": "not-offered"}
                                       for j, t in enumerate(open_terms) if j % 2 == i % 2]
    return fx


def variant_d6(fx: dict) -> dict:
    fx = copy.deepcopy(fx)
    th = fx["rules"]["graduation_thresholds"]
    fx["rules"]["graduation_thresholds"] = {k: round(v * 1.05, 5) for k, v in th.items()}
    return fx


FIXTURE_EDITS: dict[str, Callable[[dict], dict]] = {"D1": variant_d1, "D2": variant_d2, "D6": variant_d6}


def apply_variant(fx: dict, variant: str | None) -> dict:
    return FIXTURE_EDITS[variant](fx) if variant in FIXTURE_EDITS else fx


def json_diff(a: Any, b: Any, path: str = "") -> list[dict]:
    """Added, removed and changed entries from ``a`` to ``b`` (lists compared as multisets of JSON)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append({"path": f"{path}/{k}", "added": b[k]})
            elif k not in b:
                out.append({"path": f"{path}/{k}", "removed": a[k]})
            else:
                out += json_diff(a[k], b[k], f"{path}/{k}")
        return out
    if isinstance(a, list) and isinstance(b, list):
        ka = [json.dumps(x, sort_keys=True, ensure_ascii=False) for x in a]
        kb = [json.dumps(x, sort_keys=True, ensure_ascii=False) for x in b]
        added = [json.loads(x) for x in kb if x not in ka]
        removed = [json.loads(x) for x in ka if x not in kb]
        return ([{"path": path, "added": added}] if added else []) + ([{"path": path, "removed": removed}] if removed else [])
    return [] if a == b else [{"path": path, "from": a, "to": b}]


def family_d(draw: StateDraw, log: list) -> list[dict]:
    rows, students = [], set()
    for prog in ("early", "middle", "late", "middle"):
        for row in draw.queue("D", (prog, "0")):
            if row["student"] in students:
                continue
            fx, sc = base_input(row)
            base = construct(fx, sc)
            if base["status"] != "OPTIMAL" or base["invalid"]:
                log.append({"family": "D", "student": row["student"], "reason": f"base {base['status']}"})
                continue
            draw.take(row, students)
            rows.append((row, base))
            break
    out = []
    for variant in VARIANTS:
        for j, (row, base) in enumerate(rows):
            fx0, sc0 = base_input(row)
            fx, sc = apply_variant(fx0, variant), copy.deepcopy(sc0)
            label: dict[str, Any] = {"change": VARIANTS[variant]}
            if variant == "D4":
                later = [t for t in _terms(fx) if t > base["graduation"] and _main(t)]
                sc["graduate_by"] = base["graduation"] if j < 2 else later[0]
                label["graduate_by"] = sc["graduate_by"]
                label["smallest_feasible"] = base["graduation"]
            elif variant == "D5":
                sc["max_credits"] = 14
            label["diff"] = json_diff(fx0, fx) + json_diff(sc0, sc, "/scenario")
            check = construct(fx, sc)
            label["validator_passes_a_plan"] = bool(check["plan"]) and not check["invalid"]
            if not label["validator_passes_a_plan"]:
                log.append({"family": "D", "variant": variant, "student": row["student"],
                            "reason": f"no validated plan at construction ({check['status']})"})
            label["diff_summary"] = _diff_summary(label["diff"])
            out.append(_record(f"{variant}-s{row['student']:03d}-k{row['k']}", "D", row, fx, sc, label, check, variant))
            print(f"  {variant} s{row['student']:03d}: {check['status']} {check['value']}", flush=True)
    return out


def _diff_summary(diff: list[dict]) -> list[dict]:
    return [{"path": d["path"], **{k: len(v) if isinstance(v, list) else v for k, v in d.items() if k != "path"}}
            for d in diff]


# --- family F -------------------------------------------------------------------------------

def _rows(plan: dict) -> list[dict]:
    by: dict[str, list[str]] = {}
    for c, t in plan.items():
        by.setdefault(t, []).append(c)
    return [{"semester_code": t, "courses": sorted(cs)} for t, cs in sorted(by.items())]


def edit_candidates(kind: str, fx: dict, sc: dict, plan: dict, base_grad: str) -> list[tuple[dict, dict, dict]]:
    """[(new plan, scenario change, edit label)] for one edit kind, in a fixed order."""
    from planner.model.normalize import normalize
    from planner.model.student_requests import pin_rule_breaks
    nfx = normalize(fx, sc)
    terms = _terms(fx)
    credits = {c["code"]: c["credits"] for c in nfx["courses"]}
    load = lambda p, t: sum(credits.get(c, 0) for c, s in p.items() if s == t)  # noqa: E731
    in_cur = {c["course_code"] for c in fx["curriculum_courses"]}      # real courses, not elective slots
    out = []
    if kind == "before_prerequisite":
        for rel in nfx["course_relations"]:
            c, p = rel["course_code"], rel["related_course_code"]
            if rel["type"] == "prerequisite" and c in plan and p in plan:
                for t in terms:
                    if t <= plan[p] and _usable(sc, t) and t != plan[c]:
                        rest = {k: v for k, v in plan.items() if k != c}
                        br = pin_rule_breaks(nfx, sc, rest, c, t)
                        if br and all("tiên quyết" in b for b in br):
                            out.append(({**plan, c: t}, {}, {"edit": kind, "course": c, "from": plan[c], "to": t,
                                                             "prerequisite": p}))
    elif kind == "exceed_cap":
        cap = sc.get("max_credits")
        for c, t1 in sorted(plan.items()):
            if c not in in_cur:
                continue
            for t in terms:
                if t != t1 and _usable(sc, t) and cap and load(plan, t) + credits.get(c, 0) > cap:
                    rest = {k: v for k, v in plan.items() if k != c}
                    if not pin_rule_breaks(nfx, sc, rest, c, t):
                        out.append(({**plan, c: t}, {}, {"edit": kind, "course": c, "from": t1, "to": t, "cap": cap}))
    elif kind == "drop_compulsory":
        for c in _required_open(fx, sc):
            if c in plan:
                out.append(({k: v for k, v in plan.items() if k != c}, {}, {"edit": kind, "course": c}))
    elif kind == "after_graduation":
        later = [t for t in terms if t > base_grad and _usable(sc, t)]
        for c, t1 in sorted(plan.items()):
            if t1 == base_grad and c in in_cur:
                for t in later:
                    rest = {k: v for k, v in plan.items() if k != c}
                    if not pin_rule_breaks(nfx, sc, rest, c, t):
                        out.append(({**plan, c: t}, {"graduate_by": base_grad},
                                    {"edit": kind, "course": c, "from": t1, "to": t, "graduate_by": base_grad}))
                        break
    elif kind == "retake_passed":
        for c in _completed(fx):
            for t in terms:
                if _usable(sc, t) and (not sc.get("max_credits") or load(plan, t) + credits.get(c, 0) <= sc["max_credits"]):
                    if not pin_rule_breaks(nfx, sc, plan, c, t):
                        out.append(({**plan, c: t}, {}, {"edit": kind, "course": c, "to": t}))
                        break
    return out


def _attributed(messages: list[str], kinds: tuple[str, ...]) -> bool:
    """Every validator message matches one applied edit, and every edit has a message."""
    hit = {k: False for k in kinds}
    for m in messages:
        ks = [k for k in kinds if any(p in m for p in F_MESSAGES[k])]
        if not ks:
            return False
        for k in ks:
            hit[k] = True
    return all(hit.values())


def make_draft(kinds: tuple[str, ...], fx: dict, sc: dict, base: dict, rng) -> tuple[dict, dict, list] | None:
    from evaluation.validate import validate_plan
    plan, scen, labels = dict(base["plan"]), copy.deepcopy(sc), []
    touched: set[str] = set()
    for kind in kinds:
        cands = [x for x in edit_candidates(kind, fx, scen, plan, base["graduation"])
                 if x[2].get("course") not in touched]
        ok = False
        for i in rng.permutation(len(cands)):
            new, change, label = cands[int(i)]
            sc2 = _merge(scen, change)
            msgs = validate_plan(fx, sc2, _rows(new))
            if _attributed(msgs, tuple(lb["edit"] for lb in labels) + (kind,)):
                plan, scen, ok = new, sc2, True
                labels.append(label)
                touched.add(label.get("course"))
                break
        if not ok:
            return None
    return plan, scen, labels


def family_f(draw: StateDraw, log: list, rng) -> list[dict]:
    from evaluation.validate import validate_plan
    out, students = [], set()
    queue = draw.queue("F")
    for kinds in F_PLAN:
        for row in queue:
            if row["student"] in students:
                continue
            fx, sc0 = base_input(row)
            base = construct(fx, sc0)
            if base["plan"] is None or base["invalid"]:
                continue
            got = make_draft(kinds, fx, sc0, base, rng)
            if got is None:
                log.append({"family": "F", "student": row["student"], "k": row["k"], "reason": f"no draft for {kinds}"})
                continue
            plan, sc, labels = got
            msgs = sorted(validate_plan(fx, sc, _rows(plan)))
            draw.take(row, students)
            out.append(_record(f"F{len(out) + 1:02d}-s{row['student']:03d}-k{row['k']}", "F", row, fx, sc,
                               {"edits": labels, "draft": _rows(plan), "known_violations": msgs,
                                "base": _slim(base)}))
            print(f"  F {len(out)}/{COUNTS['F']}: {kinds} -> {len(msgs)} messages", flush=True)
            break
    return out


# --- build, freeze, load ----------------------------------------------------------------------

def build() -> dict:
    import clingo
    import ortools
    t0 = time.perf_counter()
    st, n_test = states()
    print(f"states: {len(st)} after removing {n_test} test-set states", flush=True)
    draw = StateDraw(st, SEED)
    rng = np.random.default_rng([SEED, 1])
    log: list[dict] = []
    fams = {}
    for name, fn in (("A", lambda: family_a(draw, log)), ("B", lambda: family_b(draw, log, rng)),
                     ("C", lambda: family_c(draw, log)), ("D", lambda: family_d(draw, log)),
                     ("F", lambda: family_f(draw, log, rng))):
        fams[name] = fn()
        print(f"family {name}: {len(fams[name])} instances ({time.perf_counter() - t0:.0f} s)", flush=True)
    inst = [x for f in fams.values() for x in f]
    *_, pool_hash = _context()
    git = _git_commit()
    return {"settings": {"pool": POOL, "pool_hash": pool_hash, "seed": SEED, "counts": COUNTS,
                         "construction_limit": CONSTRUCTION_LIMIT, "testset_sha256": _sha(TESTSET),
                         "variants": VARIANTS, "not_built": NOT_BUILT,
                         "versions": {"clingo": clingo.__version__, "ortools": ortools.__version__,
                                      "python": sys.version.split()[0], "git_commit": git,
                                      "machine": _machine()},
                         "built": f"{datetime.now():%Y-%m-%d %H:%M}", "seconds": round(time.perf_counter() - t0)},
            "summary": {f: len(v) for f, v in fams.items()} | {"total": len(inst), "log_entries": len(log)},
            "instances": inst, "log": log}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _git_commit() -> str:
    import subprocess
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True).strip()
        dirty = subprocess.call(["git", "diff", "--quiet"], cwd=Path(__file__).parent) != 0
        return head + ("+dirty" if dirty else "")
    except Exception:
        return "unknown"


def _machine() -> str:
    import os
    import platform
    return f"{platform.system()} {platform.release()}, {platform.processor()}, {os.cpu_count()} logical CPUs"


@dataclass(frozen=True)
class Instance:
    id: str
    family: str
    variant: str | None
    fixture: dict[str, Any]
    scenario: dict[str, Any]
    labels: dict[str, Any] = field(default_factory=dict)
    construction: dict[str, Any] | None = None


@lru_cache(maxsize=1)
def _load(path: str) -> tuple[Instance, ...]:
    p = Path(path)
    if not p.exists():
        raise NoInstanceSet(f"no frozen instance set at {p}: run `python -m evaluation.instance_set build`")
    data = json.loads(p.read_text(encoding="utf-8"))
    *_, pool_hash = _context(data["settings"]["pool"])
    if pool_hash != data["settings"]["pool_hash"]:
        raise RestoreError(f"pool hash {pool_hash} != frozen {data['settings']['pool_hash']}")
    out = []
    for r in data["instances"]:
        fx, _ = base_input(r["state"])
        fx = apply_variant(fx, r["variant"])
        if fixture_sha(fx) != r["fixture_sha256"]:
            raise RestoreError(f"{r['id']}: rebuilt fixture differs from the frozen one")
        out.append(Instance(r["id"], r["family"], r["variant"], fx, r["scenario"], r["labels"], r["construction"]))
    return tuple(out)


def load(path: Path = FROZEN) -> list[Instance]:
    return list(_load(str(path)))


def family(name: str, path: Path = FROZEN) -> dict[str, tuple[dict, dict]]:
    return {i.id: (i.fixture, i.scenario) for i in load(path) if i.family == name}


def instances() -> dict[str, tuple[dict, dict]]:
    """The realistic tier (family A): {name: (planner input, request)}."""
    return family("A")


def benchmark() -> dict[str, tuple[dict, dict]]:
    """Every generate instance (families A, B, D): {name: (planner input, request)}."""
    return {i.id: (i.fixture, i.scenario) for i in load() if i.family in GENERATE_FAMILIES}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("build", "describe"))
    ap.add_argument("--out", default=str(FROZEN))
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = Path(a.out)
    if a.what == "build":
        if out.exists():
            raise SystemExit(f"{out} exists: the instance set is frozen; move it away to rebuild (as v2.1)")
        data = build()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"wrote {out}: {data['summary']}")
    inst = load(out)
    print({f: sum(i.family == f for i in inst) for f in "ABCDF"}, "restored and hash-checked")


if __name__ == "__main__":
    main()
