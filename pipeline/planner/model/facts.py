"""Doc va kiem tra dau vao (fixture + kich ban), cac luat dung chung cho moi bo giai.

Facts cho engine ASP do ``planner/solvers/asp/adapter.py`` sinh (xem ``planner/solvers/asp/ADAPTER.md``).
Moi thu khong ho tro duoc bao loi ro rang thay vi am tham bo qua.
"""

from __future__ import annotations

import math
import re
from typing import Any

# Rang buoc cung. "prior" (hoc truoc): CP-SAT tinh nhu tien quyet (16/12, theo report); engine ASP va
# validator van khong xet (quyet dinh 18/11). "recommended" (khuyen nghi) la mong muon mem S6.
HARD_RELATIONS = ("prerequisite", "corequisite")
SOFT_RELATIONS = ("recommended",)
IGNORED_RELATIONS = ("prior",)
ALL_RELATIONS = HARD_RELATIONS + SOFT_RELATIONS + IGNORED_RELATIONS
STATUSES = ("not-started", "in-progress", "completed", "failed")

# Thu tu uu tien mong muon mem (ke hoach muc 3.2). S5 chi xet khi bat balanced_load;
# S7 (it hoc he) va S9 (he uu tien mon dai cuong, co so nganh) khi sinh vien bat it nhat mot ky he; S8 (ky chinh 15-18 TC) khi co
# preferred_load.
DEFAULT_ORDER = ("S1", "S6", "S4", "S9", "S7", "S2", "S11", "S8", "S5", "S3", "S10", "S12")
RECOMMENDATIONS_FIRST_ORDER = ("S6", "S1", "S4", "S9", "S7", "S2", "S11", "S8", "S5", "S3", "S10", "S12")
DEFAULT_SUMMER_PREFERRED_LOAD = (6, 9)  # nguoi duyet chon 19/11
DEFAULT_SUMMER_MAX = 12  # nguoi duyet chon 19/11; QD 285 khong quy dinh
# Sprint 11 (22/11). "ST": lech so TC sinh vien muon o tung ky (uu tien cao nhat).
# "OH": xep mon vao loai ky ma 3 nam gan day mon khong mo (lich su mo lop la mem, Q9).
# Sinh vien sap thu tu cac muc USER_PRIORITIES; cac muc con lai giu co dinh ben trong.
# Giai doan 12 (23/11, muc 12.3): S2 (khong hoc du tu chon) va S8 (ky chinh 15-18 TC) sinh vien xep duoc.
# Hai muc nay mac dinh BAT (giu cho cu trong INTERNAL_PRIORITIES) tru khi nam trong ``preferences.disabled``.
USER_PRIORITIES = ("S1", "S6", "S4", "S5", "S10", "OH", "S3", "S2", "S8")
# S12 (07/12, nguoi dung): bam ke hoach giang day, uu tien thap nhat (chi chon giua cac lo trinh hoa diem).
INTERNAL_PRIORITIES = ("S9", "S7", "S2", "S11", "S8", "S12")
DEFAULT_ON = ("S2", "S8")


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
        order = [s for s in user_order if s in USER_PRIORITIES]
        order += [s for s in INTERNAL_PRIORITIES
                  if s not in order and not (s in DEFAULT_ON and s in disabled)]
        active = {"S7": summer, "S9": summer, "S8": preferred_load(fixture, scenario) is not None,
                  "OH": offering_soft(fixture)}
    else:
        order = list(RECOMMENDATIONS_FIRST_ORDER if prefs["recommendations_first"] else DEFAULT_ORDER)
        if offering_soft(fixture):
            order.insert(order.index("S2"), "OH")
        active = {
            "S5": prefs["balanced_load"],
            "S7": summer,
            "S9": summer,
            "S10": summer,
            "S8": preferred_load(fixture, scenario) is not None,
        }
    order = [s for s in order if not (s in DEFAULT_ON and s in disabled)]
    # 08/12 (nguoi dung): "hoc du chuong trinh thi thoi, ky it hon 11 TC thi bao, khong nhet them mon". S8 (ky chinh
    # 15-18 TC) va S11 (ky chinh du 11 TC) chi duoc dan cac mon CAN hoc cho deu, khong duoc them mon de du: luon
    # xep sau S2 (tong TC, khong hoc du). Sinh vien muon hoc nhieu hon thi dat so TC muon tung ky (ST, dung dau).
    if "S2" in order:
        for name in ("S8", "S11"):
            if name in order and order.index(name) < order.index("S2"):
                order.remove(name)
                order.insert(order.index("S2") + 1, name)
    # #1, #2 (10/12): vuot muc toi da cua truong la mem nhung uu tien cao nhat (chi ST cua sinh vien dung truoc):
    # khong dat o S11 nhu Quynh vi S11 o Pods luon sau S2, dat do thi bo giai don 40 TC/ky de ra truong som.
    order.insert(0, "SM")
    if scenario.get("semester_targets"):
        order.insert(0, "ST")
    return [s for s in order if active.get(s, True)]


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


