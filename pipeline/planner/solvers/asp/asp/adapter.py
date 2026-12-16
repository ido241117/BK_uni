"""Adapter of the ASP planner (``planner.lp``): planner input -> facts -> common result.

    from planner.solvers.asp.asp.adapter import build_facts, solve
    facts, ctx = build_facts(normalize(fixture), scenario)
    result = solve(fixture, scenario, time_limit=30.0)            # generate mode

The facts are the encoding's input vocabulary, built straight from the planner input (no other
encoding or adapter is involved). The rule values come from ``planner.model.facts``, as for
CP-SAT: load bounds, summers, levels, thresholds. The record is read from the course statuses,
as CP-SAT and the validator read it; past courses sit in the current term. Goals: the active
ones of ``preference_order`` that the encoding implements (``GOALS``), in that order.
The modes check, repair and explain are in ``driver.py``.
"""
from __future__ import annotations

import json
import time
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import clingo

from instances.policy import fee_tiers
from planner.model import facts as model_facts
from planner.model.allocation import effective_members
from planner.model.calendar import Calendar
from planner.model.facts import (
    SCENARIO_FIELDS,
    FixtureError,
    assumed_fails,
    base_credit_limits,
    check_capabilities,
    course_level,
    credit_limits,
    goals_note,
    graduation_needs,
    is_offered,
    is_summer,
    level_enabled,
    offered_pairs,
    offered_terms,
    offered_types,
    offering_soft,
    pinned,
    plan_semesters,
    preferences,
    preferred_load,
    requested_courses,
    required_year,
    school_credit_limit,
    semester_year,
    summer_preferred_load,
    validate_input,
    with_pinned_retakes,
    year_thresholds,
    internship_courses,
)
from planner.model.normalize import normalize
from planner.model.result import make_result
from planner.model.student_report import build_student_report

ENCODING = Path(__file__).with_name("planner.lp")
GOALS = ("ST", "R1", "S1", "S2", "S4", "S5", "S6", "S7", "S8", "S10", "S11", "OH",
         "RT", "FEE", "LO", "TA")  # implemented
CAPABILITIES = {"fields": frozenset(SCENARIO_FIELDS), "goals": frozenset(GOALS)}
# course tags for goal TA (written by pipeline/tag_classifier; read as the legacy ASP adapter reads them)
TAGS_FILE = Path(__file__).resolve().parents[4] / "instances" / "hcmut" / "course-tags.json"


