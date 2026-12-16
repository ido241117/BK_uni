"""Brute-force reference for the check, repair and explain modes (no solver involved).

For a small instance, every plan (each course in one future term or left out) is scored with
the set of constraint families it violates, V(p). A family instance is a pair (family, key) with
readable keys (course codes, term codes, group names); the families and their split into hard
and soft are those of planner/solvers/asp/asp/planner.lp:

    m1 (C)        offering: C in a term where it does not run (records, not_offered, summers)
    m2 (C)        credit milestone of C (graduation courses, level by accumulated credits)
    m3 (C, A)     prerequisite A of C not passed in an earlier term
    m4 (C, A)     corequisite A of C not passed by C's term
    nb (C)        level of C by cohort year
    cap (s)       load of term s above an explicit student maximum (soft in repair)
                  (school-only overload emits no violation: it is a soft S11 deviation)
    skip (s)      courses in a skipped term or in a summer the student did not open (soft)
    pin (C, s)    locked course C not in term s (soft)
    rtk (C)       requested retake of C not planned (soft)
    p2 (C)        C planned after graduation
    p4 (C)        passed C planned again without a request (soft)
    surplus (C)   planned C counts toward no group and the student did not ask for it
    grad (R)      graduation requirement R unmet at the horizon: ("comp", G), ("cr", G), ("choice", C), "total"

Which electives count is a choice (an allocation, planner/model/allocation.py), and surplus, grad,
p2 and m2 depend on it. So a plan has one V(p, a) per allocation a that obeys rules 1, 3 and 4
(rule 2 is the family surplus, the required credits the family grad); V(p) below is each of them.

From the list of V(p) over all plans:
    check(draft)   = V(draft) of an allocation that breaks the fewest instances, then counts the most courses
    repairs        = the minimal V(p) among plans that violate soft families only
                     (minimal correction sets of the student's decisions, hard families on)
    explanations   = the minimal sets of family instances that every plan violates, i.e. the
                     minimal hitting sets of {V(p)} (minimal unsatisfiable subsets)
P1 (one planned attempt per course) is part of the plan space, not a family: a second attempt
can only add load, so it never takes part in a minimal set.

Scope: the planner input that evaluation/constraint_cases/case_input.to_input builds, including
normalized free allocation and raw outside candidates. Groups may overlap only through the free
candidate metadata produced by normalization. Every term up to the horizon must be listed in
fixture["semesters"], summers included; anything else raises ValueError.
"""
from __future__ import annotations

import itertools
import math
import re
from typing import Any

from planner.model.allocation import compulsory_courses, effective_members, small_slots
from planner.model.facts import requested_courses, with_pinned_retakes
from planner.model.normalize import normalize

SOFT = frozenset({"pin", "ban", "skip", "cap", "fee", "rtk", "p4", "draft"})
MAX_PLANS = 300_000

Key = tuple[str, Any]


def _summer(code: str) -> bool:
    return re.fullmatch(r"\d\d3", code) is not None


def _calendar_after(code: str) -> str:
    year, part = int(code[:2]), int(code[2])
    return f"{year:02d}{part + 1}" if part < 3 else f"{year + 1:02d}1"


