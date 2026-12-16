"""Doc va kiem tra dau vao (fixture + kich ban), cac luat dung chung cho moi bo giai.

Facts cho engine ASP do ``planner/solvers/asp/asp_set/adapter.py`` sinh (xem ``planner/solvers/asp/asp_set/ADAPTER.md``).
Moi thu khong ho tro duoc bao loi ro rang thay vi am tham bo qua.
"""

from __future__ import annotations

import math
import re
from typing import Any

# Rang buoc cung. "recommended" (khuyen nghi) la mong muon mem S6.
# Reviewer decision (28/11/2026, confirmed 07/12): HT / "prior" means prior study and is a hard
# prerequisite; normalize() turns it into "prerequisite", so no solver sees it as a separate type.
HARD_RELATIONS = ("prerequisite", "corequisite")
SOFT_RELATIONS = ("recommended",)
PRIOR_RELATION = "prior"
ALL_RELATIONS = HARD_RELATIONS + SOFT_RELATIONS + (PRIOR_RELATION,)
STATUSES = ("not-started", "in-progress", "completed", "failed")

# Thu tu uu tien mong muon mem (ke hoach muc 3.2). S5 chi xet khi bat balanced_load;
# S7 (it hoc he) khi sinh vien bat it nhat mot ky he; S8 (ky chinh 15-18 TC) khi co preferred_load.
# S11 (school load deviation) precedes earliest graduation: never prefer overload merely to finish
# sooner. A student target ST remains first, and an unavoidable overloaded plan stays feasible.
# R1 is not a normal preference: goal_order activates it only for revision with a previous plan.
DEFAULT_ORDER = ("S11", "S1", "S6", "S4", "S7", "S2", "S8", "S5", "S10")
RECOMMENDATIONS_FIRST_ORDER = ("S6", "S11", "S1", "S4", "S7", "S2", "S8", "S5", "S10")
DEFAULT_SUMMER_PREFERRED_LOAD = (6, 9)  # nguoi duyet chon 19/11
DEFAULT_SUMMER_MAX = 12  # nguoi duyet chon 19/11; QD 285 khong quy dinh
# Sprint 11 (22/11). "ST": lech so TC sinh vien muon o tung ky (uu tien cao nhat).
# "OH": xep mon vao loai ky ma 2 nam gan day mon khong mo (lich su mo lop la mem, Q9).
# Sinh vien sap thu tu cac muc USER_PRIORITIES; cac muc con lai giu co dinh ben trong.
# Giai doan 12 (23/11, muc 12.3): S2 (khong hoc du tu chon) va S8 (ky chinh 15-18 TC) sinh vien xep duoc.
# Hai muc nay mac dinh BAT (giu cho cu trong INTERNAL_PRIORITIES) tru khi nam trong ``preferences.disabled``.
USER_PRIORITIES = ("S1", "S6", "S4", "S5", "S10", "OH", "S2", "S8")
INTERNAL_PRIORITIES = ("S7", "S2", "S8")
DEFAULT_ON = ("S2", "S8")
# Soft goals that only some solvers implement (docs/PLANNER-PARITY.md). They come after the
# shared goals in every order; a request may move them (``preferences.order``) or turn them off
# (``preferences.disabled``) like the shared ones. Today only the ASP engine has them:
#   RT  retake failed courses as early as possible
#   FEE lowest future tuition (needs the tuition policy in the input)
#   LO  lower-level (1xxx, 2xxx) courses in earlier terms
#   TA  electives matching the student's interests (``scenario.interests``)
SOLVER_GOALS = ("RT", "FEE", "LO", "TA")
REQUEST_GOALS = USER_PRIORITIES + SOLVER_GOALS
# Every goal id a solver may implement, for capability declarations (D9).
ALL_GOALS = ("ST", "R1", "S1", "S2", "S4", "S5", "S6", "S7", "S8", "S10", "S11", "OH") + SOLVER_GOALS


class FixtureError(ValueError):
    """Du lieu dau vao sai hoac dung tinh nang chua ho tro."""


