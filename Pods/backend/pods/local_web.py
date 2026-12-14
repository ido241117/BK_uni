"""Bản web local để kết nối myBK và kiểm tra tiến độ; chưa dùng cho production."""
from __future__ import annotations

from datetime import datetime, timezone

import base64
import logging
import binascii
import secrets
import threading
import time
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Callable, Literal

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StrictBool, StrictInt

from .mybk_client import MyBKSourceError
from .mybk_sso import MyBKSSOError, login_and_read_mybk
from .progress import normalize_progress
from .remaining import summarize_group_progress
from .student_snapshot import prepare_student_snapshot
from .special_conditions import extract_special_conditions
from .offering_history import history_for_course
from .academic import normalize_mybk_academic_responses
from .catalog_reader import read_catalog, read_public_curriculum
from . import outline as outline_mod
from .group_rules_preview import compare_source_group_rules
from .problem_builder import build_experimental_problem
from .solver_input import build_solver_input
from .session_planning import solve_session_experiment
from . import auth, core, settings, store as store_mod
from .settings import db_connect

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
COOKIE = "pods_local_session"
TTL_SECONDS = 30 * 60
# Local: như cũ. Deploy (PODS_PUBLIC_ORIGIN): đúng một origin/host công khai (settings.py).
ORIGINS = settings.allowed_origins()
HOSTS = settings.allowed_hosts()
PUBLIC = settings.is_public()
REDIRECT_HOSTS = settings.redirect_hosts()
# Cloud Run giữ riêng các đường dẫn kết thúc bằng "z" (/healthz trả 404 của Google): dùng thêm /api/health.
HEALTH_PATHS = frozenset({"/healthz", "/api/health"})


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=256)
    password: SecretStr
    semester: str | None = Field(default=None, pattern=r"^[0-9]{5}$")


class ExperimentTerm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[0-9]{4}[123]$")
    enabled: StrictBool
    max_credits: StrictInt | None = Field(default=None, ge=0, le=40)


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terms: list[ExperimentTerm] = Field(min_length=1, max_length=18)
    assumptions: dict[str, str] = Field(default_factory=dict, max_length=200)
    free_allocations: list[str] = Field(default_factory=list, max_length=200)


SEM3 = r"^[0-9]{2}[123]$"
COURSE = r"^[A-Z0-9_]{1,32}$"


class CourseAtSemester(BaseModel):
    model_config = ConfigDict(extra="forbid")
    course_code: str = Field(pattern=COURSE)
    semester_code: str = Field(pattern=SEM3)


class CourseStatus(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    status: Literal["completed", "in-progress", "not-started"]


class CourseStatuses(BaseModel):
    """Lưu một lần mọi thay đổi ở chế độ Hiệu chỉnh (như "Lưu" của BK_uni). "mybk" = bỏ hiệu chỉnh, theo myBK."""
    model_config = ConfigDict(extra="forbid")
    changes: dict[str, Literal["completed", "in-progress", "not-started", "mybk"]] = Field(min_length=1, max_length=300)


class PlannerSettings(BaseModel):
    settings: dict[str, Any]


class CorePlanRequest(BaseModel):
    """Kịch bản gửi lõi BK_uni: cùng tên trường với SolvePlanDto của backend BK_uni (mã kỳ 3 số, vd 261)."""
    model_config = ConfigDict(extra="forbid")
    in_progress_results: dict[str, str] = Field(default_factory=dict, max_length=100)
    max_credits: StrictInt | None = Field(default=None, ge=0, le=40)
    semester_limits: dict[str, dict[str, int]] | None = Field(default=None, max_length=30)
    graduate_by: str | None = Field(default=None, pattern=SEM3)
    locked: list[CourseAtSemester] | None = Field(default=None, max_length=100)
    not_offered: list[CourseAtSemester] | None = Field(default=None, max_length=200)
    summer_opt_in: list[str] | None = Field(default=None, max_length=10)
    skip_semesters: list[str] | None = Field(default=None, max_length=10)
    frozen_semesters: list[str] | None = Field(default=None, max_length=10)
    semester_targets: dict[str, int] | None = Field(default=None, max_length=30)
    assumed_fail: list[CourseAtSemester] | None = Field(default=None, max_length=100)
    offered: list[CourseAtSemester] | None = Field(default=None, max_length=200)
    # Môn tự chọn tự do sinh viên tự chọn (mã bất kỳ trong danh mục toàn trường), như BK_uni T62.
    free_choices: list[CourseAtSemester] | None = Field(default=None, max_length=30)
    # HI (formulation 06/12): môn đã đạt xin học cải thiện, lõi tự chọn kỳ.
    improve: list[Annotated[str, Field(pattern=COURSE)]] | None = Field(default=None, max_length=30)
    preferences: dict[str, Any] | None = None
    previous_plan: dict[str, str] | None = Field(default=None, max_length=300)


class ImportRequest(BaseModel):
    """Tiến độ myBK: chữ dán (Ctrl+A, Ctrl+V trang Tiến độ) hoặc file PDF (base64). Đúng một trong hai."""
    model_config = ConfigDict(extra="forbid")
    text: str | None = Field(default=None, max_length=500_000)
    pdf_base64: str | None = Field(default=None, max_length=7_000_000)  # ~5 MB, giới hạn của bộ đọc


class CoreStudentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    in_progress: list[str] = Field(default_factory=list, max_length=20)
    current_semester: str | None = Field(default=None, pattern=SEM3)
    blocks: dict[str, str] = Field(default_factory=dict, max_length=20)  # mã môn → id khối CTĐT (07/12)


class CurriculumChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=60)


class GoogleLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: str = Field(min_length=20, max_length=4096)


class PlanSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    scenario: CorePlanRequest
    result: dict[str, Any]


def import_view(student: dict[str, Any], parsed: dict[str, Any] | None = None) -> dict[str, Any]:
    """Phần hiển thị của phiên dán/PDF (hoặc tiến độ đã lưu): không có họ tên, MSSV, lớp, GPA."""
    parsed = parsed or {"format": "saved"}
    return {"source": "import", "format": parsed.get("format"), "curriculum_code": student["curriculum_code"],
            "curriculum_name": student["curriculum_name"], "admission_year": student["admission_year"],
            "updated_at": parsed.get("updated_at"), "total_earned": parsed.get("total_earned"),
            "total_required": parsed.get("total_required"),
            "passed_count": sum(1 for r in student["imported_courses"] if r["status"] == "completed"),
            "unknown_codes": student["unknown_codes"], "curriculum_notice": core.curriculum_notice(student),
            "blocks": [{"name": b.get("name"), "required_credits": b.get("required_credits"),
                        "earned_credits": b.get("earned_credits")} for b in parsed.get("blocks") or []]}


