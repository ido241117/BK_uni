"""Validator doc lap: kiem tra mot lo trinh bang Python thuan.

Co y KHONG dung luat cua facts.py / solve.py / solve_cpsat.py / clingo, de loi
trong exporter hay encoding khong tu "xac nhan" chinh no. Chi dung chung buoc
chuan hoa du lieu ``normalize.py`` (doi hinh dang, khong chua luat).

Luu y: validator chi kiem tra TINH HOP LE, khong kiem tra toi uu, va van phu
thuoc vao viec chung ta hieu dung quy che.
"""

from __future__ import annotations

import math
import re
from typing import Any

from planner.model.allocation import allocate_groups, over_cap
from planner.model.facts import graduation_pairs, is_offered, with_pinned_retakes
from planner.model.normalize import normalize


def validate_plan(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    plan: list[dict[str, Any]],
) -> list[str]:
    """Tra ve danh sach vi pham (rong = hop le).

    ``plan``: [{"semester_code": ..., "courses": [...]}, ...]
    """
    # Normalization must see scenario-assumed history too, including outside free candidates.
    fixture = normalize(fixture, scenario)
    scenario = with_pinned_retakes(fixture, scenario)
    errors: list[str] = []
    order = {code: i for i, code in enumerate(fixture["semesters"])}
    current = order[fixture["student"]["current_semester"]]
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    cur = fixture["curriculum"]

    # Tinh trang sau ky hien tai, ap gia dinh cua kich ban.
    passed: set[str] = set()
    for sc in fixture["student"]["student_courses"]:
        code, status = sc["course_code"], sc["status"]
        if status == "completed":
            passed.add(code)
        elif status == "in-progress" and scenario["in_progress_results"][code] == "pass":
            passed.add(code)

    # Chi cac gioi han do sinh vien dat la cung. Muc 11--25 TC cua truong va 12 TC mua he
    # la tham khao: vuot chung duoc canh bao trong report, khong phai loi hop le o day.
    rules = fixture.get("rules") or {}
    personal_max = scenario.get("max_credits")

    def summer(sem_code: str) -> bool:
        return re.fullmatch(r"\d\d3", sem_code) is not None

    def limits_of(sem_code: str) -> tuple[int, int | None]:
        own = (scenario.get("semester_limits") or {}).get(sem_code, {})
        values = [v for v in (personal_max, own.get("max")) if v is not None]
        hi = min(values) if values else None
        lo = 0 if summer(sem_code) else own.get("min", 0)  # 11 TC chung la mem (19/11)
        return min(lo, hi) if hi is not None else lo, hi

    # Mon -> ky trong lo trinh. A passed course may be planned again only on a retake request
    # (scenario.retakes); that attempt adds load but no credits (a passed course is credited once).
    requested_retakes = set(scenario.get("retakes") or [])
    conditions = set(fixture.get("conditions") or [])  # HC
    when: dict[str, int] = {}
    for sem in plan:
        code_s = sem["semester_code"]
        if code_s not in order or order[code_s] <= current:
            errors.append(f"ky {code_s} khong phai ky tuong lai hop le")
            continue
        for course in sem["courses"]:
            if course not in credits:
                errors.append(f"{course}: ma mon khong ton tai")
            elif course in conditions or credits[course] == 0:  # every 0-credit course is one (HC)
                errors.append(f"{course}: condition course (external requirement), never planned")
            elif course in when:
                errors.append(f"{course}: xep nhieu hon mot ky")
            elif course in passed and course not in requested_retakes:
                errors.append(f"{course}: da dat nhung van xep lai")
            else:
                when[course] = order[code_s]

    for course in sorted(requested_retakes - set(when)):
        errors.append(f"{course}: requested retake is not planned")
    # Attempts that add credits: every planned course except the retake of a passed one.
    credited = {c: t for c, t in when.items() if c not in passed}

    # Quan he giua cac mon.
    for rel in fixture["course_relations"]:
        course, related, kind = rel["course_code"], rel["related_course_code"], rel["type"]
        if course not in when:
            continue
        t = when[course]
        earlier = related in when and when[related] < t
        same = related in when and when[related] == t
        # QD 285 Dieu 2. "prior" is a prerequisite (normalize, 28/11); "recommended" la mem, khong xet o day.
        if kind == "prerequisite" and not (related in passed or earlier):
            errors.append(f"{course}: chua dat tien quyet {related}")
        elif kind == "corequisite" and not (related in passed or earlier or same):
            errors.append(f"{course}: thieu mon song hanh {related} (phai dat truoc hoac hoc cung ky)")

    # Mo mon (H8, facts.is_offered: term types, records, student reports) va khoa mon.
    sem_of = {i: code for code, i in order.items()}
    for course, t in when.items():
        if not is_offered(fixture, scenario, course, sem_of[t]):
            errors.append(f"{course}: khong mo ky {sem_of[t]}")
    for item in scenario.get("locked", []):
        if when.get(item["course_code"]) != order[item["semester_code"]]:
            errors.append(f"{item['course_code']}: khong nam o ky da khoa {item['semester_code']}")
    for sem_code in scenario.get("skip_semesters") or []:  # HS: a skipped term stays empty
        for course, t in when.items():
            if sem_of[t] == sem_code:
                errors.append(f"{course}: term {sem_code} is skipped by the student")
    locked_at = {(i["course_code"], i["semester_code"]) for i in scenario.get("locked", [])}
    for sem_code in scenario.get("frozen_semesters") or []:  # HF: a frozen term keeps its pins only
        for course, t in when.items():
            if sem_of[t] == sem_code and (course, sem_code) not in locked_at:
                errors.append(f"{course}: term {sem_code} is frozen (locked courses only)")
    # HA: an assumed failure is an attempt in its term (load, no credits); the retake comes later
    failed_at = {i["course_code"]: order[i["semester_code"]] for i in scenario.get("assumed_fail") or []}
    for course, f in failed_at.items():
        if sem_of[f] in (scenario.get("skip_semesters") or []):
            errors.append(f"{course}: assumed failure in skipped term {sem_of[f]}")
        if sem_of[f] in (scenario.get("frozen_semesters") or []) and (course, sem_of[f]) not in locked_at:
            errors.append(f"{course}: assumed failure in frozen term {sem_of[f]} (locked courses only)")
        if summer(sem_of[f]) and sem_of[f] not in (scenario.get("summer_opt_in") or []):
            errors.append(f"{course}: ky he {sem_of[f]} sinh vien chua bat")
        if course in when and when[course] <= f:
            errors.append(f"{course}: retake must come after the assumed failure in {sem_of[f]}")
    if scenario.get("graduate_by"):
        limit = order[scenario["graduate_by"]]
        for course, t in when.items():
            if t > limit:
                errors.append(f"{course}: xep sau han tot nghiep {scenario['graduate_by']}")

    # Cap do mon (QD 285 Dieu 15.4): nam hoc theo khoa, or with rules.year_by_credits by the
    # credits accumulated before the term (Q6), as both solvers do.
    if rules.get("course_level"):
        cohort = cur["cohort"]
        thresholds = rules.get("year_by_credits")
        curriculum_codes = {cc["course_code"] for cc in fixture["curriculum_courses"]}
        base_acc = (sum(credits[c] for c in passed if c in curriculum_codes)
                    + fixture.get("_free_outside_credits", 0))
        for course, t in when.items():
            digits = [ch for ch in course if ch.isdigit()]
            head = course[: course.index(digits[0])] if digits else ""
            if not digits or not head.isalpha():
                continue
            level = int(digits[0])
            need = 1 if level <= 1 else 2 if level == 2 else 3
            if thresholds:
                if need >= 2:
                    floor = thresholds[min(need - 2, len(thresholds) - 1)]
                    have = base_acc + sum(credits[c] for c, u in credited.items() if u < t)
                    if have < floor:
                        errors.append(f"{course}: level {level} needs {floor} accumulated credits before "
                                      f"term {sem_of[t]}, has {have}")
                continue
            year = int(sem_of[t][:2]) - cohort % 100 + 1
            if year < need:
                errors.append(f"{course}: cap {level} can nam {need}, ky {sem_of[t]} moi la nam {year}")

    # Ky he (H14): mon nao (ca thuc tap, tu 2026-12-06) cung chi khi sinh vien bat ky he do.
    # Mon nao chay ky he la chuyen mo mon (H8, o tren).
    opted = set(scenario.get("summer_opt_in") or [])
    for course, t in when.items():
        if summer(sem_of[t]) and sem_of[t] not in opted:
            errors.append(f"{course}: ky he {sem_of[t]} sinh vien chua bat")

    # Mon tot nghiep (QD 285 Dieu 15.5): du TC tich luy den het ky hoc.
    thresholds = rules.get("graduation_thresholds", {})
    total_program = fixture.get("_total_credits")
    in_curr = {cc["course_code"] for cc in fixture["curriculum_courses"]}
    for kind, course in graduation_pairs(fixture):
        if course not in when or kind not in thresholds or not total_program:
            continue
        need = math.ceil(thresholds[kind] * total_program - 1e-9)
        have = (sum(credits[c] for c in passed if c in in_curr and c != course)
                + sum(credits[c] for c, t in credited.items()
                      if t <= when[course] and c != course)
                + fixture.get("_free_outside_credits", 0))
        if have < need:
            errors.append(f"{course}: can {need} TC tich luy den het ky hoc (khong tinh mon nay), "
                          f"moi co {have}")

    # Tin chi moi ky.
    load: dict[int, int] = {}
    for course, t in list(when.items()) + list(failed_at.items()):
        load[t] = load.get(t, 0) + credits[course]
    last = max(load) if load else None
    for t in range(current + 1, (last or current) + 1):
        total = load.get(t, 0)
        lo, hi = limits_of(sem_of[t])
        if hi is not None and total > hi:
            errors.append(f"ky {sem_of[t]}: {total} TC vuot toi da {hi}")
        if t != last and total < lo:
            errors.append(f"ky {sem_of[t]}: {total} TC duoi toi thieu {lo}")

    # Yeu cau tot nghiep. The allocation check is independent of solver eta/y:
    # only the raw record and the submitted plan decide whether a witness exists.
    done = passed | set(when)
    for group in fixture["course_groups"]:
        members = group["members"]
        if group["kind"] == "required":
            for course in members:
                if course not in done:
                    errors.append(f"thieu mon bat buoc {course}")
            continue
        if group.get("_free_slots"):
            continue  # surplus candidates require the joint allocation check below
        got = [c for c in members if c in done]
        if group["required_credits"] is not None:
            total = sum(credits[c] for c in got)
            if total < group["required_credits"]:
                errors.append(
                    f"khoi '{group['name']}': {total}/{group['required_credits']} TC"
                )
        if over_cap(group, done, credits):
            errors.append(f"group '{group['name']}': {sum(credits[c] for c in got)} credits taken "
                          f"beyond its maximum of {group['max_credits']}")
    if allocate_groups(fixture, done, require_compulsory=False) is None:
        for group in fixture["course_groups"]:
            if not group.get("_free_slots"):
                continue
            # Native credits left after the joint check fails. Origin candidates
            # are intentionally not added here: they may all be needed at origin.
            need = group["required_credits"] or 0
            if not need:
                continue  # a zero-credit free allocation pool imposes no additional requirement
            have = sum(credits[c] for c in group["members"] if c in done)
            errors.append(f"khoi '{group['name']}': {have}/{need} TC tu chon tu do")

    return errors
