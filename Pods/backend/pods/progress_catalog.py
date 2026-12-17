"""Nối tiến độ theo mã môn, giữ nguyên cấu trúc khối của myBK."""
from __future__ import annotations

from collections import Counter
from typing import Any


def attach_catalog_courses(
    progress: dict[str, Any], progress_curriculum_code: str, catalog: dict[str, Any]
) -> dict[str, Any]:
    """Tìm môn theo mã chính xác trong CTĐT, không suy ra đủ điều kiện hay phân bổ.

    ID khối myBK và ID khối Pods thuộc hai hệ định danh khác nhau. Không cần
    tự ghép hai khối khi mục đích chỉ là nhận diện mã môn thuộc danh mục nào.
    """
    version = catalog.get("version") if isinstance(catalog, dict) else None
    if not isinstance(version, dict) or not version.get("id") or not version.get("source_code"):
        raise ValueError("Thiếu phiên bản CTĐT")
    if not progress_curriculum_code or progress_curriculum_code != version["source_code"]:
        raise ValueError("Mã CTĐT tiến độ không khớp CTĐT")
    if not isinstance(catalog.get("courses"), list):
        raise ValueError("Thiếu danh mục môn")
    if not isinstance(progress, dict) or not isinstance(progress.get("groups"), list) or not isinstance(progress.get("rows_without_group_id"), list):
        raise ValueError("Tiến độ chưa chuẩn hóa")

    codes: set[str] = set()
    for course in catalog["courses"]:
        code = course.get("code") if isinstance(course, dict) else None
        if not isinstance(code, str) or not code.strip():
            raise ValueError("Danh mục có môn thiếu mã")
        code = code.strip().upper()
        if code in codes:
            raise ValueError("Mã môn trong CTĐT bị trùng")
        codes.add(code)

    counts: Counter[str] = Counter()

    def attach(row: dict[str, Any], group_id: str | None) -> dict[str, Any]:
        group = row["group"]
        course = row["course"]
        raw_code = course.get("mamonhoc")
        code = raw_code.strip().upper() if isinstance(raw_code, str) and raw_code.strip() else None
        if row["kind"] == "free_elective_requirement":
            status = "free_elective_requirement"
        elif code is None:
            status = "missing_course_code"
        elif code in codes:
            status = "exact_course_code_match"
        else:
            status = "course_not_in_curriculum_catalog"
        counts[status] += 1
        return {"source_row": row["row"], "source_group_id": group_id,
                "source_group_type": group.get("loainhomkhoikienthuc"),
                "source_course_code": code, "catalog_match_status": status,
                "source_group": dict(group),
                "source_pass_flag": course.get("diemdat"),
                "source_effective_flag": course.get("hieuluc")}

    rows = []
    for group in progress["groups"]:
        rows.extend(attach(row, group["source_group_id"]) for row in group["rows"])
    rows.extend(attach(row, None) for row in progress["rows_without_group_id"])
    return {"curriculum_version_id": version["id"], "curriculum_code": version["source_code"],
            "rows": rows, "counts": dict(counts),
            "interpretation": "exact_code_only_not_eligibility_or_group_allocation"}
