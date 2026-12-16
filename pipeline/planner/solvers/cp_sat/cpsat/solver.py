"""Bo giai thu hai: OR-Tools CP-SAT.

Cung dau vao (JSON + kich ban) va cung dang dau ra voi engine ASP (``planner/solvers/asp/asp_set/adapter.py``),
nhung viet doc lap: doc thang JSON, khong di qua facts hay engine ASP. Nho vay hai
bo giai co the doi chieu cheo nhau. Chi dung chung phan kiem tra dau vao va
cach doc kich ban (muc tin chi tung ky, thu tu uu tien) trong ``facts.py``.

Bien quyet dinh: x[c, i] = 1 neu mon c duoc xep vao ky thu i (i = 1..n).
"""

from __future__ import annotations

import time
from typing import Any

from ortools.sat.python import cp_model

from planner.model.allocation import compulsory_courses, effective_members, small_slots
from planner.model.facts import (
    SCENARIO_FIELDS,
    assumed_fails,
    check_capabilities,
    goals_note,
    base_credit_limits,
    course_level,
    credit_limits,
    graduation_needs,
    is_offered,
    is_summer,
    level_enabled,
    offered_pairs,
    offered_terms,
    offering_soft,
    pinned,
    plan_semesters,
    retake_requests,
    school_credit_limit,
    goal_order,
    preferences,
    preferred_load,
    summer_allowed,
    summer_preferred_load,
    with_pinned_retakes,
    required_year,
    requested_courses,
    semester_year,
    internship_courses,
    validate_input,
    year_thresholds,
)
from planner.model.normalize import normalize
from planner.model.result import make_result

# What this solver implements (docs/PLANNER-PARITY.md): every request field but the
# interests, and every shared goal. The solver-specific goals (RT, FEE, LO, TA) are ASP's.
CAPABILITIES = {
    "fields": frozenset(set(SCENARIO_FIELDS) - {"interests"}),
    "goals": frozenset({"ST", "R1", "S1", "S2", "S4", "S5", "S6", "S7", "S8", "S10", "S11", "OH"}),
}


def solve_cpsat(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    previous_plan: dict[str, str] | None = None,
    time_limit: float = 30.0,
    linearization_level: int | None = None,
    strict: bool = False,
    seed: int | None = None,
) -> dict[str, Any]:
    """``linearization_level=0`` tat noi long tuyen tinh (chi dung de chan doan).

    ``strict``: a request field or goal this solver does not implement raises ``FixtureError``
    instead of adding a warning (``facts.check_capabilities``). ``seed``: CP-SAT ``random_seed``
    (None: OR-Tools' default).

    The goals are solved one at a time in the goal order (lexicographic): minimize the first goal,
    fix its optimum as an upper bound, hint the next stage with the whole solution, and so on.
    ``time_limit`` is shared by all stages. A stage stopped by the time limit ends the search and
    the plan is ``SAT_NOT_PROVEN_OPTIMAL``; ``OPTIMAL`` means every stage was proven.
    ``result["timing"]`` (seconds since this call started): ``first_plan_s`` (first solution),
    ``best_plan_s`` (first solution with the returned goal vector), ``proof_s`` (when optimality or
    infeasibility was proven, else None).
    """
    t0 = time.perf_counter()
    fixture = normalize(fixture, scenario)
    scenario = with_pinned_retakes(fixture, scenario)
    validate_input(fixture, scenario)
    unsupported = check_capabilities(fixture, scenario, "cp-sat", CAPABILITIES["fields"], CAPABILITIES["goals"],
                                     previous_plan, strict)
    result = _solve(fixture, scenario, previous_plan, time_limit, linearization_level, seed, t0)
    result["warnings"] = unsupported + result["warnings"]
    result["assumptions"].append(goals_note(fixture, scenario, "cp-sat", CAPABILITIES["goals"], previous_plan))
    return result


