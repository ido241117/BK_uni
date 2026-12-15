"""One web request solved by the ASP planner: the ``clingo`` branch of ``planner.cli``.

Same JSON in and out as the CP-SAT path. The rules, reports and validator are the ASP planner's own
(``planner/asp/model``, ``planner/asp/validate.py``); see ``planner/asp/README.md`` for how they differ.
"""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any

from planner.asp.model.allocation import effective_members, free_credits
from planner.asp.model.facts import (
    assumed_fails,
    base_credit_limits,
    is_summer,
    offered_terms,
    plan_semesters,
)
from planner.asp.model.normalize import normalize
from planner.normalize import merge_free_units
from planner.relations import enrich
from planner.asp.model.report import warning_items
from planner.asp.model.student_requests import pin_rule_breaks
from planner.asp.model.result import diff
from planner.asp.adapter import feasible, solve
from planner.asp.validate import validate_plan

GRADING_FILE = Path(__file__).resolve().parents[1] / "data" / "grading-policy.json"


def _allocate_blocks(fixture: dict[str, Any], planned: list[str], chosen: set[str]) -> dict[str, str]:
    """Moi mon tu chon trong lo trinh lap yeu cau nao (24/11, nguoi duyet chon cach A).

    Cung luat dem voi ``normalize.py`` buoc 3: moi khoi tu chon (``listed``, khong phai khoi con chuyen
    nganh) lap phan con thieu truoc (da dat + dang hoc gia dinh dau tinh truoc); phan du cua khoi tinh vao
    tu chon tu do. Trong mot khoi, mon sinh vien ghim/chon nhan khoi truoc mon bo giai tam chon.
    Tra ve {ma mon: ten khoi}; o ``FREE_`` luon thuoc khoi tu chon tu do.
    """
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    student = fixture["student"]
    done = {sc["course_code"] for sc in student["student_courses"] if sc["status"] == "completed"}
    done |= set(student.get("_assumed_pass") or [])
    free_name = next((g["name"].replace(" (o trong)", "") for g in fixture["course_groups"] if g.get("_free_slots")), None)
    out: dict[str, str] = {}
    for g in fixture["course_groups"]:
        if g.get("_free_slots"):
            for c in effective_members(g):
                if c in planned or c.startswith("FREE_"):
                    out.setdefault(c, free_name or g["name"])
            continue
        if g.get("_free_chosen"):  # mon sinh vien chon cho o tu chon tu do
            out.update({c: free_name or g["name"] for c in g["members"]})
            continue
        if g["kind"] != "elective" or g.get("parent") or g.get("specialization"):
            continue
        members = set(g["members"])
        here = sorted((c for c in planned if c in members), key=lambda c: (c not in chosen, c))
        if g.get("required_credits"):
            need = max(0, g["required_credits"] - sum(credits[c] for c in done if c in members))
            for c in here:
                if need > 0:
                    out[c], need = g["name"], need - credits[c]
                else:  # du: mon sinh vien chon tinh vao tu chon tu do, mon bo giai them thi khong
                    out[c] = (free_name if c in chosen else None) or g["name"]
        else:
            for c in here:
                out[c] = g["name"]
    return out


def _reason(fixture: dict[str, Any], scenario: dict[str, Any], code: str) -> str:
    statuses = {sc["course_code"]: sc["status"] for sc in fixture["student"]["student_courses"]}
    if statuses.get(code) == "failed" or (
        statuses.get(code) == "in-progress" and scenario["in_progress_results"].get(code) == "fail"
    ):
        return "retake"
    if code in (scenario.get("preferences") or {}).get("wanted_courses", []):
        return "wanted"
    if code.startswith("FREE_"):
        return "free_elective"
    if any(code in g["members"] for g in fixture["course_groups"] if g.get("_free_chosen")):
        return "elective"
    in_origin = any(code in g["members"] for g in fixture["course_groups"] if not g.get("_free_slots"))
    if not in_origin and any(code in effective_members(g) for g in fixture["course_groups"] if g.get("_free_slots")):
        return "elective"
    for group in fixture["course_groups"]:
        if code in group["members"] and group["kind"] == "elective":
            return "elective"
    return "required"


def _without(items: list[Any], k: int) -> list[Any]:
    return [x for j, x in enumerate(items) if j != k]


