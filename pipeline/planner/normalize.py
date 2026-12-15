"""Chuan hoa fixture TRUOC khi giai. Chi doi hinh dang du lieu, khong chua luat.

Ca hai bo giai, validator va bao cao deu goi ``normalize`` (idempotent), nen ca
ba cung nhin mot du lieu. Cac buoc:

1. Mon "dieu kien" (``conditions``, vd ENG_GC, SA4001) bi bo khoi chuong trinh:
   khong phai lop hoc, khong xep vao ky.
2. Khoi con theo chuyen nganh (co ``parent``): neu sinh vien chon chuyen nganh
   (``student.target_specialization``), danh sach mon cua khoi goc thu lai con
   danh sach cua khoi con do (H15). Khong chon thi bo cac khoi con.
3. Khoi tu chon tu do (``pool_scope = "any"``, H13) doi thanh cac o trong
   ``FREE_k`` bat buoc, moi o 1 TC, khong co tien quyet; hien thanh mot o (``merge_free_units``).
   Tru truoc phan hoc vuot cac nhom tu chon (mon trong chuong trinh), roi moi
   tru mon da dat ngoai chuong trinh (thu tu cua file tien do myBK).
4. Ghi ``_total_credits`` = tong TC chuong trinh (bat buoc + nguong cac khoi
   goc), dung cho nguong mon tot nghiep (QD 285 Dieu 15.5).
"""

from __future__ import annotations

import copy
from typing import Any

from planner.facts import FixtureError


def free_units(k: int, credits: int) -> list[str]:
    """Free-elective credits left in group ``k`` as 1-credit units: any chosen course subtracts exactly.

    The solvers keep the units in one term (``_free_split`` lifts that when no plan exists otherwise)
    and :func:`merge_free_units` shows them as one slot. Names are padded so name order = unit order.
    """
    return [f"FREE_{k}_{j:02d}" for j in range(1, credits + 1)]


