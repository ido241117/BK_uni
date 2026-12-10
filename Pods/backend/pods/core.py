"""Gọi bộ gợi ý lộ trình từ Pods (G1, 05/12; bộ tham lam 10/12).

Mặc định là bộ tham lam `pods/greedy.py` (chép từ BK_uni nhánh prod). `PODS_SOLVER=cpsat` dùng lõi CP-SAT
`pipeline/planner` như trước (còn lỗi, chưa đưa người dùng thật).

Luồng: tiến độ sinh viên → `core_input.load_source` + `build_planner_input` (y như backend BK_uni)
→ `planner.cli.run` (đúng hàm backend BK_uni gọi qua `python -m planner.cli`) → kết quả JSON như web BK_uni nhận.
"""
from __future__ import annotations

import re
import sys
import threading
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import core_input as ci
from . import greedy
from .settings import solver_name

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


def resolve_curriculum(program: str) -> tuple[dict[str, Any] | None, str | None]:
    """Mã CTĐT myBK → (CTĐT trong bản chụp, cách tìm). Cách tìm: None = đúng mã (hoặc bảng đối chiếu mã),
    "closest" = dùng tạm CTĐT gần nhất (vd CLC → đại trà cùng ngành, khóa), "missing" = không đoán được."""
    found = ci.find_curriculum(program) or ci.find_curriculum(_program_map().get(program, ""))
    if found:
        return found, None
    found = ci.closest_curriculum(program)
    return (found, "closest") if found else (None, "missing")


def curriculum_code_of(curriculum: dict[str, Any]) -> str:
    return curriculum.get("source_code") or curriculum["code"]


def use_curriculum(student: dict[str, Any], curriculum: dict[str, Any] | None, mode: str | None) -> None:
    """Gắn CTĐT dùng để tính cho tiến độ (đổi CTĐT thì khối đã chọn cho môn đang học không còn hợp lệ)."""
    student["curriculum_code"] = curriculum_code_of(curriculum) if curriculum else None
    student["curriculum_name"] = curriculum["name"] if curriculum else None
    student["curriculum_mode"] = mode
    if student.get("in_progress_blocks"):
        set_in_progress(student, student.get("in_progress") or [], {})


def curriculum_notice(student: dict[str, Any]) -> dict[str, Any] | None:
    """Cảnh báo khi không dùng đúng CTĐT của sinh viên: mã myBK, CTĐT đang dùng tạm, môn đã đạt không có trong đó."""
    mode = student.get("curriculum_mode")
    if not mode:
        return None
    outside: list[str] = []
    if student.get("curriculum_code"):
        curriculum = ci.find_curriculum(student["curriculum_code"])
        inside = {it["course"]["code"] for it in ci.load_source(curriculum, [], {})["items"]} if curriculum else set()
        outside = sorted(r["course"]["code"] for r in student.get("imported_courses") or student["student_courses"]
                         if r["status"] == "completed" and r["course"]["code"] not in inside)
    return {"requested": student.get("requested_program"), "used": student.get("curriculum_code"),
            "used_name": student.get("curriculum_name"), "mode": mode, "outside": outside}


def curriculum_blocks(curriculum_code: str | None) -> list[dict[str, str]]:
    """Khối trong CTĐT của sinh viên, để chọn "tính vào khối" cho môn đang học (như ô T46 trang Môn học BK_uni)."""
    curriculum = ci.find_curriculum(curriculum_code or "")
    if curriculum is None:
        return []
    groups = ci.load_source(curriculum, [], {})["groups"]
    name = {g["id"]: g["name"] for g in groups}
    out = [{"id": ci.REQUIRED_BLOCK, "name": "Bắt buộc"}]
    for g in groups:
        parent = name.get(g["parent_group_id"]) if g.get("parent_group_id") else None
        label = g["name"] if not parent or g["name"].startswith(parent) else f"{parent} › {g['name']}"
        out.append({"id": g["id"], "name": label})
    return out