def get_scenario(fixture: dict[str, Any], scenario_id: str) -> dict[str, Any]:
    for scenario in fixture.get("scenarios", []):
        if scenario["id"] == scenario_id:
            return scenario
    raise FixtureError(f"khong co kich ban '{scenario_id}'")


def plan_semesters(fixture: dict[str, Any]) -> list[str]:
    """Cac ky con lai sau ky hien tai, theo thu tu thoi gian."""
    semesters = fixture["semesters"]
    current = fixture["student"]["current_semester"]
    if current not in semesters:
        raise FixtureError(f"current_semester '{current}' khong nam trong semesters")
    return semesters[semesters.index(current) + 1:]


def preferences(scenario: dict[str, Any]) -> dict[str, Any]:
    prefs = scenario.get("preferences") or {}
    return {
        "wanted_courses": list(prefs.get("wanted_courses", [])),
        "balanced_load": bool(prefs.get("balanced_load", False)),
        "recommendations_first": bool(prefs.get("recommendations_first", False)),
    }


def preferred_load(fixture: dict[str, Any], scenario: dict[str, Any]) -> tuple[int, int] | None:
    """Khoang tin chi dep cho ky chinh (S8). Kich ban ghi de ``rules.preferred_load``."""
    band = (scenario.get("preferences") or {}).get("preferred_load")
    if band is None:
        band = (fixture.get("rules") or {}).get("preferred_load")
    return (band[0], band[1]) if band else None


def preference_order(fixture: dict[str, Any], scenario: dict[str, Any]) -> list[str]:
    """Cac muc mem dang bat, tu uu tien cao xuong thap.

    ``preferences.order`` (sprint 11): danh sach cac muc trong USER_PRIORITIES theo thu tu
    sinh vien sap, chi gom muc dang bat; khi co thi S5/S10/OH theo danh sach nay. "ST"
    (so TC muon tung ky) luon dung dau khi sinh vien dat ``semester_targets``.
    """
    prefs = preferences(scenario)
    user_order = (scenario.get("preferences") or {}).get("order")
    summer = bool(scenario.get("summer_opt_in"))
    disabled = set((scenario.get("preferences") or {}).get("disabled") or [])
    if user_order is not None:
        order = ["S11"] + [s for s in user_order if s in REQUEST_GOALS and not (s in SOLVER_GOALS and s in disabled)]
        order += [s for s in INTERNAL_PRIORITIES
                  if s not in order and not (s in DEFAULT_ON and s in disabled)]
        active = {"S7": summer, "S8": preferred_load(fixture, scenario) is not None,
                  "OH": offering_soft(fixture)}
    else:
        order = list(RECOMMENDATIONS_FIRST_ORDER if prefs["recommendations_first"] else DEFAULT_ORDER)
        if offering_soft(fixture):
            order.insert(order.index("S2"), "OH")
        active = {
            "S5": prefs["balanced_load"],
            "S7": summer,
            "S10": summer,
            "S8": preferred_load(fixture, scenario) is not None,
        }
    order = [s for s in order if not (s in DEFAULT_ON and s in disabled)]
    order += [s for s in SOLVER_GOALS if s not in order and s not in disabled]
    if scenario.get("semester_targets"):
        order.insert(0, "ST")
    return [s for s in order if active.get(s, True)]


def goal_order(fixture: dict[str, Any], scenario: dict[str, Any],
               previous_plan: dict[str, str] | None = None) -> list[str]:
    """Normal soft-goal order, plus R1 only when revising a previous plan.

    School-load feasibility remains first; R1 then minimizes disruption before the ordinary
    quality goals choose among equally conservative revisions. R1 is not user-configurable.
    """
    order = preference_order(fixture, scenario)
    if previous_plan:
        order.insert(order.index("S11") + 1 if "S11" in order else 0, "R1")
    return order


def offering_soft(fixture: dict[str, Any]) -> bool:
    """Q9 (22/11): lich su mo lop chi la uu tien mem (``rules.offering_soft``)."""
    return bool((fixture.get("rules") or {}).get("offering_soft", False))