def merge_free_units(courses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One term's course rows with the units of each free group merged into one slot row."""
    out: list[dict[str, Any]] = []
    slots: dict[str, dict[str, Any]] = {}
    for row in courses:
        if not row["code"].startswith("FREE_"):
            out.append(row)
            continue
        code = row["code"].rsplit("_", 1)[0]
        if code in slots:
            slots[code]["credits"] += row["credits"]
        else:
            slots[code] = {**row, "code": code}
            out.append(slots[code])
    return out


def take_free_choices(fx: dict[str, Any], completed: set[str]) -> list[str]:
    """Courses the student chose for the free slot (``student.free_choices``), any course of the catalogue.

    A curriculum elective chosen this way leaves its own group: it counts as a free elective. A
    required, passed or 0-credit course cannot fill the slot and is ignored.
    """
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    required = {c for g in fx["course_groups"] if g["kind"] == "required" for c in g["members"]}
    chosen = sorted({c for c in fx["student"].get("free_choices") or []
                     if credits.get(c) and c not in required and c not in completed
                     and c not in (fx.get("conditions") or [])})
    for g in fx["course_groups"]:
        g["members"] = [c for c in g["members"] if c not in chosen]
    return chosen


def elective_surplus(fixture: dict[str, Any], done: set[str]) -> int:
    """Credits of ``done`` (passed or planned) beyond the needs of their elective groups that still reduce
    the free slot. The surplus of passed courses, which ``normalize`` has deducted already, is left out."""
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    total = sum(max(0, sum(credits[c] for c in g["members"] if c in done) - g["required_credits"])
                for g in fixture["course_groups"]
                if g["kind"] == "elective" and g.get("pool_scope", "listed") == "listed" and g["required_credits"]
                and not g.get("parent") and not g.get("specialization"))
    return total - fixture.get("_free_passed_excess", 0)


def normalize(fixture: dict[str, Any]) -> dict[str, Any]:
    if fixture.get("_normalized"):
        return fixture
    fx = copy.deepcopy(fixture)
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    groups = fx["course_groups"]
    for g in groups:
        g.setdefault("pool_scope", "listed")
        if g["pool_scope"] not in ("listed", "any"):
            raise FixtureError(f"pool_scope khong ho tro: {g['pool_scope']}")

    # 0. Khoi sinh vien tu chon cho mon (T46, 22/11, nguoi duyet: hoan toan ton trong lua chon cua sinh vien):
    #    ``student.block_overrides`` = {ma mon: ten khoi}. Mon bi bo khoi moi khoi cu; vao khoi ``listed`` thi
    #    thanh thanh vien khoi do; vao khoi ``any`` (tu chon tu do) thi tin chi tinh vao tu chon tu do.
    by_group = {g["name"]: g for g in groups}
    overrides = {code: name for code, name in (fx["student"].get("block_overrides") or {}).items()
                 if name in by_group and code in credits}
    for code, name in overrides.items():
        for g in groups:
            g["members"] = [c for c in g["members"] if c != code]
        if by_group[name]["pool_scope"] == "listed":
            by_group[name]["members"].append(code)
    to_listed = {c for c, n in overrides.items() if by_group[n]["pool_scope"] == "listed"}
    to_free = {c for c, n in overrides.items() if by_group[n]["pool_scope"] == "any"}
    # Mon ngoai CTDT vao khoi listed: bo giai chi xet mon trong ``curriculum_courses`` nen them vao do.
    listed_curriculum = {cc["course_code"] for cc in fx["curriculum_courses"]}
    for code in sorted(to_listed - listed_curriculum):
        fx["curriculum_courses"].append({"course_code": code, "recommended_year": None, "recommended_term": None})

    # 1. Mon dieu kien.
    conditions = set(fx.get("conditions", []))
    if conditions:
        fx["curriculum_courses"] = [cc for cc in fx["curriculum_courses"] if cc["course_code"] not in conditions]
        for g in groups:
            g["members"] = [c for c in g["members"] if c not in conditions]
        fx["course_relations"] = [r for r in fx["course_relations"]
                                  if r["course_code"] not in conditions and r["related_course_code"] not in conditions]
        fx["student"]["student_courses"] = [sc for sc in fx["student"]["student_courses"]
                                            if sc["course_code"] not in conditions]

    # 2. Chuyen nganh.
    target = fx["student"].get("target_specialization")
    children = [g for g in groups if g.get("parent")]
    if target is not None:
        chosen = [g for g in children if g.get("specialization") == target]
        if not chosen:
            raise FixtureError(f"khong co khoi con cho chuyen nganh '{target}'")
        by_name = {g["name"]: g for g in groups}
        for child in chosen:
            parent = by_name.get(child["parent"])
            if parent is None:
                raise FixtureError(f"khoi con '{child['name']}' tro toi khoi goc khong ton tai")
            keep = set(child["members"])
            parent["members"] = [c for c in parent["members"] if c in keep]
            parent["name"] = f"{parent['name']} [{target}]"
    groups = [g for g in groups if not g.get("parent")]

    # 4 (tinh truoc khi doi khoi tu do). Tong TC chuong trinh.
    total = 0
    for g in groups:
        if g["kind"] == "required":
            total += sum(credits[c] for c in g["members"])
        else:
            total += g["required_credits"] or 0

    # 3. Tu chon tu do -> o trong. Thu tu tinh tin chi theo file tien do myBK:
    #    bat buoc > tu chon > tu chon tu do; khi xet tu chon tu do thi mon TRONG
    #    chuong trinh (phan hoc vuot nhom tu chon) truoc, mon NGOAI chuong trinh sau.
    in_curriculum = {cc["course_code"] for cc in fx["curriculum_courses"]}
    #    Mon dang hoc gia dinh dau (``_assumed_pass``, cli.run ghi theo kich ban) tinh nhu da dat (22/11:
    #    truoc day mon ngoai CTDT dang hoc khong duoc tru, lo trinh xep du mot o tu chon tu do).
    completed = {sc["course_code"] for sc in fx["student"]["student_courses"] if sc["status"] == "completed"}
    completed |= set(fx["student"].get("_assumed_pass") or [])
    excess = 0
    for g in groups:
        if g["kind"] == "elective" and g["pool_scope"] == "listed" and g["required_credits"]:
            got = sum(credits[c] for c in g["members"] if c in completed)
            excess += max(0, got - g["required_credits"])
    outside = sum(credits.get(c, 0) for c in completed if c not in in_curriculum or c in to_free)
    #    Giai doan 12 (T62, 23/11): mon NGOAI chuong trinh sinh vien go ma vao o tu chon tu do
    #    (``student.free_choices``, backend ghim kem). Tru vao o trong sau mon da dat; mon nay thanh khoi
    #    bat buoc rieng de bo giai xep dung cho ghim.
    planned_free = take_free_choices(fx, completed)
    planned_credits = sum(credits[c] for c in planned_free)
    out_groups = []
    for k, g in enumerate(groups, start=1):
        if g["pool_scope"] != "any":
            out_groups.append(g)
            continue
        need = g["required_credits"] or 0
        used_excess = min(excess, need)
        excess -= used_excess
        used_outside = min(outside, need - used_excess)
        outside -= used_outside
        used_planned = min(planned_credits, need - used_excess - used_outside)
        planned_credits -= used_planned
        # Slot size before the student's choices, and passed surplus already deducted (count it once).
        fx["_free_need"] = fx.get("_free_need", 0) + need - used_excess - used_outside
        fx["_free_passed_excess"] = fx.get("_free_passed_excess", 0) + used_excess
        left = max(0, need - used_excess - used_outside - used_planned)
        slots = free_units(k, left)
        for code in slots:
            fx["courses"].append({"code": code, "name": f"O tu chon tu do ({g['name']})", "credits": 1})
            fx["curriculum_courses"].append({"course_code": code, "recommended_year": None,
                                             "recommended_term": None})
        out_groups.append({"name": f"{g['name']} (o trong)", "kind": "required", "required_count": None,
                           "required_credits": None, "pool_scope": "listed", "members": slots,
                           "_free_slots": True})
        fx.setdefault("_free_outside_credits", 0)
        fx["_free_outside_credits"] += used_outside
    if planned_free:
        for code in (c for c in planned_free if c not in in_curriculum):
            fx["curriculum_courses"].append({"course_code": code, "recommended_year": None, "recommended_term": None})
        out_groups.append({"name": "Tu chon tu do ban chon", "kind": "required", "required_count": None,
                           "required_credits": None, "pool_scope": "listed", "members": planned_free,
                           "_free_chosen": True})
    fx["course_groups"] = out_groups
    fx["_total_credits"] = total
    fx["_normalized"] = True
    return fx