def _q(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def active_goals(fixture: dict[str, Any], scenario: dict[str, Any],
                 previous_plan: dict[str, str] | None = None) -> list[tuple[str, int]]:
    """[(goal id, priority)] of the active goals this encoding implements, highest first."""
    order = [g for g in model_facts.goal_order(fixture, scenario, previous_plan) if g in GOALS]  # module attribute:
    # evaluation.goals.study_goals replaces it
    return [(g, len(order) - k) for k, g in enumerate(order)]


def build_facts(fixture: dict[str, Any], scenario: dict[str, Any],
                previous_plan: dict[str, str] | None = None) -> tuple[str, dict[str, Any]]:
    """NORMALIZED fixture + scenario (pinned retakes already added) -> (facts, context).
    ``previous_plan`` ({course: term}) activates revision objective R1."""
    cal = Calendar(fixture["semesters"])
    plan = plan_semesters(fixture)
    t = cal.index(fixture["student"]["current_semester"])
    deadline = scenario.get("graduate_by")
    n = cal.index(deadline) if deadline else (cal.index(plan[-1]) if plan else t)
    plan_index = {code: cal.index(code) for code in plan if cal.index(code) <= n}
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    out = [f"hist_end({t}).", "g_pass(1)."]
    goals = active_goals(fixture, scenario, previous_plan)
    out += [f"goal({g.lower()},{p})." for g, p in goals]

    # -- calendar -------------------------------------------------------------------------
    out += [f"type({i},{'summer' if is_summer(cal.code(i)) else 'regular'})." for i in range(1, n + 1)]
    out += [f"skip({i})." for i in range(t + 1, n + 1) if i not in plan_index.values()]   # not listed
    for sem in scenario.get("skip_semesters") or []:
        if sem not in plan_index:
            raise FixtureError(f"scenario.skip_semesters: term {sem} is not a term to plan")
        out.append(f"skip({plan_index[sem]}).")
    out += [f"allow_summer({i})." for sem, i in sorted(plan_index.items(), key=lambda kv: kv[1])
            if is_summer(sem) and sem in (scenario.get("summer_opt_in") or [])]

    # -- curriculum -----------------------------------------------------------------------
    members: set[str] = set()
    total = 0
    for k, group in enumerate(fixture["course_groups"], start=1):
        gid = f"g{k}"
        codes = sorted(effective_members(group))
        members.update(codes)
        if group.get("_choices"):  # must be planned; counts through the free electives, not a group
            out += [f"choice({_q(c)})." for c in codes]
            continue
        out += [f"in_group({gid},{_q(c)})." for c in codes]
        if group["kind"] == "required":
            out.append(f"compulsory({gid}).")
            total += sum(credits[c] for c in codes)
            continue
        out.append(f"elective({gid}).")
        if group["required_credits"] is not None:
            out.append(f"min_credits({gid},{group['required_credits']}).")
            total += group["required_credits"]
        out += [f"guest({gid},{_q(c)})." for c in codes if c not in group["members"]]
        if group.get("_free_slots"):
            out.append(f"slots({gid}).")
            out += [f"small_slot({_q(c)})." for c in group.get("_small_slots") or []]
    # A passed or requested course may be in no group (its program dropped it, or the student leaves
    # it unused): it is in the plan space and counts nowhere.
    asked = requested_courses(fixture, scenario)
    known = {cc["course_code"] for cc in fixture["curriculum_courses"]}
    passed = {sc["course_code"] for sc in fixture["student"]["student_courses"]
              if sc["status"] == "completed" or (sc["status"] == "in-progress"
                                                 and scenario["in_progress_results"].get(sc["course_code"]) == "pass")}
    members |= (asked | passed) & known - set(fixture.get("conditions") or [])
    out += [f"asked({_q(c)})." for c in sorted(asked & members)]
    out += [f"credits({_q(c)},{credits[c]})." for c in sorted(members)]
    out.append(f"total_req({total}).")
    for k, rel in enumerate(fixture["course_relations"], start=1):
        course, other = rel["course_code"], rel["related_course_code"]
        if course in members and rel["type"] in ("prerequisite", "corequisite"):
            out.append(f"{'pre' if rel['type'] == 'prerequisite' else 'co'}({_q(course)},r{k},{_q(other)}).")
    target = fixture["student"].get("target_specialization")
    for spec in fixture.get("_specializations", []):
        if spec["code"] == target and spec["required_credits"] is not None:
            h = _q(spec["code"])
            out += [f"declared({h}).", f"major_min({spec['required_credits']})."]
            out += [f"major_list({h},{_q(c)})." for c in sorted(spec["members"]) if c in members]

    if level_enabled(fixture):
        thresholds = year_thresholds(fixture)
        for code in sorted(members):
            level = course_level(code)
            if level is None:
                continue
            need = required_year(level)
            if thresholds:
                if need >= 2:
                    floor = thresholds[min(need - 2, len(thresholds) - 1)]
                    out.append(f"need_before({_q(code)},{floor}).")
                continue
            first = next((i for i in range(t + 1, n + 1)
                          if semester_year(cal.code(i), fixture["curriculum"]["cohort"]) >= need), n + 1)
            if first > t + 1:
                out.append(f"not_before({_q(code)},{first}).")
    for code, need in sorted(graduation_needs(fixture).items()):
        if code in members:
            out.append(f"need_upto({_q(code)},{need}).")

    # -- offering (H8): offer/2 from the term types, offer_x/3 the term exceptions ---------------
    # facts.is_offered decides every pair; offer_x marks the pairs where it differs from the type
    # rule, or where a record or a report names the pair (such a course is not interchangeable).
    named = {(r["course_code"], r["semester_code"])
             for r in [*fixture["offerings"]["records"], *(scenario.get("not_offered") or [])]}
    named |= offered_pairs(scenario)
    for c in sorted(members):
        types = offered_types(fixture, c)
        for i in range(1, n + 1):
            code = cal.code(i)
            by_type = code[-1] in types and not (is_summer(code) and c in set(fixture.get("summer_excluded", [])))
            if by_type:
                out.append(f"offer({_q(c)},{i}).")
            final = is_offered(fixture, scenario, c, code)
            if final != by_type or (c, code) in named:
                out.append(f"offer_x({_q(c)},{i},{'true' if final else 'false'}).")

    # -- loads ------------------------------------------------------------------------------
    base_min, base_max = base_credit_limits(fixture)
    limits = credit_limits(fixture, scenario)
    summer_max = max((school_credit_limit(fixture, sem) for sem in plan_index if is_summer(sem)),
                     default=(fixture.get("rules") or {}).get("summer_credits_max", 12))
    out += [f"formal_max(regular,{base_max}).", f"formal_max(summer,{summer_max}).",
            f"formal_min(regular,{base_min}).", "formal_min(summer,0)."]
    targets = {s: w for s, w in (scenario.get("semester_targets") or {}).items() if s in plan_index}
    for sem, i in sorted(plan_index.items(), key=lambda kv: kv[1]):
        lo, hi = limits[sem]
        if sem in targets:  # ST is soft and never changes the student's hard load_cap.
            out.append(f"target({i},{targets[sem]}).")
        if hi is not None:
            out.append(f"load_cap({i},{hi}).")
        if lo > 0:
            out.append(f"sem_min({i},{lo}).")

    # -- record (course statuses; an in-progress course is pending unless assumed failed) -----
    results = scenario.get("in_progress_results", {})
    for sc in fixture["student"]["student_courses"]:
        code, status = sc["course_code"], sc["status"]
        if code not in members or status == "not-started":
            continue
        if status == "completed":
            out.append(f"hist({_q(code)},{t},1).")
        elif status == "failed" or (status == "in-progress" and results.get(code) == "fail"):
            out.append(f"hist({_q(code)},{t},0).")
        elif status == "in-progress":
            out.append(f"enrolled({_q(code)},{t}).")

    # -- request ------------------------------------------------------------------------------
    def index_of(code: str, where: str) -> int:
        if code not in plan_index:
            raise FixtureError(f"{where}: term {code} is not a term to plan")
        return plan_index[code]

    out += [f"pin({_q(i['course_code'])},{index_of(i['semester_code'], 'scenario.locked')})."
            for i in scenario.get("locked", [])]
    out += [f"must_retake({_q(c)})." for c in sorted(scenario.get("retakes") or [])]
    out += [f"frozen({plan_index[s]})." for s in scenario.get("frozen_semesters", []) if s in plan_index]
    out += [f"afail({_q(c)},{plan_index[s]})." for c, s in sorted(assumed_fails(scenario).items())
            if s in plan_index]

    # -- goals (definitions of planner/solvers/cp_sat/cpsat/solver.py) ----------------------------------------
    band = preferred_load(fixture, scenario)
    if band:
        out.append(f"band({band[0]},{band[1]}).")                                          # S8
    out.append("sband({},{}).".format(*summer_preferred_load(fixture)))                     # S7
    out += [f"internship({_q(c)})." for c in sorted(internship_courses(fixture) & members)]   # S7/S10
    out += [f"wanted({_q(c)})." for c in preferences(scenario)["wanted_courses"]]            # S4
    out += [f"rcm({_q(r['course_code'])},{_q(r['related_course_code'])})."                  # S6
            for r in fixture["course_relations"] if r["type"] == "recommended" and r["course_code"] in members]
    out += [f"prev({_q(c)},{plan_index[s]})." for c, s in sorted((previous_plan or {}).items())
            if s in plan_index]  # R1 revision objective
    if offering_soft(fixture):                                                              # OH
        ok, pins = offered_pairs(scenario), pinned(scenario)
        for c in sorted(members):
            terms = offered_terms(fixture, c)
            if terms is None:
                continue
            out += [f"oh({_q(c)},{i})." for s, i in sorted(plan_index.items(), key=lambda kv: kv[1])
                    if s[-1] not in terms and pins.get(c) != s and (c, s) not in ok]

    # -- solver-specific goals (definitions of the legacy ASP engine) ---------------------------
    out += [f"low_c({_q(c)})." for c in sorted(members) if (course_level(c) or 99) <= 2]   # LO
    out += _score_facts(fixture, scenario, members)                                        # TA
    out += _fee_facts(fixture, scenario, plan_index)                                       # FEE

    ctx = {"calendar": cal, "t": t, "n": n, "plan": plan, "plan_index": plan_index, "goals": goals,
           "fixture": fixture, "scenario": scenario}
    return "\n".join(out) + "\n", ctx


def _score_facts(fixture: dict[str, Any], scenario: dict[str, Any], members: set[str]) -> list[str]:
    """score(C,X): number of the student's interests among the tags of elective C (C's own code is
    one of its tags, as in the legacy engine)."""
    interests = scenario.get("interests") or []
    if not isinstance(interests, list) or not all(isinstance(x, str) and x for x in interests):
        raise FixtureError("scenario.interests: expected a list of tag names")
    if not interests:
        return []
    data = json.loads(TAGS_FILE.read_text(encoding="utf-8")) if TAGS_FILE.exists() else {}
    family = (data.get("families") or {}).get(fixture["curriculum"].get("code"))
    by_tag = (data.get("by_family") or {}).get(family) if family else None
    if by_tag is None:
        by_tag = data.get("tags") or {}
    tags: dict[str, set[str]] = {}
    for tag, codes in by_tag.items():
        for code in codes:
            tags.setdefault(code, set()).add(tag)
    electives = {c for g in fixture["course_groups"] if g["kind"] != "required" for c in g["members"]}
    wanted = set(interests)
    out = []
    for c in sorted(electives & members):
        x = len((tags.get(c, set()) | {c}) & wanted)
        if x:
            out.append(f"score({_q(c)},{x}).")
    return out


def _fee_facts(fixture: dict[str, Any], scenario: dict[str, Any], plan_index: dict[str, int]) -> list[str]:
    """fee_tier(Type,K,Lo,Hi,Base,Rate,Over), money in thousandths of the policy's unit (as the legacy
    engine). Every load a term may take must fall in a tier."""
    tuition = (fixture.get("policy") or {}).get("tuition")
    program = fixture["curriculum"].get("program")
    if not tuition or not program:
        return []

    def money(v: Any) -> int:
        return int(Decimal(str(v)).scaleb(3).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    out = []
    limits = credit_limits(fixture, scenario)
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    total_possible = sum(credits.values()) + sum(credits[item["course_code"]]
                                                 for item in scenario.get("assumed_fail") or [])
    for ty, tiers in sorted(fee_tiers(tuition, program).items()):
        for k, (lo, hi, base, rate, over) in enumerate(tiers, start=1):
            out.append(f"fee_tier({ty},{k},{max(lo, 1)},{hi},{money(base)},{money(rate)},{over}).")
        for sem in plan_index:
            if ("summer" if is_summer(sem) else "regular") != ty:
                continue
            student_max = limits[sem][1]
            cap = min(total_possible, student_max) if student_max is not None else total_possible
            gap = next((x for x in range(1, cap + 1) if not any(lo <= x <= hi for lo, hi, *_ in tiers)), None)
            if gap is not None:
                raise FixtureError(f"policy.tuition: no {ty} tier for a load of {gap} credits")
    return out


def prepare(fixture: dict[str, Any], scenario: dict[str, Any],
            previous_plan: dict[str, str] | None = None) -> tuple[str, dict[str, Any]]:
    """Raw planner input -> (facts, context): normalize, pinned retakes, input checks."""
    fx = normalize(fixture, scenario)
    sc = with_pinned_retakes(fx, scenario)
    validate_input(fx, sc)
    return build_facts(fx, sc, previous_plan)


def ground(facts: str, ctx: dict[str, Any], mode: str = "generate", extra: str = "",
           args: tuple[str, ...] = ()) -> clingo.Control:
    """A grounded control of the encoding in ``mode`` on ``facts`` (plus ``extra`` program text)."""
    ctl = clingo.Control(["--warn=none", f"-c horizon={ctx['n']}", *args])
    # Not ctl.load(): clingo on Windows cannot open paths with accented characters.
    ctl.add("base", [], ENCODING.read_text(encoding="utf-8"))
    ctl.add("base", [], facts + f"mode({mode}).\n" + extra)
    ctl.ground([("base", [])])
    return ctl


def run_generate(facts: str, ctx: dict[str, Any], time_limit: float = 30.0, threads: int = 1,
                 solve_limit: int | None = None, seed: int | None = None) -> dict[str, Any]:
    """Generate mode: best plan, status, timings and grounding size. ``seed``: clasp's random seed
    with ``--rand-freq=0.01`` (the solver benchmark's ASP seeds); None keeps clasp's defaults."""
    args = ["--opt-mode=opt", "--stats", f"--parallel-mode={threads}"]
    if solve_limit is not None:
        args.append(f"--solve-limit={solve_limit}")
    if seed is not None:
        args += [f"--seed={seed}", "--rand-freq=0.01"]
    t0 = time.perf_counter()
    ctl = ground(facts, ctx, "generate", args=tuple(args))
    ground_s = time.perf_counter() - t0
    best, cost, priorities, proven = None, [], [], False
    model_s: list[float] = []   # seconds since t0 of each model (each one better than the last)

    def on_model(model: clingo.Model) -> None:
        nonlocal best, cost, priorities, proven
        model_s.append(time.perf_counter() - t0)
        best = list(model.symbols(shown=True))
        cost, priorities = list(model.cost), list(model.priority)
        proven = model.optimality_proven

    t1 = time.perf_counter()
    timed_out = False
    with ctl.solve(on_model=on_model, async_=True) as handle:
        if not handle.wait(max(0.1, time_limit - ground_s)):
            timed_out = True
            handle.cancel()
        outcome = handle.get()
    solve_s = time.perf_counter() - t1
    # a model without cost (nothing to optimize) is optimal: clingo does not mark it proven
    proven = proven or (best is not None and (outcome.exhausted or not cost))
    status = ("UNSAT" if outcome.unsatisfiable else "TIMEOUT") if best is None else \
        ("OPTIMAL" if proven else "SAT_NOT_PROVEN_OPTIMAL")
    lp = ctl.statistics["problem"]["lp"]
    takes, attempts = [], {}
    for s in best or []:
        if s.name == "take" and s.arguments[1].number > ctx["t"]:
            takes.append((s.arguments[0].string, s.arguments[1].number))
        elif s.name == "attempt" and s.arguments[1].number > ctx["t"]:
            attempts[s.arguments[0].string] = s.arguments[2].number
    return {"status": status, "plan": sorted(takes) if best is not None else None, "attempts": attempts,
            "cost": cost, "priorities": priorities, "timed_out": timed_out,
            "stopped_by": "proven" if proven or outcome.unsatisfiable
            else "time_limit" if timed_out else "solve_limit",
            "ground_s": ground_s, "solve_s": solve_s, "total_s": ground_s + solve_s,
            "timing": {"first_plan_s": model_s[0] if model_s else None,
                       "best_plan_s": model_s[-1] if model_s else None,
                       "proof_s": ground_s + solve_s if proven or outcome.unsatisfiable else None},
            "atoms": int(lp["atoms"]), "rules": int(lp["rules"])}


def plan_rows(run: dict[str, Any], ctx: dict[str, Any]) -> list[dict[str, Any]]:
    """The plan of a run as [{"semester_code", "courses"}], the validator's shape."""
    by_term: dict[str, list[str]] = {}
    for code, i in run["plan"] or []:
        by_term.setdefault(ctx["calendar"].code(i), []).append(code)
    return [{"semester_code": s, "courses": sorted(cs)} for s, cs in sorted(by_term.items())]


def solve(fixture: dict[str, Any], scenario: dict[str, Any], previous_plan: dict[str, str] | None = None,
          time_limit: float = 30.0, threads: int = 1, solve_limit: int | None = None,
          seed: int | None = None) -> dict[str, Any]:
    """Generate mode -> the planner's common result (``planner.model.result.make_result``)."""
    facts, ctx = prepare(fixture, scenario, previous_plan)
    run = run_generate(facts, ctx, time_limit, threads, solve_limit, seed)
    fx, sc = ctx["fixture"], ctx["scenario"]
    pos = {code: k for k, code in enumerate(ctx["plan"], start=1)}
    cal = ctx["calendar"]
    takes = [(c, pos[cal.code(i)]) for c, i in run["plan"]] if run["plan"] is not None else None
    fails = [(c, pos[s]) for c, s in sorted(assumed_fails(sc).items()) if s in pos]
    result = make_result(fx, sc, "asp", run["status"], takes, previous_plan,
                         attempts=fails if takes is not None else None)
    by_priority = {priority: goal for goal, priority in ctx["goals"]}
    objective = [{"level": by_priority.get(priority, str(priority)), "priority": priority, "value": value}
                 for priority, value in zip(run["priorities"], run["cost"])]
    report, report_warnings = build_student_report(fx, sc, result, objective)
    report.update({"stopped_by": run["stopped_by"], "attempts": run["attempts"],
                   "ground_and_solve_ms": round(run["total_s"] * 1000)})
    result["engine_report"] = report
    result["timing"] = run["timing"]
    unsupported = check_capabilities(fx, sc, "asp", CAPABILITIES["fields"], CAPABILITIES["goals"], previous_plan)
    result["warnings"] = unsupported + report_warnings + result["warnings"]
    result["assumptions"].append(goals_note(fx, sc, "asp", CAPABILITIES["goals"], previous_plan))
    return result