def _knobs(fixture: dict[str, Any], scenario: dict[str, Any], skip_target: str | None = None
           ) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Tung lua chon cua sinh vien, bo rieng tung cai: [(cach go, kich ban da bo)].

    ``cach go`` (giai doan 12, M11) co ``kind`` de giao dien bam la ap dung: unpin, unskip, remove_not_offered,
    remove_target, remove_assumed_fail, assume_pass, enable_summer, remove_graduate_by, remove_frozen.
    """
    out: list[tuple[dict[str, Any], dict[str, Any]]] = []

    def add(fix: dict[str, Any], **changes: Any) -> None:
        t = copy.deepcopy(scenario)
        for key, value in changes.items():
            if value is None:
                t.pop(key, None)
            else:
                t[key] = value
        out.append((fix, t))

    for k, item in enumerate(scenario.get("locked", [])):
        add({"kind": "unpin", "course": item["course_code"], "semester": item["semester_code"],
             "label": f"Bỏ ghim {item['course_code']} ở {item['semester_code']}"},
            locked=_without(scenario["locked"], k))
    for sem in scenario.get("skip_semesters") or []:
        add({"kind": "unskip", "semester": sem, "label": f"Không nghỉ kỳ {sem}"},
            skip_semesters=[x for x in scenario["skip_semesters"] if x != sem])
    for k, item in enumerate(scenario.get("not_offered") or []):
        add({"kind": "remove_not_offered", "course": item["course_code"], "semester": item["semester_code"],
             "label": f"Cho {item['course_code']} mở lại kỳ {item['semester_code']}"},
            not_offered=_without(scenario["not_offered"], k))
    for sem in list(scenario.get("semester_targets") or {}):
        if sem != skip_target:
            add({"kind": "remove_target", "semester": sem, "label": f"Bỏ số TC muốn ở kỳ {sem}"},
                semester_targets={k: v for k, v in scenario["semester_targets"].items() if k != sem})
    for code in assumed_fails(scenario):
        add({"kind": "remove_assumed_fail", "course": code, "label": f"Bỏ giả định rớt {code}"},
            assumed_fail=[i for i in scenario["assumed_fail"] if i["course_code"] != code])
    for code, r in sorted((scenario.get("in_progress_results") or {}).items()):
        if r == "fail":
            add({"kind": "assume_pass", "course": code, "label": f"Giả định đậu {code}"},
                in_progress_results={**scenario["in_progress_results"], code: "pass"})
    opted = scenario.get("summer_opt_in") or []
    summers = [x for x in plan_semesters(fixture) if is_summer(x) and x not in opted]
    for sem in summers[:3]:
        add({"kind": "enable_summer", "semester": sem, "label": f"Học hè {sem}"}, summer_opt_in=[*opted, sem])
    if scenario.get("graduate_by"):
        add({"kind": "remove_graduate_by", "label": "Bỏ hạn tốt nghiệp"}, graduate_by=None)
    if scenario.get("frozen_semesters"):
        add({"kind": "remove_frozen", "label": "Bỏ các kỳ đã khóa"}, frozen_semesters=None)
    if scenario.get("max_credits"):
        add({"kind": "remove_max_credits", "label": "Bỏ mức tín chỉ tối đa"}, max_credits=None)
    if scenario.get("semester_limits"):
        add({"kind": "remove_semester_limits", "label": "Bỏ giới hạn tín chỉ từng kỳ"}, semester_limits=None)
    return out


def _blocking_rules(fixture: dict[str, Any], scenario: dict[str, Any], time_limit: float) -> list[str]:
    """Noi tung luat cua truong de chi ra luat nao chan (dung khi bo lua chon cua sinh vien khong du)."""
    rules = fixture.get("rules") or {}
    relaxations: list[tuple[str, dict[str, Any]]] = []
    if rules.get("course_level"):
        relaxations.append(("cấp độ môn (QĐ 285 Điều 15.4: môn cấp 3 trở lên từ năm 3)",
                            {**fixture, "rules": {**rules, "course_level": False}}))
    if rules.get("graduation_thresholds"):
        relaxations.append(("ngưỡng tín chỉ của môn tốt nghiệp (QĐ 285 Điều 15.5)",
                            {**fixture, "rules": {**rules, "graduation_thresholds": {}}}))
    relaxations.append(("tiên quyết, song hành (QĐ 285 Điều 2.1)",
                        {**fixture, "course_relations": [r for r in fixture["course_relations"]
                                                         if r["type"] not in ("prerequisite", "corequisite")]}))
    return [label for label, fx in relaxations if feasible(fx, scenario, time_limit)]


def _pin_breaks(fixture: dict[str, Any], scenario: dict[str, Any], time_limit: float) -> dict[tuple[str, str], list[str]]:
    """{(course, term): school rules that pin breaks}, judged against the plan without any pin
    (the pinned course moved to its pinned term). Only pins that break a rule; empty when there
    are no pins or no plan exists even without them."""
    pins = [(i["course_code"], i["semester_code"]) for i in scenario.get("locked", [])]
    if not pins:
        return {}
    r = solve(fixture, {**scenario, "locked": []}, None, time_limit)
    if not r["semesters"]:
        return {}
    plan = {c: s["semester_code"] for s in r["semesters"] for c in s["courses"]}
    out = {}
    for c, sem in pins:
        breaks = pin_rule_breaks(fixture, scenario, {**plan, c: sem}, c, sem)
        if breaks:
            out[(c, sem)] = breaks
    return out


def _explain_unsat(fixture: dict[str, Any], scenario: dict[str, Any], time_limit: float
                   ) -> tuple[str, list[dict[str, Any]]]:
    """Thu bo tung lua chon cua sinh vien de tim nut gay ra UNSAT. Tra (loi giai thich, cach go).

    A pin that breaks a school rule is named with the rules it breaks (an unpin fix carries them
    in ``breaks``): every school rule applies to pins, so such a pin has no plan.
    """
    knobs = _knobs(fixture, scenario)
    fixes = [fix for fix, trial in knobs if feasible(fixture, trial, time_limit)]
    breaks = _pin_breaks(fixture, scenario, time_limit)
    for fix in fixes:
        if fix["kind"] == "unpin" and (fix["course"], fix["semester"]) in breaks:
            fix["breaks"] = breaks[fix["course"], fix["semester"]]
    pin_text = "".join(f"Ghim {c} ở {sem} trái luật: {'; '.join(b)}. " for (c, sem), b in breaks.items())
    if fixes:
        return pin_text + "Bỏ một trong các lựa chọn sau thì có lộ trình: " + "; ".join(f["label"] for f in fixes), fixes
    blocking = _blocking_rules(fixture, scenario, time_limit)
    prefix = pin_text + ("Bỏ từng lựa chọn một vẫn không có lộ trình. " if knobs else "")
    if blocking:
        return (prefix + "Luật đang chặn lộ trình: " + "; ".join(blocking)
                + ". Thường gặp khi còn ít môn học được ở một kỳ; nên hỏi phòng đào tạo"), []
    return prefix + "Không có lộ trình trong các kỳ còn lại với dữ liệu chương trình hiện tại", []


def _explain_targets(fixture: dict[str, Any], scenario: dict[str, Any], requests: list[dict[str, Any]],
                     plan: dict[str, str], time_limit: float, limit: int = 2) -> None:
    """T53 (23/11): thay loi doan "khong con mon du dieu kien" bang ly do that, cho toi da ``limit`` ky.

    1) Ky cuoi cung co mon: chi con bay nhieu TC de hoc. 2) Giai lai voi so TC muon thanh muc toi thieu cung:
    khong giai duoc thi bo tung lua chon cua sinh vien, roi noi tung luat, de chi ra cai chan.
    """
    targets = scenario.get("semester_targets") or {}
    semesters = plan_semesters(fixture)
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    last = max(plan.values(), key=semesters.index) if plan else None
    done = 0
    for row in requests:
        if row["kind"] != "target" or row["status"] == "met" or done >= limit:
            continue
        sem = row["item"].split(":")[0]
        want = targets.get(sem)
        got = sum(credits[c] for c, s in plan.items() if s == sem)
        if want is None or got >= want:
            continue
        done += 1
        if last is None or semesters.index(sem) >= semesters.index(last):
            row["detail"] = f"xếp được {got} TC: đây là kỳ cuối, các môn còn lại chỉ có {got} TC"
            continue
        hard = copy.deepcopy(scenario)
        limits = hard.setdefault("semester_limits", {})
        limits[sem] = {**limits.get(sem, {}), "min": want}
        hard["semester_targets"] = {k: v for k, v in targets.items() if k != sem}
        if feasible(fixture, hard, time_limit):
            continue  # giu loi cu: co cach xep du nhung pha uu tien cao hon
        culprits = [fix["label"] for fix, trial in _knobs(fixture, hard, skip_target=sem)
                    if feasible(fixture, trial, time_limit)]
        if culprits:
            row["detail"] = f"xếp được {got} TC; muốn đủ {want} TC thì: " + " hoặc ".join(culprits)
            continue
        rules = _blocking_rules(fixture, hard, time_limit)
        if rules:
            row["detail"] = f"xếp được {got} TC; các môn còn lại chưa đủ điều kiện học ở kỳ này (" + "; ".join(rules) + ")"
        else:
            row["detail"] = f"xếp được {got} TC; không có tổ hợp môn đủ điều kiện để đạt {want} TC ở kỳ này"


def _course_facts(fixture: dict[str, Any], passed: set[str]) -> dict[str, Any]:
    """Giai doan 12 (M6, T61): du lieu de trang tu to ky duoc / khong duoc khi sinh vien chon mon, khong goi bo giai."""
    excluded = set(fixture.get("summer_excluded", []))
    out: dict[str, Any] = {}
    in_curriculum = {cc["course_code"] for cc in fixture["curriculum_courses"]}
    for code in sorted(c for c in in_curriculum - passed if not c.startswith("FREE_")):
        rels = [r for r in fixture["course_relations"]
                if r["course_code"] == code and r["related_course_code"] not in passed]
        terms = offered_terms(fixture, code)
        if code in excluded:
            summer = "excluded"
        elif terms is None or "3" in terms:
            summer = "history"
        else:
            summer = "no_history"
        out[code] = {
            "prerequisites": sorted(r["related_course_code"] for r in rels if r["type"] == "prerequisite"),
            "corequisites": sorted(r["related_course_code"] for r in rels if r["type"] == "corequisite"),
            "summer": summer,
            "terms": sorted(terms) if terms is not None else None,
        }
    return out


def run(payload: dict[str, Any], time_limit: float, snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    raw = {k: v for k, v in payload.items() if k not in ("scenario", "previous_plan")}
    scenario = dict(payload.get("scenario") or {})
    scenario.setdefault("id", "request")
    # The web calls the goal "few changes against the previous plan" S3; here it is R1, at the same rank.
    prefs = scenario.get("preferences") or {}
    if prefs.get("order") is not None:
        scenario["preferences"] = {**prefs, "order": ["R1" if g == "S3" else g for g in prefs["order"]]}
    # The web sends scores but no grading policy: without one the report has no GPA.
    raw["policy"] = {"grading": json.loads(GRADING_FILE.read_text(encoding="utf-8")), **(raw.get("policy") or {})}
    # Nguoi duyet 19/11: khong dung quan he suy ra tu chuong trinh khac khi giai. Ban chup chi
    # dung de liet ke mon khong co thong tin tien quyet (unverified_prerequisites).
    use_inferred = scenario.pop("use_inferred_relations", False)
    if snapshot is not None:
        raw = enrich(raw, snapshot)
        if not use_inferred:
            raw["course_relations"] = [r for r in raw["course_relations"] if r.get("source") != "inferred"]
    # An in-progress assumption also changes the whole-course history available to free allocation.
    fixture = normalize(raw, scenario)
    previous = payload.get("previous_plan")
    inferred = [{k: r[k] for k in ("course_code", "related_course_code", "type", "inferred_from")}
                for r in fixture["course_relations"] if r.get("source") == "inferred"]

    start = time.perf_counter()
    result = solve(fixture, scenario, previous, time_limit)
    solve_ms = round((time.perf_counter() - start) * 1000)

    locked = {(i["course_code"], i["semester_code"]) for i in scenario.get("locked", [])}
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    # O khoi (Q7, 22/11): mon tu chon bo giai tu chon (sinh vien chua ghim, chua chon) va o tu chon
    # tu do hien thanh "khoi (x TC) ▾" tren giao dien; mon sinh vien ghim/chon thi hien ten mon.
    # 24/11: nhan khoi = yeu cau mon do LAP (_allocate_blocks), khong phai khoi goc cua mon.
    chosen = {c for c, _ in locked} | set((scenario.get("preferences") or {}).get("wanted_courses", []))
    planned = [c for s in result["semesters"] for c in s["courses"]]
    block_of = _allocate_blocks(fixture, planned, chosen)
    semesters = [
        {
            "semester_code": s["semester_code"],
            "credits": s["credits"],
            "courses": merge_free_units([
                {"code": c, "credits": credits[c], "reason": _reason(fixture, scenario, c),
                 "locked": (c, s["semester_code"]) in locked,
                 "block": block_of.get(c),
                 "slot": c in block_of and c not in chosen}
                for c in s["courses"]
            ] + [
                # W1: lan hoc gia dinh rot (tinh TC cua ky, khong dat)
                {"code": c, "credits": credits[c], "reason": _reason(fixture, scenario, c), "locked": False,
                 "block": block_of.get(c), "slot": False, "assumed_fail": True}
                for c in s.get("failed_attempts", [])
            ]),
        }
        for s in result["semesters"]
    ]
    violations = validate_plan(fixture, scenario, result["semesters"]) if result["semesters"] else []
    plan_now = {c: s["semester_code"] for s in result["semesters"] for c in s["courses"]}
    if result["semesters"]:
        _explain_targets(fixture, scenario, result.get("requests", []), plan_now, time_limit)
    reason, fixes = _explain_unsat(fixture, scenario, time_limit) if result["status"] == "UNSAT" else (None, [])
    results_now = scenario.get("in_progress_results") or {}
    passed_now = {sc["course_code"] for sc in fixture["student"]["student_courses"]
                  if sc["status"] == "completed"
                  or (sc["status"] == "in-progress" and results_now.get(sc["course_code"]) == "pass")}
    diff_vs_previous: list[str] = []
    if previous and result["semesters"]:
        diff_vs_previous = diff({"semesters": [{"semester_code": s, "courses": [c]}
                                               for c, s in previous.items()]},
                                {"semesters": [{**s, "courses": [c for c in s["courses"] if not c.startswith("FREE_")]}
                                               for s in result["semesters"]]})
    return {
        "status": result["status"],
        "solver": "clingo",
        "solve_ms": solve_ms,
        "semesters": semesters,
        "graduation_semester": result["graduation_semester"],
        "preferences_report": result["preferences_report"],
        "assumptions": result["assumptions"] + (
            [f"{len(inferred)} quan hệ tiên quyết/song hành suy ra từ chương trình khác "
             f"(bản chụp {fixture.get('relations_snapshot')})"] if inferred else []),
        "warnings": result["warnings"],
        # 22/11: canh bao gan voi mon / ky, loi nhe nhang, co the tu xac nhan (giao dien dung thay vi chuoi).
        "warning_items": warning_items(fixture, scenario, {c: s["semester_code"] for s in result["semesters"]
                                                           for c in s["courses"]}),
        "requests": result.get("requests", []),
        "unverified_prerequisites": fixture.get("unverified_prerequisites", []),
        "inferred_relations": inferred,
        "relations_snapshot": fixture.get("relations_snapshot"),
        "violations": violations,
        "diff_vs_previous": diff_vs_previous,
        "infeasible_reason": reason,
        # Giai doan 12 (M11): cach go co cau truc, giao dien bam la ap dung.
        "infeasible_fixes": fixes,
        # Giai doan 12 (M6): tien quyet, song hanh, ky he, loai ky tung mo cua tung mon chua dat.
        "course_facts": _course_facts(fixture, passed_now),
        "credit_rules": {"main_max": base_credit_limits(fixture)[1],
                         "summer_max": (fixture.get("rules") or {}).get("summer_credits_max", 12)},
        # TC o tu do khi sinh vien chua chon mon nao cho o: giao dien tru cac mon dang chon.
        "free_credits": free_credits(fixture, passed_now | {c for s in result["semesters"] for c in s["courses"]})
        if result["semesters"] else None,
        # Chi bo giai ASP co: GPA, chuyen nganh, dieu kien tot nghiep.
        "engine_report": result.get("engine_report"),
    }