def _exact_counts(model, elective_groups, pool, credits, prior, done) -> bool:
    """Fast path of the allocation, for KHMT-like inputs: every group takes a fixed number of courses.

    It applies when the courses of each group have equal credits, only members of listed groups move,
    all of them to the one free block, and the passed and requested courses fit in the groups. Then
    no course can be unused, and rules 1-4 say that each group gets exactly the courses it needs.
    Returns False, adding nothing, when it does not apply.
    """
    free = [(k, g) for k, g in elective_groups if g.get("_free_slots")]
    listed = [(k, g) for k, g in elective_groups if not g.get("_free_slots")]
    if len(free) > 1 or any(g.get("_candidates") for _, g in listed):
        return False
    need: dict[int, int] = {}
    for k, g in elective_groups:
        sizes = {credits[c] for c in pool[k]}
        if len(sizes) > 1 or g.get("_small_slots"):
            return False
        need[k] = -(-(g["required_credits"] or 0) // sizes.pop()) if sizes else 0
        if not pool[k] and g["required_credits"]:
            return False
    free_k = free[0][0] if free else None
    movable = set(pool[free_k]) if free else set()
    home = {c for k, _ in listed for c in pool[k]}
    if sum(len(pool[k]) for k, _ in listed) != len(home) \
            or any(set(pool[k]) & movable and not set(pool[k]) <= movable for k, _ in listed):
        return False
    spare = need.get(free_k, 0) - sum(c in prior for c in movable - home)
    for k, _ in listed:
        over = sum(c in prior for c in pool[k]) - need[k]
        if over > 0:
            if not set(pool[k]) <= movable:
                return False
            spare -= over
    if spare < 0:
        return False
    moved = []
    for k, _ in listed:
        total = sum(done(c) for c in pool[k])
        if pool[k] and set(pool[k]) <= movable:
            model.add(total >= need[k])
            moved.append(total - need[k])
        else:
            model.add(total == need[k])
    if free:
        model.add(sum(done(c) for c in movable - home) + sum(moved) == need[free_k])
    return True


def _solve(fixture, scenario, previous_plan, time_limit, linearization_level, seed, t0) -> dict[str, Any]:
    semesters = plan_semesters(fixture)
    n = len(semesters)
    index = {code: i for i, code in enumerate(semesters, start=1)}
    sems = range(1, n + 1)
    in_curriculum = {cc["course_code"] for cc in fixture["curriculum_courses"]}
    grouped = {c for g in fixture["course_groups"] for c in effective_members(g)}
    credits = {c["code"]: c["credits"] for c in fixture["courses"]
               if c["code"] in in_curriculum or c["code"] in grouped}
    limits = credit_limits(fixture, scenario)
    prefs = preferences(scenario)

    # --- Tinh trang sau ky hien tai --------------------------------------
    passed: set[str] = set()
    for sc in fixture["student"]["student_courses"]:
        code, status = sc["course_code"], sc["status"]
        if status == "completed" or (
            status == "in-progress" and scenario["in_progress_results"][code] == "pass"
        ):
            passed.add(code)

    model = cp_model.CpModel()

    # --- Bien: moi mon chua dat duoc xep nhieu nhat mot ky ---------------
    open_courses = [c for c in credits if c not in passed]
    # Requested retake of a passed course (scenario.retakes): planned exactly once; it adds load
    # (and tuition) to its term but no credits, and every per-term rule applies to it.
    improve = sorted(c for c in retake_requests(scenario) if c in passed and c in credits)
    x = {(c, i): model.new_bool_var(f"x_{c}_{i}") for c in open_courses + improve for i in sems}
    taken = {c: sum(x[c, i] for i in sems) for c in open_courses + improve}
    for c in open_courses:
        model.add(taken[c] <= 1)
    for c in improve:
        model.add(taken[c] == 1)
    for c in retake_requests(scenario):  # a requested retake of a failed course must be planned too
        if c in open_courses:
            model.add(taken[c] == 1)

    # --- Sprint 11 (22/11) -------------------------------------------------
    # W1 (23/11): mon gia dinh rot o ky f: lan hoc do tinh TC cua ky f nhung KHONG dat; phai hoc lai sau f.
    fails = {c: index[s] for c, s in assumed_fails(scenario).items() if s in index and c in taken}
    pins = {c: index[s] for c, s in pinned(scenario).items() if s in index and c in taken}

    # HA: the assumed failure of c in f is an attempt of the plan, fixed in f (load, no credits).
    # Every rule on an attempt is stated once, over ``attempt``: the planned attempt x[c, i] plus
    # the fixed one, so it binds the failed attempt as it binds a planned one.
    def attempt(c: str, i: int):
        return x[c, i] + (1 if fails.get(c) == i else 0)

    def on_attempt(constraint, c: str, i: int) -> None:
        """``constraint`` holds whenever c has an attempt in term i."""
        if fails.get(c) == i:
            model.add(constraint)
        else:
            model.add(constraint).only_enforce_if(x[c, i])

    def done(c: str):
        return 1 if c in passed else taken[c] if c in taken else 0

    def before(c: str, i: int, inclusive: bool = False):
        """So lan c duoc xep truoc ky i (0 hoac 1)."""
        if c not in taken:
            return 0
        return sum(x[c, j] for j in sems if j < i or (inclusive and j == i))

    # --- Yeu cau tot nghiep ----------------------------------------------
    # Whole-course allocation (planner/model/allocation.py, rules 1-4). ``counts[c]`` (0/1): c counts in
    # a group; only counted courses accumulate credits. It is missing for a course that always
    # counts when it is done.
    compulsory = compulsory_courses(fixture)
    prior = passed | {c for c in requested_courses(fixture, scenario) if c in credits}
    elective_groups = [(k, g) for k, g in enumerate(fixture["course_groups"]) if g["kind"] == "elective"]
    pool = {k: [c for c in effective_members(g) if c in credits and c not in compulsory]
            for k, g in elective_groups}
    in_pool = {c for cs in pool.values() for c in cs}
    counts: dict[str, Any] = {c: 0 for c in credits if c not in compulsory and c not in in_pool}
    for c in counts:  # in no group: never planned, unless requested
        if c in taken and c not in prior:
            model.add(taken[c] == 0)
    if not _exact_counts(model, elective_groups, pool, credits, prior, done):
        allocate = {(c, k): model.new_bool_var(f"alloc_{c}_{k}") for k, cs in pool.items() for c in cs}
        homes: dict[str, list[int]] = {}
        for c, k in allocate:
            homes.setdefault(c, []).append(k)
        own = {c: k for k, g in elective_groups for c in g["members"]}
        for c, ks in homes.items():
            total = sum(allocate[c, k] for k in ks)
            if c in prior:
                counts[c] = model.new_bool_var(f"counts_{c}")
                model.add(total == counts[c])
                model.add(counts[c] <= done(c))
            else:
                model.add(total == done(c))  # rule 2
        for k, group in elective_groups:
            need = group["required_credits"] or 0
            inside = sum(credits[c] * allocate[c, k] for c in pool[k])
            model.add(inside >= need)
            for c in pool[k]:  # rule 1: no allocated course is redundant
                model.add(inside - credits[c] < need).only_enforce_if(allocate[c, k])
            new = [c for c in pool[k] if c not in prior]
            if group.get("_free_slots"):  # rule 4
                for c in new:
                    model.add(inside <= need).only_enforce_if(allocate[c, k])
                model.add(sum(allocate[c, k] for c in small_slots(group) if c in credits) <= 1)
            for p in (c for c in prior if (c, k) in allocate):  # rule 3
                smaller = [c for c in new if credits[c] <= credits[p]]
                for c in smaller:
                    model.add(allocate[c, k] + done(p) - counts[p] <= 1)
                    if own.get(p) == k:
                        for j in homes[p]:
                            if j != k:
                                model.add(allocate[c, k] + allocate[p, j] <= 1)
    for group in fixture["course_groups"]:
        if group["kind"] == "required":
            for c in group["members"]:
                if c in credits:
                    model.add(done(c) == 1)

    # --- Quan he giua cac mon (QD 285 Dieu 2) ----------------------------
    kn_terms = []
    for rel in fixture["course_relations"]:
        c, r, kind = rel["course_code"], rel["related_course_code"], rel["type"]
        if c not in taken or r in passed:
            continue
        if kind == "prerequisite":  # r phai dat o ky truoc
            for i in sems:
                model.add(attempt(c, i) <= before(r, i))
        elif kind == "corequisite":  # r dat truoc hoac hoc cung ky
            for i in sems:
                model.add(attempt(c, i) <= before(r, i, inclusive=True))
        elif kind == "recommended":  # S6: pha khi c hoc ma r chua hoc o ky truoc
            broken = model.new_bool_var(f"kn_{c}_{r}")
            for i in sems:
                model.add(broken >= x[c, i] - before(r, i))
            kn_terms.append(broken)
        # "prior" never arrives here: normalize() turns it into "prerequisite" (28/11).

    # --- Mo mon, khoa mon, han tot nghiep, cap do mon ---------------------
    # Not-offered records and reports are decided by facts.is_offered (offering block below).
    for c, f in fails.items():  # hoc lai phai sau ky rot
        for i in sems:
            if i <= f:
                model.add(x[c, i] == 0)
    for item in scenario.get("locked", []):
        key = (item["course_code"], index[item["semester_code"]])
        if key in x:
            model.add(attempt(*key) == 1)  # a lock in the term of an assumed failure is that attempt
        else:
            model.add_bool_or([])  # a pinned course that cannot be planned: no plan
    if scenario.get("graduate_by"):
        deadline = index[scenario["graduate_by"]]
        for c, i in x:
            if i > deadline:
                model.add(attempt(c, i) == 0)
    # Nghi ky (Q13) va khoa ky (Q15): mon khong ghim thi khong xep vao.
    skipped = {index[s] for s in scenario.get("skip_semesters", []) if s in index}
    frozen = {index[s] for s in scenario.get("frozen_semesters", []) if s in index}
    for c, i in x:
        # HS skipped terms are always empty, including pinned courses; HF frozen terms admit only pins.
        if i in skipped or (i in frozen and pins.get(c) != i):
            model.add(attempt(c, i) == 0)

    # --- Tin chi moi ky ---------------------------------------------------
    # A pinned passed course is a requested retake (facts.with_pinned_retakes), so it is in ``improve``.
    fail_load = {i: sum(credits[c] for c, j in fails.items() if j == i) for i in sems}
    improve_load = {i: sum(credits[c] * x[c, i] for c in improve) for i in sems}
    load = {i: sum(credits[c] * x[c, i] for c in open_courses) + improve_load[i] + fail_load[i] for i in sems}
    # Credits accumulated in a term: those of its planned courses that count in a group.
    credit_of: dict[tuple[str, int], Any] = {}
    for c in open_courses:
        for i in sems:
            if c not in counts:
                credit_of[c, i] = credits[c] * x[c, i]
            elif isinstance(counts[c], int):
                credit_of[c, i] = 0
            else:
                both = model.new_bool_var(f"credited_{c}_{i}")
                model.add_bool_and(x[c, i], counts[c]).only_enforce_if(both)
                model.add_bool_or(x[c, i].negated(), counts[c].negated(), both)
                credit_of[c, i] = credits[c] * both
    earned = {i: sum(credit_of[c, i] for c in open_courses) for i in sems}
    base_acc = sum(credits[c] * counts.get(c, 1) for c in passed if c in credits)

    def acc_before(i: int):
        return base_acc + sum(earned[j] for j in sems if j < i)

    thresholds = year_thresholds(fixture)
    if level_enabled(fixture):
        cohort = fixture["curriculum"]["cohort"]
        for c, i in x:
            level = course_level(c)
            if level is None:
                continue
            year = required_year(level)
            if thresholds:  # Q6: nam hoc theo TC tich luy (QD 285 Dieu 24)
                if year >= 2:
                    on_attempt(acc_before(i) >= thresholds[min(year - 2, len(thresholds) - 1)], c, i)
            elif semester_year(semesters[i - 1], cohort) < year:
                model.add(attempt(c, i) == 0)

    # Offering applies to all three term types. Summer opt-in is independent, including internships.
    for c, i in x:
        semester = semesters[i - 1]
        if not is_offered(fixture, scenario, c, semester) \
                or (is_summer(semester) and not summer_allowed(fixture, scenario, c, semester)):
            model.add(attempt(c, i) == 0)

    # --- Graduation courses (QD 285 art. 15.5): credits through the course's own term ----------
    # Counted as the ASP engine and the validator do (docs/PLANNER-PARITY.md): credits before
    # the term plus the other courses of that term, the course itself excluded.
    for g, need_credits in graduation_needs(fixture).items():
        if g not in taken:
            continue
        for i in sems:
            # the course's own credits never count (they are in base_acc when g is a passed retake;
            # a failed attempt of g adds none)
            own_credits = credits[g] * counts.get(g, 1) if g in improve else credit_of[g, i]
            through = acc_before(i) + earned[i] - own_credits
            on_attempt(through >= need_credits, g, i)
    used = {i: model.new_bool_var(f"used_{i}") for i in sems}
    targets = {index[s]: v for s, v in (scenario.get("semester_targets") or {}).items() if s in index}
    # ``caps`` la mien HUU HAN cho bien muc tieu, khong phai luat cua truong. Khi sinh vien
    # khong dat cap, moi mon co the o cung mot ky nen tong tai kha dung la can tren an toan.
    # Target chi la muc tieu ST va tuyet doi khong duoc nang cap cung cua sinh vien.
    total_possible = sum(credits.values()) + sum(fail_load.values())
    caps: dict[int, int] = {}
    for i in sems:
        hi = limits[semesters[i - 1]][1]
        caps[i] = min(total_possible, hi) if hi is not None else total_possible
        if hi is not None:
            model.add(load[i] <= hi)
        model.add(load[i] >= limits[semesters[i - 1]][0])  # student minimum, hard in every term
        for c in open_courses + improve:
            model.add_implication(x[c, i], used[i])
        if fail_load[i]:
            model.add(used[i] == 1)
        else:
            model.add(sum(x[c, i] for c in open_courses + improve) >= used[i])
    used_after: dict[int, Any] = {}
    for i in sems:
        later = [used[j] for j in sems if j > i]
        if not later:
            continue
        used_after[i] = model.new_bool_var(f"used_after_{i}")
        model.add_max_equality(used_after[i], later)

    # S11: lech khoi muc tham khao cua truong. Giu nguyen phan thieu 11 TC o ky chinh truoc
    # ky cuoi va cong them phan vuot 25 TC ky chinh / 12 TC ky he (ke ca ky cuoi va tai rot co dinh).
    # Mot goal S11 duy nhat danh gia ca hai phia, nen muc trong gioi han truong van co chi phi 0.
    base_min = base_credit_limits(fixture)[0]
    deficits = []
    for i, flag in used_after.items():
        if is_summer(semesters[i - 1]):
            continue
        short = model.new_int_var(0, base_min, f"deficit_{i}")
        model.add(short >= base_min - load[i]).only_enforce_if(flag)
        deficits.append(short)
    for i in sems:
        reference_max = school_credit_limit(fixture, semesters[i - 1])
        excess = model.new_int_var(0, caps[i], f"school_excess_{i}")
        model.add(excess >= load[i] - reference_max)
        deficits.append(excess)

    # S8: ky chinh lech khoi khoang dep; ky cuoi khong tinh phan thieu.
    band = preferred_load(fixture, scenario)
    deviation = []
    if band:
        lo_pref, hi_pref = band
        for i in sems:
            if is_summer(semesters[i - 1]):
                continue
            over = model.new_int_var(0, caps[i], f"over_{i}")
            model.add(over >= load[i] - hi_pref)
            deviation.append(over)
            if i in used_after:
                under = model.new_int_var(0, lo_pref, f"under_{i}")
                model.add(under >= lo_pref - load[i]).only_enforce_if(used_after[i])
                deviation.append(under)
    # S10: tin chi hoc o ky he (tru thuc tap). S7: ky he co hoc lech khoi khoang dep.
    internships = internship_courses(fixture)
    summer_load = sum(credits[c] * x[c, i] for (c, i) in x
                      if is_summer(semesters[i - 1]) and c not in internships)
    s_lo, s_hi = summer_preferred_load(fixture)
    summer_dev = []
    regular = [c for c in open_courses + improve if c not in internships]
    for i in sems:
        if not is_summer(semesters[i - 1]):
            continue
        s_load = sum(credits[c] * x[c, i] for c in regular)
        studied = model.new_bool_var(f"summer_used_{i}")
        for c in regular:
            model.add_implication(x[c, i], studied)
        model.add(sum(x[c, i] for c in regular) >= studied)
        s_over = model.new_int_var(0, caps[i], f"s_over_{i}")
        s_under = model.new_int_var(0, s_lo, f"s_under_{i}")
        model.add(s_over >= s_load - s_hi)
        model.add(s_under >= s_lo * studied - s_load)
        summer_dev += [s_over, s_under]
    # --- Muc tieu: moi muc uu tien mot bieu thuc, giai lan luot (thu tu tu dien) ----------
    # Before 2026-12-10 one weighted sum (weight = product of the lower goals' bounds), which
    # overflowed on long goal orders; now one stage per goal, see solve_cpsat.
    last = model.new_int_var(0, n, "last")
    for i in sems:
        model.add(last >= i * used[i])
    total_credits = sum(credits[c] * taken[c] for c in open_courses)
    max_cap = max(caps.values(), default=0)
    max_load = model.new_int_var(0, max_cap, "max_load")
    for i in sems:
        model.add(max_load >= load[i])
    wanted = [c for c in prefs["wanted_courses"] if c not in passed]
    # ST (Q5): lech so TC sinh vien muon o tung ky. OH (Q9): xep vao loai ky mon chua tung mo.
    target_dev = []
    for i, want in targets.items():
        d = model.new_int_var(0, max(want, max_cap) + 2, f"target_dev_{i}")
        model.add(d >= load[i] - want)
        model.add(d >= want - load[i])
        target_dev.append(d)
    off_history = []
    if offering_soft(fixture):
        for (c, i), var in x.items():
            terms_ok = offered_terms(fixture, c)
            if terms_ok is not None and semesters[i - 1][-1] not in terms_ok and pins.get(c) != i                     and (c, semesters[i - 1]) not in offered_pairs(scenario):
                off_history.append(var)
    prev = [(c, index[s]) for c, s in (previous_plan or {}).items() if s in index]
    terms = {
        "ST": sum(target_dev),
        "OH": sum(off_history),
        "S1": last,
        "S6": sum(kn_terms),
        "S4": sum(1 - done(c) for c in wanted),
        "S2": total_credits,
        "S5": max_load,
        "R1": sum((1 - x[c, i]) if (c, i) in x else 1 for c, i in prev),
        "S7": sum(summer_dev),
        "S10": summer_load,
        "S8": sum(deviation),
        "S11": sum(deficits),
    }
    # Lexicographic: one stage per goal, highest first (a goal whose term is a constant needs none).
    order = [g for g in goal_order(fixture, scenario, previous_plan)
             if g in terms]  # a goal only another solver implements is skipped (facts.SOLVER_GOALS)
    exprs = [terms[g] for g in order]
    stages = [e for e in exprs if not isinstance(e, int)] or [None]
    found: list[tuple[float, tuple[int, ...]]] = []   # (seconds since t0, goal vector) per solution

    class Clock(cp_model.CpSolverSolutionCallback):
        def on_solution_callback(self) -> None:
            found.append((time.perf_counter() - t0,
                          tuple(e if isinstance(e, int) else self.value(e) for e in exprs)))

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1  # mot luong de so sanh cong bang va lap lai duoc
    if seed is not None:
        solver.parameters.random_seed = seed
    if linearization_level is not None:
        solver.parameters.linearization_level = linearization_level
    deadline = time.perf_counter() + time_limit
    proven = True
    # size before the stage bounds; stage goals are the non-constant goals in order
    details = {"variables": len(model.proto.variables), "constraints": len(model.proto.constraints),
               "stage_goals": [g for g, e in zip(order, exprs) if not isinstance(e, int)], "stages_proven": 0}
    for k, expr in enumerate(stages):
        if expr is not None:
            model.minimize(expr)
        remaining = deadline - time.perf_counter()
        if k and remaining <= 0:
            proven = False
            break
        solver.parameters.max_time_in_seconds = max(remaining, 0.0)
        code = solver.solve(model, Clock())
        details["last_stage"] = {"stage": k, "status": solver.status_name(code),   # why the search stopped
                                 "limit_s": round(solver.parameters.max_time_in_seconds, 3),
                                 "wall_s": round(solver.wall_time, 3)}
        if code == cp_model.INFEASIBLE:
            if k:   # the earlier stages' optimum satisfies every bound added since
                raise RuntimeError(f"cp-sat: stage {k} infeasible after a feasible stage")
            res = make_result(fixture, scenario, "cp-sat", "UNSAT", None, previous_plan)
            res["timing"] = {"first_plan_s": None, "best_plan_s": None, "proof_s": time.perf_counter() - t0}
            return res
        if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            if k:
                proven = False
                break
            res = make_result(fixture, scenario, "cp-sat", "TIMEOUT", None, previous_plan)
            res["timing"] = {"first_plan_s": None, "best_plan_s": None, "proof_s": None}
            res["solver_details"] = details
            return res
        solution = list(solver.response_proto.solution)
        takes = [(c, i) for (c, i), var in x.items() if solver.value(var)]
        vector = tuple(e if isinstance(e, int) else solver.value(e) for e in exprs)
        if code != cp_model.OPTIMAL:
            proven = False
            break
        details["stages_proven"] = k + 1
        if expr is not None:
            model.add(expr <= solver.value(expr))
        model.clear_hints()
        model.proto.solution_hint.vars.extend(range(len(solution)))
        model.proto.solution_hint.values.extend(solution)
    status = "OPTIMAL" if proven else "SAT_NOT_PROVEN_OPTIMAL"
    res = make_result(fixture, scenario, "cp-sat", status, takes, previous_plan, attempts=sorted(fails.items()))
    res["timing"] = {"first_plan_s": found[0][0] if found else None,
                     "best_plan_s": min((t for t, v in found if v == vector), default=None),
                     "proof_s": time.perf_counter() - t0 if proven else None}
    res["solver_details"] = details
    return res