def dashboard_from_import(student: dict[str, Any], parsed: dict[str, Any]) -> dict[str, Any]:
    """07/12 (người dùng: lưu hết, Tổng quan đầy đủ như SSO): bản dán/PDF → cùng dạng màn hình Tổng quan của SSO.

    Có họ tên, MSSV, lớp, điểm từng môn như trang Tiến độ myBK; lưu theo tài khoản Google (pods_progress.view).
    """
    view = import_view(student, parsed)
    info = parsed.get("student") or {}
    name = (info.get("full_name") or "").strip()
    groups = []
    for b in parsed.get("blocks") or []:
        courses = [{"code": c["code"], "name": (core.ci.course_by_code(c["code"]) or {}).get("name") or c.get("name") or c["code"],
                    "credits": c.get("credits"), "source_pass_flag": 1 if c.get("passed") else 0,
                    "score": c.get("score"), "letter": c.get("letter")} for c in b.get("courses") or []]
        groups.append({"name": b.get("name"), "type": "TUCHON_TUDO" if b.get("kind") == "TD" else b.get("kind"),
                       "required": b.get("required_credits"), "earned": b.get("earned_credits"), "courses": courses})
    attempts = [{"code": c["code"], "semester": None, "grade": c["score"], "letter": c["letter"]}
                for g in groups for c in g["courses"] if c["score"] or c["letter"]]
    earned, required = parsed.get("total_earned"), parsed.get("total_required")
    view.update({
        "profile": {"name": name or None, "first_name": name.split()[-1].title() if name else None,
                    "student_number": info.get("student_number"), "class_code": info.get("class_code"),
                    "major": parsed.get("specialization") or student.get("curriculum_name"),
                    "cohort": info.get("applied_from_year") or student.get("admission_year"), "department": info.get("faculty")},
        "academic_summary": {"status": "success" if earned is not None else "missing",
                             "credits": f"{earned}/{required}" if earned is not None else None,
                             "gpa_10": info.get("gpa_10"), "gpa_4": info.get("gpa_4")},
        "catalog": {"name": student.get("curriculum_name"), "status": "matched" if student.get("curriculum_code") else "not_found"},
        "groups": groups, "attempts": attempts, "schedule": [], "semester": parsed.get("exported_semester"),
        "source_status": {"progress": "success", "grades": "success" if attempts else "missing", "schedule": "not_in_paste"},
        "overrides": {}})
    return view


def apply_overrides(student: dict[str, Any], overrides: dict[str, str]) -> None:
    """Hiệu chỉnh trạng thái môn (như nút "Hiệu chỉnh" trang Môn học BK_uni): Đạt / Đang học / Chưa học."""
    if not overrides:
        return
    base = student.get("imported_courses")
    if base is None:  # phiên SSO: sửa thẳng danh sách môn
        rows = [r for r in student["student_courses"] if r["course"]["code"] not in overrides]
        for code, status in overrides.items():
            course = core.ci.course_by_code(code)
            if course and status in ("completed", "in-progress"):
                rows.append({"course": course, "status": status, "passed_before": status == "completed"})
        student["student_courses"] = rows
        return
    rows = [r for r in base if r["course"]["code"] not in overrides]
    for code, status in overrides.items():
        course = core.ci.course_by_code(code)
        if course and status == "completed":
            rows.append({"course": course, "status": "completed", "passed_before": True})
    student["imported_courses"] = rows
    doing = [c for c in student.get("in_progress") or [] if overrides.get(c, "in-progress") == "in-progress"]
    doing += [c for c, st in overrides.items() if st == "in-progress" and c not in doing]
    core.set_in_progress(student, doing, student.get("in_progress_blocks") or {})


def _flag(value: Any) -> int:
    return 1 if value in (1, "1", True) else 0


def view_base(view: dict[str, Any]) -> dict[str, Any]:
    """Số liệu myBK gốc của màn hình Tổng quan (cờ đạt từng môn, TC đạt từng khối, tổng TC), chụp lần đầu hiệu chỉnh
    để hiệu chỉnh sau luôn tính lại từ gốc, không cộng dồn sai. Màn hình lưu trước 07/12 đã bị sửa cờ trực tiếp:
    khi đó gốc lấy theo cờ hiện tại (số TC myBK vẫn đúng vì bản cũ không sửa TC)."""
    if "base" not in view:
        flags: dict[str, int] = {}
        for g in view.get("groups") or []:
            for c in g.get("courses") or []:
                if c.get("code"):
                    flags.setdefault(c["code"], _flag(c.get("source_pass_flag")))
        view["base"] = {"flags": flags, "earned": [g.get("earned") for g in view.get("groups") or []],
                        "credits": (view.get("academic_summary") or {}).get("credits")}
    return view["base"]


def refresh_view(view: dict[str, Any]) -> None:
    """Áp hiệu chỉnh lên Tổng quan: cờ đạt từng môn, TC đạt của từng khối và tổng TC tích lũy (07/12: trước đây chỉ
    đổi nhãn, TC không tính lại). Đạt = 1; Đang học / Chưa học = 0; không hiệu chỉnh = theo myBK."""
    base = view_base(view)
    overrides = view.get("overrides") or {}

    def eff(code: str) -> int:
        st = overrides.get(code)
        return base["flags"].get(code, 0) if st is None else int(st == "completed")

    def credits(c: dict[str, Any]) -> int:
        return c["credits"] if isinstance(c.get("credits"), int) else 0

    seen: dict[str, int] = {}
    for g, earned0 in zip(view.get("groups") or [], base["earned"]):
        delta = 0
        for c in g.get("courses") or []:
            code = c.get("code")
            if not code:
                continue
            c["source_pass_flag"] = eff(code)
            d = credits(c) * (eff(code) - base["flags"].get(code, 0))
            delta += d
            seen[code] = d
        if isinstance(earned0, (int, float)):
            g["earned"] = max(0, earned0 + delta)
    total = base.get("credits")
    if isinstance(total, str) and "/" in total:
        got, need = total.split("/", 1)
        if got.strip().isdigit():
            view.setdefault("academic_summary", {})["credits"] = f"{max(0, int(got) + sum(seen.values()))}/{need}"


