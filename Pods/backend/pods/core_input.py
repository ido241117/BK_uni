"""Lõi BK_uni trong Pods (G1, 05/12): ghép đầu vào cho `pipeline/planner` từ bản chụp CTĐT BK_uni.

Hai phần, cùng quy tắc với backend BK_uni:
- `load_source`: như `PlannerService.loadSource` (Backend/src/planner/planner.service.ts), nhưng đọc
  `Pods/data/bkuni-hoc-vu/*.json` (bản chụp DB BK_uni, không có dữ liệu sinh viên) thay cho database.
- `build_planner_input`: chép 1-1 `buildPlannerInput` (Backend/src/planner/planner-input.ts). Đổi bên đó
  thì đổi bên này; `tools/so-khop-dau-vao-loi.cjs` so hai bản trên cùng dữ liệu.
"""
from __future__ import annotations

import json
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

SNAPSHOT = Path(__file__).resolve().parents[2] / "data" / "bkuni-hoc-vu"

GRADUATION_CONDITION_CODES = ["ENG_GC", "ENG_GC_600", "SA4001"]
NOT_SCHEDULED_CODES = ["PE1003", "PE1005", "LA1003", "LA1005", "LA1007", "LA1009"]
PLANNER_RULES = {
    "credits_min": 11, "credits_max": 25, "course_level": True, "summer_credits_max": 12,
    "preferred_load": [15, 18], "summer_preferred_load": [6, 9],
    "graduation_thresholds": {"internship": 0.65, "specialized_project": 0.7, "thesis": 0.85},
    "year_by_credits": [28, 56, 84], "offering_soft": True,
}
MAIN_SEMESTERS = 12
REQUIRED_BLOCK = "required"
REQUIRED_GROUP_NAME = "Bat buoc (suy ra)"
CATEGORY_NAMES = {
    "graduation": {"names": ["tốt nghiệp", "học phần tốt nghiệp", "tốt nghiệp bậc cử nhân"], "prefixes": ["d."]},
    "conditions": {"names": [], "prefixes": ["điều kiện tốt nghiệp", "e."]},
}
SCENARIO_KEYS = ["max_credits", "semester_limits", "graduate_by", "locked", "not_offered", "summer_opt_in",
                 "preferences", "use_inferred_relations", "skip_semesters", "frozen_semesters", "semester_targets",
                 "interests", "assumed_fail", "offered", "improve"]


