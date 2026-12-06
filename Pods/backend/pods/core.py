"""Gọi lõi gợi ý học phần BK_uni (`pipeline/planner`, CP-SAT) từ Pods (G1, 05/12).

Luồng: tiến độ sinh viên → `core_input.load_source` + `build_planner_input` (y như backend BK_uni)
→ `planner.cli.run` (đúng hàm backend BK_uni gọi qua `python -m planner.cli`) → kết quả JSON như web BK_uni nhận.
"""
from __future__ import annotations

import sys
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import core_input as ci

PIPELINE = Path(__file__).resolve().parents[3] / "pipeline"
if PIPELINE.is_dir() and str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))  # local; trong Docker PYTHONPATH đã có /app/pipeline

TIME_LIMIT = 20.0  # như backend BK_uni (planner.runner.ts)
# Mỗi lượt giải có thể chạy tới 20 s CPU: giới hạn số lượt chạy cùng lúc để máy chủ nhỏ không treo.
_SLOTS = threading.BoundedSemaphore(2)


class CoreBusy(RuntimeError):
    """Đã đủ lượt giải đang chạy."""


@lru_cache(maxsize=1)
def _relations_snapshot() -> dict[str, Any] | None:
    from planner.cli import DEFAULT_SNAPSHOT, load_snapshot
    return load_snapshot(DEFAULT_SNAPSHOT) if DEFAULT_SNAPSHOT.exists() else None