def offered_terms(fixture: dict[str, Any], course: str) -> set[str] | None:
    """Loai ky (1, 2, 3 = he) ma mon tung mo trong lich su; None neu khong co du lieu."""
    hist = (fixture.get("offering_history") or {}).get(course)
    return set(hist) if hist else None


def offered_pairs(scenario: dict[str, Any]) -> set[tuple[str, str]]:
    """W2 (23/11): (mon, ky) sinh vien bao "ky nay co mo": bo phat lich su mo lop (OH) va canh bao cho cap do."""
    return {(i["course_code"], i["semester_code"]) for i in scenario.get("offered") or []}


def offered_types(fixture: dict[str, Any], course: str) -> set[str]:
    """Term types ("1", "2", "3" = summer) ``course`` is offered in, before per-term exceptions (H8).

    ``offering_history`` (the planner form of the curriculum's ``offered_terms``) restricts every
    term type, unless ``rules.offering_soft`` makes it the soft goal OH. A course without data is
    offered in every type. A free-elective slot (``FREE_k``) is any course, so no history applies.
    """
    types = {"1", "2", "3"}
    if not course.startswith("FREE_") and not offering_soft(fixture):
        known = offered_terms(fixture, course)
        if known is not None:
            types &= known
    return types


def is_offered(fixture: dict[str, Any], scenario: dict[str, Any], course: str, semester: str) -> bool:
    """H8: is ``course`` offered in the planned term ``semester``? Shared by all solvers and
    the validator. First match wins:

    1. a rule forbids the term type (``summer_excluded``: projects never in summer) -> no;
    2. the student reports it not offered (``not_offered``) -> no, or offered (``offered``) -> yes;
    3. an offering record for that term: ``not-offered`` -> no, ``confirmed`` -> yes;
    4. otherwise the term type (last digit of the code) is in ``offered_types``.

    Whether a summer may hold courses at all is a separate rule (H14, ``summer_opt_in``).
    """
    if is_summer(semester) and course in set(fixture.get("summer_excluded", [])):
        return False
    if any(r["course_code"] == course and r["semester_code"] == semester for r in scenario.get("not_offered") or []):
        return False
    if (course, semester) in offered_pairs(scenario):
        return True
    for r in fixture["offerings"]["records"]:
        if r["course_code"] == course and r["semester_code"] == semester:
            return r["status"] == "confirmed"
    return semester[-1] in offered_types(fixture, course)


def assumed_fails(scenario: dict[str, Any]) -> dict[str, str]:
    """W1 (23/11): {mon: ky} sinh vien gia dinh se RỚT o ky do: van hoc (tinh TC cua ky), khong dat, hoc lai sau."""
    return {i["course_code"]: i["semester_code"] for i in scenario.get("assumed_fail") or []}


def retake_requests(scenario: dict[str, Any]) -> set[str]:
    """Courses the student asks to retake (``scenario.retakes``). Each has a recorded attempt.

    A requested retake must be planned, once. If the course is already passed, the retake adds
    load (and tuition) to its term but no credits: a passed course is credited once. Every
    per-term rule (offering, requisites, milestones, level, summers, skips, loads) applies to it.
    """
    return set(scenario.get("retakes") or [])


def pinned(scenario: dict[str, Any]) -> dict[str, str]:
    """{ma mon: ky} sinh vien ghim (``scenario.locked``). Every school rule still applies to a pin."""
    return {item["course_code"]: item["semester_code"] for item in scenario.get("locked", [])}


def with_pinned_retakes(fixture: dict[str, Any], scenario: dict[str, Any]) -> dict[str, Any]:
    """The scenario with every pinned passed course added to ``retakes`` (Q20, reviewer 22/11:
    a student who pins a passed course wants to retake it there). Passed: completed, or in
    progress and assumed passed. The retake then follows every school rule. Idempotent; returns
    ``scenario`` itself when nothing is added.
    """
    results = scenario.get("in_progress_results") or {}
    passed = {sc["course_code"] for sc in fixture["student"]["student_courses"]
              if sc["status"] == "completed"
              or (sc["status"] == "in-progress" and results.get(sc["course_code"]) == "pass")}
    have = list(scenario.get("retakes") or [])
    extra = [c for c in pinned(scenario) if c in passed and c not in have]
    return {**scenario, "retakes": have + extra} if extra else scenario