@lru_cache(maxsize=64)
def course_block_labels(curriculum_code: str) -> dict[str, str]:
    """Mã môn → khối của môn trong CTĐT này (để hiện khi sinh viên tự ghim môn). Môn ngoài CTĐT: Tự chọn tự do.

    Quét toàn bản chụp 07/12: 150 trường hợp môn nằm ở hơn một khối (không lồng nhau), đều là khối của các chuyên
    ngành khác nhau: khi đó hiện tên gốc của khối cha chung (vd "Chuyên ngành - nhóm C ..."). Còn ca không có khối cha
    chung thì mới ghép tên "A / B" (quét 132 CTĐT ngày 07/12: không còn ca nào).
    """
    curriculum = ci.find_curriculum(curriculum_code)
    if curriculum is None:
        return {}
    src = ci.load_source(curriculum, [], {})
    groups = {g["id"]: g for g in src["groups"]}
    parents = lambda g: {p for p in [groups[g].get("parent_group_id")] if p}  # noqa: E731
    by_course: dict[str, set[str]] = {}
    for g in src["groups"]:
        for course_id in g["member_course_ids"]:
            by_course.setdefault(course_id, set()).add(g["id"])
    out = {}
    for it in src["items"]:
        gs = by_course.get(it["course"]["id"], set())
        leaves = {g for g in gs if not any(g in parents(h) for h in gs if h != g)}
        if len(leaves) > 1:
            # 07/12 (người dùng: hiện tên gốc): môn nằm ở khối con của nhiều chuyên ngành → tên gốc khối cha chung.
            common = set.intersection(*(parents(g) for g in leaves))
            if len(common) == 1:
                leaves = common
        out[it["course"]["code"]] = " / ".join(sorted(groups[g]["name"] for g in leaves)) if leaves else "Bắt buộc"
    return out


def student_from_import(parsed: dict[str, Any]) -> dict[str, Any]:
    """Kết quả bộ đọc myBK → tiến độ cho lõi (`context["core_student"]`).

    Chỉ giữ mã CTĐT, khóa (suy từ MSSV, không giữ MSSV), trạng thái môn. Không giữ họ tên, MSSV, lớp, GPA.
    Mã CTĐT myBK = `curricula.source_code`; không khớp thì tra `mybk-program-map.json` như backend BK_uni.
    """
    program = parsed.get("official_program_code") or ""
    curriculum, mode = resolve_curriculum(program)
    rows, unknown = student_courses_from_import(parsed)
    # 07/12: mã không có (vd CLC) không còn báo lỗi: dùng tạm CTĐT gần nhất, hoặc để sinh viên tự chọn.
    student = {"requested_program": program or None, "admission_year": parsed.get("cohort_hint"),
               "imported_courses": rows, "student_courses": rows, "in_progress": [], "in_progress_blocks": {},
               "unknown_codes": unknown, "current_semester": ci.current_semester()}
    use_curriculum(student, curriculum, mode)
    return student


def remaining_courses(student: dict[str, Any]) -> list[dict[str, Any]]:
    """Môn trong CTĐT chưa đạt, theo năm/kỳ khuyến nghị: để sinh viên đánh dấu môn đang học kỳ này."""
    curriculum = ci.find_curriculum(student["curriculum_code"])
    done = {sc["course"]["code"] for sc in student["imported_courses"] if sc["status"] == "completed"}
    items = ci.load_source(curriculum, [], {})["items"] if curriculum else []
    items = sorted(items, key=lambda it: (it["recommended_year"] or 99, it["recommended_term"] or 9, it["course"]["code"]))
    return [{"code": it["course"]["code"], "name": it["course"]["name"], "credits": it["course"]["credits"],
             "recommended_year": it["recommended_year"], "recommended_term": it["recommended_term"]}
            for it in items if it["course"]["code"] not in done]