def _lower(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def is_category(name: str, kind: str) -> bool:
    low = _lower(name).strip()
    rule = CATEGORY_NAMES[kind]
    return low in rule["names"] or any(low.startswith(p) for p in rule["prefixes"])


def graduation_kind(name: str) -> str | None:
    low = _lower(name)
    if "thực tập" in low:
        return "internship"
    if "chuyên ngành" in low:
        return "specialized_project"
    if any(k in low for k in ("tốt nghiệp", "luận văn", "khóa luận", "khoá luận", "capstone")):
        return "thesis"
    return None


def current_semester(today: date | None = None) -> str:
    """Tháng 8-12 là kỳ 1, tháng 1-5 kỳ 2, tháng 6-7 kỳ hè của năm học trước (Backend/src/common/semester.ts)."""
    today = today or date.today()
    if today.month >= 8:
        return f"{today.year % 100:02d}1"
    if today.month <= 5:
        return f"{(today.year - 1) % 100:02d}2"
    return f"{(today.year - 1) % 100:02d}3"


def semesters_for(cohort: int, current: str) -> list[str]:
    out: list[str] = []
    yy = cohort % 100
    mains = lambda: sum(1 for s in out if not s.endswith("3"))  # noqa: E731
    def mains_after() -> int:
        return sum(1 for s in out[out.index(current) + 1:] if not s.endswith("3")) if current in out else 0
    while mains() < MAIN_SEMESTERS or mains_after() < 6:
        out += [f"{yy}1", f"{yy}2", f"{yy}3"]
        yy += 1
        if yy > cohort % 100 + 20:
            break
    return out


def english_flag(student_courses: list[dict[str, Any]]) -> dict[str, bool]:
    eng = [sc for sc in student_courses if sc["course"]["code"].startswith("ENG_GC")]
    return {"english_grad_reading": any(sc["status"] == "completed" for sc in eng)} if eng else {}


# --- Bản chụp CTĐT ------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _tables() -> dict[str, list[dict[str, Any]]]:
    names = ["curricula", "courses", "curriculum_courses", "course_groups", "course_group_members",
             "curriculum_specializations", "course_categories", "course_category_members", "course_relations",
             "course_opened_semesters"]
    return {n: json.loads((SNAPSHOT / f"{n}.json").read_text(encoding="utf-8")) for n in names}


def find_curriculum(code: str) -> dict[str, Any] | None:
    """Theo mã myBK (`source_code`, vd DH_CQ_MT_KHM_2023) hoặc mã BK_uni (`code`)."""
    code = (code or "").strip()
    hits = [c for c in _tables()["curricula"] if c.get("source_code") == code] \
        or [c for c in _tables()["curricula"] if c.get("code") == code]
    return hits[0] if len(hits) == 1 else None


def closest_curriculum(code: str) -> dict[str, Any] | None:
    """Mã myBK không có trong bản chụp (vd CLC DH_CLC_MT_KHM_2023): lấy CTĐT cùng bậc, khoa, ngành, khóa gần nhất.

    Mã có dạng BẬC_HỆ_KHOA_NGÀNH_KHÓA. Ưu tiên cùng khóa, rồi khóa gần nhất (hòa thì khóa cũ hơn). Chỉ để dùng tạm,
    giao diện phải nói rõ là bản thay thế (07/12, theo người dùng).
    """
    parts = (code or "").strip().upper().split("_")
    if len(parts) != 5 or not parts[4].isdigit():
        return None
    level, _system, faculty, major, year = parts
    same = []
    for c in _tables()["curricula"]:
        p = (c.get("source_code") or "").split("_")
        if len(p) == 5 and p[4].isdigit() and (p[0], p[2], p[3]) == (level, faculty, major):
            same.append((abs(int(p[4]) - int(year)), int(p[4]), c))
    return min(same, key=lambda t: (t[0], t[1]))[2] if same else None


def list_curricula() -> list[dict[str, Any]]:
    """Mọi CTĐT có trong bản chụp, để sinh viên tự chọn khi Pods không đoán được."""
    return sorted(({"code": c.get("source_code") or c["code"], "name": c["name"]} for c in _tables()["curricula"]),
                  key=lambda c: c["code"])


def course_by_code(code: str) -> dict[str, Any] | None:
    for c in _tables()["courses"]:
        if c["code"] == code:
            return {"id": c["id"], "code": c["code"], "name": c["name"], "credits": c["credits"]}
    return None


def load_source(curriculum: dict[str, Any], student_courses: list[dict[str, Any]],
                profile: dict[str, Any] | None = None) -> dict[str, Any]:
    """`PlannerSource` như backend. `student_courses`: [{course: {id, code, name, credits}, status, ...}]."""
    t = _tables()
    cid = curriculum["id"]
    by_id = {c["id"]: c for c in t["courses"]}
    course = lambda c: {"id": c["id"], "code": c["code"], "name": c["name"], "credits": c["credits"]}  # noqa: E731
    items = [it for it in t["curriculum_courses"] if it["curriculum_id"] == cid and it["course_id"] in by_id]
    members = [m for m in t["course_group_members"] if m["curriculum_id"] == cid]
    cat_members = [m for m in t["course_category_members"] if m["curriculum_id"] == cid]
    course_ids = {it["course_id"] for it in items}
    profile = profile or {}
    return {
        "curriculum": {k: curriculum[k] for k in ("code", "name", "cohort", "duration_years",
                                                  "min_semester_credits", "max_semester_credits")},
        "items": [{"course": course(by_id[it["course_id"]]), "recommended_year": it["recommended_year"],
                   "recommended_term": it["recommended_term"]} for it in items],
        "groups": [{**{k: g[k] for k in ("id", "name", "kind", "required_count", "required_credits", "pool_scope",
                                          "pool_course_credits", "specialization_id", "parent_group_id")},
                    "member_course_ids": [m["course_id"] for m in members if m["group_id"] == g["id"]]}
                   for g in t["course_groups"] if g["curriculum_id"] == cid],
        "relations": [{"course_id": r["course_id"], "related_course_id": r["related_course_id"], "type": r["type"]}
                      for r in t["course_relations"] if r["curriculum_id"] == cid],
        "categories": [{"name": c["name"],
                        "member_course_ids": [m["course_id"] for m in cat_members if m["category_id"] == c["id"]]}
                       for c in t["course_categories"] if c["curriculum_id"] == cid],
        "specializations": [{"id": s["id"], "code": s["code"]}
                            for s in t["curriculum_specializations"] if s["curriculum_id"] == cid],
        "openedSemesters": [{"course_id": o["course_id"], "semester_code": o["semester_code"]}
                            for o in t["course_opened_semesters"] if o["course_id"] in course_ids],
        "profile": {"admission_year": profile.get("admission_year"),
                    "target_specialization_id": None,
                    "current_semester": profile.get("current_semester")},
        "studentCourses": student_courses,
    }


# --- buildPlannerInput ----------------------------------------------------------------------------

def build_planner_input(src: dict[str, Any], dto: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    code_of = {it["course"]["id"]: it["course"]["code"] for it in src["items"]}
    name_of = {it["course"]["code"]: it["course"]["name"] for it in src["items"]}
    in_curriculum = set(code_of.values())

    def category_codes(kind: str) -> list[str]:
        cat = next((c for c in src["categories"] if is_category(c["name"], kind)), None)
        return [code_of[i] for i in (cat["member_course_ids"] if cat else []) if i in code_of]

    conditions = sorted(set(category_codes("conditions"))
                        | {c for c in GRADUATION_CONDITION_CODES + NOT_SCHEDULED_CODES if c in in_curriculum})
    graduation: dict[str, list[str]] = {}
    for code in category_codes("graduation"):
        graduation.setdefault(graduation_kind(name_of.get(code, "")) or "specialized_project", []).append(code)

    group_name = {g["id"]: g["name"] for g in src["groups"]}
    spec_code = {s["id"]: s["code"] for s in src["specializations"]}
    in_root: set[str] = set()
    groups: list[dict[str, Any]] = []
    for g in src["groups"]:
        members = sorted(code_of[i] for i in g["member_course_ids"] if i in code_of)
        entry: dict[str, Any] = {"name": g["name"], "kind": g["kind"], "required_count": g["required_count"],
                                 "required_credits": g["required_credits"], "pool_scope": g["pool_scope"],
                                 "pool_course_credits": g["pool_course_credits"], "members": members}
        if g["parent_group_id"]:
            entry["parent"] = group_name.get(g["parent_group_id"])
            entry["specialization"] = spec_code.get(g["specialization_id"]) if g["specialization_id"] else None
        elif g["pool_scope"] == "listed":
            in_root.update(members)
        groups.append(entry)
    required = sorted(c for c in in_curriculum if c not in in_root and c not in conditions)
    groups.insert(0, {"name": REQUIRED_GROUP_NAME, "kind": "required", "required_count": None,
                      "required_credits": None, "pool_scope": "listed", "members": required})

    relations = [{"course_code": code_of.get(r["course_id"]), "related_course_code": code_of.get(r["related_course_id"]),
                  "type": r["type"], "source": "curriculum"} for r in src["relations"]]
    relations = [r for r in relations if r["course_code"] and r["related_course_code"]]

    internships = graduation.get("internship", [])
    summer_excluded = sorted(c for c in in_curriculum if "đồ án" in _lower(name_of.get(c, "")) and c not in internships)
    opened_by_code: dict[str, list[str]] = {}
    for o in src["openedSemesters"]:
        code = code_of.get(o["course_id"])
        if code:
            opened_by_code.setdefault(code, []).append(o["semester_code"])
    opened_by_code = {k: sorted(set(v)) for k, v in opened_by_code.items()}
    offering_history = {k: sorted({s[-1] for s in v}) for k, v in opened_by_code.items()}
    summer_history = sorted({code_of[o["course_id"]] for o in src["openedSemesters"]
                             if o["semester_code"].endswith("3") and o["course_id"] in code_of})

    current = src["profile"].get("current_semester") or current_semester(today)
    cohort = src["profile"].get("admission_year") or src["curriculum"]["cohort"]

    all_courses = {it["course"]["code"]: it["course"] for it in src["items"]}
    for sc in src["studentCourses"]:
        all_courses.setdefault(sc["course"]["code"], sc["course"])
    student_courses = [{"course_code": sc["course"]["code"],
                        "status": "completed" if sc["status"] == "in-progress" and sc.get("passed_before") else sc["status"]}
                       for sc in src["studentCourses"] if sc["status"] != "not-started"]
    in_progress = [sc["course_code"] for sc in student_courses
                   if sc["status"] == "in-progress" and sc["course_code"] not in conditions]
    results = {c: (dto.get("in_progress_results") or {}).get(c, "pass") for c in in_progress}

    block_overrides: dict[str, str] = {}
    for sc in src["studentCourses"]:
        if not sc.get("counted_block"):
            continue
        code = sc["course"]["code"]
        name = REQUIRED_GROUP_NAME if sc["counted_block"] == REQUIRED_BLOCK else group_name.get(sc["counted_block"])
        if name and code in all_courses and code not in conditions:
            block_overrides[code] = name
    condition_codes = set(category_codes("conditions")) | set(GRADUATION_CONDITION_CODES)
    scores = sorted(({"code": sc["course"]["code"], "score": sc.get("score"), "letter": sc.get("letter_grade")}
                     for sc in src["studentCourses"] if sc.get("score") or sc.get("letter_grade")),
                    key=lambda s: s["code"])
    graduation_conditions = sorted(({"code": sc["course"]["code"], "passed": sc["status"] == "completed"}
                                    for sc in src["studentCourses"] if sc["course"]["code"] in condition_codes),
                                   key=lambda s: s["code"])

    scenario: dict[str, Any] = {"id": "request", "label": "Yeu cau tu trang Goi y", "in_progress_results": results}
    for key in SCENARIO_KEYS:
        if dto.get(key) is not None:
            scenario[key] = dto[key]

    free_choices: list[str] = []
    known = {c["code"]: c for c in src.get("freeCourses") or []}
    locked = list(scenario.get("locked") or [])
    for item in dto.get("free_choices") or []:
        c = known.get(item["course_code"])
        if not c or c["code"] in conditions:
            continue
        all_courses.setdefault(c["code"], c)
        if c["code"] not in in_curriculum:
            free_choices.append(c["code"])
        if not any(l["course_code"] == c["code"] for l in locked):
            locked.append({"course_code": c["code"], "semester_code": item["semester_code"]})
    if locked:
        scenario["locked"] = locked

    out = {
        "schema_version": 1,
        "curriculum": {**src["curriculum"], "cohort": cohort},
        "rules": {**PLANNER_RULES, "summer_courses": internships},
        "semesters": semesters_for(cohort, current),
        "courses": sorted(({"code": c["code"], "name": c["name"], "credits": c["credits"]} for c in all_courses.values()),
                          key=lambda c: c["code"]),
        "curriculum_courses": sorted(({"course_code": it["course"]["code"], "recommended_year": it["recommended_year"],
                                       "recommended_term": it["recommended_term"]} for it in src["items"]),
                                     key=lambda c: c["course_code"]),
        "course_relations": relations,
        "course_groups": groups,
        "conditions": conditions,
        "graduation_courses": graduation,
        "summer_history": summer_history,
        "offering_history": offering_history,
        "opened_semesters": opened_by_code,
        "summer_excluded": summer_excluded,
        "offerings": {"unknown_policy": "assume-open", "records": []},
        "student": {
            "current_semester": current, "source": "student_courses", "target_specialization": None,
            "flags": {**(dto.get("student_flags") or {}), **english_flag(src["studentCourses"])},
            "student_courses": student_courses, "block_overrides": block_overrides,
            "free_choices": free_choices, "scores": scores, "graduation_conditions": graduation_conditions,
        },
        "scenario": scenario,
    }
    if dto.get("previous_plan") is not None:
        out["previous_plan"] = dto["previous_plan"]
    return out