def assumed_fails(scenario: dict[str, Any]) -> dict[str, str]:
    """W1 (23/11): {mon: ky} sinh vien gia dinh se RỚT o ky do: van hoc (tinh TC cua ky), khong dat, hoc lai sau."""
    return {i["course_code"]: i["semester_code"] for i in scenario.get("assumed_fail") or []}


def pinned(scenario: dict[str, Any]) -> dict[str, str]:
    """{ma mon: ky} sinh vien ghim (``scenario.locked``). H9 (06/12): ghim van theo moi luat cua truong."""
    return {item["course_code"]: item["semester_code"] for item in scenario.get("locked", [])}


def improvements(scenario: dict[str, Any]) -> set[str]:
    """HI (06/12): mon da dat sinh vien xin hoc cai thien (``scenario.improve``), bo giai tu chon ky."""
    return set(scenario.get("improve") or [])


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


def summer_specialized(fixture: dict[str, Any], course: str) -> bool:
    """S9: mon cap 3 tro len (nganh, chuyen nganh; QD 285 Phu luc 1) va khong phai thuc tap.

    Cap 1 la mon chung (dai cuong), cap 2 la co so nganh: ky he uu tien hai loai nay.
    """
    if course in summer_courses(fixture):
        return False
    if course in set(fixture.get("summer_excluded", [])):  # do an: it xep vao he (mem tu 06/12)
        return True
    level = course_level(course)
    return level is not None and level >= 3


def summer_allowed(fixture: dict[str, Any], scenario: dict[str, Any], course: str, semester: str) -> bool:
    """Mon ``course`` co duoc xep vao ky he ``semester`` khong (quyet dinh 19/11).

    Thuc tap (``rules.summer_courses``) luon duoc. Mon khac chi khi sinh vien bat ky he
    do (``scenario.summer_opt_in``) VA mon tung mo he trong lich su (``summer_history``;
    fixture khong co lich su thi khong loc).
    """
    if course in summer_courses(fixture):
        return True
    # #4 (10/12): ``summer_excluded`` (do an khong mo he) la du lieu suy ra, cung cong tac voi lich su mo lop:
    # ``offering_soft`` bat (Pods that) -> mem (S9) + canh bao; tat (mac dinh report) -> cung.
    if course in set(fixture.get("summer_excluded", [])) and not offering_soft(fixture) \
            and (course, semester) not in offered_pairs(scenario):
        return False
    if semester not in (scenario.get("summer_opt_in") or []):
        return False
    if (course, semester) in offered_pairs(scenario):  # W2: sinh vien bao ky he nay co mo
        return True
    history = fixture.get("summer_history")
    if offering_soft(fixture):  # Q9: lich su chi con la uu tien mem (muc "OH")
        return True
    return history is None or course in history


def base_credit_limits(fixture: dict[str, Any]) -> tuple[int, int]:
    """Muc tin chi chung: ``rules`` neu co, khong thi lay cua chuong trinh."""
    rules = fixture.get("rules") or {}
    cur = fixture["curriculum"]
    return (
        rules.get("credits_min", cur["min_semester_credits"]),
        rules.get("credits_max", cur["max_semester_credits"]),
    )


def school_credit_limit(fixture: dict[str, Any], semester: str) -> int:
    """Muc toi da THAM KHAO cua truong (25 TC ky chinh, 12 TC ky he), 10/12 theo report Quynh: MEM (muc "SM"
    + canh bao ``high_credits``), khong phai gioi han cung. Tran he doc lap voi tran ky chinh."""
    _, regular_max = base_credit_limits(fixture)
    if not is_summer(semester):
        return regular_max
    return (fixture.get("rules") or {}).get("summer_credits_max", DEFAULT_SUMMER_MAX)


def credit_limits(fixture: dict[str, Any], scenario: dict[str, Any]) -> dict[str, tuple[int, int | None]]:
    """{ma ky: (toi thieu, toi da)} CUNG, chi do chinh sinh vien dat; toi da None neu khong dat.

    10/12 (nguoi dung chot #1, #2, #7 theo report Quynh): muc 11-25 TC (he 12) cua truong KHONG nam o day
    (xem ``school_credit_limit``, muc mem). Toi da = nho nhat cua ``max_credits`` va
    ``semester_limits[ky].max``; toi thieu = ``semester_limits[ky].min``, cung o MOI ky (ke ca sau ky cuoi).
    """
    cap = scenario.get("max_credits")
    out = {}
    for sem in plan_semesters(fixture):
        own = (scenario.get("semester_limits") or {}).get(sem, {})
        values = [v for v in (cap, own.get("max")) if v is not None]
        s_hi = min(values) if values else None
        s_lo = own.get("min", 0)
        out[sem] = (min(s_lo, s_hi) if s_hi is not None else s_lo, s_hi)
    return out