def requested_courses(fixture: dict[str, Any], scenario: dict[str, Any]) -> set[str]:
    """Courses the student asks for: pinned, retake, wanted or typed into the free electives. Only
    these may be planned without counting in any group (``allocation``). A course assumed failed is
    not asked for again by the pin of that failed attempt, nor by the free choice.

    ``scenario["_requested"]`` (internal) replaces the answer: a caller that fixes a given plan
    through pins names the student's real requests there."""
    if "_requested" in scenario:
        return set(scenario["_requested"])
    fails = {i["course_code"]: i["semester_code"] for i in scenario.get("assumed_fail") or []}
    asked = {c for c, s in pinned(scenario).items() if fails.get(c) != s} | retake_requests(scenario)
    asked |= set((scenario.get("preferences") or {}).get("wanted_courses") or [])
    return asked | (set(fixture["student"].get("free_choices") or []) - set(fails))


def graduation_pairs(fixture: dict[str, Any]) -> list[tuple[str, str]]:
    """[(loai, ma mon)] cua ``graduation_courses``; gia tri la mot ma hoac danh sach ma (Q11)."""
    out = []
    for kind, codes in (fixture.get("graduation_courses") or {}).items():
        out += [(kind, c) for c in ([codes] if isinstance(codes, str) else codes)]
    return out


def year_thresholds(fixture: dict[str, Any]) -> list[int] | None:
    """Q6 (22/11): nam hoc theo TC tich luy (QD 285 Dieu 24), vd [28, 56, 84] cho nam 2, 3, 4."""
    t = (fixture.get("rules") or {}).get("year_by_credits")
    return list(t) if t else None


def summer_preferred_load(fixture: dict[str, Any]) -> tuple[int, int]:
    """S7: khoang tin chi dep cua ky he co hoc (khong tinh thuc tap)."""
    band = (fixture.get("rules") or {}).get("summer_preferred_load", DEFAULT_SUMMER_PREFERRED_LOAD)
    return band[0], band[1]


def summer_allowed(fixture: dict[str, Any], scenario: dict[str, Any], course: str, semester: str) -> bool:
    """A summer placement needs both student opt-in and an offering, for every course.

    Offering exceptions and ``offered_terms`` are decided by :func:`is_offered`; neither an
    internship nor a historical summer list can waive either requirement.
    """
    return semester in (scenario.get("summer_opt_in") or []) and is_offered(fixture, scenario, course, semester)


def base_credit_limits(fixture: dict[str, Any]) -> tuple[int, int]:
    """Muc tin chi chung: ``rules`` neu co, khong thi lay cua chuong trinh."""
    rules = fixture.get("rules") or {}
    cur = fixture["curriculum"]
    return (
        rules.get("credits_min", cur["min_semester_credits"]),
        rules.get("credits_max", cur["max_semester_credits"]),
    )


def school_credit_limit(fixture: dict[str, Any], semester: str) -> int:
    """Muc toi da tham khao cua nha truong, khong phai gioi han cung cua sinh vien."""
    _, regular_max = base_credit_limits(fixture)
    if not is_summer(semester):
        return regular_max
    return (fixture.get("rules") or {}).get("summer_credits_max", DEFAULT_SUMMER_MAX)


def credit_limits(fixture: dict[str, Any], scenario: dict[str, Any]) -> dict[str, tuple[int, int | None]]:
    """{ma ky: (min, max)} gioi han CUNG do chinh sinh vien dat; max=None neu khong dat.

    Muc 11--25 TC cua truong KHONG nam trong day: no duoc tinh rieng boi
    :func:`school_credit_limit` va la muc tham khao mem S11. ``semester_targets`` cung khong
    duoc phep nang max cua sinh vien. Cac bo giai dung mot mien tim kiem huu han rieng khi
    max=None; mien do khong phai mot rang buoc hop le cua lo trinh.
    """
    cap = scenario.get("max_credits")
    out = {}
    for sem in plan_semesters(fixture):
        own = (scenario.get("semester_limits") or {}).get(sem, {})
        values = [v for v in (cap, own.get("max")) if v is not None]
        s_hi = min(values) if values else None
        s_lo = own.get("min", 0)  # the student's own minimum is hard in every term (H9)
        out[sem] = (min(s_lo, s_hi) if s_hi is not None else s_lo, s_hi)
    return out


