"""Chuẩn bị dữ liệu sinh viên tối thiểu để lưu; không thực hiện ghi database.

Kết quả chứa điểm và tiến độ cá nhân. Bên gọi phải bảo vệ như dữ liệu nhạy cảm,
không log hay đưa cho client khác. Chưa thay thế xác thực hoặc phân quyền.
"""
from __future__ import annotations

import math
from typing import Any

from .academic import _result
from .progress import normalize_progress


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("Trường nguồn dạng chữ không hợp lệ")
    text = str(value).strip()
    if len(text) > 512:
        raise ValueError("Trường nguồn quá dài")
    return text or None


def _scalar(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        if isinstance(value, str) and len(value) > 512:
            raise ValueError("Giá trị nguồn quá dài")
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ValueError("Giá trị nguồn không phải dữ liệu đơn")


def prepare_student_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Chỉ giữ các trường học vụ cần thiết trong snapshot chưa xác thực.

    Không lưu mã sinh viên, tên, token, cookie hay toàn bộ response. Các nguồn
    lỗi được giữ trạng thái failed; dòng không đọc được được báo, không giả vờ
    là đã nhập đầy đủ. Hàm này không được tự ghi dữ liệu trước khi có phân quyền.
    """
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("sources"), dict):
        raise ValueError("Snapshot myBK không hợp lệ")
    semester = snapshot.get("semester")
    if not isinstance(semester, str) or len(semester) != 5 or not semester.isascii() or not semester.isdigit():
        raise ValueError("Học kỳ không hợp lệ")
    sources = snapshot["sources"]
    for name in ("student_info", "progress", "grades", "schedule"):
        if not isinstance(sources.get(name), dict) or sources[name].get("status") not in ("success", "failed", "not_requested"):
            raise ValueError("Thiếu trạng thái nguồn")

    def response(name: str, expected: type) -> Any:
        source = sources[name]
        if source["status"] != "success":
            if source.get("response") is not None:
                raise ValueError("Nguồn thất bại không được có response")
            return None
        wrapper = source.get("response")
        if not isinstance(wrapper, dict) or str(wrapper.get("code")) != "200" or not isinstance(wrapper.get("data"), expected):
            raise ValueError("Response nguồn không hợp lệ")
        return wrapper["data"]

    info = response("student_info", dict)
    if info is None:
        raise ValueError("Thiếu nguồn thông tin sinh viên")
    curriculum = info.get("curriculum")
    curriculum_code = _text(curriculum.get("code")) if isinstance(curriculum, dict) else None
    grade_rows = response("grades", list)
    progress_rows = response("progress", list)
    schedule_rows = response("schedule", list)
    identity = snapshot.get("identity_field_check")
    if not isinstance(identity, dict) or identity.get("scope") != "response_field_consistency_only":
        raise ValueError("Thiếu kiểm tra nguồn")
    if identity.get("authentication_verified") is not False or snapshot.get("authentication_verified_by_pods") is not False:
        raise ValueError("Trạng thái xác thực không hợp lệ")
    try:
        status_grades, status_schedule = identity["grades"]["status"], identity["schedule"]["status"]
    except (KeyError, TypeError):
        raise ValueError("Thiếu trạng thái định danh nguồn") from None
    allowed = ("not_provided", "unknown", "mismatch", "partial_match", "matching_fields")
    if status_grades not in allowed or status_schedule not in allowed:
        raise ValueError("Trạng thái định danh nguồn không hợp lệ")
    field_status = "field_mismatch" if "mismatch" in (status_grades, status_schedule) else "unverified"
    if field_status == "field_mismatch":
        raise ValueError("Các nguồn có định danh sinh viên không khớp")
    # Matching fields alone do not prove ownership; never mark a snapshot authenticated here.

    groups, attempts, schedule_candidates, issues = [], [], [], []
    allowed_reasons = {"network_error", "authorization_failed", "http_error", "invalid_response_size", "invalid_json", "invalid_response", "redirect_rejected"}
    for name in ("progress", "grades", "schedule"):
        if sources[name]["status"] == "failed":
            reason = sources[name].get("reason")
            issues.append({"kind": "source_failed", "source": name,
                           "reason": reason if isinstance(reason, str) and reason in allowed_reasons else "unknown"})
    if progress_rows is not None:
        progress = normalize_progress({"code": "200", "data": progress_rows})
        if any(item["kind"] == "invalid_row" for item in progress["warnings"]):
            raise ValueError("Nguồn tiến độ có dòng không hợp lệ")
        issues.extend(progress["warnings"])
        source_groups = list(progress["groups"])
        # Do not merge multiple rows with no group ID or infer an identity by name.
        source_groups.extend({"source_group_id": None, "rows": [row]} for row in progress["rows_without_group_id"])
        for group in source_groups:
            rows = []
            for item in group["rows"]:
                source_group, course = item["group"], item["course"]
                rows.append({
                    "source_row_index": item["row"],
                    "source_group_name": _text(source_group.get("tenkhoikienthuc")),
                    "source_group_type": _text(source_group.get("loainhomkhoikienthuc")),
                    "course_code": _text(course.get("mamonhoc")), "course_name": _text(course.get("tenmonhoc")),
                    "source_unique_id": _text(course.get("uniqueid")), "source_course_id": _text(course.get("monhocid")),
                    "source_equivalent_course_id": _text(course.get("monhoctuongduongid")),
                    "source_credits": _scalar(course.get("sotc")), "source_pass_flag": _scalar(course.get("diemdat")),
                    "source_effective_flag": _scalar(course.get("hieuluc")), "source_free_elective_flag": _scalar(course.get("xetchontctd")),
                    "source_priority": _scalar(course.get("douutien")),
                    "source_temporary_flag": _scalar(course.get("tamdat")), "source_group_completion_flag": _scalar(source_group.get("hoanthanh")),
                    "source_group_mandatory_flag": _scalar(source_group.get("khoikienthucbatbuoc")),
                    "source_required_credits": _scalar(source_group.get("tcyeucau")), "source_earned_credits": _scalar(source_group.get("tcdat")),
                    "source_required_course_count": _scalar(source_group.get("mhyeucau")), "source_earned_course_count": _scalar(source_group.get("mhdat")),
                })
            groups.append({"source_group_id": group["source_group_id"], "rows": rows})

    if grade_rows is not None:
        for index, row in enumerate(grade_rows):
            if not isinstance(row, dict):
                raise ValueError("Bảng điểm có dòng không hợp lệ")
            attempts.append({"source_row_index": index, "course_code": _text(row.get("maMonHoc")),
                "semester_code": _text(row.get("maHocKy")), "source_pass_flag": _scalar(row.get("diemDat")),
                "source_grade_letter": _text(row.get("diemChu")), "source_grade_number": _scalar(row.get("diemSo")),
                "interpreted_result": _result(row)})

    if schedule_rows is not None:
        schedule_index: dict[tuple[str, str], dict[str, Any]] = {}
        for index, row in enumerate(schedule_rows):
            if not isinstance(row, dict):
                raise ValueError("Lịch có dòng không hợp lệ")
            subject = row.get("subject")
            code = _text(subject.get("code")) if isinstance(subject, dict) else None
            row_semester = _text(row.get("semesterYearCode"))
            if not code or not row_semester:
                issues.append({"kind": "schedule_row_missing_code_or_semester", "row": index})
                continue
            if row_semester != semester:
                issues.append({"kind": "schedule_row_other_semester", "row": index})
                continue
            key = (code.upper(), row_semester)
            credits = _scalar(subject.get("numOfCredits"))
            name = _text(subject.get("nameVi"))
            if key not in schedule_index:
                schedule_index[key] = {"source_row_count": 0, "source_credits": credits,
                                       "source_course_name": name, "credits_conflict": False, "name_conflict": False}
            item = schedule_index[key]
            item["source_row_count"] += 1
            if item["source_credits"] != credits or type(item["source_credits"]) is not type(credits):
                item["credits_conflict"] = True
            if item["source_course_name"] != name:
                item["source_course_name"] = None
                item["name_conflict"] = True
        for (code, term), item in sorted(schedule_index.items()):
            if item["credits_conflict"]:
                issues.append({"kind": "schedule_course_credits_conflict", "course_code": code})
            if item["name_conflict"]:
                issues.append({"kind": "schedule_course_name_conflict", "course_code": code})
            schedule_candidates.append({"course_code": code, "semester_code": term,
                "source_row_count": item["source_row_count"], "source_course_name": item["source_course_name"],
                "source_credits": None if item["credits_conflict"] else item["source_credits"]})

    return {"source_curriculum_code": curriculum_code, "current_semester": semester,
            "source_status": {name: sources[name]["status"] for name in ("student_info", "progress", "grades", "schedule")},
            "identity_status": field_status, "progress_groups": groups, "course_attempts": attempts,
            "schedule_course_candidates": schedule_candidates, "issues": issues,
            "scope": "unpersisted_personal_data_not_authenticated"}
