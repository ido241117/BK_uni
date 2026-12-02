"""Bước 1: hợp đồng đầu vào của hộp đen (JSON backend gửi vào ``planner.cli``).

Chỉ KIỂM TRA và BÁO, không sửa dữ liệu. Ba mức:
- "loi":    thiếu trường bắt buộc hoặc sai kiểu → hộp đen chắc chắn hỏng (INPUT_ERROR).
- "chu_y":  trường lạ, hộp đen bỏ qua (có thể web gửi cho engine ASP, hoặc gõ nhầm tên).
- "thong_tin": thống kê để người đọc biết cục JSON to cỡ nào.
Danh sách trường lấy từ code đang đọc chúng (planner/model/facts.py, normalize.py, solvers/cpsat.py).
"""

from __future__ import annotations

from typing import Any

# Trường cấp cao nhất: tên -> kiểu mong đợi.
REQUIRED_TOP: dict[str, type] = {
    "curriculum": dict,
    "semesters": list,
    "courses": list,
    "curriculum_courses": list,
    "course_relations": list,
    "course_groups": list,
    "offerings": dict,
    "student": dict,
}
OPTIONAL_TOP: dict[str, type] = {
    "schema_version": int,
    "rules": dict,
    "conditions": list,
    "graduation_courses": (dict, list),  # type: ignore[dict-item]
    "summer_history": (dict, list),  # type: ignore[dict-item]
    "summer_excluded": list,
    "scenario": dict,
    "previous_plan": dict,
}
REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "curriculum": ("code", "cohort", "min_semester_credits", "max_semester_credits"),
    "courses[]": ("code", "credits"),
    "curriculum_courses[]": ("course_code",),
    "course_relations[]": ("course_code", "related_course_code", "type"),
    "course_groups[]": ("name", "kind", "members"),
    "offerings": ("unknown_policy", "records"),
    "student": ("current_semester", "student_courses"),
    "student.student_courses[]": ("course_code", "status"),
}
# Trường kịch bản (what-if) mà hộp đen đọc. Cứng/mềm: xem stepwise/README.md.
SCENARIO_KEYS = {
    "id", "label", "in_progress_results", "locked", "not_offered", "offered", "assumed_fail",
    "summer_opt_in", "skip_semesters", "frozen_semesters", "graduate_by", "max_credits",
    "semester_limits", "semester_targets", "preferences", "interests", "use_inferred_relations",
}


def check(payload: Any) -> dict[str, Any]:
    """Trả về {"loi": [...], "chu_y": [...], "thong_tin": {...}}."""
    loi: list[str] = []
    chu_y: list[str] = []
    if not isinstance(payload, dict):
        return {"loi": ["đầu vào phải là một object JSON"], "chu_y": [], "thong_tin": {}}

    for key, kind in REQUIRED_TOP.items():
        if key not in payload:
            loi.append(f"thiếu trường bắt buộc '{key}'")
        elif not isinstance(payload[key], kind):
            loi.append(f"'{key}' phải là {kind.__name__}, nhận {type(payload[key]).__name__}")
    for key, kind in OPTIONAL_TOP.items():
        if key in payload and not isinstance(payload[key], kind):
            loi.append(f"'{key}' sai kiểu, nhận {type(payload[key]).__name__}")
    for key in payload:
        if key not in REQUIRED_TOP and key not in OPTIONAL_TOP:
            chu_y.append(f"trường lạ '{key}' (hộp đen CP-SAT không đọc)")

    def need(obj: Any, fields: tuple[str, ...], where: str) -> None:
        if not isinstance(obj, dict):
            loi.append(f"{where} phải là object")
            return
        for f in fields:
            if f not in obj:
                loi.append(f"{where} thiếu '{f}'")

    if isinstance(payload.get("curriculum"), dict):
        need(payload["curriculum"], REQUIRED_FIELDS["curriculum"], "curriculum")
    if isinstance(payload.get("offerings"), dict):
        need(payload["offerings"], REQUIRED_FIELDS["offerings"], "offerings")
    student = payload.get("student")
    if isinstance(student, dict):
        need(student, REQUIRED_FIELDS["student"], "student")
        for i, sc in enumerate(student.get("student_courses") or []):
            need(sc, REQUIRED_FIELDS["student.student_courses[]"], f"student.student_courses[{i}]")
    for key in ("courses", "curriculum_courses", "course_relations", "course_groups"):
        for i, item in enumerate(payload.get(key) or [] if isinstance(payload.get(key), list) else []):
            need(item, REQUIRED_FIELDS[f"{key}[]"], f"{key}[{i}]")

    scenario = payload.get("scenario") or {}
    if not scenario:
        chu_y.append("không có 'scenario': hộp đen sẽ coi mọi giả định là mặc định")
    for key in scenario if isinstance(scenario, dict) else []:
        if key not in SCENARIO_KEYS:
            chu_y.append(f"scenario có trường lạ '{key}' (hộp đen CP-SAT không đọc)")

    info = {
        "so_mon": len(payload.get("courses") or []),
        "so_mon_trong_chuong_trinh": len(payload.get("curriculum_courses") or []),
        "so_quan_he": len(payload.get("course_relations") or []),
        "so_khoi": len(payload.get("course_groups") or []),
        "so_ky_se_xep": len(payload.get("semesters") or []),
        "so_mon_sinh_vien_da_khai": len((student or {}).get("student_courses") or []) if isinstance(student, dict) else 0,
        "truong_kich_ban": sorted(scenario) if isinstance(scenario, dict) else [],
    }
    return {"loi": loi, "chu_y": chu_y, "thong_tin": info}