def is_summer(semester_code: str) -> bool:
    """Ma ky YYS voi S = 3 la ky he (QD 285 Dieu 6.1)."""
    return re.fullmatch(r"\d\d3", semester_code) is not None


def internship_courses(fixture: dict[str, Any]) -> set[str]:
    """Courses marked as internships, used for milestones and legacy S7/S10 scoring only."""
    return {course for kind, course in graduation_pairs(fixture) if kind == "internship"}


def graduation_needs(fixture: dict[str, Any]) -> dict[str, int]:
    """{ma mon tot nghiep: so TC tich luy toi thieu truoc ky hoc mon do} (QD 1260 Dieu 1.2c, new 5.5).

    Mau so la tong TC chuong trinh (``_total_credits``, do normalize tinh).
    """
    thresholds = (fixture.get("rules") or {}).get("graduation_thresholds", {})
    courses = fixture.get("graduation_courses", {})
    total = fixture.get("_total_credits")
    out = {}
    for kind, codes in courses.items():
        if kind in thresholds and total:
            # Q11 (22/11): mot loai co the co nhieu mon (vd song nganh co 2 do an chuyen nganh).
            for code in ([codes] if isinstance(codes, str) else codes):
                out[code] = math.ceil(thresholds[kind] * total - 1e-9)
    return out


_LEVEL = re.compile(r"^[A-Za-z]+(\d)")


def course_level(code: str) -> int | None:
    """Cap do mon = chu so dau cua ma (QD 285 Phu luc 1: MMLXXX). None neu khong doc duoc."""
    m = _LEVEL.match(code)
    return int(m.group(1)) if m else None


def required_year(level: int) -> int:
    """QD 285 Dieu 15.4: cap 1 moi nam; cap 2 tu nam 2; cap 3 tro len tu nam 3."""
    return 1 if level <= 1 else 2 if level == 2 else 3


def semester_year(semester_code: str, cohort: int) -> int:
    """Nam hoc theo khoa (quyet dinh 18/11): ky YYS thuoc nam YY - (khoa mod 100) + 1."""
    return int(semester_code[:2]) - cohort % 100 + 1


def level_enabled(fixture: dict[str, Any]) -> bool:
    return bool((fixture.get("rules") or {}).get("course_level", False))