def set_in_progress(student: dict[str, Any], codes: list[str], blocks: dict[str, str] | None = None) -> list[str]:
    """Đánh dấu môn đang học kỳ hiện tại (dán/PDF không có thông tin này). Trả mã bị bỏ qua.

    Môn bất kỳ trong danh mục toàn trường, kể cả ngoài CTĐT (như BK_uni). `blocks`: mã môn → id khối của CTĐT
    sinh viên ("required" = Bắt buộc) để lõi tính môn vào khối đó (`counted_block`); id lạ thì để lõi tự xếp.
    """
    done = {sc["course"]["code"] for sc in student["imported_courses"] if sc["status"] == "completed"}
    valid = {b["id"] for b in curriculum_blocks(student.get("curriculum_code"))} if blocks else set()
    extra, skipped, chosen = [], [], {}
    for code in dict.fromkeys(codes):
        course = ci.course_by_code(code)
        if course is None or code in done:
            skipped.append(code)
            continue
        row = {"course": course, "status": "in-progress", "passed_before": False}
        if blocks and blocks.get(code) in valid:
            row["counted_block"] = chosen[code] = blocks[code]
        extra.append(row)
    student["student_courses"] = student["imported_courses"] + extra
    student["in_progress"] = [r["course"]["code"] for r in extra]
    student["in_progress_blocks"] = chosen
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


def recommended_semesters(built: dict[str, Any]) -> dict[str, str]:
    """Mã môn → kỳ theo kế hoạch giảng dạy (cùng công thức S12 của lõi), cho bảng so sánh "Kế hoạch giảng dạy"."""
    from planner.model.facts import teaching_plan_targets
    return teaching_plan_targets(built)