class Instance:
    """The data of one (fixture, scenario) that the families read."""

    def __init__(self, fixture: dict[str, Any], scenario: dict[str, Any]) -> None:
        fx = normalize(fixture, scenario)
        self.fx, self.sc = fx, scenario
        sems = fx["semesters"]
        cur = fx["student"]["current_semester"]
        deadline = scenario.get("graduate_by")
        future = sems[sems.index(cur) + 1:]
        if deadline:
            future = future[:future.index(deadline) + 1]
        code = cur
        for s in future:  # every calendar term up to the horizon must be listed
            code = _calendar_after(code)
            if s != code:
                raise ValueError(f"term {code} is missing from semesters: list every term, summers included")
        rules = fx.get("rules") or {}
        if rules.get("offering_soft") or scenario.get("assumed_fail") \
                or scenario.get("frozen_semesters") or scenario.get("offered"):
            raise ValueError("input outside the reference's scope")
        self.terms = future
        self.pos = {s: i for i, s in enumerate(sems)}
        self.cur = cur
        self.credits = {c["code"]: c["credits"] for c in fx["courses"]}
        in_curriculum = {cc["course_code"] for cc in fx["curriculum_courses"]}
        self.courses = sorted(in_curriculum | {c for g in fx["course_groups"] for c in effective_members(g)})
        results = scenario.get("in_progress_results", {})
        self.passed = {sc["course_code"] for sc in fx["student"]["student_courses"]
                       if sc["status"] == "completed"
                       or (sc["status"] == "in-progress" and results.get(sc["course_code"]) == "pass")}
        self.retakes = set(with_pinned_retakes(fx, scenario).get("retakes") or [])  # a pinned passed course is one
        self.groups = []
        for g in fx["course_groups"]:
            if g.get("pool_scope", "listed") != "listed" or g.get("parent"):
                raise ValueError("group kind outside the reference's scope")
            self.groups.append(g)
        self.compulsory = compulsory_courses(fx)
        self.prior = self.passed | requested_courses(fx, scenario)
        self._allocations: dict[frozenset[str], list[dict[str, int]]] = {}
        self.total = fx.get("_total_credits")  # original degree total, used for course milestones
        self.degree_total = sum(
            (0 if g.get("_choices") else sum(self.credits[c] for c in g["members"])) if g["kind"] == "required"
            else g.get("required_credits") or 0
            for g in self.groups
        )
        self.relations = [(r["course_code"], r["related_course_code"], r["type"]) for r in fx["course_relations"]]
        self.blocked = {(r["course_code"], r["semester_code"]) for r in fx["offerings"]["records"]
                        if r["status"] == "not-offered"}
        self.blocked |= {(r["course_code"], r["semester_code"]) for r in scenario.get("not_offered", [])}
        self.offered_terms = fx.get("offering_history") or {}
        self.summer_excluded = set(fx.get("summer_excluded", []))
        self.opted = set(scenario.get("summer_opt_in") or [])
        self.skipped = set(scenario.get("skip_semesters") or [])
        self.pins = {(i["course_code"], i["semester_code"]) for i in scenario.get("locked", [])}
        personal = scenario.get("max_credits")
        self.personal_max = {}
        for s in self.terms:
            own = (scenario.get("semester_limits") or {}).get(s, {})
            values = [v for v in (personal, own.get("max")) if v is not None]
            self.personal_max[s] = min(values) if values else None
        if any((own or {}).get("min") for own in (scenario.get("semester_limits") or {}).values()):
            raise ValueError("semester_limits min is outside the reference's scope")
        self.rules = rules
        thresholds = rules.get("graduation_thresholds", {})
        self.need_upto = {}
        for kind, codes in (fx.get("graduation_courses") or {}).items():
            if kind in thresholds and self.total:
                for c in ([codes] if isinstance(codes, str) else codes):
                    self.need_upto[c] = math.ceil(thresholds[kind] * self.total - 1e-9)

    # -- which electives count --------------------------------------------------------
    def allocations(self, done: set[str]) -> list[dict[str, int]]:
        """Every assignment of the electives in ``done`` to groups (or to none) under rules 1, 3, 4."""
        key = frozenset(done)
        if key not in self._allocations:
            codes = sorted(done - self.compulsory)
            homes = [[None, *(k for k, g in enumerate(self.groups)
                              if g["kind"] == "elective" and c in effective_members(g))] for c in codes]
            found = ({c: k for c, k in zip(codes, pick) if k is not None} for pick in itertools.product(*homes))
            self._allocations[key] = [a for a in found if self.obeys(done, a)]
        return self._allocations[key]

    def obeys(self, done: set[str], chosen: dict[str, int]) -> bool:
        cr = self.credits
        for k, g in enumerate(self.groups):
            if g["kind"] != "elective":
                continue
            need = g["required_credits"] or 0
            inside = [c for c, j in chosen.items() if j == k]
            total = sum(cr[c] for c in inside)
            if any(total - cr[c] >= need for c in inside):                       # 1
                return False
            new = [cr[c] for c in inside if c not in self.prior]
            if not new:
                if g.get("_free_slots") and sum(c in small_slots(g) for c in inside) > 1:
                    return False
                continue
            for c in (done & self.prior) - self.compulsory:                      # 3
                replaceable = c not in chosen and c in effective_members(g)
                away = c in chosen and chosen[c] != k and c in g["members"]
                if (replaceable or away) and cr[c] >= min(new):
                    return False
            if g.get("_free_slots") and (total > need or sum(c in small_slots(g) for c in inside) > 1):  # 4
                return False
        return True

    # -- requirements by a term ----------------------------------------------------
    def unmet(self, done: set[str], chosen: dict[str, int]) -> set[Key]:
        """Requirements not met by the courses of ``done``, the electives counting as in ``chosen``."""
        out: set[Key] = set()
        counted = {c for c in done if c in self.compulsory or c in chosen}
        for k, g in enumerate(self.groups):
            if g["kind"] == "required":
                if g.get("_choices"):
                    out |= {("grad", ("choice", c)) for c in g["members"] if c not in done}
                elif any(c not in done for c in g["members"]):
                    out.add(("grad", ("comp", g["name"])))
            elif sum(self.credits[c] for c in done if chosen.get(c) == k) < (g["required_credits"] or 0):
                out.add(("grad", ("cr", g["name"])))
        if sum(self.credits[c] for c in counted) < self.degree_total:
            out.add(("grad", "total"))
        return out