def validate_input(fixture: dict[str, Any], scenario: dict[str, Any]) -> None:
    codes = [c["code"] for c in fixture["courses"]]
    if len(codes) != len(set(codes)):
        raise FixtureError("trung ma mon trong courses")
    known = set(codes)
    in_curriculum = {cc["course_code"] for cc in fixture["curriculum_courses"]}

    def need(code: str, where: str) -> None:
        if code not in known:
            raise FixtureError(f"{where}: ma mon '{code}' khong ton tai")

    for code in in_curriculum:
        need(code, "curriculum_courses")
    for rel in fixture["course_relations"]:
        need(rel["course_code"], "course_relations")
        need(rel["related_course_code"], "course_relations")
        if rel["type"] not in ALL_RELATIONS:
            raise FixtureError(f"loai quan he khong ho tro: {rel['type']}")

    seen_member: dict[str, str] = {}
    for group in fixture["course_groups"]:
        if group["kind"] not in ("required", "elective"):
            raise FixtureError(f"kind khong ho tro: {group['kind']}")
        if group["kind"] == "elective" and group["required_credits"] is None:
            raise FixtureError(f"khoi tu chon '{group['name']}' khong co nguong")
        for code in group.get("_candidates") or []:
            # Free allocation deliberately overlaps origin electives. Raw outside
            # courses are admitted here only when already present in the catalogue.
            need(code, f"course_groups[{group['name']}]._candidates")
        for code in group["members"]:
            need(code, f"course_groups[{group['name']}]")
            if code in seen_member:
                raise FixtureError(
                    f"mon {code} thuoc 2 khoi ({seen_member[code]}, {group['name']}): "
                    "khoi chong lan chua duoc ho tro"
                )
            seen_member[code] = group["name"]

    plan = set(plan_semesters(fixture))
    policy = fixture["offerings"]["unknown_policy"]
    if policy != "assume-open":
        raise FixtureError(f"unknown_policy chua ho tro: {policy}")
    for rec in fixture["offerings"]["records"]:
        need(rec["course_code"], "offerings")
        if rec["status"] not in ("confirmed", "not-offered"):
            raise FixtureError(f"offering status khong ho tro: {rec['status']}")

    statuses: dict[str, str] = {}
    for sc in fixture["student"]["student_courses"]:
        need(sc["course_code"], "student_courses")
        if sc["status"] not in STATUSES:
            raise FixtureError(f"trang thai khong hop le: {sc['status']}")
        if sc["course_code"] in statuses:
            raise FixtureError(f"trung trang thai cho mon {sc['course_code']}")
        statuses[sc["course_code"]] = sc["status"]

    in_progress = {c for c, s in statuses.items() if s == "in-progress"}
    results = scenario.get("in_progress_results", {})
    if set(results) != in_progress:
        raise FixtureError(
            "kich ban phai gia dinh pass/fail cho DUNG cac mon dang hoc: "
            f"can {sorted(in_progress)}, nhan {sorted(results)}"
        )
    for code, result in results.items():
        if result not in ("pass", "fail"):
            raise FixtureError(f"ket qua gia dinh khong hop le cho {code}: {result}")

    for key in ("locked", "not_offered", "offered", "assumed_fail"):
        for item in scenario.get(key) or []:
            need(item["course_code"], f"scenario.{key}")
            if item["semester_code"] not in plan:
                raise FixtureError(
                    f"scenario.{key}: ky {item['semester_code']} khong nam trong cac ky se xep"
                )

    def positive_int(value: Any, where: str) -> None:
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise FixtureError(f"{where}: phai la so nguyen khong am, nhan {value!r}")

    if scenario.get("max_credits") is not None:
        positive_int(scenario["max_credits"], "scenario.max_credits")
    for sem, own in (scenario.get("semester_limits") or {}).items():
        if sem not in plan:
            raise FixtureError(f"scenario.semester_limits: ky {sem} khong nam trong cac ky se xep")
        for k, v in own.items():
            if k not in ("min", "max"):
                raise FixtureError(f"scenario.semester_limits[{sem}]: khoa la {k}")
            positive_int(v, f"scenario.semester_limits[{sem}].{k}")
    # Sprint 11 (22/11): so TC muon, nghi ky, khoa ky, thu tu uu tien do sinh vien sap.
    for sem, want in (scenario.get("semester_targets") or {}).items():
        if sem not in plan:
            raise FixtureError(f"scenario.semester_targets: ky {sem} khong nam trong cac ky se xep")
        positive_int(want, f"scenario.semester_targets[{sem}]")
    for key in ("skip_semesters", "frozen_semesters"):
        for sem in scenario.get(key) or []:
            if sem not in plan:
                raise FixtureError(f"scenario.{key}: ky {sem} khong nam trong cac ky se xep")
    for key in ("order", "disabled"):
        for item in (scenario.get("preferences") or {}).get(key) or []:
            if item not in REQUEST_GOALS:
                raise FixtureError(f"scenario.preferences.{key}: unknown goal {item} (allowed: {', '.join(REQUEST_GOALS)})")
    for code in assumed_fails(scenario):
        if statuses.get(code) == "completed" or code not in in_curriculum:
            raise FixtureError(f"scenario.assumed_fail: {code} da dat hoac khong thuoc chuong trinh")
    retakes = scenario.get("retakes") or []
    if len(retakes) != len(set(retakes)):
        raise FixtureError("scenario.retakes: a course is listed twice")
    for code in retakes:
        need(code, "scenario.retakes")
        if code not in in_curriculum:
            raise FixtureError(f"scenario.retakes: {code} is not in the program")
        if statuses.get(code, "not-started") == "not-started":
            raise FixtureError(f"scenario.retakes: {code} has no recorded attempt, so it cannot be retaken")
        if code in assumed_fails(scenario):
            raise FixtureError(f"scenario.retakes: {code} is also in assumed_fail")
    deadline = scenario.get("graduate_by")
    if deadline is not None and deadline not in plan:
        raise FixtureError(f"scenario.graduate_by: ky {deadline} khong nam trong cac ky se xep")

    for sem in scenario.get("summer_opt_in") or []:
        if sem not in plan or not is_summer(sem):
            raise FixtureError(f"scenario.summer_opt_in: {sem} khong phai ky he con lai")
    raw_prefs = scenario.get("preferences") or {}
    for k in raw_prefs:
        if k not in ("wanted_courses", "balanced_load", "recommendations_first", "preferred_load", "order", "disabled"):
            raise FixtureError(f"scenario.preferences: khoa la {k}")
    band = preferred_load(fixture, scenario)
    if band is not None and not (isinstance(band[0], int) and isinstance(band[1], int) and 0 <= band[0] <= band[1]):
        raise FixtureError(f"preferred_load phai la [thap, cao], nhan {band}")
    for code in raw_prefs.get("wanted_courses", []):
        need(code, "scenario.preferences.wanted_courses")
        if code not in in_curriculum:
            raise FixtureError(f"scenario.preferences.wanted_courses: {code} khong thuoc chuong trinh")

    if level_enabled(fixture) and not isinstance(fixture["curriculum"].get("cohort"), int):
        raise FixtureError("rules.course_level can curriculum.cohort")
    for kind, code in graduation_pairs(fixture):
        if kind not in ("internship", "specialized_project", "thesis"):
            raise FixtureError(f"graduation_courses: loai la {kind}")
        if code not in in_curriculum:
            raise FixtureError(f"graduation_courses.{kind}: {code} khong thuoc chuong trinh")