def apply_status_changes(context: dict[str, Any], view: dict[str, Any] | None, changes: dict[str, str]) -> None:
    """Một nguồn cho trạng thái môn: `overrides` (Hiệu chỉnh) → tiến độ của lõi và màn hình Tổng quan.
    "mybk" = bỏ hiệu chỉnh: lõi quay về trạng thái myBK (đạt nếu myBK báo đạt, còn lại chưa học)."""
    overrides = context.setdefault("overrides", {})
    base_flags = view_base(view)["flags"] if view is not None else {}
    for code, status in changes.items():
        if status == "mybk":
            overrides.pop(code, None)
            core_status = "completed" if base_flags.get(code) else "not-started"
        else:
            overrides[code] = core_status = status
        if context.get("core_student"):  # dán/PDF: tiến độ lõi lưu sẵn, sửa tại chỗ; SSO dựng lại từ overrides
            apply_overrides(context["core_student"], {code: core_status})
    if view is not None:
        view["overrides"] = dict(overrides)
        refresh_view(view)


def core_student(context: dict[str, Any]) -> dict[str, Any]:
    """Tiến độ đưa vào lõi: từ dán/PDF (G2, `context["core_student"]`) hoặc từ phiên SSO."""
    if context.get("core_student"):
        return context["core_student"]
    academic = context.get("academic") or {}
    rows, unknown = core.student_courses_from_sso(academic)
    program = context.get("curriculum_code") or ""
    if context.get("curriculum_override"):  # sinh viên tự chọn CTĐT (PUT /api/curriculum)
        code, name, mode = context["curriculum_override"], context.get("curriculum_override_name"), "manual"
    else:
        found, mode = core.resolve_curriculum(program)
        code, name = (core.curriculum_code_of(found), found["name"]) if found else (None, None)
    student = {"curriculum_code": code, "curriculum_name": name, "requested_program": program or None,
               "curriculum_mode": mode, "student_courses": rows, "unknown_codes": unknown,
               "current_semester": core.short_semester(academic.get("current_semester"))}
    apply_overrides(student, context.get("overrides") or {})
    return student


class Sessions:
    def __init__(self) -> None:
        self._items: dict[str, tuple[float, dict[str, Any], threading.Timer, dict[str, Any] | None]] = {}
        self._lock = threading.Lock()

    def put(self, view: dict[str, Any], previous: str | None, context: dict[str, Any] | None = None) -> str:
        key = secrets.token_urlsafe(32)
        now = time.monotonic()
        timer = threading.Timer(TTL_SECONDS, self.delete, args=(key,))
        timer.daemon = True
        with self._lock:
            stale = [k for k, v in self._items.items() if v[0] <= now or k == previous]
            for old_key in stale:
                self._items.pop(old_key)[2].cancel()
            self._items[key] = (now + TTL_SECONDS, view, timer, context)
            timer.start()
        return key

    def get(self, key: str | None) -> dict[str, Any] | None:
        if not key:
            return None
        now = time.monotonic()
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            if item[0] <= now:
                self._items.pop(key)[2].cancel()
                return None
            return item[1]

    def delete(self, key: str | None) -> None:
        if key:
            with self._lock:
                item = self._items.pop(key, None)
                if item:
                    item[2].cancel()

    def get_context(self, key: str | None) -> dict[str, Any] | None:
        if not key:
            return None
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            if item[0] <= time.monotonic():
                self._items.pop(key)[2].cancel()
                return None
            return item[3]


def make_planning_context(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Keep only the source fields needed for planning, in this local session."""
    prepared = prepare_student_snapshot(snapshot)
    sources = snapshot["sources"]
    progress_response = sources["progress"].get("response")
    progress = normalize_progress(progress_response) if progress_response is not None else None
    if progress is not None:
        rows = [row for group in progress["groups"] for row in group["rows"]] + progress["rows_without_group_id"]
        for row in rows:
            row["course"].pop("diemso", None)
            row["course"].pop("diemchu", None)
    academic = normalize_mybk_academic_responses(sources["grades"].get("response"),
                                                   sources["schedule"].get("response"), snapshot["semester"])
    for course in academic["courses"]:
        for attempt in course["attempts"]:
            attempt.pop("numeric_grade", None)
            attempt.pop("letter_grade", None)
    identity = snapshot["identity_field_check"]
    identity_safe = {"scope": identity["scope"], "authentication_verified": False,
                     "curriculum_code": identity.get("curriculum_code"),
                     **{name: {"status": identity[name]["status"]} for name in ("grades", "schedule", "progress")}}
    return {"curriculum_code": prepared["source_curriculum_code"], "progress": progress,
            "academic": academic, "identity": identity_safe}


def planning_readiness(context: dict[str, Any], catalog: dict[str, Any], public: dict[str, Any]) -> dict[str, Any]:
    """Connect real session data to the experimental input; do not claim a plan."""
    code, progress, academic = context["curriculum_code"], context["progress"], context["academic"]
    missing = [name for name, available in (("progress", progress is not None),
               ("grades", academic["source_availability"]["grades"]),
               ("schedule", academic["source_availability"]["schedule"])) if not available]
    if missing:
        return {"status": "missing_sources", "missing": missing}
    comparison = compare_source_group_rules(progress, public, code)
    draft = build_solver_input(catalog, progress, code, academic, {"terms": []}, identity_report=context["identity"])
    problem = build_experimental_problem(draft, comparison)
    group_names = {group["source_group_id"]: (group["rows"][0]["group"].get("tenkhoikienthuc") or "Khối chưa có tên")
                   for group in progress["groups"] if group["rows"]}
    blockers = [{"code": item["code"], "group_name": group_names.get(item.get("group_id"))}
                for item in problem["blockers"]]
    return {"status": problem["status"], "blockers": blockers,
            "candidate_group_count": sum(g["status"] == "candidate" for g in comparison["groups"]),
            "scope": "input_check_not_a_graduation_plan"}


def lookup_catalog(code: str | None) -> dict[str, Any]:
    if not code:
        return {"status": "unknown"}
    try:
        with db_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""SELECT v.name,v.cohort,v.verification_status
                    FROM pods_catalog.curriculum c JOIN pods_catalog.curriculum_version v ON v.curriculum_id=c.id
                    WHERE c.source_code=%s""", (code,))
                rows = cursor.fetchall()
    except (OSError, psycopg.Error):
        return {"status": "unavailable"}
    if not rows:
        return {"status": "not_found"}
    if len(rows) != 1:
        return {"status": "multiple_versions"}
    name, cohort, verification = rows[0]
    return {"status": "matched", "name": name, "cohort": cohort, "verification": verification}


@lru_cache(maxsize=1)
def _load_history_snapshot() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    root = ROOT / "data" / "bkuni-hoc-vu"
    courses = json.loads((root / "courses.json").read_text(encoding="utf-8"))
    history = json.loads((root / "course_opened_semesters.json").read_text(encoding="utf-8"))
    if not isinstance(courses, list) or not isinstance(history, list):
        raise ValueError("Dữ liệu lịch sử không hợp lệ")
    return courses, history