def violations(inst: Instance, plan: dict[str, str]) -> list[frozenset[Key]]:
    """The V(p, a): the family instances that plan ``plan`` ({course: term}) violates, for each
    allocation a, inclusion-minimal only."""
    done = inst.passed | set(plan)
    fixed = _plan_violations(inst, plan)
    return _minimal(fixed | _count_violations(inst, plan, a) for a in inst.allocations(done))


def _plan_violations(inst: Instance, plan: dict[str, str]) -> set[Key]:
    """The families that do not depend on which electives count."""
    v: set[Key] = set()
    pos = inst.pos
    credits = inst.credits
    load: dict[str, int] = {}
    for c, s in plan.items():
        load[s] = load.get(s, 0) + credits[c]

    for c, s in plan.items():
        if c in inst.passed and c not in inst.retakes:
            v.add(("p4", c))
        offered = inst.offered_terms.get(c)
        if ((c, s) in inst.blocked or (offered is not None and s[-1] not in offered)
                or (_summer(s) and c in inst.summer_excluded)):
            v.add(("m1", c))
    for c in inst.retakes:
        if c not in plan:
            v.add(("rtk", c))
    for c, s in inst.pins:
        if plan.get(c) != s:
            v.add(("pin", (c, s)))
    for s, ld in load.items():
        if ld > 0 and (s in inst.skipped or (_summer(s) and s not in inst.opted)):
            v.add(("skip", s))
        if inst.personal_max[s] is not None and ld > inst.personal_max[s]:
            v.add(("cap", s))

    for c, a, kind in inst.relations:
        if c not in plan:
            continue
        t, ta = pos[plan[c]], pos.get(plan.get(a, ""), None)
        if kind == "prerequisite" and not (a in inst.passed or (ta is not None and ta < t)):
            v.add(("m3", (c, a)))
        elif kind == "corequisite" and not (a in inst.passed or (ta is not None and ta <= t)):
            v.add(("m4", (c, a)))

    if inst.rules.get("course_level") and not inst.rules.get("year_by_credits"):
        cohort = inst.fx["curriculum"]["cohort"]
        for c, s in plan.items():
            need = _level_year(c)
            if need is not None and int(s[:2]) - cohort % 100 + 1 < need:
                v.add(("nb", c))
    return v


def _level_year(course: str) -> int | None:
    m = re.match(r"^[A-Za-z]+(\d)", course)
    if not m:
        return None
    level = int(m.group(1))
    return 1 if level <= 1 else 2 if level == 2 else 3


def _count_violations(inst: Instance, plan: dict[str, str], chosen: dict[str, int]) -> set[Key]:
    """surplus, m2, grad and p2 of ``plan`` when the electives count as in ``chosen``."""
    v: set[Key] = set()
    pos, credits = inst.pos, inst.credits
    counts = {c for c in inst.passed | set(plan) if c in inst.compulsory or c in chosen}
    v |= {("surplus", c) for c in plan if c not in counts and c not in inst.prior}
    credited = {c: s for c, s in plan.items() if c not in inst.passed and c in counts}  # add credits

    def have(last: int, but: str | None = None) -> int:
        return (sum(credits[d] for d in inst.passed if d in counts and d != but)
                + sum(credits[d] for d, u in credited.items() if pos[u] <= last and d != but))

    thresholds = inst.rules.get("year_by_credits")
    if inst.rules.get("course_level") and thresholds:
        for c, s in plan.items():
            need = _level_year(c)
            if need is not None and need >= 2 \
                    and have(pos[s] - 1) < thresholds[min(need - 2, len(thresholds) - 1)]:
                v.add(("m2", c))
    for c, need in inst.need_upto.items():
        if c in plan and have(pos[plan[c]], c) < need:
            v.add(("m2", c))

    # graduation term: the first term (the record counts as the current term) by which every
    # requirement is met, extended to the last requested retake or requested unused course;
    # nothing may come after it
    done = set(inst.passed)
    grad = inst.cur if not inst.unmet(done, chosen) else None
    for s in inst.terms:
        done |= {c for c, u in plan.items() if u == s}
        if grad is None and not inst.unmet(done, chosen):
            grad = s
    v |= inst.unmet(done, chosen)  # requirements unmet at the horizon
    if grad is not None:
        late = inst.retakes | (inst.prior - counts)
        fin = max([grad] + [plan[c] for c in late if c in plan], key=pos.__getitem__)
        v |= {("p2", c) for c, s in plan.items() if pos[s] > pos[fin]}
    return v


