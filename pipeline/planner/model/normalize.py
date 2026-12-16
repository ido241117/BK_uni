"""Chuan hoa fixture TRUOC khi giai. Chi doi hinh dang du lieu, khong chua luat.

Ca hai bo giai, validator va bao cao deu goi ``normalize`` (idempotent), nen ca
ba cung nhin mot du lieu. Cac buoc:

1. Mon "dieu kien" (``conditions``, vd ENG_GC, SA4001) bi bo khoi chuong trinh:
   khong phai lop hoc, khong xep vao ky.
2. Khoi con theo chuyen nganh (co ``parent``): neu sinh vien chon chuyen nganh
   (``student.target_specialization``), danh sach mon cua khoi goc thu lai con
   danh sach cua khoi con do (H15). Khong chon thi bo cac khoi con.
3. Khoi tu chon tu do (``pool_scope = "any"``, H13) doi thanh khoi phan bo
   tu chon gom cac o trong ``FREE_k``, moi o ``pool_course_credits`` TC, khong co
   tien quyet, them o le ``FREE_k_r`` (r TC) khi phan thieu co the khong chia het. Mon ngoai
   chuong trinh (da biet trong catalogue) la ung vien cua khoi nay; moi mon chi lap mot khoi.
   Surplus of a group goes to the groups it names: ``surplus_transferable`` (default true) and
   ``surplus_to`` (group names; default every free-elective block). They get its members as
   ``_candidates``.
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
import math
from typing import Any

from planner.model.facts import FixtureError

DEFAULT_FREE_SLOT_CREDITS = 3
UNUSED = "unused"  # ``block_overrides`` value: the course counts in no group (no credits, no GPA)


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
        g["_block"] = g["name"]  # the declared name, as the student knows it
        if g["pool_scope"] not in ("listed", "any"):
            raise FixtureError(f"pool_scope khong ho tro: {g['pool_scope']}")

    # 0. Khoi sinh vien tu chon cho mon (T46, 22/11, nguoi duyet: hoan toan ton trong lua chon cua sinh vien):
    #    ``student.block_overrides`` = {ma mon: ten khoi}. Mon bi bo khoi moi khoi cu; vao khoi ``listed`` thi
    #    thanh thanh vien khoi do; vao khoi ``any`` (tu chon tu do) thi tin chi tinh vao tu chon tu do.
    by_group = {g["name"]: g for g in groups}
    overrides = {code: name for code, name in (fx["student"].get("block_overrides") or {}).items()
                 if (name in by_group or name == UNUSED) and code in credits}
    # An ineligible choice is respected too; ``_overrides`` lets the report warn about it. The
    # automatic input (no choices) is kept to compare the GPA of both.
    if overrides:
        fx["_automatic"] = copy.deepcopy(fixture)
        fx["_automatic"]["student"]["block_overrides"] = {}
        fx["_overrides"] = []
    for code, name in overrides.items():
        source = next((g for g in groups if code in g["members"] and not g.get("parent")), None)
        if name == UNUSED or (source is not None and source["name"] == name):
            eligible = True
        elif source is None:
            eligible = by_group[name]["pool_scope"] == "any"
        else:
            eligible = any(g["name"] == name for g in surplus_destinations(groups, source))
        fx["_overrides"].append({"course": code, "from": source["name"] if source else None, "to": name,
                                 "eligible": eligible})
    for code, name in overrides.items():
        for g in groups:
            g["members"] = [c for c in g["members"] if c != code]
        if name != UNUSED and by_group[name]["pool_scope"] == "listed":
            by_group[name]["members"].append(code)
    unused = {c for c, n in overrides.items() if n == UNUSED}
    to_listed = {c for c, n in overrides.items() if n != UNUSED and by_group[n]["pool_scope"] == "listed"}
    to_free = {c for c, n in overrides.items() if n != UNUSED and by_group[n]["pool_scope"] == "any"}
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
    # Trang thai mon dieu kien truoc khi bo: engine ASP dung lam external_requirement.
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
    for g in groups:
        g["_surplus_to"] = [d["name"] for d in destinations[id(g)]]

    # 2. Chuyen nganh.
    target = fx["student"].get("target_specialization")
    children = [g for g in groups if g.get("parent")]
    refined_names = {g["parent"] for g in children}
    specialization_only = {c for g in groups if g.get("parent") or g["name"] in refined_names
                           for c in g["members"]}
    # Khoi con theo chuyen nganh truoc khi gop: engine ASP dung lam major/major_course.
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
    # Surplus: each destination group receives the (narrowed) members of the groups that name it.
    incoming: dict[int, list[str]] = {id(g): [] for g in groups}
    for g in groups:
        for target_group in destinations.get(id(g), []):
            incoming[id(target_group)] += g["members"]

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
    #    Giai doan 12 (T62, 23/11): mon NGOAI chuong trinh sinh vien go ma vao o tu chon tu do
    #    (``student.free_choices``, backend ghim kem): bat buoc phai xep, nhung van la ung vien cua khoi
    #    tu do nhu moi mon khac. A choice assumed failed need not be retaken: any free elective can
    #    supply its credits.
    failed_choices = {i["course_code"] for i in (scenario or {}).get("assumed_fail") or []}
    choices = sorted({c for c in fx["student"].get("free_choices") or []
                      if credits.get(c) and c not in in_curriculum and c not in completed})
    planned_free = [c for c in choices if c not in failed_choices]
    grouped = {c for g in groups for c in g["members"]}
    outside_candidates = [
        c["code"] for c in fx["courses"]
        # A 0-credit course is never a planning candidate (condition rule above), in the
        # curriculum or not.
        if c["credits"] > 0 and c["code"] not in conditions and c["code"] not in unused
        and c["code"] not in grouped and c["code"] not in to_listed
        and (c["code"] not in in_curriculum or c["code"] in to_free
             or not any(g["pool_scope"] == "any" for g in groups))
        # Deselecting a specialization must not turn its other courses into free
        # electives. An explicit student override still wins.
        and (c["code"] not in specialization_only or c["code"] in to_free)
    ]
    out_groups = []
    for k, g in enumerate(groups, start=1):
        if g["pool_scope"] != "any":
            if incoming[id(g)]:
                g["_candidates"] = list(dict.fromkeys(incoming[id(g)]))
            out_groups.append(g)
            continue
        need = g["required_credits"] or 0
        per = g.get("pool_course_credits") or DEFAULT_FREE_SLOT_CREDITS
        candidates = list(dict.fromkeys([*incoming[id(g)], *outside_candidates]))
        # A full slot stands for ``per`` credits. The gap left by other courses need not be a
        # multiple of ``per`` (9 required, 8 taken: 1 credit is missing, not 3): a remainder slot
        # of r credits fills it exactly (allocation rule 4). Without such courses no r is needed.
        if any(credits[c] % per for c in candidates):
            remainders = list(range(1, per))
        else:
            remainders = [need % per] if need % per else []
        remainders = [r for r in remainders if r <= need]
        slots = {f"FREE_{k}_{j}": per for j in range(1, need // per + 1)}
        small = {f"FREE_{k}_r{r}": r for r in remainders}
        for code, size in {**slots, **small}.items():
            fx["courses"].append({"code": code, "name": f"O tu chon tu do ({g['name']})", "credits": size})
            fx["curriculum_courses"].append({"course_code": code, "recommended_year": None,
                                             "recommended_term": None})
        out_groups.append({"name": f"{g['name']} (o trong)", "_block": g["name"], "kind": "elective",
                           "required_credits": need, "pool_scope": "listed", "members": [*slots, *small],
                           "pool_course_credits": per, "_free_slots": True, "_small_slots": list(small),
                           "_candidates": candidates})
    if not any(g["pool_scope"] == "any" for g in groups) and outside_candidates:
        # No free block: a catalogue course without a group counts nowhere. It can still be pinned.
        out_groups.append({"name": "Tu chon tu do (o trong)", "kind": "elective",
                           "required_credits": 0, "pool_scope": "listed", "members": [],
                           "pool_course_credits": DEFAULT_FREE_SLOT_CREDITS, "_free_slots": True,
                           "_candidates": outside_candidates})
    for code in choices:
        fx["curriculum_courses"].append({"course_code": code, "recommended_year": None, "recommended_term": None})
    if planned_free:
        # ``_choices``: every member must be planned; its credits count through the free block.
        out_groups.append({"name": "Tu chon tu do ban chon", "kind": "required", "_choices": True,
                           "required_credits": None, "pool_scope": "listed", "members": planned_free})
    fx["course_groups"] = out_groups
    fx["_total_credits"] = total
    fx["_normalized"] = True
    return fx