def lookup_course_history(code: str, target_term: str) -> dict[str, Any]:
    courses, records = _load_history_snapshot()
    return history_for_course(code, target_term, courses, records)


def make_view(snapshot: dict[str, Any], catalog_lookup: Callable[[str | None], dict[str, Any]]) -> dict[str, Any]:
    prepared = prepare_student_snapshot(snapshot)
    info = snapshot["sources"]["student_info"]["response"]["data"]

    def safe_text(value: Any, limit: int = 120) -> str | None:
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            return None
        text = str(value).strip()
        return text if text and len(text) <= limit else None

    major = info.get("major") if isinstance(info.get("major"), dict) else {}
    department = info.get("teachingDep") if isinstance(info.get("teachingDep"), dict) else {}
    first, last = safe_text(info.get("firstName")), safe_text(info.get("lastName"))
    profile = {"first_name": first, "name": " ".join(x for x in (last, first) if x) or None,
               "class_code": safe_text(info.get("classCode")), "major": safe_text(major.get("nameVi")),
               "department": safe_text(department.get("nameVi")), "cohort": safe_text(info.get("applyForYear"))}
    summary_source = snapshot["sources"].get("curriculum_summary", {})
    summary_response = summary_source.get("response") if summary_source.get("status") == "success" else None
    summary_data = summary_response.get("data", {}) if isinstance(summary_response, dict) else {}
    if not isinstance(summary_data, dict):
        summary_data = {}
    academic_summary = {"credits": safe_text(summary_data.get("sotctl"), 40),
                        "gpa_10": safe_text(summary_data.get("tbtlhe10"), 40),
                        "gpa_4": safe_text(summary_data.get("tbtlhe4"), 40),
                        "status": summary_source.get("status", "not_requested")}
    progress_response = snapshot["sources"]["progress"]["response"]
    summaries = {}
    if progress_response is not None:
        normalized = normalize_progress(progress_response)
        summaries = {g["source_group_id"]: g for g in summarize_group_progress(normalized)["groups"]}
    groups = []
    for group in prepared["progress_groups"]:
        rows = group["rows"]
        summary = summaries.get(group["source_group_id"], {}) if group["source_group_id"] is not None else {}
        groups.append({
            "name": rows[0]["source_group_name"] if rows else None,
            "type": rows[0]["source_group_type"] if rows else None,
            "required": summary.get("reported_required_credits"),
            "earned": summary.get("reported_earned_credits"),
            "remaining": summary.get("reported_remaining_credits"),
            "required_courses": summary.get("reported_required_courses"),
            "earned_courses": summary.get("reported_earned_courses"),
            "remaining_courses": summary.get("reported_remaining_courses"),
            "courses": [{"code": row["course_code"], "name": row["course_name"], "credits": row["source_credits"],
                         "source_pass_flag": row["source_pass_flag"]} for row in rows if row["course_code"]],
        })
    return {"semester": prepared["current_semester"], "semester_source": snapshot.get("semester_source", "user_selected"),
            "curriculum_code": prepared["source_curriculum_code"],
            "catalog": catalog_lookup(prepared["source_curriculum_code"]), "profile": profile,
            "academic_summary": academic_summary,
            "source_status": prepared["source_status"], "groups": groups,
            "special_conditions": extract_special_conditions(prepared),
            "schedule": prepared["schedule_course_candidates"],
            "attempts": [{"code": row["course_code"], "semester": row["semester_code"],
                          "grade": row["source_grade_number"], "letter": row["source_grade_letter"],
                          "result": row["interpreted_result"]} for row in prepared["course_attempts"]],
            "needs_review": bool(prepared["issues"]), "plan_available": False}