def block_summary(built: dict[str, Any], dto: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Khối tự chọn cấp trên (tên khối như lõi trả ở `course.block`): cần bao nhiêu TC, đã đạt bao nhiêu (kể cả môn
    đang học giả định đậu), các môn chưa đạt trong khối. Để ô "Tự chọn · khối" cho sinh viên tự chọn môn (07/12)."""
    results = dto.get("in_progress_results") or {}
    done = {sc["course_code"] for sc in built["student"]["student_courses"]
            if sc["status"] == "completed" or (sc["status"] == "in-progress" and results.get(sc["course_code"], "pass") == "pass")}
    info = {c["code"]: c for c in built["courses"]}
    credits = lambda codes: sum(info[c]["credits"] or 0 for c in codes if c in info)  # noqa: E731
    top = [g for g in built["course_groups"] if g["kind"] == "elective" and not g.get("parent")]
    # Khối "Tự chọn tự do" (pool any) không có danh sách môn: tính như lõi (planner/model/normalize.py bước 3):
    # TC học vượt các nhóm tự chọn có danh sách, rồi môn ngoài CTĐT đã đạt (vd IM3047 với KHMT) hoặc môn sinh viên
    # chỉ định tính vào khối này. Trước 08/12 chỉ đếm thành viên → luôn 0, ô hiện "còn 9/9" dù đã đạt môn ngoài CTĐT.
    in_curriculum = {cc["course_code"] for cc in built["curriculum_courses"]}
    any_names = {g["name"] for g in top if g.get("pool_scope") == "any"}
    to_free = {c for c, n in (built["student"].get("block_overrides") or {}).items() if n in any_names}
    excess = sum(max(0, credits(c for c in g.get("members") or [] if c in done) - g["required_credits"])
                 for g in top if g.get("pool_scope") != "any" and g.get("required_credits"))
    free_done = excess + credits(c for c in done if c not in in_curriculum or c in to_free)
    out = {}
    for g in top:
        members = g.get("members") or []
        if g.get("pool_scope") == "any":
            got = min(free_done, g.get("required_credits") or 0)
            free_done -= got
        else:
            got = credits(c for c in members if c in done)
        out[g["name"]] = {
            "required_credits": g.get("required_credits"), "required_count": g.get("required_count"),
            "done_credits": got,
            "any_course": g.get("pool_scope") == "any",
            "members": [{"code": c, "name": info[c]["name"], "credits": info[c]["credits"]}
                        for c in members if c not in done and c in info]}
    return out


RELATION_TYPES = ("prerequisite", "prior", "corequisite", "recommended")


def course_relations(curriculum_code: str | None, code: str) -> dict[str, Any]:
    """Quan hệ của một môn theo CTĐT (bản chụp BK_uni): môn này cần gì, và môn nào cần nó.
    {"needs": {type: [mã]}, "needed_by": {type: [mã]}}; type như BK_uni: prerequisite (tiên quyết), prior (học trước),
    corequisite (song hành), recommended (khuyến nghị). Không có CTĐT thì rỗng."""
    out: dict[str, Any] = {"needs": {}, "needed_by": {}}
    found = ci.find_curriculum(curriculum_code) if curriculum_code else None
    course = ci.course_by_code(code)
    if not found or not course:
        return out
    t = ci._tables()
    code_of = {c["id"]: c["code"] for c in t["courses"]}
    for r in t["course_relations"]:
        if r["curriculum_id"] != found["id"] or r["type"] not in RELATION_TYPES:
            continue
        if r["course_id"] == course["id"] and r["related_course_id"] in code_of:
            out["needs"].setdefault(r["type"], []).append(code_of[r["related_course_id"]])
        elif r["related_course_id"] == course["id"] and r["course_id"] in code_of:
            out["needed_by"].setdefault(r["type"], []).append(code_of[r["course_id"]])
    for side in out.values():
        for k in side:
            side[k] = sorted(set(side[k]))
    return out


def _fold(text: str) -> str:
    """Bỏ dấu tiếng Việt, chữ thường: "Giải tích" và "giai tich" khớp nhau (như `searchable` ở app.js)."""
    out = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(ch for ch in out if unicodedata.category(ch) != "Mn")


def search_courses(query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Tìm môn trong danh mục toàn trường theo mã hoặc tên (để chọn môn tự chọn tự do)."""
    q = _fold(query.strip())
    if len(q) < 2:
        return []
    out = []
    for c in ci._tables()["courses"]:
        if (q in c["code"].lower() or q in _fold(c["name"] or "")) and c["credits"]:
            out.append({"code": c["code"], "name": c["name"], "credits": c["credits"]})
            if len(out) >= limit:
                break
    return out


def solve(payload: dict[str, Any], time_limit: float = TIME_LIMIT, solver: str | None = None) -> dict[str, Any]:
    """Giải một đầu vào đã ghép bằng bộ tham lam (mặc định) hoặc CP-SAT (`PODS_SOLVER=cpsat`)."""
    if (solver or solver_name()) == "greedy":
        # Hàm thuần, vài chục ms: không cần giới hạn lượt chạy như CP-SAT. Pods không có hồ sơ chuyên ngành mục tiêu.
        return greedy.solve_greedy(payload)
    return _solve_cpsat(payload, time_limit)


def _solve_cpsat(payload: dict[str, Any], time_limit: float) -> dict[str, Any]:
    """Lõi CP-SAT. Bận thì báo CoreBusy, không xếp hàng vô hạn."""
    from planner.cli import run
    from planner.model.facts import FixtureError
    if not _SLOTS.acquire(timeout=30):
        raise CoreBusy()
    try:
        for _ in range(20):
            try:
                return run(payload, "cpsat", time_limit, _relations_snapshot())
            except FixtureError as exc:  # như cli.main: lỗi đầu vào thành INPUT_ERROR, không thành 500
                # Khóa kỳ (08/12) ghim cả ô ảo "Tự chọn tự do" (FREE_k_j). Sinh viên chọn thêm môn tự chọn ở kỳ khác
                # thì lõi sinh ít ô hơn, ô đã ghim có thể không còn: bỏ ghim ô đó rồi giải lại (ô thừa vốn không cần).
                gone = re.search(r"scenario\.locked: ma mon '(FREE_[0-9_]+)' khong ton tai", str(exc))
                scenario = payload.get("scenario") or {}
                if gone and scenario.get("locked"):
                    scenario["locked"] = [x for x in scenario["locked"] if x.get("course_code") != gone.group(1)]
                    continue
                return {"status": "INPUT_ERROR", "solver": "cpsat", "error": str(exc), "semesters": [],
                        "graduation_semester": None, "violations": []}
        raise RuntimeError("Bỏ ghim ô tự chọn quá nhiều lần")
    finally:
        _SLOTS.release()
