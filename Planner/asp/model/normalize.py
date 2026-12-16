"""Chuan hoa fixture TRUOC khi giai. Chi doi hinh dang du lieu, khong chua luat.

Ca hai bo giai, validator va bao cao deu goi ``normalize`` (idempotent), nen ca
ba cung nhin mot du lieu. Cac buoc:

1. Mon "dieu kien" (``conditions``, vd ENG_GC, SA4001) bi bo khoi chuong trinh:
   khong phai lop hoc, khong xep vao ky.
2. Khoi con theo chuyen nganh (co ``parent``): neu sinh vien chon chuyen nganh
   (``student.target_specialization``), danh sach mon cua khoi goc thu lai con
   danh sach cua khoi con do (H15). Khong chon thi bo cac khoi con.
3. Khoi tu chon tu do (``pool_scope = "any"``, H13) gom cac don vi 1 TC ``FREE_k_jj`` (giao dien gop lai
   thanh mot o) va cac ung vien ``_candidates``: mon du cua khoi khac va mon ngoai chuong trinh, chi khi
   sinh vien da dat hoac yeu cau. Moi mon chi lap mot khoi; phan bo nguyen mon o ``allocation.py``.
   Surplus of a group goes to the groups it names: ``surplus_transferable`` (default true) and
   ``surplus_to`` (group names; default every free-elective block).
   Neu khong co khoi tu do ma van co mon khong thuoc khoi nao, tao khoi 0 TC de mon do van ghim duoc.
4. Ghi ``_total_credits`` = tong TC chuong trinh (bat buoc + nguong cac khoi
   goc), dung cho nguong mon tot nghiep (QD 285 Dieu 15.5).
"""

from __future__ import annotations

import copy
from typing import Any

from Planner.asp.model.facts import FixtureError, requested_courses
from Planner.common import free_units, take_free_choices


def block_label(group: dict[str, Any]) -> str:
    """Name of a group as the student knows it."""
    return group["name"].replace(" (o trong)", "")


def surplus_destinations(groups: list[dict[str, Any]], group: dict[str, Any]) -> list[dict[str, Any]]:
    """The groups that accept the surplus courses of elective ``group``."""
    if group["kind"] != "elective" or group.get("pool_scope") == "any" or group.get("parent") \
            or not group.get("surplus_transferable", True):
        return []
    names = group.get("surplus_to")
    if names is None:
        return [g for g in groups if g.get("pool_scope") == "any"]
    by_name = {g["name"]: g for g in groups}
    for name in names:
        if name not in by_name or by_name[name]["kind"] != "elective" or name == group["name"]:
            raise FixtureError(f"surplus_to of group '{group['name']}': '{name}' is not another elective group")
    return [by_name[name] for name in names]


