"""Bon luat cua CP-SAT cho khop report (16/12/2026), dap an XEP TAY tren de bai nho.

Giai thich tung luat va cach chay: pipeline/docs/CPSAT-THAY-DOI-2026-12-16.md.
Ky hien tai la 252; cac ky se xep: 261, 262, 263 (he), 271, 272. Moi mon 3 TC tru khi ghi khac.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.validate import validate_plan  # noqa: E402
from planner.model.result import plan_map  # noqa: E402
from planner.solvers.cpsat import solve_cpsat  # noqa: E402


def de_bai(required, relations=(), groups=(), passed=(), failed=(), **them):
    codes = list(dict.fromkeys([*required, *(c for g in groups for c in g["members"])]))
    fx = {
        "curriculum": {"code": "T", "cohort": 2023, "min_semester_credits": 0, "max_semester_credits": 25},
        "courses": [{"code": c, "name": c, "credits": 3} for c in codes],
        "curriculum_courses": [{"course_code": c, "recommended_year": None, "recommended_term": None} for c in codes],
        "course_relations": [{"course_code": c, "related_course_code": r, "type": t} for c, r, t in relations],
        "course_groups": [{"name": "BB", "kind": "required", "required_count": None, "required_credits": None,
                           "members": list(required)}, *groups],
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "semesters": ["251", "252", "261", "262", "263", "271", "272"],
        "student": {"current_semester": "252",
                    "student_courses": [{"course_code": c, "status": s} for s, cs in (("completed", passed), ("failed", failed))
                                        for c in cs]},
        "scenarios": [],
    }
    return {**fx, **them}


def khoi(name, members, credits, **them):
    return {"name": name, "kind": "elective", "required_count": None, "required_credits": credits,
            "members": list(members), **them}


def giai(fx, kiem=True, **scenario):
    sc = {"id": "t", "in_progress_results": {}, **scenario}
    r = solve_cpsat(fx, sc, None, 20.0)
    if r["semesters"] and kiem:
        assert validate_plan(fx, sc, r["semesters"]) == []
    return r


def o(course, semester):
    return {"course_code": course, "semester_code": semester}


# --- 1. Lan gia dinh rot cung phai theo luat ---------------------------------------------------

def test_khong_the_rot_mon_chua_du_tien_quyet():
    # B can A. Rot B o 261 nghia la da hoc B o 261, nhung A chua dat truoc 261: vo nghiem.
    fx = de_bai(["A", "B"], [("B", "A", "prerequisite")])
    assert giai(fx, assumed_fail=[o("B", "261")])["status"] == "UNSAT"


def test_rot_hop_le_thi_hoc_lai_sau():
    # A 261, rot B o 262, hoc lai B som nhat 271 (263 la ky he, khong bat).
    fx = de_bai(["A", "B"], [("B", "A", "prerequisite")])
    r = giai(fx, assumed_fail=[o("B", "262")])
    assert r["status"] == "OPTIMAL" and plan_map(r) == {"A": "261", "B": "271"}


def test_khong_the_rot_o_ky_khong_mo_hoac_ky_nghi():
    fx = de_bai(["A"])
    assert giai(fx, assumed_fail=[o("A", "261")], not_offered=[o("A", "261")])["status"] == "UNSAT"
    assert giai(fx, assumed_fail=[o("A", "261")], skip_semesters=["261"])["status"] == "UNSAT"
    assert giai(fx, assumed_fail=[o("A", "263")])["status"] == "UNSAT"  # ky he chua bat


def test_ky_khoa_giu_lan_rot_da_ghim():
    fx = de_bai(["A"])
    kich_ban = {"assumed_fail": [o("A", "261")], "frozen_semesters": ["261"]}
    assert giai(fx, **kich_ban)["status"] == "UNSAT"
    # kiem=False: validator cua nhanh chua biet ghim o ky gia dinh rot la lan rot (bao "khong nam o ky da khoa").
    r = giai(fx, kiem=False, locked=[o("A", "261")], **kich_ban)
    assert r["status"] == "OPTIMAL" and plan_map(r) == {"A": "262"}


def test_lan_rot_mon_tot_nghiep_can_du_moc():
    # Tong 12 TC, moc thuc tap 75 % = 9 TC (khong tinh T): A, B, C phai xong truoc hoac cung ky voi lan rot.
    # Tran 6 TC o 261: lan rot chiem 3, chi con cho cho mot mon, thieu moc. Tran 12 TC: vua du.
    fx = de_bai(["A", "B", "C", "T"], graduation_courses={"internship": "T"},
                rules={"graduation_thresholds": {"internship": 0.75}})
    assert giai(fx, assumed_fail=[o("T", "261")], max_credits=6)["status"] == "UNSAT"
    r = giai(fx, assumed_fail=[o("T", "261")], max_credits=12)
    assert r["status"] == "OPTIMAL" and plan_map(r) == {"A": "261", "B": "261", "C": "261", "T": "262"}


# --- 2. Hoc cai thien mon da dat cung phai theo luat ---------------------------------------------

def test_hoc_cai_thien_can_mon_song_hanh():
    # B song hanh A. Ky truoc A rot, B dat (hoc cung ky). Cai thien B thi A phai dat truoc hoac hoc cung ky;
    # A chi mo tu 271 nen B som nhat 271.
    fx = de_bai(["A", "B"], [("B", "A", "corequisite")], passed=["B"], failed=["A"])
    khong_mo = [o("A", "261"), o("A", "262")]
    r = giai(fx, improve=["B"], not_offered=khong_mo)
    assert r["status"] == "OPTIMAL" and plan_map(r) == {"A": "271", "B": "271"}
    assert giai(fx, improve=["B"], locked=[o("B", "261")], not_offered=khong_mo)["status"] == "UNSAT"


def test_hoc_cai_thien_mon_tot_nghiep_can_du_moc():
    # Tong 12 TC, moc 75 % = 9 TC khong tinh T. Da dat T, A, B (6 TC ngoai T), C rot: T chi hoc lai duoc khi C xong.
    fx = de_bai(["A", "B", "C", "T"], passed=["A", "B", "T"], failed=["C"],
                graduation_courses={"internship": "T"},
                rules={"graduation_thresholds": {"internship": 0.75}})
    assert giai(fx, improve=["T"], locked=[o("T", "261"), o("C", "262")])["status"] == "UNSAT"
    assert giai(fx, improve=["T"], locked=[o("T", "262"), o("C", "261")])["status"] == "OPTIMAL"


# --- 3. Phan du cua khoi tu chon -----------------------------------------------------------------

def _khoi_va_tu_do(**them):
    return [khoi("K", ["K1", "K2", "K3"], 3, **them),
            khoi("TD", [], 3, pool_scope="any", pool_course_credits=3)]


def test_khoi_khong_cho_chuyen_thi_phan_du_khong_tinh_tu_do():
    # Can 3 TC khoi K + 3 TC tu do. K1, K2 da dat: duoc chuyen thi xong; khong duoc thi con thieu mot o tu do.
    duoc = giai(de_bai([], groups=_khoi_va_tu_do(), passed=["K1", "K2"]))
    assert duoc["status"] == "OPTIMAL" and plan_map(duoc) == {}
    khong = giai(de_bai([], groups=_khoi_va_tu_do(surplus_transferable=False), passed=["K1", "K2"]))
    assert khong["status"] == "OPTIMAL" and list(plan_map(khong)) == ["FREE_3_1"]


def test_khong_tu_them_mon_thua_de_day_tai():
    # Con thieu dung 6 TC. Sinh vien muon 12 TC o 261 (muc mem ST): bo giai van chi xep 6 TC.
    r = giai(de_bai([], groups=_khoi_va_tu_do()), semester_targets={"261": 12})
    assert r["status"] == "OPTIMAL" and sum(s["credits"] for s in r["semesters"]) == 6


def test_mon_sinh_vien_xin_van_duoc_du():
    # Ghim ca ba mon cua khoi K (9 TC, can 6): yeu cau cua sinh vien duoc ton trong, khong them o tu do.
    r = giai(de_bai([], groups=_khoi_va_tu_do()), locked=[o("K1", "261"), o("K2", "261"), o("K3", "261")])
    assert r["status"] == "OPTIMAL" and plan_map(r) == {"K1": "261", "K2": "261", "K3": "261"}


def test_duong_tong_quat_cung_khong_them_mon_thua():
    # Khoi co mon 2 TC va 3 TC thi dung phan bo tung mon. Can 4 TC: {3, 3}, {3, 2} hoac {2, 2}; khong bao gio 3 mon.
    fx = de_bai([], groups=[khoi("K", ["K1", "K2", "K3", "K4"], 4)])
    for c in fx["courses"][2:]:
        c["credits"] = 2
    r = giai(fx, semester_targets={"261": 12})
    assert r["status"] == "OPTIMAL" and len(plan_map(r)) == 2


# --- 4. Quan he hoc truoc ("prior") --------------------------------------------------------------

def test_hoc_truoc_tinh_nhu_tien_quyet():
    fx = de_bai(["A", "B"], [("B", "A", "prior")])
    assert plan_map(giai(fx)) == {"A": "261", "B": "262"}
    assert giai(fx, locked=[o("B", "261")])["status"] == "UNSAT"
