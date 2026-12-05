"""Hợp đồng đầu vào sơ bộ, chưa thực thi hay khẳng định luật solver."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from .group_matching import progress_group_candidates
from .progress_catalog import attach_catalog_courses
from .scenario import normalize_scenario
from .remaining import describe_current_course_assumptions, summarize_group_progress
from .progress_preview import preview_progress_if_passed
from .special_conditions import extract_conditions_from_progress


def build_solver_input(
    catalog: dict[str, Any], progress: dict[str, Any] | None,
    progress_curriculum_code: str | None, academic: dict[str, Any] | None,
    scenario: dict[str, Any], group_comparison: dict[str, Any] | None = None,
    identity_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Ghép các bản đầu vào đã chọn; không tự tính điều kiện tốt nghiệp.

    `academic=None` có nghĩa chưa có nguồn điểm/lịch, khác với danh sách rỗng
    đã đồng bộ thành công. Đầu ra không chứa tên, MSSV hay điểm số cá nhân.
    """
    if not isinstance(catalog, dict) or not isinstance(catalog.get("version"), dict):
        raise ValueError("Thiếu phiên bản CTĐT")
    version = catalog["version"]
    if not version.get("id") or not version.get("source_code"):
        raise ValueError("Phiên bản CTĐT thiếu định danh hoặc mã nguồn")
    identity_status = None
    if identity_report is not None:
        if not isinstance(identity_report, dict) or identity_report.get("scope") != "response_field_consistency_only" or identity_report.get("authentication_verified") is not False:
            raise ValueError("Kết quả đối chiếu danh tính không hợp lệ")
        if identity_report.get("curriculum_code") is not None and identity_report["curriculum_code"] != version["source_code"]:
            raise ValueError("Mã CTĐT sinh viên không khớp CTĐT đã chọn")
        try:
            grade_status = identity_report["grades"]["status"]
            schedule_status = identity_report["schedule"]["status"]
            progress_status = identity_report["progress"]["status"]
        except (KeyError, TypeError):
            raise ValueError("Thiếu trạng thái đối chiếu danh tính") from None
        allowed = ("not_provided", "unknown", "mismatch", "partial_match", "matching_fields")
        if grade_status not in allowed or schedule_status not in allowed or progress_status not in (
            "not_provided", "unverified_uninterpreted_identifiers", "unverified_no_embedded_identifier"):
            raise ValueError("Trạng thái đối chiếu danh tính không hợp lệ")
        identity_status = {"grades": grade_status, "schedule": schedule_status, "progress": progress_status,
                           "authentication_verified": False}
    for field in ("courses", "groups", "group_courses", "relations", "specializations", "requirements", "categories", "category_courses"):
        if not isinstance(catalog.get(field), list):
            raise ValueError(f"Thiếu danh sách CTĐT: {field}")
    if progress is not None:
        if progress_curriculum_code != version["source_code"]:
            raise ValueError("Mã CTĐT tiến độ không khớp CTĐT đã chọn")
        if not isinstance(progress.get("groups"), list) or not isinstance(progress.get("rows_without_group_id"), list):
            raise ValueError("Tiến độ chưa chuẩn hóa")
    course_comparison = attach_catalog_courses(progress, progress_curriculum_code, catalog) if progress is not None else None
    candidate_links = None
    if group_comparison is not None:
        if progress is None or group_comparison.get("curriculum_version_id") != version["id"]:
            raise ValueError("Đối chiếu khối không cùng phiên bản CTĐT hoặc thiếu tiến độ")
        candidate_links = progress_group_candidates(progress, group_comparison, progress_curriculum_code)
    prepared_scenario = normalize_scenario(scenario)
    normalized = prepared_scenario["current_course_assumptions"]
    group_progress_summary = summarize_group_progress(progress) if progress is not None else None
    current_assumptions = describe_current_course_assumptions(academic, normalized)
    fields_conflict = identity_status is not None and "mismatch" in (identity_status["grades"], identity_status["schedule"])
    progress_preview = (preview_progress_if_passed(progress, academic, normalized)
                        if progress is not None and academic is not None and not fields_conflict else None)

    warnings = [{"code": "solver_not_implemented"}, {"code": "student_group_mapping_unverified"},
                {"code": "student_source_identity_not_verified"}]
    if identity_status and "mismatch" in (identity_status["grades"], identity_status["schedule"]):
        warnings.append({"code": "student_identity_fields_mismatch"})
    if version.get("verification_status") != "verified":
        warnings.append({"code": "curriculum_unverified"})
    if any(item.get("verification_status") != "verified" for item in catalog["relations"]):
        warnings.append({"code": "course_relations_unverified"})
    if progress is None:
        warnings.append({"code": "student_progress_missing"})
    elif progress.get("warnings") or progress["rows_without_group_id"]:
        warnings.append({"code": "student_progress_needs_review"})
    if course_comparison and course_comparison["counts"].get("course_not_in_curriculum_catalog", 0):
        warnings.append({"code": "progress_courses_outside_catalog_need_review"})
    if course_comparison and course_comparison["counts"].get("missing_course_code", 0):
        warnings.append({"code": "progress_course_code_missing"})
    if group_progress_summary and group_progress_summary["issues"]:
        warnings.append({"code": "group_progress_values_need_review"})
    if progress_preview is not None:
        warnings.append({"code": "progress_preview_is_conditional"})
    if academic is None:
        warnings.append({"code": "grades_and_schedule_missing"})
    elif not isinstance(academic, dict) or not isinstance(academic.get("courses"), list) or not isinstance(academic.get("source_availability"), dict):
        raise ValueError("Dữ liệu điểm/lịch chưa chuẩn hóa")
    else:
        availability = academic["source_availability"]
        if not isinstance(availability.get("grades"), bool) or not isinstance(availability.get("schedule"), bool):
            raise ValueError("Trạng thái nguồn điểm/lịch không hợp lệ")
        if not availability["grades"]:
            warnings.append({"code": "grades_missing"})
        if not availability["schedule"]:
            warnings.append({"code": "schedule_missing"})
        elif academic.get("schedule_requires_confirmation"):
            warnings.append({"code": "current_enrollment_needs_confirmation"})
        if academic.get("warnings"):
            warnings.append({"code": "academic_rows_need_review"})
    warnings.extend(prepared_scenario["issues"])
    if prepared_scenario["course_moves"]:
        warnings.append({"code": "course_moves_not_applied"})
        catalog_codes = {c["code"].strip().upper() for c in catalog["courses"] if isinstance(c.get("code"), str)}
        for move in prepared_scenario["course_moves"]:
            if move["course_code"] not in catalog_codes:
                warnings.append({"code": "course_move_not_in_catalog", **move})
    if any(term["credit_preference"] is not None for term in prepared_scenario["terms"]):
        warnings.append({"code": "credit_preferences_not_applied"})
    if prepared_scenario["graduation_term"] is not None:
        warnings.append({"code": "graduation_target_not_applied"})
    if normalized or current_assumptions["courses"]:
        warnings.append({"code": "course_assumptions_not_applied"})
    if normalized:
        scheduled = {c["course_code"] for c in academic["courses"] if c.get("scheduled_current_semester")} if academic is not None else set()
        if set(normalized) - scheduled:
            warnings.append({"code": "assumption_course_not_confirmed_in_schedule"})

    # Copy only source fields needed for a future mapping; no grade values.
    def progress_row(row: dict[str, Any]) -> dict[str, Any]:
        return {"kind": row["kind"], "group": deepcopy(row["group"]),
                "course_code": row["course"].get("mamonhoc"),
                "source_credits": row["course"].get("sotc"),
                "source_pass_flag": row["course"].get("diemdat"),
                "source_effective_flag": row["course"].get("hieuluc"),
                "source_free_elective_flag": row["course"].get("xetchontctd")}

    student_groups = []
    if progress is not None:
        for group in progress["groups"]:
            student_groups.append({
                "source_group_id": group["source_group_id"],
                "rows": [progress_row(row) for row in group["rows"]],
            })
    academic_courses = None
    if academic is not None:
        academic_courses = [{
            "course_code": c["course_code"],
            "attempts": [{"semester": a["semester"], "result": a["result"]} for a in c["attempts"]],
            "scheduled_current_semester": c["scheduled_current_semester"],
            "active_context": c["active_context"],
        } for c in academic["courses"]]

    return {
        "contract_version": "0.1-draft", "ready_to_solve": False,
        "catalog": deepcopy(catalog),
        "student": {"progress_available": progress is not None, "groups": student_groups,
                    "special_conditions": extract_conditions_from_progress(progress) if progress is not None else None,
                    "source_identity_field_status": identity_status,
                    "rows_without_group_id": [progress_row(row) for row in progress["rows_without_group_id"]] if progress is not None else None,
                    "group_mapping_candidates": candidate_links,
                    "course_code_comparison": course_comparison,
                    "group_progress_summary": group_progress_summary,
                    "conditional_progress_preview": progress_preview,
                    "current_course_assumptions": current_assumptions,
                    "academic_current_semester": academic.get("current_semester") if academic is not None else None,
                    "academic_source_availability": deepcopy(academic["source_availability"]) if academic is not None else None,
                    "academic_courses": academic_courses},
        "scenario": {key: value for key, value in prepared_scenario.items() if key != "issues"},
        "issues": warnings,
    }