def student_courses_from_import(parsed: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Kết quả bộ đọc myBK (dán/PDF) → trạng thái môn, như `planImportStatuses` của backend.

    Đạt → completed (kèm passed_before); chưa đạt → bỏ (backend ghi "Chưa học", bộ giải bỏ qua).
    Không giữ họ tên, MSSV; điểm giữ như backend (CP-SAT không dùng). Trả kèm mã không có trong danh mục.
    """
    passed: dict[str, bool] = {}
    grade: dict[str, tuple[str | None, str | None]] = {}
    rows = [c for b in parsed.get("blocks") or [] for c in b.get("courses") or []] + list(parsed.get("graduation_conditions") or [])
    for row in rows:
        code = row["code"]
        passed[code] = passed.get(code, False) or bool(row.get("passed"))
        score, letter = (row.get("score") or None), (row.get("letter") or None)
        if score or letter:
            grade[code] = (score, letter)
    out, unknown = [], []
    for code, ok in passed.items():
        course = ci.course_by_code(code)
        if course is None:
            unknown.append(code)
        elif ok:
            score, letter = grade.get(code, (None, None))
            out.append({"course": course, "status": "completed", "score": score, "letter_grade": letter,
                        "passed_before": True})
    return out, sorted(unknown)


@lru_cache(maxsize=1)
def _program_map() -> dict[str, str]:
    path = PIPELINE / "instances" / "importers" / "hcmut" / "mybk-program-map.json"
    try:
        import json
        return json.loads(path.read_text(encoding="utf-8")).get("programs", {})
    except OSError:
        return {}


def missing_program_message(program: str) -> str:
    """Góp ý dùng thử 06/12: mã CLC/tiếng Anh (vd DH_CLC_MT_KHM_2023) chưa có, phải nói rõ thay vì gãy."""
    kind = " (chương trình chất lượng cao / tiếng Anh)" if "_CLC_" in program else ""
    return (f"Pods chưa có dữ liệu chương trình {program}{kind}. Bản dùng thử hiện chỉ có "
            f"{len(ci._tables()['curricula'])} chương trình đại học chính quy (đại trà).")


def student_from_import(parsed: dict[str, Any]) -> dict[str, Any]:
    """Kết quả bộ đọc myBK → tiến độ cho lõi (`context["core_student"]`).

    Chỉ giữ mã CTĐT, khóa (suy từ MSSV, không giữ MSSV), trạng thái môn. Không giữ họ tên, MSSV, lớp, GPA.
    Mã CTĐT myBK = `curricula.source_code`; không khớp thì tra `mybk-program-map.json` như backend BK_uni.
    """
    program = parsed.get("official_program_code") or ""
    curriculum = ci.find_curriculum(program) or ci.find_curriculum(_program_map().get(program, ""))
    if curriculum is None:
        raise ValueError(missing_program_message(program or "(file không ghi mã chương trình)"))
    rows, unknown = student_courses_from_import(parsed)
    return {"curriculum_code": curriculum.get("source_code") or curriculum["code"],
            "curriculum_name": curriculum["name"], "admission_year": parsed.get("cohort_hint"),
            "imported_courses": rows, "student_courses": rows, "in_progress": [],
            "unknown_codes": unknown, "current_semester": ci.current_semester()}


def remaining_courses(student: dict[str, Any]) -> list[dict[str, Any]]:
    """Môn trong CTĐT chưa đạt, theo năm/kỳ khuyến nghị: để sinh viên đánh dấu môn đang học kỳ này."""
    curriculum = ci.find_curriculum(student["curriculum_code"])
    done = {sc["course"]["code"] for sc in student["imported_courses"] if sc["status"] == "completed"}
    items = ci.load_source(curriculum, [], {})["items"] if curriculum else []
    items = sorted(items, key=lambda it: (it["recommended_year"] or 99, it["recommended_term"] or 9, it["course"]["code"]))
    return [{"code": it["course"]["code"], "name": it["course"]["name"], "credits": it["course"]["credits"],
             "recommended_year": it["recommended_year"], "recommended_term": it["recommended_term"]}
            for it in items if it["course"]["code"] not in done]


def set_in_progress(student: dict[str, Any], codes: list[str]) -> list[str]:
    """Đánh dấu môn đang học kỳ hiện tại (dán/PDF không có thông tin này). Trả mã bị bỏ qua."""
    done = {sc["course"]["code"] for sc in student["imported_courses"] if sc["status"] == "completed"}
    extra, skipped = [], []
    for code in dict.fromkeys(codes):
        course = ci.course_by_code(code)
        if course is None or code in done:
            skipped.append(code)
        else:
            extra.append({"course": course, "status": "in-progress", "passed_before": False})
    student["student_courses"] = student["imported_courses"] + extra
    student["in_progress"] = [r["course"]["code"] for r in extra]
    return skipped


def short_semester(code: str | None) -> str | None:
    """Mã kỳ myBK 5 số (20261) → mã kỳ của lõi (261)."""
    code = (code or "").strip()
    if len(code) == 5 and code.isdigit():
        return code[2:]
    return code if len(code) == 3 and code.isdigit() else None


def student_courses_from_sso(academic: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Dữ liệu phiên SSO (academic.normalize_academic_data) → trạng thái môn theo luật BK_uni.

    Đã đạt → completed (đang học lại = học cải thiện, vẫn completed như backend `passed_before`);
    trên lịch kỳ này, chưa từng đạt → in-progress; chỉ có lần rớt → failed.
    """
    out, unknown = [], []
    for row in academic.get("courses") or []:
        course = ci.course_by_code(row["course_code"])
        if course is None:
            unknown.append(row["course_code"])
            continue
        if row.get("has_passed_attempt"):
            status = "completed"
        elif row.get("scheduled_current_semester"):
            status = "in-progress"
        elif any(a.get("result") == "failed" for a in row.get("attempts") or []):
            status = "failed"
        else:
            continue
        out.append({"course": course, "status": status, "passed_before": bool(row.get("has_passed_attempt"))})
    return out, sorted(unknown)


def build_input(curriculum_code: str, student_courses: list[dict[str, Any]], dto: dict[str, Any],
                current_semester: str | None = None, admission_year: int | None = None) -> dict[str, Any]:
    curriculum = ci.find_curriculum(curriculum_code)
    if curriculum is None:
        raise ValueError(missing_program_message(curriculum_code))
    src = ci.load_source(curriculum, student_courses,
                         {"admission_year": admission_year, "current_semester": current_semester})
    # Như planner.service.ts của BK_uni: tra mã ô tự do trong danh mục toàn trường.
    found = [ci.course_by_code(item["course_code"]) for item in dto.get("free_choices") or []]
    src["freeCourses"] = [c for c in found if c]
    return ci.build_planner_input(src, dto)


def search_courses(query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Tìm môn trong danh mục toàn trường theo mã hoặc tên (để chọn môn tự chọn tự do)."""
    q = query.strip().lower()
    if len(q) < 2:
        return []
    out = []
    for c in ci._tables()["courses"]:
        if (q in c["code"].lower() or q in (c["name"] or "").lower()) and c["credits"]:
            out.append({"code": c["code"], "name": c["name"], "credits": c["credits"]})
            if len(out) >= limit:
                break
    return out


def solve(payload: dict[str, Any], time_limit: float = TIME_LIMIT) -> dict[str, Any]:
    """Giải một đầu vào đã ghép. Bận thì báo CoreBusy, không xếp hàng vô hạn."""
    from planner.cli import run
    from planner.model.facts import FixtureError
    if not _SLOTS.acquire(timeout=30):
        raise CoreBusy()
    try:
        try:
            return run(payload, "cpsat", time_limit, _relations_snapshot())
        except FixtureError as exc:  # như cli.main: lỗi đầu vào thành INPUT_ERROR, không thành 500
            return {"status": "INPUT_ERROR", "solver": "cpsat", "error": str(exc), "semesters": [],
                    "graduation_semester": None, "violations": []}
    finally:
        _SLOTS.release()
