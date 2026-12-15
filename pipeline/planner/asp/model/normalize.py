"""Chuan hoa fixture TRUOC khi giai. Chi doi hinh dang du lieu, khong chua luat.

Ca hai bo giai, validator va bao cao deu goi ``normalize`` (idempotent), nen ca
ba cung nhin mot du lieu. Cac buoc:

1. Mon "dieu kien" (``conditions``, vd ENG_GC, SA4001) bi bo khoi chuong trinh:
   khong phai lop hoc, khong xep vao ky.
2. Khoi con theo chuyen nganh (co ``parent``): neu sinh vien chon chuyen nganh
   (``student.target_specialization``), danh sach mon cua khoi goc thu lai con
   danh sach cua khoi con do (H15). Khong chon thi bo cac khoi con.
3. Khoi tu chon tu do (``pool_scope = "any"``, H13) doi thanh khoi phan bo
   tu chon gom cac o trong ``FREE_k``, moi o 1 TC, khong co
   tien quyet. Mon du cua khoi tu chon goc va mon ngoai chuong trinh (da biet
   trong catalogue) la ung vien cua khoi nay; moi mon chi lap mot khoi.
   Mon da dat van giu nguyen so tin chi yeu cau cho den khi phan bo nguyen mon;
   khong tru roi lai dung chinh mon do mot lan nua.
 Neu khong khai bao khoi tu do nhung con
   mon da biet khong thuoc khoi nao, tao khoi phan bo 0 TC de mon do van duoc
   ghim hoac dung cho muc tai mem.
4. Ghi ``_total_credits`` = tong TC chuong trinh (bat buoc + nguong cac khoi
   goc), dung cho nguong mon tot nghiep (QD 285 Dieu 15.5).
"""

from __future__ import annotations

import copy
from typing import Any

from planner.asp.model.facts import FixtureError
from planner.normalize import free_units, take_free_choices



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

    # Free allocation (H13): preserve complete courses and outside-catalogue courses as candidates.
    # Never estimate historical surplus by credit subtraction: 4 courses of 4 credits (16 TC) do
    # not become 15 TC origin + 1 TC free when all four are needed by the origin group. Allocate
    # whole courses in every engine and independently in the validator.
    in_curriculum = {cc["course_code"] for cc in fx["curriculum_courses"]}
    completed = {sc["course_code"] for sc in fx["student"]["student_courses"] if sc["status"] == "completed"}
    completed |= set(fx["student"].get("_assumed_pass") or [])
    outside_history = sum(credits.get(c, 0) for c in completed if c not in in_curriculum)
    #    Giai doan 12 (T62, 23/11): mon NGOAI chuong trinh sinh vien go ma vao o tu chon tu do
    #    (``student.free_choices``, backend ghim kem). Tru vao o trong sau mon da dat; mon nay thanh khoi
    #    bat buoc rieng de bo giai xep dung cho ghim.
    planned_free = take_free_choices(fx, completed)
    planned_credits = sum(credits[c] for c in planned_free)
    # A capped group's courses are never surplus (taking more breaks the regulation), so they
    # are no free-elective candidates.
    origin_electives = [c for g in groups
                        if g["kind"] == "elective" and g.get("pool_scope", "listed") == "listed"
                        and g.get("max_credits") is None
                        for c in g["members"]]
    grouped = {c for g in groups for c in g["members"]}
    outside_candidates = [
        c["code"] for c in fx["courses"]
        # A 0-credit course is never a planning candidate (condition rule above), in the
        # curriculum or not.
        if c["credits"] > 0 and c["code"] not in planned_free and c["code"] not in conditions
        and c["code"] not in grouped and c["code"] not in to_listed
        and (c["code"] not in in_curriculum or c["code"] in to_free
             or not any(g["pool_scope"] == "any" for g in groups))
        # Deselecting a specialization must not turn its other courses into free
        # electives. An explicit student override still wins.
        and (c["code"] not in specialization_only or c["code"] in to_free)
    ]
    # Only courses the student passed or chose reduce the free slot, and only once their own group is
    # full. The solver's own picks stay possible as extra courses (the last free group below) but
    # never fill the slot by themselves.
    candidates = list(dict.fromkeys([*origin_electives, *outside_candidates]))
    sc = scenario or {}
    fixed = completed | {i["course_code"] for i in sc.get("locked") or []}
    picked = fixed | set((sc.get("preferences") or {}).get("wanted_courses") or [])
    spare = {c for c in candidates if c in fixed | to_free}
    for g in groups:
        if g["kind"] != "elective" or g["pool_scope"] != "listed" or g.get("max_credits") is not None:
            continue
        need = g["required_credits"] or 0
        if sum(credits[c] for c in g["members"] if c in picked) <= need:
            spare -= set(g["members"])
        else:
            spare |= picked & set(g["members"])
        if need and sum(credits[c] for c in g["members"] if c in fixed) >= need:
            g["members"] = [c for c in g["members"] if c in picked]
    out_groups = []
    for k, g in enumerate(groups, start=1):
        if g["pool_scope"] != "any":
            out_groups.append(g)
            continue
        need = g["required_credits"] or 0
        # Completed surplus/outside history stays in the requirement as whole-course candidates.
        # Deducting it here AND allocating it below would count the same passed course twice.
        # Only explicit future free choices occupy a separately required group outside this pool.
        used_planned = min(planned_credits, need)
        planned_credits -= used_planned
        fx["_free_need"] = fx.get("_free_need", 0) + need  # before passed courses and the student's choices
        left = max(0, need - used_planned)
        slots = free_units(k, left)
        for code in slots:
            fx["courses"].append({"code": code, "name": f"O tu chon tu do ({g['name']})", "credits": 1})
            fx["curriculum_courses"].append({"course_code": code, "recommended_year": None,
                                             "recommended_term": None})
        out_groups.append({"name": f"{g['name']} (o trong)", "kind": "elective",
                           "required_credits": left, "pool_scope": "listed", "members": slots,
                           "_free_slots": True,
                           "_free_candidates": [c for c in candidates if c in spare]})
    # Historical credits outside the curriculum count once toward levels/milestones, across all pools.
    # Whole-course allocation, not this scalar, decides the unsatisfied free-elective requirements.
    fx["_free_outside_credits"] = outside_history
    if candidates if any(g["pool_scope"] == "any" for g in groups) else outside_candidates:
        # Extra courses beyond every requirement: for a pin or a soft load goal (S2 keeps them out
        # otherwise), also when the curriculum declares no free block.
        out_groups.append({"name": "Tu chon tu do (o trong)", "kind": "elective",
                           "required_credits": 0, "pool_scope": "listed", "members": [],
                           "_free_slots": True, "_free_extra": True, "_free_candidates": candidates})
    if planned_free:
        for code in (c for c in planned_free if c not in in_curriculum):
            fx["curriculum_courses"].append({"course_code": code, "recommended_year": None, "recommended_term": None})
        out_groups.append({"name": "Tu chon tu do ban chon", "kind": "required",
                           "required_credits": None, "pool_scope": "listed", "members": planned_free,
                           "_free_chosen": True})
    fx["course_groups"] = out_groups
    fx["_total_credits"] = total
    fx["_normalized"] = True
    return fx
