"""Bo giai OR-Tools CP-SAT, chia theo TANG cua report "Modeling Academic Planning" (10/12/2026).

Report (nhanh research-pipeline, pipeline/docs/latex/main.tex) tach bai toan thanh cac tang:
  - QUY DINH R_g u R_t: luat cua truong, co dinh theo chuong trinh (``_quy_dinh_*``).
  - HO SO + GIA DINH: mon da dat / dang hoc / gia dinh rot (``_ho_so_*``).
  - NGOAI SINH (Omega, R_x): truong bao mon khong mo (``_ngoai_sinh_*``).
  - YEU CAU SINH VIEN R_s: ghim, nghi ky, khoa ky, han, he, hoc cai thien (``_yeu_cau_*``).
  - CHIEN LUOC Sigma = (R_p, thu tu muc tieu): P1 moi mon mot lan, P4 khong tu hoc lai mon da dat,
    cac muc mem va thu tu uu tien (``_chien_luoc_*``, ``_muc_tieu``).
What-if chi duoc doi ho so (gia dinh), ngoai sinh, yeu cau va thu tu muc tieu; KHONG doi tang quy dinh.

10/12 (buoi 1) tach code theo tang, khong doi mo hinh. 10/12 (buoi 2, nguoi dung chot #1-#8) DOI mo hinh cho khop
report: tai truong mem (muc SM), tran he rieng, san sinh vien moi ky, lich su mo lop / summer_excluded theo
``offering_soft``, mon 0 TC la dieu kien, phan bo nguyen mon (alloc ~ y_{m,H}) + tran nhom, xin hoc lai mon chua dat.
Kiem: evaluation/constraint_cases (nhanh research-pipeline) 160/160. Cho con lech ghi o ``LECH_REPORT``.

Ma luat trong code van theo ``formulation.md`` (H1..H15, HC, HS, HF, HA, HM, HI; S1..S12); report dung
H1..H17 khac nghia, bang doi chieu o ``TANG``. Ma muc mem (API trang Goi y BK_uni):
  formulation S1 (lech TC muon tung ky) = code "ST"; S2..S9, S12 trung ma; chi co trong code:
  "S1" (ra truong som), "S10" (TC ky he), "S11" (ky chinh duoi 11 TC), "OH" (loai ky chua tung mo),
  "SM" (vuot muc toi da cua truong 25/12 TC, 10/12).

Tap hop: C mon trong CTDT (``credits``); C_p da dat ke ca dang hoc gia dinh dau (``passed``);
C_o = C \\ C_p (``open_courses``); C_improv mon da dat xin hoc cai thien (``improv``); S cac ky se xep.
Bien quyet dinh: x[c, i] in {0, 1}, = 1 neu mon c (thuoc C_o hoac C_improv) duoc xep vao ky i.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from ortools.sat.python import cp_model

from planner.model.allocation import effective_members
from planner.model.facts import (
    assumed_fails,
    base_credit_limits,
    course_level,
    credit_limits,
    graduation_needs,
    improvements,
    is_summer,
    level_enabled,
    offered_pairs,
    offered_terms,
    offering_soft,
    school_credit_limit,
    pinned,
    plan_semesters,
    preference_order,
    preferences,
    preferred_load,
    summer_allowed,
    summer_preferred_load,
    summer_specialized,
    required_year,
    semester_year,
    summer_courses,
    teaching_plan_targets,
    validate_input,
    year_thresholds,
)
from planner.model.normalize import normalize
from planner.model.result import make_result


OBJECTIVE_LIMIT = 2 ** 50  # 10/12: chua 2^13 lan cho can theo MIEN bien (S2/S9/S10 nhan so ky) duoi int64; truoc 2^62 bi MODEL_INVALID

# Moi khoi rang buoc: (ma trong code, tang, ham, muc tuong ung trong report). Dung de truy vet.
TANG = [
    ("P1 / H1", "chien luoc", "_chien_luoc_p1_mot_lan", "(P1) one planned attempt"),
    ("HI", "yeu cau", "_yeu_cau_hoc_cai_thien", "R_s requested retake; mien (P4)"),
    ("HA", "ho so", "_ho_so_gia_dinh_rot", "assumed failure (request)"),
    ("H9", "yeu cau", "_yeu_cau_ghim", "R_s pin"),
    ("H2, H3, H13", "quy dinh", "_quy_dinh_nhom", "(G1) groups, free electives"),
    ("H4, H5", "quy dinh", "_quy_dinh_quan_he", "(M3) prerequisite, (M4) corequisite"),
    ("S6", "chien luoc", "_quy_dinh_quan_he", "recommended order (soft)"),
    ("H8 du lieu", "quy dinh", "_quy_dinh_mo_mon", "(M1) offering"),
    ("H8 kich ban", "ngoai sinh", "_ngoai_sinh_khong_mo", "Omega override of Offer"),
    ("H10", "yeu cau", "_yeu_cau_han", "R_s deadline"),
    ("HS, HF", "yeu cau", "_yeu_cau_nghi_khoa_ky", "R_s skip / frozen"),
    ("H11", "quy dinh", "_quy_dinh_cap_do", "(M2) course level, H8 trong report"),
    ("H14", "yeu cau", "_yeu_cau_ky_he", "R_s closed summer"),
    ("H12", "quy dinh", "_quy_dinh_moc_tin_chi", "(M2) credit milestone, H7 trong report"),
    ("HM", "yeu cau", "_quy_dinh_tai_ky", "R_s caps/min (cung, moi ky); tai truong 25/12 la muc mem SM"),
]

# Cho code nay CON lech report (10/12, sau khi sua #1-#8; evaluation/constraint_cases nhanh research-pipeline 160/160).
# Da khop tu 10/12: tai truong mem (SM + canh bao), tran he rieng, san sinh vien moi ky, lich su mo lop va
# summer_excluded theo cong tac offering_soft, mon 0 TC la dieu kien, phan bo nguyen mon (eta) + tran nhom u(H),
# xin hoc lai mon chua dat thi bat buoc xep.
LECH_REPORT = [
    "So TC muon (ST) nang tran SINH VIEN tu dat len muon + 2 (Pods 23/11); report: target khong nang tran.",
    "Quan he prior bi bo qua (facts.IGNORED_RELATIONS); report: prior tinh nhu tien quyet (M3).",
    "Tu chon tu do: o FREE_ nguyen mon (thieu 1 TC van xep o 3 TC); report dem theo TC con thieu.",
    "Phan du chi sang khoi tu do; report cho khoi khac nhan (surplus_to) va mon 'khong tinh' khong cong TC.",
    "Phan vuot muc truong la muc rieng SM dung dau (sau ST); report: gop vao S11. Pods de S11 sau S2 (08/12).",
]


@dataclass
class _MoHinh:
    """Trang thai chung khi dung mo hinh: tap hop, bien x va cac bieu thuc dan xuat."""

    fixture: dict[str, Any]
    scenario: dict[str, Any]
    semesters: list[str]
    index: dict[str, int]
    sems: range
    summer: set[int]
    credits: dict[str, int]
    limits: dict[str, tuple[int, int]]
    prefs: dict[str, Any]
    passed: set[str]
    open_courses: list[str]
    improv: list[str]
    planned: list[str]
    model: cp_model.CpModel
    x: dict[tuple[str, int], Any]
    taken: dict[str, Any]
    fails: dict[str, int] = field(default_factory=dict)
    pins: dict[str, int] = field(default_factory=dict)
    kn_terms: list[Any] = field(default_factory=list)
    fail_load: dict[int, int] = field(default_factory=dict)
    acc_load: dict[int, Any] = field(default_factory=dict)
    load: dict[int, Any] = field(default_factory=dict)
    base_acc: int = 0
    caps: dict[int, int] = field(default_factory=dict)
    used: dict[int, Any] = field(default_factory=dict)
    used_after: dict[int, Any] = field(default_factory=dict)
    targets: dict[int, int] = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.semesters)

    def attempts(self) -> dict[tuple[str, int], Any]:
        """Moi lan hoc: bien x[c, i], va hang so 1 o ky gia dinh rot (x o do luon bang 0, xem HA). Luat cua truong
        viet tren day thi rang buoc ca lan rot: khong the "rot" mot mon chua du dieu kien hoc."""
        return {**self.x, **{(c, f): 1 for c, f in self.fails.items()}}

    def done(self, c: str):
        """Mon c dat khi ket thuc lo trinh (0/1): da dat, hoac duoc xep. Report: P^<=_{c,n}."""
        return 1 if c in self.passed else self.taken[c] if c in self.taken else 0

    def before(self, c: str, i: int, inclusive: bool = False):
        """So lan c duoc xep truoc ky i (hoac cung ky neu inclusive); 0 neu c khong mo. Report: Sigma^<, Sigma^<=."""
        if c not in self.taken:
            return 0
        return sum(self.x[c, j] for j in self.sems if j < i or (inclusive and j == i))

    def acc_before(self, i: int):
        """TC tich luy truoc ky i. Report: sum c(m) P^<_{m,i}."""
        return self.base_acc + sum(self.acc_load[j] for j in self.sems if j < i)


# ============================ Tap hop va bien (B1-B4) ============================

def _tap_hop_va_bien(fixture: dict[str, Any], scenario: dict[str, Any]) -> _MoHinh:
    semesters = plan_semesters(fixture)
    index = {code: i for i, code in enumerate(semesters, start=1)}
    sems = range(1, len(semesters) + 1)
    summer = {i for i in sems if is_summer(semesters[i - 1])}
    in_curriculum = {cc["course_code"] for cc in fixture["curriculum_courses"]}
    # 10/12: ung vien tu chon tu do (mon ngoai CTDT, normalize ``_free_candidates``) cung xep duoc.
    free_candidates = {c for g in fixture["course_groups"] for c in (g.get("_free_candidates") or [])}
    credits = {c["code"]: c["credits"] for c in fixture["courses"]
               if c["code"] in in_curriculum or c["code"] in free_candidates}
    limits = credit_limits(fixture, scenario)
    prefs = preferences(scenario)

    # Ho so: C_p = da dat, hoac dang hoc va kich ban gia dinh dau.
    passed: set[str] = set()
    for sc in fixture["student"]["student_courses"]:
        code, status = sc["course_code"], sc["status"]
        if status == "completed" or (
            status == "in-progress" and scenario["in_progress_results"][code] == "pass"
        ):
            passed.add(code)
    open_courses = [c for c in credits if c not in passed]                       # C_o = C \ C_p
    # Chien luoc P4: mon da dat chi duoc xep lai khi sinh vien xin (``improve``) hoac ghim mon da dat.
    improv = sorted((improvements(scenario) | set(pinned(scenario))) & passed & set(credits))
    planned = open_courses + improv                                             # C_open = C_o u C_improv

    model = cp_model.CpModel()
    x = {(c, i): model.new_bool_var(f"x_{c}_{i}") for c in planned for i in sems}
    taken = {c: sum(x[c, i] for i in sems) for c in open_courses}
    return _MoHinh(fixture, scenario, semesters, index, sems, summer, credits, limits, prefs,
                   passed, open_courses, improv, planned, model, x, taken)


# ============================ Tang QUY DINH (R_g, R_t) ============================

def _quy_dinh_nhom(m: _MoHinh) -> None:
    """H2 bat buoc, H3 tu chon (+ H15 qua normalize), H13 tu chon tu do. Report: (G1) voi ham phan bo eta.

    10/12 (nguoi dung chot #5, theo report Quynh): moi mon tu chon lap toi da MOT khoi, phan bo nguyen mon
    (bien ``alloc[c,k]``). Khoi tu do nhan o FREE_, mon du cua khoi goc khong co tran, mon ngoai CTDT.
    Truoc 10/12: dem phan du theo TC (``excess``) va o FREE_ bat buoc.
    """
    model, credits = m.model, m.credits
    groups = m.fixture["course_groups"]
    compulsory = {c for g in groups if g["kind"] == "required" for c in g["members"]}
    for group in groups:
        if group["kind"] == "required":
            for c in group["members"]:
                if c in credits:
                    model.add(m.done(c) == 1)
        elif group.get("max_credits") is not None:
            # Khoi co tran: da dat + se hoc khong vuot tran (allocation.over_cap).
            model.add(sum(credits[c] * m.done(c) for c in group["members"] if c in credits)
                      <= group["max_credits"])
    if _nhom_duong_nhanh(m, groups):
        return
    alloc: dict[tuple[str, int], Any] = {}
    for k, group in enumerate(groups):
        if group["kind"] != "elective":
            continue
        for c in effective_members(group):
            if c in credits and c not in compulsory and (c in m.passed or c in m.taken):
                alloc[c, k] = model.new_bool_var(f"alloc_{c}_{k}")
                model.add(alloc[c, k] <= m.done(c))
    prior = _da_dat_hoac_xin(m)
    by_course: dict[str, list[Any]] = {}
    for (c, _), var in alloc.items():
        by_course.setdefault(c, []).append(var)
    for c, vars_ in by_course.items():
        model.add(sum(vars_) <= 1)
    # Report H2: mon xep moi phai lap mot khoi (khong xep mon khong tinh vao dau).
    for c in m.open_courses:
        if c not in compulsory:
            model.add(m.taken[c] <= sum(by_course.get(c, [])))
    for k, group in enumerate(groups):
        if group["kind"] != "elective":
            continue
        mine = [(c, var) for (c, j), var in alloc.items() if j == k]
        if group.get("required_credits") is not None:
            total = sum(credits[c] * var for c, var in mine)
            model.add(total >= group["required_credits"])
            if group.get("required_count") is None:
                for c, var in mine:  # 16/12: mon tu them phai can: bo no ra thi khoi thieu TC
                    if c not in prior:
                        model.add(total - credits[c] < group["required_credits"]).only_enforce_if(var)
        if group.get("required_count") is not None:
            model.add(sum(var for _, var in mine) >= group["required_count"])
        if group.get("max_credits") is not None:
            model.add(sum(credits[c] * var for c, var in mine) <= group["max_credits"])


def _nhom_duong_nhanh(m: _MoHinh, groups: list[dict[str, Any]]) -> bool:
    """Duong nhanh (nhu Quynh, ca KHMT): toi da mot khoi tu do va moi khoi tu chon goc cung so TC moi mon.
    Khi do phan bo nguyen mon tuong duong: nhom goc giu ``ceil(nguong/TC mon)`` mon, phan con lai la mon du
    sang tu do. Khong can bien ``alloc`` cho tung mon (cham tren KHMT that). Tra ve False neu khong ap dung."""
    model, credits = m.model, m.credits
    electives = [g for g in groups if g["kind"] == "elective"]
    free_groups = [g for g in electives if g.get("_free_slots")]
    origin = [g for g in electives if not g.get("_free_slots")]

    def per_course(g: dict[str, Any]) -> int | None:
        values = {credits[c] for c in g["members"] if c in credits}
        return next(iter(values)) if len(values) == 1 else None

    if len(free_groups) > 1 or any(per_course(g) is None for g in origin if g["members"]):
        return False
    in_curriculum = {cc["course_code"] for cc in m.fixture["curriculum_courses"]}
    origin_codes = {c for g in origin for c in g["members"]}
    surplus = []
    for k, g in enumerate(origin):
        members = [c for c in g["members"] if c in credits]
        if not members:
            if g.get("required_credits") or g.get("required_count"):
                model.add_bool_or([])
            continue
        per = per_course(g)
        need = max(-(-(g.get("required_credits") or 0) // per), g.get("required_count") or 0)
        have = sum(credits[c] * m.done(c) for c in members)
        model.add(have >= need * per)
        if g.get("max_credits") is not None and need * per > g["max_credits"]:
            model.add_bool_or([])  # khong phan bo nguyen mon nao vua tran
        if free_groups and _du_sang_tu_do(g):
            ex = model.new_int_var(0, sum(credits[c] for c in members), f"surplus_{k}")
            model.add(ex <= have - need * per)
            surplus.append(ex)
    for g in free_groups:
        native = [c for c in g["members"] if c in credits]
        outside = [c for c in (g.get("_free_candidates") or [])
                   if c in credits and (c not in in_curriculum or c not in origin_codes)]
        model.add(sum(credits[c] * m.done(c) for c in dict.fromkeys(native + outside)) + sum(surplus)
                  >= (g.get("required_credits") or 0))
    _khong_xep_mon_thua(m, origin, free_groups, per_course)
    return True


def _da_dat_hoac_xin(m: _MoHinh) -> set[str]:
    """Mon da dat va mon sinh vien xin (ghim, hoc lai, muon hoc): chi cac mon nay moi duoc du so voi khoi."""
    pins = {c for c, i in m.pins.items() if m.fails.get(c) != i}
    return m.passed | pins | improvements(m.scenario) | set(m.prefs["wanted_courses"])


def _du_sang_tu_do(group: dict[str, Any]) -> bool:
    """Phan du cua khoi tu chon goc co duoc tinh vao tu chon tu do khong (giong normalize, ``origin_electives``)."""
    return group.get("max_credits") is None and group.get("surplus_transferable") is not False


def _khong_xep_mon_thua(m: _MoHinh, origin: list[dict[str, Any]], free_groups: list[dict[str, Any]],
                        per_course: Any) -> None:
    """16/12, report H2 cho duong nhanh: mon tu chon bo giai TU THEM chi vua du phan con thieu cua cac khoi.
    Khong co luat nay, muc tieu tai ky (S11, S8, ST) co the keo them mon khong tinh vao khoi nao."""
    model, credits = m.model, m.credits
    prior = _da_dat_hoac_xin(m)

    def total(codes: Any) -> Any:
        return sum(credits[c] * m.done(c) for c in codes)

    seen = {c for g in m.fixture["course_groups"] if g["kind"] == "required" for c in g["members"]}
    shared, room, spare = [], 0, 0  # mon duoc sang tu do; TC con thieu cua khoi goc; TC du san co
    for g in origin:
        members = [c for c in g["members"] if c in credits]
        if not members:
            continue
        seen |= set(members)
        per = per_course(g)
        need = per * max(-(-(g.get("required_credits") or 0) // per), g.get("required_count") or 0)
        have = sum(credits[c] for c in members if c in prior)
        added = [c for c in members if c not in prior]
        if free_groups and _du_sang_tu_do(g):
            shared += added
            room += max(0, need - have)
            spare += max(0, have - need)
        else:
            model.add(total(added) <= max(0, need - have))
    accepted = {c for g in free_groups for c in [*g["members"], *(g.get("_free_candidates") or [])]} - seen
    for c in m.open_courses:
        if c not in prior and c not in seen and c not in accepted:
            model.add(m.taken[c] == 0)  # khong thuoc khoi nao
    for g in free_groups:
        per = g["pool_course_credits"]
        left = (g.get("required_credits") or 0) - spare - sum(credits[c] for c in accepted & prior if c in credits)
        slots = -(-max(0, left) // per) * per  # o FREE_ nguyen mon: thieu 1 TC van can mot o
        model.add(total(shared) + total(sorted(accepted - prior)) <= room + slots)


def _quy_dinh_quan_he(m: _MoHinh) -> None:
    """H4 tien quyet (M3), H5 song hanh (M4) theo QD 285 Dieu 2. Cung vong lap tao bien muc mem S6
    (chien luoc: pha thu tu khuyen nghi), giu nguyen trinh tu tao bien."""
    model, x, lan_hoc = m.model, m.x, m.attempts()
    for rel in m.fixture["course_relations"]:
        c, r, kind = rel["course_code"], rel["related_course_code"], rel["type"]
        # Hoc cai thien (``improv``) cung theo luat cung; khuyen nghi chi xet mon chua dat.
        if c not in (m.taken if kind == "recommended" else m.planned) or r in m.passed:
            continue
        if kind == "prerequisite":  # H4. "prior" bi bo qua (facts.IGNORED_RELATIONS, 18/11): xem LECH_REPORT
            for i in m.sems:
                model.add(lan_hoc[c, i] <= m.before(r, i))
        elif kind == "corequisite":  # H5: r dat truoc hoac hoc cung ky
            for i in m.sems:
                model.add(lan_hoc[c, i] <= m.before(r, i, inclusive=True))
        elif kind == "recommended":  # S6 (chien luoc): pha khi c hoc ma r chua hoc o ky truoc
            broken = model.new_bool_var(f"kn_{c}_{r}")
            for i in m.sems:
                model.add(broken >= x[c, i] - m.before(r, i))
            m.kn_terms.append(broken)


def _quy_dinh_mo_mon(m: _MoHinh) -> None:
    """H8: khong xep vao ky truong cong bo 'not-offered' (luon cung). Report: (M1).

    #3 (10/12, nguoi dung chot): lich su mo lop (``offering_history``) chi la suy doan: ``offering_soft`` bat
    (Pods that) -> mem OH + canh bao ``offering_history``; tat (mac dinh report) -> cung theo loai ky.
    Sinh vien bao ``offered`` hoac ban ghi 'confirmed' thi bo qua lich su. O FREE_ la mon bat ky, khong xet.
    """
    confirmed = {(r["course_code"], r["semester_code"]) for r in m.fixture["offerings"]["records"]
                 if r["status"] == "confirmed"} | offered_pairs(m.scenario)
    lan_hoc = m.attempts()
    for rec in [r for r in m.fixture["offerings"]["records"] if r["status"] == "not-offered"]:
        key = (rec["course_code"], m.index.get(rec["semester_code"]))
        if key in lan_hoc:
            m.model.add(lan_hoc[key] == 0)
    if offering_soft(m.fixture):
        return
    for (c, i), var in lan_hoc.items():
        sem = m.semesters[i - 1]
        terms_ok = None if c.startswith("FREE_") else offered_terms(m.fixture, c)
        if terms_ok is not None and sem[-1] not in terms_ok and (c, sem) not in confirmed:
            m.model.add(var == 0)


def _quy_dinh_cap_do(m: _MoHinh) -> None:
    """H11 cap do mon (QD 285 Dieu 15.4); nam hoc theo khoa, hoac theo TC tich luy (``year_by_credits``).
    Report: (M2) dang thu nhat, H8 cua report."""
    thresholds = year_thresholds(m.fixture)
    if level_enabled(m.fixture):
        cohort = m.fixture["curriculum"]["cohort"]
        for (c, i), var in m.attempts().items():
            level = course_level(c)
            if level is None:
                continue
            year = required_year(level)
            if thresholds:  # nam hoc theo TC tich luy (QD 285 Dieu 24)
                if year >= 2:
                    m.model.add(m.acc_before(i) >= thresholds[min(year - 2, len(thresholds) - 1)]).only_enforce_if(var)
            elif semester_year(m.semesters[i - 1], cohort) < year:
                m.model.add(var == 0)


def _quy_dinh_moc_tin_chi(m: _MoHinh) -> None:
    """H12 mon tot nghiep (thuc tap >= 65 %, DACN >= 70 %, DATN >= 85 % tong TC; QD 285 Dieu 15.5).
    Dem TC tich luy den het ky hoc mon do, khong tinh chinh mon do. Report: (M2) dang thu hai."""
    lan_hoc = m.attempts()
    for g, need_credits in graduation_needs(m.fixture).items():
        if g not in m.planned:
            continue
        for i in m.sems:
            # TC cua chinh mon do: hoc cai thien thi nam trong base_acc; lan rot khong cong TC nen khong tru.
            own = m.credits[g] if g in m.passed else m.credits[g] * m.x[g, i]
            m.model.add(m.acc_before(i) + m.acc_load[i] - own >= need_credits).only_enforce_if(lan_hoc[g, i])


def _quy_dinh_tai_ky(m: _MoHinh) -> None:
    """HM: tran/san TC CUNG chi do sinh vien tu dat (``max_credits``, ``semester_limits``), san ap MOI ky.

    10/12 (nguoi dung chot #1, #2, #7 theo report Quynh): muc 25 TC ky chinh / 12 TC ky he cua truong la mem
    (muc "SM" trong ``_muc_tieu``, canh bao ``high_credits``); so TC muon (ST) khong nang tran cua sinh vien.
    Truoc 10/12: tran truong cung, tran he = min(tran ky chinh, 12), san chi ap truoc ky cuoi.
    """
    model, x, sems = m.model, m.x, m.sems
    m.used = {i: model.new_bool_var(f"used_{i}") for i in sems}
    m.targets = {m.index[s]: v for s, v in (m.scenario.get("semester_targets") or {}).items() if s in m.index}
    # caps: mien HUU HAN cho bien phu (max_load, over, s_over), khong phai luat. Khong co tran sinh vien thi
    # moi mon co the o cung mot ky, nen tong tai kha dung la can an toan.
    total_possible = sum(m.credits[c] for c in m.planned) + sum(m.fail_load.values())
    for i in sems:
        lo, hi = m.limits[m.semesters[i - 1]]
        if hi is not None and i in m.targets:
            # Pods 23/11 (giu, CHUA theo report): so TC muon thang tran sinh vien tu dat, lech toi 2 TC.
            # Report Quynh: ST khong nang tran. Xem LECH_REPORT.
            hi = max(hi, m.targets[i] + 2)
        m.caps[i] = min(total_possible, hi) if hi is not None else total_possible
        if hi is not None:
            model.add(m.load[i] <= hi)
        model.add(m.load[i] >= lo)  # san cua sinh vien: cung o moi ky
        for c in m.planned:
            model.add_implication(x[c, i], m.used[i])
        if m.fail_load[i]:
            model.add(m.used[i] == 1)
        else:
            model.add(sum(x[c, i] for c in m.planned) >= m.used[i])
    for i in sems:
        later = [m.used[j] for j in sems if j > i]
        if not later:
            continue
        m.used_after[i] = model.new_bool_var(f"used_after_{i}")
        model.add_max_equality(m.used_after[i], later)


def _tai_va_tin_chi_tich_luy(m: _MoHinh) -> None:
    """Bieu thuc dan xuat (khong them rang buoc). Tai ky = mon xep + hoc cai thien + lan gia dinh rot;
    TC tich luy chi tinh mon C_o (hoc cai thien va lan rot khong cong). Report: L_i = sum c x + l_i."""
    x, credits = m.x, m.credits
    m.fail_load = {i: sum(credits[c] for c, j in m.fails.items() if j == i) for i in m.sems}
    m.acc_load = {i: sum(credits[c] * x[c, i] for c in m.open_courses) for i in m.sems}
    m.load = {i: m.acc_load[i] + sum(credits[c] * x[c, i] for c in m.improv) + m.fail_load[i] for i in m.sems}
    # Mon ngoai CTDT da dat nam trong ``_free_outside_credits`` (normalize), khong cong lai lan nua.
    in_curriculum = {cc["course_code"] for cc in m.fixture["curriculum_courses"]}
    m.base_acc = (sum(credits[c] for c in m.passed if c in credits and c in in_curriculum)
                  + m.fixture.get("_free_outside_credits", 0))


# ============================ Tang HO SO / GIA DINH ============================

def _ho_so_gia_dinh_rot(m: _MoHinh) -> None:
    """HA: mon gia dinh rot o ky f: lan hoc do tinh TC cua ky f nhung khong dat; hoc lai sau f."""
    m.fails = {c: m.index[s] for c, s in assumed_fails(m.scenario).items() if s in m.index and c in m.taken}
    for c, f in m.fails.items():
        for i in m.sems:
            if i <= f:
                m.model.add(m.x[c, i] == 0)


# ============================ Tang NGOAI SINH (Omega, R_x) ============================

def _ngoai_sinh_khong_mo(m: _MoHinh) -> None:
    """H8 phan kich ban: mon bao khong mo o ky (``scenario.not_offered``). Report: Omega ghi de Offer."""
    lan_hoc = m.attempts()
    for rec in m.scenario.get("not_offered", []):
        key = (rec["course_code"], m.index.get(rec["semester_code"]))
        if key in lan_hoc:
            m.model.add(lan_hoc[key] == 0)


# ============================ Tang YEU CAU SINH VIEN (R_s) ============================

def _yeu_cau_hoc_cai_thien(m: _MoHinh) -> None:
    """HI: mon xin hoc cai thien xep dung mot ky (mien P4 cho rieng mon do).

    #8 (10/12, theo report Quynh): sinh vien xin hoc lai mon CHUA dat (vd tu chon da rot) thi mon do phai
    duoc xep, khong bi thay bang mon re hon. Truoc 10/12: yeu cau nay bi bo im lang.
    """
    for c in m.improv:
        m.model.add(sum(m.x[c, i] for i in m.sems) == 1)
    for c in sorted(improvements(m.scenario)):
        if c in m.taken and c not in m.passed:
            m.model.add(m.taken[c] == 1)


def _yeu_cau_ghim(m: _MoHinh) -> None:
    """H9: ghim. Moi luat cua truong van ap cho o ghim (bo ``pins_absolute``, formulation 06/12):
    ghim pha luat thi vo nghiem, ``cli._explain_unsat`` neu cach go. Ghim mon da dat = hoc cai thien (HI)."""
    for item in m.scenario.get("locked", []):
        c, i = item["course_code"], m.index[item["semester_code"]]
        if m.fails.get(c) == i:
            m.pins[c] = i  # ky khoa van giu lan rot da ghim
            continue  # ghim dung ky gia dinh rot: lan hoc do la lan rot, da tinh o HA
        if (c, i) in m.x:
            m.model.add(m.x[c, i] == 1)
            m.pins[c] = i
        else:
            m.model.add_bool_or([])  # ghim mon khong xep duoc (khong thuoc chuong trinh): khong the thoa


def _yeu_cau_han(m: _MoHinh) -> None:
    """H10: xong moi mon truoc han ``graduate_by``."""
    if m.scenario.get("graduate_by"):
        deadline = m.index[m.scenario["graduate_by"]]
        for (c, i), var in m.attempts().items():
            if i > deadline:
                m.model.add(var == 0)


def _yeu_cau_nghi_khoa_ky(m: _MoHinh) -> None:
    """HS: ky nghi de trong. HF: ky khoa chi giu mon ghim."""
    skipped = {m.index[s] for s in m.scenario.get("skip_semesters", []) if s in m.index}
    frozen = {m.index[s] for s in m.scenario.get("frozen_semesters", []) if s in m.index}
    for (c, i), var in m.attempts().items():
        if i in skipped or (i in frozen and m.pins.get(c) != i):
            m.model.add(var == 0)


def _yeu_cau_ky_he(m: _MoHinh) -> None:
    """H14: ky he chi co mon khi sinh vien chon hoc ky he do (thuc tap luon duoc)."""
    for (c, i), var in m.attempts().items():
        if i in m.summer and not summer_allowed(m.fixture, m.scenario, c, m.semesters[i - 1]):
            m.model.add(var == 0)


# ============================ Tang CHIEN LUOC (R_p) ============================

def _chien_luoc_p1_mot_lan(m: _MoHinh) -> None:
    """P1 (code H1): moi mon trong C_o xep nhieu nhat mot ky. P4 nam o cach dung C_open (_tap_hop_va_bien)."""
    for c in m.open_courses:
        m.model.add(m.taken[c] <= 1)


# ============================ Muc tieu (chien luoc: thu tu ⪯) ============================

def _muc_tieu(m: _MoHinh, previous_plan: dict[str, str] | None) -> dict[str, tuple[Any, int]]:
    """Cac muc mem: {ma: (bieu thuc, can tren)}. Tao bien phu dung trinh tu cu."""
    model, x, credits, sems, summer = m.model, m.x, m.credits, m.sems, m.summer
    fixture, scenario, semesters, n = m.fixture, m.scenario, m.semesters, m.n
    # S11 (code): ky chinh (tru ky cuoi) thieu so voi muc chung 11 TC.
    base_min = base_credit_limits(fixture)[0]
    deficits = []
    for i, flag in m.used_after.items():
        if i in summer:
            continue
        short = model.new_int_var(0, base_min, f"deficit_{i}")
        model.add(short >= base_min - m.load[i]).only_enforce_if(flag)
        deficits.append(short)

    # SM (10/12, report: phan vuot cua S11): TC vuot muc toi da tham khao cua truong (25 ky chinh, 12 ky he).
    school_excess = []
    for i in sems:
        ex = model.new_int_var(0, m.caps[i], f"school_excess_{i}")
        model.add(ex >= m.load[i] - school_credit_limit(fixture, semesters[i - 1]))
        school_excess.append(ex)

    # S8: ky chinh lech khoi khoang dep 15-18 TC; ky cuoi khong tinh phan thieu.
    band = preferred_load(fixture, scenario)
    deviation = []
    if band:
        lo_pref, hi_pref = band
        for i in sems:
            if i in summer:
                continue
            over = model.new_int_var(0, m.caps[i], f"over_{i}")
            model.add(over >= m.load[i] - hi_pref)
            deviation.append(over)
            if i in m.used_after:
                under = model.new_int_var(0, lo_pref, f"under_{i}")
                model.add(under >= lo_pref - m.load[i]).only_enforce_if(m.used_after[i])
                deviation.append(under)
    # S10 (code): TC hoc o ky he (tru thuc tap). S7: ky he co hoc lech khoi khoang dep.
    internships = summer_courses(fixture)
    summer_load = sum(credits[c] * var for (c, i), var in x.items() if i in summer and c not in internships)
    s_lo, s_hi = summer_preferred_load(fixture)
    summer_dev = []
    regular = [c for c in m.planned if c not in internships]
    for i in sorted(summer):
        s_load = sum(credits[c] * x[c, i] for c in regular)
        studied = model.new_bool_var(f"summer_used_{i}")
        for c in regular:
            model.add_implication(x[c, i], studied)
        model.add(sum(x[c, i] for c in regular) >= studied)
        s_over = model.new_int_var(0, m.caps[i], f"s_over_{i}")
        s_under = model.new_int_var(0, s_lo, f"s_under_{i}")
        model.add(s_over >= s_load - s_hi)
        model.add(s_under >= s_lo * studied - s_load)
        summer_dev += [s_over, s_under]
    # S9: TC mon cap 3+ va do an (khong phai thuc tap) xep vao ky he: he uu tien mon chung, co so.
    summer_specialized_load = sum(credits[c] * var for (c, i), var in x.items()
                                  if i in summer and summer_specialized(fixture, c))

    # S1 (code): ky cuoi co mon (ra truong som). S5: ky nang nhat. S2: tong TC. S4: mon muon hoc.
    last = model.new_int_var(0, n, "last")
    for i in sems:
        model.add(last >= i * m.used[i])
    total_credits = sum(credits[c] * m.taken[c] for c in m.open_courses)
    max_cap = max(m.caps.values(), default=0)
    max_load = model.new_int_var(0, max_cap, "max_load")
    for i in sems:
        model.add(max_load >= m.load[i])
    wanted = [c for c in m.prefs["wanted_courses"] if c not in m.passed]
    # S1 formulation (code "ST"): lech so TC sinh vien muon o tung ky.
    target_dev = []
    for i, want in m.targets.items():
        d = model.new_int_var(0, max(want, max_cap) + 2, f"target_dev_{i}")
        model.add(d >= m.load[i] - want)
        model.add(d >= want - m.load[i])
        target_dev.append(d)
    # OH (code): xep vao loai ky ma mon chua tung mo (lich su mo lop la mem).
    off_history = []
    if offering_soft(fixture):
        for (c, i), var in x.items():
            terms_ok = offered_terms(fixture, c)
            if (terms_ok is not None and semesters[i - 1][-1] not in terms_ok and m.pins.get(c) != i
                    and (c, semesters[i - 1]) not in offered_pairs(scenario)):
                off_history.append(var)
    # S12: mon con mo co ky ke hoach giang day nam trong lo trinh nhung khong xep dung ky do.
    # Ky ke hoach da qua thi khong tinh (khong phat sinh vien hoc tre hay hoc som hon).
    plan_targets = [(c, m.index[t]) for c, t in teaching_plan_targets(fixture).items() if c in m.taken and t in m.index]
    # S3: mon doi ky so voi ban truoc.
    prev = [(c, m.index[s]) for c, s in (previous_plan or {}).items() if s in m.index]
    return {
        "ST": (sum(target_dev), sum(max(w, max_cap) + 2 for w in m.targets.values())),
        "OH": (sum(off_history), len(off_history)),
        "S1": (last, n),
        "S6": (sum(m.kn_terms), len(m.kn_terms)),
        "S4": (sum(1 - m.done(c) for c in wanted), len(wanted)),
        "S2": (total_credits, sum(credits[c] for c in m.open_courses)),
        "S5": (max_load, max_cap),
        "S3": (sum((1 - x[c, i]) if (c, i) in x else 1 for c, i in prev), len(prev)),
        "S7": (sum(summer_dev), n * (max_cap + s_lo)),
        "S10": (summer_load, sum(credits[c] for c in m.planned)),
        "S9": (summer_specialized_load, sum(credits[c] for c in m.planned)),
        "S8": (sum(deviation), n * (max_cap + (band[0] if band else 0))),
        "S11": (sum(deficits), n * base_min),
        "SM": (sum(school_excess), sum(m.caps.values())),
        "S12": (sum(1 - x[c, i] for c, i in plan_targets), len(plan_targets)),
    }


def _chang_muc_tieu(m: _MoHinh, terms: dict[str, tuple[Any, int]]) -> list[Any]:
    """Gop cac muc thanh tong co trong so theo thu tu tu dien: trong so muc k = tich (ub_j + 1) cua cac
    muc thap hon. 07/12: tich co the vuot int64 (MODEL_INVALID, truoc day hien thanh TIMEOUT); khi do chia
    nhieu chang, giai chang muc cao truoc. Tra ve cac chang, muc cao nhat truoc."""
    stages, objective, weight = [], 0, 1
    for name in reversed(preference_order(m.fixture, m.scenario)):
        expr, ub = terms[name]
        if weight * (ub + 1) > OBJECTIVE_LIMIT and weight > 1:
            stages.append(objective)
            objective, weight = 0, 1
        objective += weight * expr
        weight *= ub + 1
    stages.append(objective)
    stages.reverse()
    return stages


# ============================ Dung mo hinh va giai ============================

def _dung_mo_hinh(fixture: dict[str, Any], scenario: dict[str, Any],
                  previous_plan: dict[str, str] | None) -> tuple[_MoHinh, list[Any]]:
    """Goi cac tang theo DUNG trinh tu truoc 10/12 (giu nguyen mo hinh gui vao CP-SAT)."""
    m = _tap_hop_va_bien(fixture, scenario)
    _chien_luoc_p1_mot_lan(m)      # P1 / H1
    _yeu_cau_hoc_cai_thien(m)      # HI
    _ho_so_gia_dinh_rot(m)         # HA
    _yeu_cau_ghim(m)               # H9
    _quy_dinh_nhom(m)              # H2, H3, H13
    _quy_dinh_quan_he(m)           # H4, H5 (+ bien S6)
    _quy_dinh_mo_mon(m)            # H8 du lieu
    _ngoai_sinh_khong_mo(m)        # H8 kich ban
    _yeu_cau_han(m)                # H10
    _yeu_cau_nghi_khoa_ky(m)       # HS, HF
    _tai_va_tin_chi_tich_luy(m)    # bieu thuc dan xuat
    _quy_dinh_cap_do(m)            # H11
    _yeu_cau_ky_he(m)              # H14
    _quy_dinh_moc_tin_chi(m)       # H12
    _quy_dinh_tai_ky(m)            # H7 + HM
    stages = _chang_muc_tieu(m, _muc_tieu(m, previous_plan))
    return m, stages


def _giai(m: _MoHinh, stages: list[Any], previous_plan: dict[str, str] | None, time_limit: float,
          linearization_level: int | None) -> dict[str, Any]:
    """Giai tung chang; chot gia tri chang truoc roi toi uu chang sau (van thu tu tu dien)."""
    model = m.model
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1  # mot luong de so sanh cong bang va lap lai duoc
    if linearization_level is not None:
        solver.parameters.linearization_level = linearization_level
    started = time.monotonic()
    best, proven = None, True
    for k, stage in enumerate(stages):
        model.minimize(stage)
        solver.parameters.max_time_in_seconds = max(1.0, time_limit - (time.monotonic() - started)) if k else time_limit
        code = solver.solve(model)
        if code == cp_model.INFEASIBLE and best is None:
            return make_result(m.fixture, m.scenario, "cp-sat", "UNSAT", None, previous_plan)
        if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            if best is None:
                return make_result(m.fixture, m.scenario, "cp-sat", "TIMEOUT", None, previous_plan)
            proven = False
            break
        best = [(c, i) for (c, i), var in m.x.items() if solver.value(var)]
        proven = proven and code == cp_model.OPTIMAL
        if k + 1 < len(stages):
            model.add(stage <= int(solver.objective_value))
            model.clear_hints()
            for var in m.x.values():
                model.add_hint(var, solver.value(var))
    status = "OPTIMAL" if proven else "SAT_NOT_PROVEN_OPTIMAL"
    return make_result(m.fixture, m.scenario, "cp-sat", status, best, previous_plan, attempts=sorted(m.fails.items()))


def solve_cpsat(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    previous_plan: dict[str, str] | None = None,
    time_limit: float = 30.0,
    linearization_level: int | None = None,
) -> dict[str, Any]:
    """Vao: CTDT + ho so (``fixture``), kich ban what-if (``scenario``). Ra: lo trinh (``make_result``).

    ``linearization_level=0`` tat noi long tuyen tinh (chi dung de chan doan).
    """
    fixture = normalize(fixture)
    validate_input(fixture, scenario)
    m, stages = _dung_mo_hinh(fixture, scenario, previous_plan)
    return _giai(m, stages, previous_plan, time_limit, linearization_level)
