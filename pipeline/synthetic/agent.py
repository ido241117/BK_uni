"""Step 2 agent (AGENT-MODEL.md): no solver, no plan (``[agent] mode``).

Default ``mode = "free"``: the student follows no plan, official or real (user, 2026-12-03; the
real records are anchors for checking the output, never an input). Each term (``choose``):

| Term | Courses registered | Source |
|---|---|---|
| Main semester 1 | Set by the university: the official plan's semester-1 courses; English 1 (LA1003) only when the English requirement is not met at entrance (14 or 16 credits) | ``semester1`` |
| Main semester k | Every still-needed course that is legal now (offered, prerequisites, corequisites, level, credit thresholds, internship window) and not advised after a still-needed required course (the curriculum's "recommended" relations, e.g. SP1031 -> SP1033 -> SP1035), ranked: failed courses, the internship when its window is open, then required courses before electives, each by ``chain - level + rank_noise * eps``; registered greedily within the load cap | ``ranked`` |
| ... main semester 2 | Courses whose code starts with ``closed_in_semester2`` (SP) are not registered (user, 2026-12-03) | |
| ... deviation | The course with the highest fail risk is dropped with probability ``min(1, p * risk / drop_risk_ref)`` (``drop_risk_ref`` = 0.15), ``p`` = ``p_drop`` (``p_drop_shock`` after a main semester with a fail or a warning), if the rest is legal and still reaches 11 credits | ``drop_hardest`` |
| ... nothing legal | Retried with the internship allowed in any term | ``all_left`` |
| Summer, summer users | Failed courses, then the other ranked courses (internship excluded) legal in that summer, within the student's summer load | ``summer`` |
| Summer, others | Nothing | ``none`` |

``chain``: length of the longest chain of courses that need this one (prerequisite or corequisite)
or that the curriculum advises after it ("recommended" relations, not enforced), so blocking courses
come first (SP1031 heads a chain of 4); ``level``: the code's first digit; ``eps``: one N(0, 1) draw per
(student, course), the student's own taste, fixed for the whole record. Elective groups: members in
the student's preference order (``plans.elective_order``), only as many legal ones as the group
still needs. Free electives: the open free slots.

``mode = "official"``: the plan follower of 2026-12-03 on the official plan (failed, internship,
overdue, this semester's courses; filled to 11 credits), with the same drop rule.

Draws are keyed on (seed, student[, term]), so a rerun makes the same choices. The rates are
placeholders (``config.toml`` ``[agent]``).
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from synthetic.grades import fail_probability
from synthetic.plans import (MAX_MAIN_CREDITS, due, fit, internship_allowed, official_spec, registrable,
                             slot_credits)

_STREAM_AGENT = 3
_STREAM_TASTE = 10


def credits_of(cur, spec: str, bundle) -> int:
    return sum(slot_credits(cur, spec, bundle).values())


def level(code: str) -> int:
    digits = [ch for ch in code if ch.isdigit()]
    return int(digits[0]) if digits and not code.startswith("FREE_") else 1


@lru_cache(maxsize=None)
def _chains(cur, spec: str) -> dict[str, int]:
    """Course -> length of the longest chain of courses that need it or are advised after it
    (prerequisite, corequisite and the curriculum's "recommended" relations)."""
    needs: dict[str, set[str]] = {}
    for r in cur.normalized(spec)["course_relations"]:
        if r["type"] in ("prerequisite", "corequisite", "recommended"):
            needs.setdefault(r["related_course_code"], set()).add(r["course_code"])

    @lru_cache(maxsize=None)
    def chain(c: str) -> int:
        return max((1 + chain(d) for d in needs.get(c, ())), default=0)

    return {c: chain(c) for c in cur.credits(spec)}


@lru_cache(maxsize=None)
def _advised_before(cur, spec: str) -> dict[str, set[str]]:
    """Course -> courses the curriculum advises before it ("recommended" relations)."""
    out: dict[str, set[str]] = {}
    for r in cur.normalized(spec)["course_relations"]:
        if r["type"] == "recommended":
            out.setdefault(r["course_code"], set()).add(r["related_course_code"])
    return out


def taste(ctx, student) -> dict[str, float]:
    codes = ctx.cur.all_codes()
    z = np.random.default_rng([ctx.seed, _STREAM_TASTE, student.id]).standard_normal(len(codes))
    return dict(zip(codes, z.tolist()))


# --- plan-free agent ------------------------------------------------------------------

def needed(cur, student, state, order) -> tuple[list[str], list[tuple[list[str], int, int]], list[str]]:
    """(required courses, elective groups as (members in preference order, courses short,
    credits short), open free slots) still needed in ``state``."""
    spec = student.specialization
    credits = cur.credits(spec)
    required, groups = [], []
    for g in cur.groups(spec):
        if g.get("_free_slots"):
            continue
        if g["kind"] == "required":
            required += [c for c in g["members"] if c not in state.passed and c not in cur.conditions]
            continue
        key = cur.elective_group_key(g)
        if not key:
            continue
        done = [c for c in g["members"] if c in state.passed]
        n_short = (g.get("required_count") or 0) - len(done)
        cr_short = (g.get("required_credits") or 0) - sum(credits[c] for c in done)
        if n_short > 0 or cr_short > 0:
            groups.append(([c for c in order[key] if c not in state.passed], n_short, cr_short))
    return required, groups, cur.free_slots(spec, state.passed)


def ranked(ctx, student, state, semester: str, k: int, order, tastes, force: bool = False,
           summer_opt_in=None) -> list[str]:
    """Still-needed courses legal now, in the agent's order (module docstring)."""
    cur, spec = ctx.cur, student.specialization
    sigma = ctx.params(student)[1]["rank_noise"]
    required, groups, free = needed(cur, student, state, order)
    pool = required + [c for members, _, _ in groups for c in members] + free
    if k == 2:
        closed = tuple(ctx.cfg["agent"].get("closed_in_semester2", ()))
        pool = [c for c in pool if not c.startswith(closed)] if closed else pool
    if not force:
        if not internship_allowed(cur, semester, pool, k):
            pool = [c for c in pool if c not in cur.internships]
        # The curriculum's advised order: not before a still-needed required course advised first.
        open_req = set(required)
        pool = [c for c in pool if not _advised_before(cur, spec).get(c, set()) & open_req]
    legal = set(cur.individually_legal(spec, state.passed, state.failed_open, state.current, semester,
                                       pool, summer_opt_in))
    credits = slot_credits(cur, spec, pool)
    electives = []
    for members, n_short, cr_short in groups:
        n = cr = 0
        for c in sorted(members, key=lambda c: c not in state.failed_open):   # stable: failed first
            if c in legal and (n < n_short or cr < cr_short):
                electives.append(c)
                n += 1
                cr += credits[c]
    chains = _chains(cur, spec)

    def value(c):
        return chains.get(c, 0) - level(c) + sigma * tastes.get(c, 0.0)

    req = [c for c in required if c in legal]
    failed = sorted(c for c in req + electives if c in state.failed_open)
    intern = [c for c in req if c in cur.internships and c not in failed]
    rest_req = sorted((c for c in req if c not in failed and c not in intern), key=lambda c: (-value(c), c))
    rest_el = sorted((c for c in electives + [c for c in free if c in legal] if c not in failed),
                     key=lambda c: (-value(c), c))
    return failed + intern + rest_req + rest_el


def free_main(ctx, student, state, semester: str, k: int, official, order, tastes) -> tuple[list[str], str]:
    cur = ctx.cur
    if k == 1:
        sem1 = [c for s in official["semesters"] if s["semester"] == 1 for c in s["required"]
                if c not in cur.conditions and c not in state.passed]
        return fit(cur, state, student, semester, sem1, MAX_MAIN_CREDITS), "semester1"
    cap = min(MAX_MAIN_CREDITS, student.preferred_load[1])
    for force in (False, True):
        r = ranked(ctx, student, state, semester, k, order, tastes, force)
        bundle = fit(cur, state, student, semester, r, cap) if r else []
        if bundle:
            return bundle, ("ranked" if not force else "all_left")
    return [], "none"


def free_summer(ctx, student, state, semester: str, k: int, order, tastes) -> list[str]:
    cur = ctx.cur
    if not student.summer_opt_in:
        return []
    opt_in = cur.summers_from(cur.start)
    r = [c for c in ranked(ctx, student, state, semester, k, order, tastes, summer_opt_in=opt_in)
         if c not in cur.internships]
    return fit(cur, state, student, semester, r, student.summer_load, opt_in) if r else []


def free_registrable(ctx, student, state, semester: str, k: int, order, tastes) -> list[str]:
    """Every still-needed course that can be registered now (main semester, within 25)."""
    r = ranked(ctx, student, state, semester, k, order, tastes, force=True)
    return fit(ctx.cur, state, student, semester, r, MAX_MAIN_CREDITS) if r else []


# --- plan follower (mode "official") ------------------------------------------------------

def main_bundle(ctx, ps, state, student, semester: str, k: int) -> tuple[list[str], str]:
    """Plan bundle of main semester ``k`` before any deviation: (courses, source)."""
    cur, spec = ctx.cur, student.specialization
    cap = min(MAX_MAIN_CREDITS, student.preferred_load[1])
    low = cur.standing.min_main_load
    for force in (False, True):
        this, back = due(cur, ps, state, student, k, semester, force)
        if k == 1:
            bundle = fit(cur, state, student, semester, this, MAX_MAIN_CREDITS) if this else []
            source = "plan"
        else:
            failed = [c for c in back if c in state.failed_open]
            intern = [c for c in back + this if c in cur.internships and c not in failed]
            ranked_ = (failed + intern + [c for c in back if c not in state.failed_open and c not in intern]
                       + [c for c in this if c not in intern])
            bundle = fit(cur, state, student, semester, ranked_, cap) if ranked_ else []
            source = "plan"
            if credits_of(cur, spec, bundle) < low:
                later = sorted((c for c, s in ps.semester.items()
                                if s > k and c not in state.passed and c not in bundle
                                and (force or c not in cur.internships)),
                               key=lambda c: (ps.semester[c], c))
                for c in later:
                    if credits_of(cur, spec, bundle) >= low:
                        break
                    trial = bundle + [c]
                    if credits_of(cur, spec, trial) <= cap and not cur.registration_errors(
                            spec, state.passed, state.failed_open, state.current, semester, trial):
                        bundle, source = trial, "fill"
        if bundle:
            return bundle, (source if not force else "all_left")
    return [], "none"


def summer_bundle(ctx, ps, state, student, semester: str, k: int) -> list[str]:
    cur = ctx.cur
    if not student.summer_opt_in:
        return []
    opt_in = cur.summers_from(cur.start)
    failed = sorted(c for c in state.failed_open if c not in cur.internships)
    this, back = due(cur, ps, state, student, k, semester)
    later = sorted((c for c, s in ps.semester.items() if s > k and c not in state.passed),
                   key=lambda c: (ps.semester[c], c))
    ranked_ = failed + [c for c in back + this + later if c not in failed and c not in cur.internships]
    return fit(cur, state, student, semester, ranked_, student.summer_load, opt_in) if ranked_ else []


# --- deviation, shared --------------------------------------------------------------------

def risks(ctx, student, state, semester: str, bundle) -> dict[str, float]:
    """Fail probability of each course of ``bundle`` for this student (the score model)."""
    p, _, diff = ctx.params(student)
    year = ctx.year(semester)
    out = {}
    for c in bundle:
        name = c
        if c.startswith("FREE_"):
            name = f"ELECTIVE_{state.free_taken + 1}"
        if name not in diff:
            out[c] = 0.0
            continue
        out[c] = fail_probability(p, student.theta, diff[name], year, state.attempts.get(name, 0) + 1,
                                  ctx.pass_score(name))
    return out


def drop_hardest(ctx, student, state, semester: str, bundle: list[str], risk) -> list[str] | None:
    """``bundle`` minus its riskiest course, or None when the rest is illegal or under 11 credits."""
    cur, spec = ctx.cur, student.specialization
    if len(bundle) < 2:
        return None
    hardest = max(bundle, key=lambda c: (risk[c], c))
    rest = [c for c in bundle if c != hardest]
    if credits_of(cur, spec, rest) < cur.standing.min_main_load:
        return None
    if cur.registration_errors(spec, state.passed, state.failed_open, state.current, semester, rest):
        return None
    return rest


def drop_probability(a: dict, shock: bool, risk: float) -> float:
    rate = a["p_drop_shock"] if shock else a["p_drop"]
    return min(1.0, rate * risk / a["drop_risk_ref"])


def deviate(ctx, student, state, semester: str, k: int, sem_index: int, bundle, source):
    if k == 1 or not bundle:
        return bundle, source
    a = ctx.params(student)[1]
    risk = risks(ctx, student, state, semester, bundle)
    p = drop_probability(a, state.shock, max(risk.values()))
    u = np.random.default_rng([ctx.seed, _STREAM_AGENT, student.id, sem_index]).uniform()
    if u < p:
        rest = drop_hardest(ctx, student, state, semester, bundle, risk)
        if rest is not None:
            return rest, "drop_hardest"
    return bundle, source


# --- policy ----------------------------------------------------------------------------------

def make_policy(ctx, student, official):
    """(policy, registrable) for ``simulate.run_student``."""
    from synthetic.plans import elective_order
    cur = ctx.cur
    order = elective_order(cur, student, ctx.seed)
    mode = ctx.cfg["agent"].get("mode", "free")
    if mode == "official":
        ps = official_spec(cur, official, order)

        def policy(state, k, semester, sem_index):
            if cur.is_summer(semester):
                b = summer_bundle(ctx, ps, state, student, semester, k)
                return b, ("summer" if b else "none")
            return deviate(ctx, student, state, semester, k, sem_index,
                           *main_bundle(ctx, ps, state, student, semester, k))

        return policy, (lambda state, k, sem: registrable(cur, ps, state, student, sem, k))
    if mode != "free":
        raise ValueError(f"[agent] mode must be 'free' or 'official', got {mode!r}")
    tastes = taste(ctx, student)

    def policy(state, k, semester, sem_index):
        if cur.is_summer(semester):
            b = free_summer(ctx, student, state, semester, k, order, tastes)
            return b, ("summer" if b else "none")
        return deviate(ctx, student, state, semester, k, sem_index,
                       *free_main(ctx, student, state, semester, k, official, order, tastes))

    return policy, (lambda state, k, sem: free_registrable(ctx, student, state, sem, k, order, tastes))


def record(ctx, student, official: dict):
    """One run of the student through the program (step 2)."""
    from synthetic.simulate import run_student
    policy, reg = make_policy(ctx, student, official)
    return run_student(ctx, student, policy, reg)