def is_summer(semester_code: str) -> bool:
    """Ma ky YYS voi S = 3 la ky he (QD 285 Dieu 6.1)."""
    return re.fullmatch(r"\d\d3", semester_code) is not None


def summer_courses(fixture: dict[str, Any]) -> set[str]:
    """Mon duoc xep vao ky he (H14: chi thuc tap ngoai truong)."""
    return set((fixture.get("rules") or {}).get("summer_courses", []))


def graduation_needs(fixture: dict[str, Any]) -> dict[str, int]:
    """{ma mon tot nghiep: so TC tich luy toi thieu truoc ky hoc mon do} (QD 285 Dieu 15.5).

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


def teaching_plan_targets(fixture: dict[str, Any]) -> dict[str, str]:
    """S12: ma mon -> ky theo ke hoach giang day (nam ``recommended_year``, ky ``recommended_term`` cua khoa).

    Nam y cua khoa K la ky ``(K mod 100 + y - 1)`` + so ky, vd khoa 2023 nam 3 ky 1 = 251. Mon khong ghi nam/ky
    thi khong co dich. Nguoi dung 07/12: mon nao dat duoc dung ky ke hoach thi tot; ky da qua, hoac rut ngan tien
    do lam lech, thi khong sao (chi la muc mem thap nhat).
    """
    cohort = (fixture.get("curriculum") or {}).get("cohort")
    if not isinstance(cohort, int):
        return {}
    out = {}
    for cc in fixture["curriculum_courses"]:
        year, term = cc.get("recommended_year"), cc.get("recommended_term")
        if isinstance(year, int) and year >= 1 and term in (1, 2, 3):
            out[cc["course_code"]] = f"{cohort % 100 + year - 1:02d}{term}"
    return out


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
        if group["kind"] == "elective" and group["required_count"] is None \
                and group["required_credits"] is None:
            raise FixtureError(f"khoi tu chon '{group['name']}' khong co nguong")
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
            if item not in USER_PRIORITIES:
                raise FixtureError(f"scenario.preferences.{key}: muc la {item} (cho phep {', '.join(USER_PRIORITIES)})")
    # #8 (10/12, theo report Quynh): xin hoc lai ca mon chua dat (vd tu chon da rot): mon do bat buoc duoc xep.
    for code in scenario.get("improve") or []:
        need(code, "scenario.improve")
        if code not in in_curriculum:
            raise FixtureError(f"scenario.improve: {code} khong thuoc chuong trinh")
    for code in assumed_fails(scenario):
        if statuses.get(code) == "completed" or code not in in_curriculum:
            raise FixtureError(f"scenario.assumed_fail: {code} da dat hoac khong thuoc chuong trinh")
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
    for code in summer_courses(fixture):
        need(code, "rules.summer_courses")


def assumptions(fixture: dict[str, Any], scenario: dict[str, Any]) -> list[str]:
    """Cac gia dinh ma ket qua phu thuoc vao, de in kem lo trinh."""
    notes = [
        f"Môn đang học {code}: giả định {'đậu' if r == 'pass' else 'rớt'}"
        for code, r in sorted(scenario["in_progress_results"].items())
    ]
    notes.append("Mọi môn xếp trong tương lai được giả định sẽ đậu")
    notes.append("Môn không có thông tin mở lớp được giả định là có mở")
    notes.append("Quan hệ học trước (HT) được tính như tiên quyết")
    notes.append("Khuyến nghị (KN) là mong muốn, không bắt buộc: có thể bị phá, xem phần mong muốn")
    notes.append("Kỳ khuyến nghị trong chương trình không bắt buộc")
    notes.append("Kỳ chính cố gắng đủ 11 TC nhưng không học thừa để đủ; kỳ nào dưới 11 TC có ghi chú để trao đổi phòng đào tạo")
    if level_enabled(fixture):
        notes.append("Năm học tính theo khóa; cấp độ môn lấy từ chữ số đầu của mã môn")
    if scenario.get("summer_opt_in"):
        notes.append("Kỳ hè bạn bật: ưu tiên môn từng mở hè và không xếp đồ án (xếp thì có cảnh báo); mức "
                     f"{(fixture.get('rules') or {}).get('summer_credits_max', DEFAULT_SUMMER_MAX)} TC "
                     "của trường là tham khảo, vượt thì có cảnh báo")
    else:
        notes.append("Không xếp môn thường vào kỳ hè (bạn chưa bật kỳ hè nào)")
    for item in scenario.get("locked", []):
        notes.append(f"Bạn khóa {item['course_code']} vào kỳ {item['semester_code']}")
    for item in scenario.get("not_offered", []):
        notes.append(f"Giả định {item['course_code']} không mở kỳ {item['semester_code']}")
    for code, sem in sorted(assumed_fails(scenario).items()):
        notes.append(f"Giả định rớt {code} ở kỳ {sem}: học lại ở kỳ sau")
    for item in scenario.get("offered") or []:
        notes.append(f"Bạn báo {item['course_code']} có mở kỳ {item['semester_code']}")
    return notes