def normalize(fixture: dict[str, Any], scenario: dict[str, Any] | None = None) -> dict[str, Any]:
    if fixture.get("_normalized"):
        return fixture
    fx = copy.deepcopy(fixture)
    if scenario is not None:
        # An assumed pass is history for allocation too, not only for the validated final record.
        # Keep this at the common boundary so direct solvers, CLI and evaluators see the same state.
        results = scenario.get("in_progress_results") or {}
        fx["student"]["_assumed_pass"] = sorted(
            sc["course_code"] for sc in fx["student"]["student_courses"]
            if sc["status"] == "in-progress" and results.get(sc["course_code"]) == "pass"
        )
    credits = {c["code"]: c["credits"] for c in fx["courses"]}
    # "prior" (hoc truoc) is an obsolete name of a prerequisite (decision of 28/11/2026).
    for rel in fx["course_relations"]:
        if rel["type"] == "prior":
            rel["type"] = "prerequisite"
    groups = fx["course_groups"]
    for g in groups:
        g.setdefault("pool_scope", "listed")
        if g["pool_scope"] not in ("listed", "any"):
            raise FixtureError(f"pool_scope khong ho tro: {g['pool_scope']}")
        # This solver has no course counts: a group that gives only a count sets no requirement.
        # A specialization's own block keeps None, which the report reads as "no credit minimum".
        if (g["kind"] == "elective" and not g.get("parent") and g["required_credits"] is None
                and g.get("required_count") is not None):
            g["required_credits"] = 0

    # 0. Khoi sinh vien tu chon cho mon (T46, 22/11, nguoi duyet: hoan toan ton trong lua chon cua sinh vien):
    #    ``student.block_overrides`` = {ma mon: ten khoi}. Mon bi bo khoi moi khoi cu; vao khoi ``listed`` thi
    #    thanh thanh vien khoi do; vao khoi ``any`` (tu chon tu do) thi tin chi tinh vao tu chon tu do.
    by_group = {g["name"]: g for g in groups}
    overrides = {code: name for code, name in (fx["student"].get("block_overrides") or {}).items()
                 if name in by_group and code in credits}
    # An ineligible choice is respected too; ``_overrides`` lets the report warn about it.
    fx["_overrides"] = []
    for code, name in overrides.items():
        source = next((g for g in groups if code in g["members"] and not g.get("parent")), None)
        if source is None:
            eligible = by_group[name]["pool_scope"] == "any"
        else:
            eligible = source["name"] == name or any(g["name"] == name for g in surplus_destinations(groups, source))
        fx["_overrides"].append({"course": code, "from": source["name"] if source else None, "to": name,
                                 "eligible": eligible})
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

    # 1. Mon dieu kien. A course of 0 credits is a condition too (external requirement, never
    #    planned; decision of 2026-11-28), whether or not the input lists it in ``conditions``.
    zero = {cc["course_code"] for cc in fx["curriculum_courses"] if credits.get(cc["course_code"]) == 0}
    conditions = set(fx.get("conditions", [])) | zero
    if zero - set(fx.get("conditions", [])):
        fx["conditions"] = sorted(conditions)
    # Trang thai mon dieu kien truoc khi bo: bao cao dung xet dieu kien tot nghiep.
    fx["_condition_statuses"] = {sc["course_code"]: sc["status"] for sc in fx["student"]["student_courses"]
                                 if sc["course_code"] in conditions}
    if conditions:
        fx["curriculum_courses"] = [cc for cc in fx["curriculum_courses"] if cc["course_code"] not in conditions]
        for g in groups:
            g["members"] = [c for c in g["members"] if c not in conditions]
        fx["course_relations"] = [r for r in fx["course_relations"]
                                  if r["course_code"] not in conditions and r["related_course_code"] not in conditions]
        fx["student"]["student_courses"] = [sc for sc in fx["student"]["student_courses"]
                                            if sc["course_code"] not in conditions]

    destinations = {id(g): surplus_destinations(groups, g) for g in groups}  # before parents are renamed

    # 2. Chuyen nganh.
    target = fx["student"].get("target_specialization")
    children = [g for g in groups if g.get("parent")]
    refined_names = {g["parent"] for g in children}
    specialization_only = {c for g in groups if g.get("parent") or g["name"] in refined_names
                           for c in g["members"]}
    # Khoi con theo chuyen nganh truoc khi gop: adapter va bao cao dung xet chuyen nganh.
    fx["_specializations"] = [
        {"code": g.get("specialization"), "name": g["name"], "members": list(g["members"]),
         "required_credits": g.get("required_credits")}
        for g in children if g.get("specialization")
    ]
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

    # Free allocation (H13): whole courses only, never credits subtracted from the requirement: 4
    # courses of 4 credits (16 TC) are not 15 TC for their own group plus 1 TC free.
    in_curriculum = {cc["course_code"] for cc in fx["curriculum_courses"]}
    completed = {sc["course_code"] for sc in fx["student"]["student_courses"] if sc["status"] == "completed"}
    completed |= set(fx["student"].get("_assumed_pass") or [])
    # Courses the student chose for the free slot (T62): they must be planned and count like any other
    # free elective. One assumed failed need not be retaken: other free credits can replace it.
    choices = take_free_choices(fx, completed)
    failed = {i["course_code"] for i in (scenario or {}).get("assumed_fail") or []}
    planned_free = [c for c in choices if c not in failed]
    # Surplus: each destination receives the members of the groups that name it.
    incoming: dict[int, list[str]] = {id(g): [] for g in groups}
    for g in groups:
        for destination in destinations[id(g)]:
            incoming[id(destination)] += g["members"]
    grouped = {c for g in groups for c in g["members"]}
    outside_candidates = [
        c["code"] for c in fx["courses"]
        # A 0-credit course is never a planning candidate (condition rule above), in the
        # curriculum or not.
        if c["credits"] > 0 and c["code"] not in choices and c["code"] not in conditions
        and c["code"] not in grouped and c["code"] not in to_listed
        and (c["code"] not in in_curriculum or c["code"] in to_free
             or not any(g["pool_scope"] == "any" for g in groups))
        # Deselecting a specialization must not turn its other courses into free
        # electives. An explicit student override still wins.
        and (c["code"] not in specialization_only or c["code"] in to_free)
    ]
    # Only courses the student passed or asked for take credits off the free slot: the solver's own
    # picks never stand in for it.
    own = completed | requested_courses(fx, scenario or {}) | to_free | set(choices)
    out_groups = []
    for k, g in enumerate(groups, start=1):
        if g["pool_scope"] != "any":
            if incoming[id(g)]:
                g["_candidates"] = list(dict.fromkeys(incoming[id(g)]))
            out_groups.append(g)
            continue
        need = g["required_credits"] or 0
        slots = free_units(k, need)
        for code in slots:
            fx["courses"].append({"code": code, "name": f"O tu chon tu do ({g['name']})", "credits": 1})
            fx["curriculum_courses"].append({"course_code": code, "recommended_year": None,
                                             "recommended_term": None})
        candidates = dict.fromkeys([*incoming[id(g)], *outside_candidates, *choices])
        out_groups.append({"name": f"{g['name']} (o trong)", "kind": "elective",
                           "required_credits": need, "pool_scope": "listed", "members": slots,
                           "_free_slots": True, "_candidates": [c for c in candidates if c in own]})
    if not any(g["pool_scope"] == "any" for g in groups) and (outside_candidates or choices):
        # No free block: a catalogue course without a group counts nowhere. It can still be pinned.
        out_groups.append({"name": "Tu chon tu do (o trong)", "kind": "elective",
                           "required_credits": 0, "pool_scope": "listed", "members": [],
                           "_free_slots": True, "_candidates": [*outside_candidates, *choices]})
    for code in (c for c in choices if c not in in_curriculum):
        fx["curriculum_courses"].append({"course_code": code, "recommended_year": None, "recommended_term": None})
    if planned_free:
        # ``_choices``: every member must be planned; its credits count through the free block.
        out_groups.append({"name": "Tu chon tu do ban chon", "kind": "required", "_choices": True,
                           "required_credits": None, "pool_scope": "listed", "members": planned_free})
    fx["course_groups"] = out_groups
    fx["_total_credits"] = total
    fx["_normalized"] = True
    return fx