def all_violation_sets(inst: Instance) -> set[frozenset[Key]]:
    """{V(p)} over every plan."""
    size = (len(inst.terms) + 1) ** len(inst.courses)
    if size > MAX_PLANS:
        raise ValueError(f"{size} plans (limit {MAX_PLANS}): instance too big for the reference")
    out = set()
    for choice in itertools.product([None, *inst.terms], repeat=len(inst.courses)):
        out.update(violations(inst, {c: s for c, s in zip(inst.courses, choice) if s is not None}))
    return out


def _minimal(sets) -> list[frozenset]:
    """The inclusion-minimal sets, smallest first (ties by sorted text, for a stable order)."""
    ordered = sorted({frozenset(s) for s in sets}, key=lambda x: (len(x), sorted(map(str, x))))
    out: list[frozenset] = []
    for s in ordered:
        if not any(m <= s for m in out):
            out.append(s)
    return out


def minimal_hitting_sets(sets) -> list[frozenset]:
    """Every inclusion-minimal set that meets each of ``sets`` (empty list if one of them is empty)."""
    family = _minimal(sets)
    if not family:
        return [frozenset()]
    if frozenset() in family:
        return []
    out: list[frozenset] = []

    def grow(chosen: frozenset, rest: list[frozenset]) -> None:
        if not rest:
            if not any(m <= chosen for m in out):
                out[:] = [m for m in out if not chosen <= m] + [chosen]
            return
        if any(m <= chosen for m in out):
            return
        first = rest[0]
        for e in sorted(first, key=str):
            new = chosen | {e}
            grow(new, [s for s in rest[1:] if not (s & new)])

    grow(frozenset(), family)
    return _minimal(out)


def check(inst: Instance, plan: dict[str, str]) -> frozenset[Key]:
    fixed = _plan_violations(inst, plan)
    return min(((frozenset(fixed | _count_violations(inst, plan, a)), len(a))
                for a in inst.allocations(inst.passed | set(plan))), key=lambda x: (len(x[0]), -x[1]))[0]


def repairs(inst: Instance, vsets=None) -> list[frozenset[Key]]:
    """Minimal correction sets of soft family instances, smallest first; [] if no repair exists;
    [frozenset()] if the instance is feasible as it is."""
    vsets = all_violation_sets(inst) if vsets is None else vsets
    return _minimal(v for v in vsets if all(f in SOFT for f, _ in v))


def explanations(inst: Instance, vsets=None) -> list[frozenset[Key]]:
    """Minimal unsatisfiable subsets of family instances; [] if the instance is feasible."""
    vsets = all_violation_sets(inst) if vsets is None else vsets
    return minimal_hitting_sets(vsets)


def soft_cores(inst: Instance, vsets=None) -> list[frozenset[Key]]:
    """Minimal sets F of soft family instances such that F plus every hard family is unsatisfiable.
    By hitting-set duality these are exactly the minimal hitting sets of the repairs."""
    vsets = all_violation_sets(inst) if vsets is None else vsets
    return minimal_hitting_sets({frozenset(k for k in v if k[0] in SOFT)
                                 for v in vsets if all(f in SOFT for f, _ in v)})


def draft_repairs(inst: Instance, draft: dict[str, str]) -> list[frozenset[Key]]:
    """Repairs of a draft plan: minimal sets of soft family instances, where each (course, term)
    cell that differs from the draft is one more soft family ("draft", (C, s)).

    As in planner.lp, a cell has no draft family when another decision already fixes it to the
    same value: a draft cell that is also locked (the pin covers it), or a cell outside the draft
    in a skipped term, in a closed summer, or of a passed course without a retake request.
    """
    cells = set()
    for c in inst.courses:
        for s in inst.terms:
            in_draft = draft.get(c) == s
            fixed_in = (c, s) in inst.pins
            fixed_out = (s in inst.skipped or (_summer(s) and s not in inst.opted)
                         or (c in inst.passed and c not in inst.retakes))
            if not ((in_draft and fixed_in) or (not in_draft and fixed_out)):
                cells.add((c, s))
    size = (len(inst.terms) + 1) ** len(inst.courses)
    if size > MAX_PLANS:
        raise ValueError(f"{size} plans (limit {MAX_PLANS}): instance too big for the reference")
    vsets = set()
    for choice in itertools.product([None, *inst.terms], repeat=len(inst.courses)):
        plan = {c: s for c, s in zip(inst.courses, choice) if s is not None}
        changed = {("draft", (c, s)) for c, s in cells if (draft.get(c) == s) != (plan.get(c) == s)}
        vsets.update(v | changed for v in violations(inst, plan))
    return _minimal(v for v in vsets if all(f in SOFT for f, _ in v))