# --- Capabilities (docs/PLANNER-PARITY.md) ------------------------------------------
# A solver declares the request fields and goals it implements; ``check_capabilities``
# compares a request with that declaration, so nothing is silently ignored.
SCENARIO_FIELDS = ("in_progress_results", "locked", "not_offered", "offered", "assumed_fail", "graduate_by",
                   "max_credits", "semester_limits", "semester_targets", "summer_opt_in", "skip_semesters",
                   "frozen_semesters", "interests", "retakes")


def requested(fixture: dict[str, Any], scenario: dict[str, Any],
              previous_plan: dict[str, str] | None = None) -> tuple[set[str], set[str]]:
    """(input fields, goals) the request asks for explicitly. Empty values do not count."""
    fields = {k for k in SCENARIO_FIELDS if k != "in_progress_results" and scenario.get(k)}
    prefs = scenario.get("preferences") or {}
    goals = set(prefs.get("order") or [])
    if prefs.get("wanted_courses"):
        goals.add("S4")
    if prefs.get("balanced_load"):
        goals.add("S5")
    if prefs.get("preferred_load") is not None:
        goals.add("S8")
    if prefs.get("recommendations_first"):
        goals.add("S6")
    if scenario.get("semester_targets"):
        goals.add("ST")
    if previous_plan:
        goals.add("R1")
    return fields, goals


def check_capabilities(fixture: dict[str, Any], scenario: dict[str, Any], solver: str,
                       fields: set[str] | frozenset[str], goals: set[str] | frozenset[str],
                       previous_plan: dict[str, str] | None = None, strict: bool = False) -> list[str]:
    """Warnings for request parts ``solver`` does not implement; ``FixtureError`` instead when ``strict``."""
    want_fields, want_goals = requested(fixture, scenario, previous_plan)
    missing_fields = sorted(want_fields - set(fields))
    missing_goals = sorted(want_goals - set(goals))
    if strict and (missing_fields or missing_goals):
        raise FixtureError(f"{solver} does not support: " + ", ".join(missing_fields + missing_goals))
    out = [f"{solver} ignores the input field {f}: it is not implemented in this solver." for f in missing_fields]
    out += [f"{solver} ignores the goal {g}: it is not implemented in this solver." for g in missing_goals]
    return out


