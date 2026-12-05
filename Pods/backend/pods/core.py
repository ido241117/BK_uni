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
        raise ValueError(f"Chưa có chương trình {curriculum_code} trong dữ liệu")
    src = ci.load_source(curriculum, student_courses,
                         {"admission_year": admission_year, "current_semester": current_semester})
    return ci.build_planner_input(src, dto)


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