def create_app(*, connect: Callable[..., dict[str, Any]] = login_and_read_mybk,
               catalog_lookup: Callable[[str | None], dict[str, Any]] = lookup_catalog,
               history_lookup: Callable[[str, str], dict[str, Any]] = lookup_course_history,
               planning_catalog: Callable[[str], dict[str, Any]] = read_catalog,
               public_curriculum: Callable[[str], dict[str, Any]] = read_public_curriculum,
               allow_test_client: bool = False,
               store: Any = "env",
               google_verify: Callable[[str, str], dict[str, str]] = auth.verify_google) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    sessions = Sessions()
    if store == "env":
        store = store_mod.from_env()

    def current_user(request: Request) -> dict[str, str] | None:
        return auth.read_cookie(request.cookies.get(auth.COOKIE)) if store is not None else None

    def set_session_cookie(response: Response, key: str) -> None:
        response.set_cookie(COOKIE, key, httponly=True, samesite="strict", max_age=TTL_SECONDS, path="/",
                            secure=PUBLIC)

    def context_for(request: Request, response: Response) -> dict[str, Any] | None:
        """Phiên tạm 30 phút; hết phiên mà đã đăng nhập Google thì nạp lại tiến độ đã lưu."""
        key = request.cookies.get(COOKIE)
        context = sessions.get_context(key)
        if context is not None:
            return context
        user = current_user(request)
        if user is None:
            return None
        try:  # một lượt đọc cả tiến độ lẫn màn hình đã lưu
            data, saved_view = store.load_progress(user["user_id"])
            if not data:
                return None
            student = store_mod.restore_progress(data)
        except Exception:  # DB lỗi hoặc CTĐT không còn: coi như chưa có tiến độ
            return None
        try:  # màn hình đã lưu lúc đồng bộ/dán; tài khoản lưu trước 07/12 chưa có thì dựng bản tóm tắt
            view = saved_view or import_view(student)
        except Exception:
            view = import_view(student)
        context = {"core_student": student, "curriculum_code": student["curriculum_code"], "progress": None,
                   "academic": {}, "identity": None,
                   "overrides": dict(view.get("overrides") or {})}  # hiệu chỉnh đã lưu (lõi đã áp sẵn)
        request.state.pods_session = sessions.put(view, key, context)
        set_session_cookie(response, request.state.pods_session)
        return context

    def save_progress(request: Request, context: dict[str, Any], user: dict[str, str] | None = None,
                      view: dict[str, Any] | None = None) -> bool:
        """Lưu tiến độ (và màn hình Tổng quan nếu có `view`) vào tài khoản. Không có mật khẩu trong view."""
        user = user or current_user(request)
        if user is None:
            return False
        try:
            student = core_student(context)
            if not student.get("curriculum_code"):
                return False
            if "curriculum_name" not in student:
                found = core.ci.find_curriculum(student["curriculum_code"])
                student = {**student, "curriculum_name": found["name"] if found else None}
            if view is not None:
                view = {**view, "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            store.save_progress(user["user_id"], store_mod.compact_progress(student), view)
            return True
        except Exception:
            return False

    def require_user(request: Request) -> dict[str, str]:
        user = current_user(request)
        if user is None:
            raise HTTPException(status_code=401, detail="Đăng nhập Google để lưu và xem phương án nhé.")
        return user
    def note_missing(student: dict[str, Any]) -> None:
        """2c (07/12): đếm mã CTĐT chưa có. Chỉ mã CTĐT, không gắn tài khoản."""
        code = student.get("requested_program") or ""
        if student.get("curriculum_mode") not in {"closest", "missing"} or not re.fullmatch(r"[A-Z0-9_]{1,60}", code):
            return
        logging.getLogger("pods").info("Mã CTĐT chưa có trong dữ liệu: %s (%s)", code, student["curriculum_mode"])
        if store is not None:
            try:
                store.note_missing_program(code)
            except Exception:
                pass

    connection_slots = threading.BoundedSemaphore(2)
    solving_slot = threading.BoundedSemaphore(1)
    app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        # Never echo submitted credentials in validation error responses.
        return JSONResponse({"detail": "Vui lòng kiểm tra thông tin đã nhập."}, status_code=422)

    try:  # DB lỗi/hết kết nối: báo 503 dễ hiểu, không lộ câu SQL hay dữ liệu (transaction đã tự rollback)
        import psycopg
        from psycopg_pool import PoolTimeout

        @app.exception_handler(psycopg.Error)
        @app.exception_handler(PoolTimeout)
        async def store_error(_request: Request, _exc: Exception) -> JSONResponse:
            return JSONResponse({"detail": "Kho dữ liệu đang bận, bạn thử lại sau ít phút nhé."}, status_code=503)
    except ImportError:
        pass

    @app.middleware("http")
    async def local_guard(request: Request, call_next: Any) -> Response:
        host = request.headers.get("host", "")
        client_host = request.client.host if request.client else ""
        if request.url.path in HEALTH_PATHS:
            return await call_next(request)
        if host in REDIRECT_HOSTS and request.method in {"GET", "HEAD"}:
            target = settings.public_origin() + request.url.path + (f"?{request.url.query}" if request.url.query else "")
            return RedirectResponse(target, status_code=301)
        # Deploy: máy chủ đứng sau proxy HTTPS nên IP client không phải 127.0.0.1; chỉ kiểm host.
        local_client = PUBLIC or client_host in {"127.0.0.1", "::1"}
        if not (allow_test_client and host == "testserver") and (host not in HOSTS or not local_client):
            return JSONResponse({"detail": "Ứng dụng này chỉ chạy trên máy của bạn."}, status_code=403)
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin not in ORIGINS and not (allow_test_client and origin == "http://testserver"):
                return JSONResponse({"detail": "Nguồn yêu cầu không hợp lệ."}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        # HSTS: trình duyệt nhớ 1 năm chỉ vào bằng HTTPS; qua HTTP (localhost) trình duyệt bỏ qua header này.
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"  # Google Sign-In cần origin
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' https://fonts.googleapis.com https://accounts.google.com/gsi/style; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https://*.googleusercontent.com; script-src 'self' https://accounts.google.com/gsi/client; frame-src https://accounts.google.com/gsi/; connect-src 'self' https://accounts.google.com/gsi/; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.get("/healthz")
    @app.get("/api/health")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config")
    def config() -> dict[str, Any]:
        """Giao diện đọc để ẩn SSO / đăng nhập Google khi máy chủ tắt."""
        return {"sso_enabled": settings.sso_enabled(),
                "google_client_id": auth.client_id() if store is not None else None}

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONTEND / "index.html")

    @app.get("/roadmap")
    def roadmap() -> FileResponse:
        return FileResponse(FRONTEND / "roadmap.html")

    @app.get("/privacy")
    def privacy() -> FileResponse:
        """Chính sách quyền riêng tư: Google bắt buộc có URL này để đưa đăng nhập Google sang In production (10/12)."""
        return FileResponse(FRONTEND / "privacy.html")

    @app.get("/api/session")
    def get_session(request: Request, response: Response) -> dict[str, Any]:
        view = sessions.get(request.cookies.get(COOKIE))
        if view is None and context_for(request, response) is not None:
            view = sessions.get(request.state.pods_session)
        if view is None:
            return {"connected": False}
        return {"connected": True, "data": view}

    @app.get("/api/course-history/{course_code}")
    def course_history(course_code: str, request: Request, target_term: str = Query(pattern=r"^(?:[0-9]{3}|[0-9]{5})$")) -> dict[str, Any]:
        if sessions.get(request.cookies.get(COOKIE)) is None:
            raise HTTPException(status_code=401, detail="Hãy kết nối myBK trước nhé.")
        code = course_code.strip().upper()
        if not re.fullmatch(r"[A-Z0-9_]{1,32}", code):
            raise HTTPException(status_code=422, detail="Mã môn không hợp lệ.")
        try:
            return history_lookup(code, target_term)
        except (OSError, json.JSONDecodeError):
            raise HTTPException(status_code=503, detail="Chưa đọc được lịch sử mở môn.") from None
        except ValueError:
            raise HTTPException(status_code=422, detail="Mã học kỳ hoặc dữ liệu lịch sử không hợp lệ.") from None

    @app.get("/api/planning-readiness")
    def get_planning_readiness(request: Request) -> dict[str, Any]:
        context = sessions.get_context(request.cookies.get(COOKIE))
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy kết nối myBK trước nhé.")
        code = context["curriculum_code"]
        if not code:
            return {"status": "curriculum_missing"}
        try:
            return planning_readiness(context, planning_catalog(code), public_curriculum(code))
        except (OSError, psycopg.Error):
            return {"status": "catalog_unavailable"}
        except (ValueError, KeyError, TypeError):
            return {"status": "data_needs_review"}

    @app.get("/api/free-allocation-options")
    def free_allocation_options(request: Request) -> dict[str, Any]:
        context = sessions.get_context(request.cookies.get(COOKIE))
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy kết nối myBK trước nhé.")
        code, progress = context["curriculum_code"], context["progress"]
        if not code or progress is None:
            return {"courses": []}
        try:
            catalog, public = planning_catalog(code), public_curriculum(code)
            comparison = compare_source_group_rules(progress, public, code)
            free = [r for r in comparison["groups"] if r.get("status") == "candidate" and r.get("candidate_rule") == "free_credits_only"]
            selectable = {r["source_group_id"] for r in comparison["groups"] if r.get("status") == "candidate" and r.get("candidate_rule") == "select_from_list"}
            draft = build_solver_input(catalog, progress, code, context["academic"], {"terms": []}, identity_report=context["identity"])
            preview = draft["student"].get("conditional_progress_preview") or {}
            courses = [c["course_code"] for c in preview.get("course_checks", []) if c.get("status") == "conditional_credit_candidate" and c.get("source_group_id") in selectable]
            return {"courses": courses if len(free) == 1 else []}
        except (OSError, psycopg.Error, ValueError, KeyError, TypeError):
            return {"courses": []}

    @app.post("/api/experimental-plan")
    def experimental_plan(payload: ExperimentRequest, request: Request) -> dict[str, Any]:
        context = sessions.get_context(request.cookies.get(COOKIE))
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy kết nối myBK trước nhé.")
        if not solving_slot.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="Một lượt tính đang chạy. Hãy thử lại sau nhé.")
        try:
            code = context["curriculum_code"]
            if not code:
                return {"status": "curriculum_missing"}
            try:
                return solve_session_experiment(context, planning_catalog(code), public_curriculum(code),
                    [term.model_dump() for term in payload.terms], payload.assumptions, payload.free_allocations)
            except (OSError, psycopg.Error):
                return {"status": "catalog_unavailable"}
            except (ValueError, KeyError, TypeError):
                return {"status": "data_needs_review"}
        finally:
            solving_slot.release()

    @app.post("/api/core-plan")
    def core_plan(payload: CorePlanRequest, request: Request, response: Response) -> dict[str, Any]:
        """G1: lộ trình từ dịch vụ Pods Solver, cùng kết quả như trang Gợi ý của BK_uni."""
        context = context_for(request, response)
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy đưa tiến độ myBK lên trước nhé.")
        student = core_student(context)
        if not student.get("curriculum_code"):
            return {"status": "curriculum_missing"}
        try:
            built = core.build_input(student["curriculum_code"], student["student_courses"],
                                     payload.model_dump(exclude_none=True), student.get("current_semester"),
                                     student.get("admission_year"))
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        try:
            result = core.solve(built)
        except core.SolverUnavailable:
            raise HTTPException(status_code=503, detail="Dịch vụ lập kế hoạch tạm thời gián đoạn.") from None
        except core.CoreBusy:
            raise HTTPException(status_code=429, detail="Máy chủ đang tính cho nhiều bạn. Thử lại sau ít giây nhé.") from None
        current = built["student"]["current_semester"]
        return {"status": "ok", "result": result, "unknown_codes": student.get("unknown_codes", []),
                "curriculum_code": student["curriculum_code"], "current_semester": current,
                "horizon": [s for s in built["semesters"] if s > current],
                "in_progress": [r["course"]["code"] for r in student["student_courses"] if r["status"] == "in-progress"],
                "names": {c["code"]: c["name"] for c in built["courses"]},
                "blocks": core.block_summary(built, payload.model_dump(exclude_none=True)),
                "recommended": core.recommended_semesters(built)}

    @app.get("/api/course-search")
    def course_search(request: Request, q: str = "") -> dict[str, Any]:
        """Danh mục môn toàn trường (dữ liệu công khai), để chọn môn cho ô tự chọn tự do / ghim môn.
        Có phiên thì ghi kèm khối của môn theo CTĐT của sinh viên (ngoài CTĐT = Tự chọn tự do)."""
        courses = core.search_courses(q[:60])
        context = sessions.get_context(request.cookies.get(COOKIE))
        code = core_student(context).get("curriculum_code") if context else None
        if code:
            labels = core.course_block_labels(code)
            for c in courses:
                c["block"] = labels.get(c["code"], "Tự chọn tự do")
        return {"courses": courses}

    @app.post("/api/import")
    def import_progress(payload: ImportRequest, request: Request, response: Response) -> dict[str, Any]:
        """G2: dán trang Tiến độ myBK hoặc tải PDF, đọc bằng bộ đọc của BK_uni."""
        from .mybk import MybkError, parse_bytes
        if (payload.text is None) == (payload.pdf_base64 is None):
            raise HTTPException(status_code=422, detail="Gửi nội dung dán hoặc file PDF, một trong hai.")
        if payload.text is not None:
            data = payload.text.encode("utf-8")
        else:
            try:
                data = base64.b64decode(payload.pdf_base64, validate=True)
            except (binascii.Error, ValueError):
                raise HTTPException(status_code=422, detail="File PDF gửi lên bị hỏng. Chọn lại file nhé.") from None
            if not data.startswith(b"%PDF-"):
                raise HTTPException(status_code=422, detail="Chỉ nhận file PDF tiến độ tải từ myBK.")
        try:
            parsed = parse_bytes(data)
            student = core.student_from_import(parsed)
        except (MybkError, ValueError) as error:
            # Thông báo của bộ đọc chỉ nói về định dạng/mã môn, không chứa điểm hay họ tên.
            raise HTTPException(status_code=422, detail=str(error)) from None
        except Exception:
            raise HTTPException(status_code=422, detail="Chưa đọc được nội dung này. Hãy copy cả trang Tiến độ myBK (Ctrl+A) rồi dán lại.") from None
        finally:
            del data
        view = dashboard_from_import(student, parsed)
        del parsed
        note_missing(student)
        context = {"core_student": student, "curriculum_code": student["curriculum_code"], "progress": None,
                   "academic": {}, "identity": None}
        set_session_cookie(response, sessions.put(view, request.cookies.get(COOKIE), context))
        return {"connected": True, "data": view, "saved": save_progress(request, context, view=view)}

    @app.get("/api/core-student")
    def get_core_student(request: Request, response: Response) -> dict[str, Any]:
        """Tiến độ lõi đang dùng + các môn chưa đạt để sinh viên đánh dấu đang học."""
        context = context_for(request, response)
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy đưa tiến độ myBK lên trước nhé.")
        student = core_student(context)
        if "imported_courses" not in student:  # phiên SSO: môn đang học đã lấy từ thời khóa biểu
            return {"source": "sso", "curriculum_code": student.get("curriculum_code"),
                    "current_semester": student.get("current_semester"), "remaining": [],
                    "in_progress": [r["course"]["code"] for r in student["student_courses"] if r["status"] == "in-progress"]}
        return {"source": "import", "curriculum_code": student["curriculum_code"],
                "current_semester": student["current_semester"], "in_progress": student["in_progress"],
                "remaining": core.remaining_courses(student) if student["curriculum_code"] else [],
                "blocks": core.curriculum_blocks(student["curriculum_code"]),
                "in_progress_blocks": student.get("in_progress_blocks") or {},
                "in_progress_courses": [{k: c[k] for k in ("code", "name", "credits")}
                                        for c in map(core.ci.course_by_code, student["in_progress"]) if c]}

    @app.put("/api/core-student")
    def update_core_student(payload: CoreStudentUpdate, request: Request, response: Response) -> dict[str, Any]:
        context = context_for(request, response)
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy đưa tiến độ myBK lên trước nhé.")
        student = context.get("core_student")
        if not student:
            raise HTTPException(status_code=409, detail="Phiên SSO đã lấy môn đang học từ thời khóa biểu.")
        if any(not re.fullmatch(COURSE, code) for code in [*payload.in_progress, *payload.blocks]):
            raise HTTPException(status_code=422, detail="Mã môn không hợp lệ.")
        skipped = core.set_in_progress(student, payload.in_progress, payload.blocks)
        if payload.current_semester:
            student["current_semester"] = payload.current_semester
        # 07/12: popup "Môn đang học" và Hiệu chỉnh ở Tổng quan dùng chung `overrides` (trước đây mỗi nơi một danh sách).
        key = getattr(request.state, "pods_session", None) or request.cookies.get(COOKIE)
        view = sessions.get(key)
        base_flags = view_base(view)["flags"] if view is not None else {}
        overrides = context.setdefault("overrides", {})
        now = set(student["in_progress"])
        for code in now:
            overrides[code] = "in-progress"
        for code, status in list(overrides.items()):
            if status == "in-progress" and code not in now:  # bỏ tick: về myBK; myBK báo đạt thì ghi rõ Chưa học
                if base_flags.get(code):
                    overrides[code] = "not-started"
                else:
                    overrides.pop(code)
        if view is not None:
            view["overrides"] = dict(overrides)
            refresh_view(view)
        return {"in_progress": student["in_progress"], "in_progress_blocks": student["in_progress_blocks"],
                "skipped": skipped, "current_semester": student["current_semester"],
                "saved": save_progress(request, context, view=view)}

    def change_statuses(changes: dict[str, str], request: Request, response: Response) -> dict[str, Any]:
        context = context_for(request, response)
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy đưa tiến độ myBK lên trước nhé.")
        clean = {}
        for raw, status in changes.items():
            code = raw.strip().upper()
            if not re.fullmatch(COURSE, code) or core.ci.course_by_code(code) is None:
                raise HTTPException(status_code=422, detail=f"Pods chưa có môn {code[:20]} trong danh mục.")
            clean[code] = status
        key = getattr(request.state, "pods_session", None) or request.cookies.get(COOKIE)
        view = sessions.get(key)
        apply_status_changes(context, view, clean)
        return {"changes": clean, "overrides": context["overrides"],
                "summary": (view or {}).get("academic_summary"), "groups": (view or {}).get("groups"),
                "saved": save_progress(request, context, view=view)}

    @app.put("/api/course-status")
    def course_status(payload: CourseStatus, request: Request, response: Response) -> dict[str, Any]:
        """Hiệu chỉnh một môn (giữ cho tương thích); trang dùng /api/course-statuses."""
        return change_statuses({payload.code: payload.status}, request, response)

    @app.put("/api/course-statuses")
    def course_statuses(payload: CourseStatuses, request: Request, response: Response) -> dict[str, Any]:
        """Lưu mọi thay đổi của chế độ Hiệu chỉnh một lần; lõi, Tổng quan (TC khối, tổng TC) và tài khoản cùng cập nhật."""
        return change_statuses(dict(payload.changes), request, response)

    @app.get("/api/curricula")
    def curricula() -> dict[str, Any]:
        """Danh sách CTĐT có trong dữ liệu (công khai), để chọn khi Pods không có đúng CTĐT của sinh viên."""
        return {"curricula": core.ci.list_curricula()}

    @app.put("/api/curriculum")
    def choose_curriculum(payload: CurriculumChoice, request: Request, response: Response) -> dict[str, Any]:
        """2b (07/12): sinh viên tự chọn CTĐT để tính khi Pods không có đúng mã myBK của họ."""
        context = context_for(request, response)
        if context is None:
            raise HTTPException(status_code=401, detail="Hãy đưa tiến độ myBK lên trước nhé.")
        found = core.ci.find_curriculum(payload.code.strip())
        if found is None:
            raise HTTPException(status_code=422, detail="Không có chương trình này trong dữ liệu Pods.")
        key = getattr(request.state, "pods_session", None) or request.cookies.get(COOKIE)
        view = dict(sessions.get(key) or {})
        if context.get("core_student"):
            student = context["core_student"]
            core.use_curriculum(student, found, "manual")
            context["curriculum_code"] = student["curriculum_code"]
            view.update(curriculum_code=student["curriculum_code"], curriculum_name=student["curriculum_name"])
        else:  # phiên SSO
            context["curriculum_override"] = core.curriculum_code_of(found)
            context["curriculum_override_name"] = found["name"]
            student = core_student(context)
        view["curriculum_notice"] = core.curriculum_notice(student)
        view.pop("saved_at", None)
        set_session_cookie(response, sessions.put(view, key, context))
        return {"connected": True, "data": view, "saved": save_progress(request, context, view=view)}

    @app.post("/api/connect")
    def connect_mybk(payload: Credentials, request: Request, response: Response) -> dict[str, Any]:
        if not settings.sso_enabled():
            raise HTTPException(status_code=403, detail="Máy chủ đang tắt đồng bộ SSO. Bạn dùng cách dán nội dung hoặc tải PDF myBK nhé.")
        if not connection_slots.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="Có một lượt kết nối khác đang chạy. Thử lại sau nhé.")
        try:
            password = payload.password.get_secret_value()
            if not password or len(password) > 1024:
                raise HTTPException(status_code=422, detail="Vui lòng kiểm tra tài khoản và mật khẩu.")
            try:
                snapshot = connect(payload.username, password, payload.semester)
                del password
                view = make_view(snapshot, catalog_lookup)
                context = make_planning_context(snapshot)
                del snapshot
                sso_student = core_student(context)
                view["curriculum_notice"] = core.curriculum_notice(sso_student)
                note_missing(sso_student)
            except MyBKSourceError as error:
                if error.reason == "current_semester_unavailable":
                    raise HTTPException(status_code=422, detail="myBK chưa xác định được học kỳ hiện tại. Bạn có thể mở phần chọn kỳ khác và nhập mã kỳ nhé.") from None
                raise HTTPException(status_code=502, detail="Không kết nối được myBK. Hãy kiểm tra thông tin và thử lại.") from None
            except MyBKSSOError:
                raise HTTPException(status_code=502, detail="Không kết nối được myBK. Hãy kiểm tra thông tin và thử lại.") from None
            except ValueError:
                raise HTTPException(status_code=422, detail="Dữ liệu myBK chưa thể đọc an toàn. Vui lòng thử lại sau.") from None
            except Exception:
                raise HTTPException(status_code=502, detail="Chưa thể kết nối myBK lúc này. Vui lòng thử lại sau.") from None
            set_session_cookie(response, sessions.put(view, request.cookies.get(COOKIE), context))
            return {"connected": True, "data": view, "saved": save_progress(request, context, view=view)}
        finally:
            connection_slots.release()

    @app.get("/api/me")
    def me(request: Request) -> dict[str, Any]:
        user = current_user(request)
        if user is None:
            return {"logged_in": False, "login_available": store is not None and auth.client_id() is not None}
        return {"logged_in": True, "email": user["email"]}

    @app.post("/api/auth/google")
    def login_google(payload: GoogleLogin, request: Request, response: Response) -> dict[str, Any]:
        client = auth.client_id()
        if store is None or client is None:
            raise HTTPException(status_code=404, detail="Máy chủ chưa bật đăng nhập Google.")
        try:
            who = google_verify(payload.credential, client)
        except auth.AuthError as error:
            raise HTTPException(status_code=401, detail=str(error)) from None
        try:
            user_id = store.upsert_user(who["sub"], who["email"])
        except Exception:
            raise HTTPException(status_code=503, detail="Chưa lưu được tài khoản. Thử lại sau nhé.") from None
        response.set_cookie(auth.COOKIE, auth.make_cookie(user_id, who["email"]), httponly=True, samesite="lax",
                            max_age=auth.TTL_SECONDS, path="/", secure=PUBLIC)
        # Đang có tiến độ trong phiên tạm (dán trước khi đăng nhập) thì lưu luôn vào tài khoản.
        context = sessions.get_context(request.cookies.get(COOKIE))
        saved = False
        if context is not None:
            saved = save_progress(request, context, {"user_id": user_id, "email": who["email"]},
                                  view=sessions.get(request.cookies.get(COOKIE)))
        return {"logged_in": True, "email": who["email"], "saved": saved}

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response) -> dict[str, bool]:
        sessions.delete(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE, path="/", samesite="strict")
        response.delete_cookie(auth.COOKIE, path="/", samesite="lax")
        return {"logged_in": False}

    @app.delete("/api/me")
    def delete_me(request: Request, response: Response) -> dict[str, bool]:
        """P5: xóa tài khoản, tiến độ, mọi phương án đã lưu; xóa luôn phiên tạm."""
        user = require_user(request)
        try:
            store.delete_user(user["user_id"])
        except Exception:
            raise HTTPException(status_code=503, detail="Chưa xóa được. Thử lại sau nhé.") from None
        sessions.delete(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE, path="/", samesite="strict")
        response.delete_cookie(auth.COOKIE, path="/", samesite="lax")
        return {"deleted": True}

    # Chi tiết môn (như CourseDrawer của BK_uni): đề cương + kỳ đã mở, từ schema bk_uni trong DB Pods. Dữ liệu học vụ
    # công khai, không cần đăng nhập.
    @app.get("/api/course-detail/{course_code}")
    def course_detail(course_code: str, request: Request) -> dict[str, Any]:
        """07/12: thêm tên, TC, khối và quan hệ theo CTĐT của sinh viên (có phiên), để tra một môn bất kỳ từ Tổng quan."""
        code = course_code.strip().upper()
        if not re.fullmatch(r"[A-Z0-9_]{2,20}", code):
            raise HTTPException(status_code=422, detail="Mã môn không hợp lệ.")
        known = core.ci.course_by_code(code)
        context = sessions.get_context(request.cookies.get(COOKIE))
        curriculum = core_student(context).get("curriculum_code") if context else None
        out: dict[str, Any] = {"code": code, "name": known["name"] if known else None,
                               "credits": known["credits"] if known else None, "opened": [], "outline": None,
                               "relations": core.course_relations(curriculum, code), "curriculum_code": curriculum,
                               "block": core.course_block_labels(curriculum).get(code, "Tự chọn tự do") if curriculum else None}
        found = store.course_detail(code) if store is not None else None
        if found:
            o = found.get("outline")
            out["opened"] = found.get("opened") or []
            out["outline"] = {"version": o["version"], "applies_from": o["applies_from"],
                              "sections": outline_mod.sections(o["content"] or {})} if o else None
        return out

    # Trạng thái trang Lộ trình theo tài khoản (như `GET/PUT /plans/settings` của BK_uni).
    @app.get("/api/planner-settings")
    def get_planner_settings(request: Request) -> dict[str, Any]:
        user = require_user(request)
        return {"settings": store.get_settings(user["user_id"])}

    @app.put("/api/planner-settings")
    def put_planner_settings(payload: PlannerSettings, request: Request) -> dict[str, Any]:
        user = require_user(request)
        if len(json.dumps(payload.settings)) > 50_000:
            raise HTTPException(status_code=413, detail="Cài đặt quá lớn.")
        store.save_settings(user["user_id"], payload.settings)
        return {"saved": True}

    @app.get("/api/plans")
    def list_plans(request: Request) -> dict[str, Any]:
        user = require_user(request)
        return {"plans": store.list_plans(user["user_id"])}

    @app.post("/api/plans")
    def save_plan(payload: PlanSave, request: Request) -> dict[str, Any]:
        user = require_user(request)
        if len(json.dumps(payload.result)) > 300_000:
            raise HTTPException(status_code=413, detail="Phương án quá lớn.")
        if not payload.name.strip():
            raise HTTPException(status_code=422, detail="Đặt tên cho phương án nhé.")
        try:
            plan_id = store.add_plan(user["user_id"], payload.name.strip(),
                                     payload.scenario.model_dump(exclude_none=True), payload.result)
        except LookupError:
            raise HTTPException(status_code=401, detail="Tài khoản không còn, hãy đăng nhập lại.") from None
        return {"id": plan_id}

    @app.get("/api/plans/{plan_id}")
    def get_plan(plan_id: str, request: Request) -> dict[str, Any]:
        user = require_user(request)
        if not re.fullmatch(r"[0-9a-f-]{36}", plan_id):
            raise HTTPException(status_code=404, detail="Không có phương án này.")
        plan = store.get_plan(user["user_id"], plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="Không có phương án này.")
        return plan

    @app.delete("/api/plans/{plan_id}")
    def delete_plan(plan_id: str, request: Request) -> dict[str, bool]:
        user = require_user(request)
        if not re.fullmatch(r"[0-9a-f-]{36}", plan_id) or not store.delete_plan(user["user_id"], plan_id):
            raise HTTPException(status_code=404, detail="Không có phương án này.")
        return {"deleted": True}

    @app.post("/api/disconnect")
    def disconnect(request: Request, response: Response) -> dict[str, bool]:
        sessions.delete(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE, path="/", samesite="strict")
        return {"connected": False}

    return app


app = create_app()