def goals_note(fixture: dict[str, Any], scenario: dict[str, Any], solver: str,
               goals: set[str] | frozenset[str], previous_plan: dict[str, str] | None = None) -> str:
    """Assumption line: the goals that ranked the plan, highest first, and the active ones left out."""
    order = goal_order(fixture, scenario, previous_plan)
    used = [g for g in order if g in goals]
    left = [g for g in order if g not in goals]
    return (f"Goals used by {solver}, highest priority first: {', '.join(used) or 'none'}"
            + (f"; active but not implemented: {', '.join(left)}" if left else ""))


def assumptions(fixture: dict[str, Any], scenario: dict[str, Any]) -> list[str]:
    """Cac gia dinh ma ket qua phu thuoc vao, de in kem lo trinh."""
    notes = [
        f"Môn đang học {code}: giả định {'đậu' if r == 'pass' else 'rớt'}"
        for code, r in sorted(scenario["in_progress_results"].items())
    ]
    notes.append("Mọi môn xếp trong tương lai được giả định sẽ đậu")
    notes.append("Môn không có thông tin mở lớp được giả định là có mở")
    notes.append("The prior relation (HT) is treated as a prerequisite")
    notes.append("Khuyến nghị (KN) là mong muốn, không bắt buộc: có thể bị phá, xem phần mong muốn")
    notes.append("Kỳ khuyến nghị trong chương trình không bắt buộc")
    base_min, base_max = base_credit_limits(fixture)
    notes.append(f"Mức {base_min}–{base_max} TC kỳ chính là tham khảo: thiếu hoặc vượt vẫn được xếp, "
                 "có tính chi phí S11 và cảnh báo để trao đổi phòng đào tạo")
    if level_enabled(fixture):
        thresholds = year_thresholds(fixture)
        if thresholds:
            level2 = thresholds[0]
            higher = thresholds[min(1, len(thresholds) - 1)]
            notes.append(f"Năm học tính theo tín chỉ tích lũy: môn cấp 2 cần {level2} TC trước kỳ học; "
                         f"môn cấp 3–5 cần {higher} TC; cấp độ môn lấy từ chữ số đầu của mã môn")
        else:
            notes.append("Năm học tính theo khóa; cấp độ môn lấy từ chữ số đầu của mã môn")
    if scenario.get("summer_opt_in"):
        notes.append("Kỳ hè bạn bật: chỉ xếp môn từng mở hè trong lịch sử, không xếp đồ án; mức tham khảo tối đa "
                     f"{(fixture.get('rules') or {}).get('summer_credits_max', DEFAULT_SUMMER_MAX)} TC, vượt mức có cảnh báo")
    else:
        notes.append("Không xếp môn thường vào kỳ hè (bạn chưa bật kỳ hè nào)")
    for item in scenario.get("locked", []):
        notes.append(f"Bạn khóa {item['course_code']} vào kỳ {item['semester_code']}")
    for item in scenario.get("not_offered", []):
        notes.append(f"Giả định {item['course_code']} không mở kỳ {item['semester_code']}")
    for code in sorted(retake_requests(scenario)):
        notes.append(f"Bạn yêu cầu học lại {code}: môn đã đạt thì lần học lại tính vào tải của kỳ, "
                     "không cộng thêm tín chỉ tích lũy")
    for code, sem in sorted(assumed_fails(scenario).items()):
        notes.append(f"Giả định rớt {code} ở kỳ {sem}: học lại ở kỳ sau")
    for item in scenario.get("offered") or []:
        notes.append(f"Bạn báo {item['course_code']} có mở kỳ {item['semester_code']}")
    return notes
