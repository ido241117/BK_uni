"""Đọc tiến độ myBK và đối chiếu nguồn CTĐT mà không suy đoán luật học vụ.

Mẫu response hiện mới được kiểm chứng trên một sinh viên. Các giá trị xét và
ngưỡng được giữ nguyên; sự thiếu vắng một dòng không chứng minh điều kiện đạt.
"""
from __future__ import annotations

from typing import Any


GROUP_FIELDS = (
    "tenkhoikienthuc", "loainhomkhoikienthuc", "loaikhoikienthuc",
    "tcyeucau", "mhyeucau", "tcdat", "mhdat", "hoanthanh",
    "khoikienthucbatbuoc",
)
COURSE_FIELDS = (
    "uniqueid", "monhocid", "mamonhoc", "tenmonhoc", "sotc", "diemso",
    "diemchu", "diemdat", "douutien", "hieuluc", "tamdat", "xetchontctd",
    "ghichu", "monhoctuongduongid",
)


def _identifier(value: Any) -> str | None:
    if value is None or isinstance(value, (dict, list, bool)):
        return None
    result = str(value).strip()
    return result or None


def normalize_progress(response: dict[str, Any]) -> dict[str, Any]:
    """Giữ từng dòng và giá trị nguồn; chỉ nhóm những dòng có cùng ID khối.

    Không áp đặt ý nghĩa cho cờ đạt hay loại khối. Không có ID khối thì để
    riêng từng dòng, không gộp theo tên. Không trả về thông tin tài khoản.
    """
    if not isinstance(response, dict) or str(response.get("code")) != "200":
        raise ValueError("myBK không trả response thành công")
    rows = response.get("data")
    if not isinstance(rows, list):
        raise ValueError("Dữ liệu tiến độ không phải danh sách")
    groups: dict[str, dict[str, Any]] = {}
    missing_id_rows: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            warnings.append({"kind": "invalid_row", "row": index})
            continue
        group_id = _identifier(row.get("khoikienthucid"))
        group_fields = {key: row[key] for key in GROUP_FIELDS if key in row}
        course_fields = {key: row[key] for key in COURSE_FIELDS if key in row}
        is_free_elective_requirement = (
            row.get("loainhomkhoikienthuc") == "TUCHON_TUDO"
            and _identifier(row.get("mamonhoc")) is None
        )
        entry = {"row": index, "group": group_fields, "course": course_fields,
                 "kind": "free_elective_requirement" if is_free_elective_requirement else "source_row"}
        if group_id is None:
            missing_id_rows.append(entry)
            warnings.append({"kind": "missing_group_id", "row": index})
            continue
        group = groups.setdefault(group_id, {"source_group_id": group_id, "rows": []})
        group["rows"].append(entry)

    for group_id, group in groups.items():
        for field in GROUP_FIELDS:
            # Preserve all original row values. Comparison is intentionally type-sensitive.
            values = []
            for entry in group["rows"]:
                value = entry["group"].get(field)
                if value is not None and not any(type(value) is type(v) and value == v for v in values):
                    values.append(value)
            if len(values) > 1:
                warnings.append({"kind": "group_field_conflict", "group_id": group_id, "field": field})

    return {"groups": list(groups.values()), "rows_without_group_id": missing_id_rows,
            "source_row_count": len(rows), "warnings": warnings}


def compare_to_public_curriculum(
    progress: dict[str, Any], curriculum: dict[str, Any], progress_curriculum_code: str
) -> dict[str, Any]:
    """So sánh cặp (ID khối, mã môn) với response CTĐT công khai gốc.

    Kết quả chỉ mô tả tập dữ liệu được cung cấp, không tự diễn giải khác biệt
    là sai, không xác nhận tốt nghiệp hay áp cho các phiên bản CTĐT khác.
    """
    if not isinstance(curriculum, dict) or not isinstance(curriculum.get("subjectGroups"), list):
        raise ValueError("Chi tiết CTĐT công khai thiếu danh sách khối")
    student_code = _identifier(progress_curriculum_code)
    public_code = _identifier(curriculum.get("code"))
    if student_code is None or public_code is None or student_code != public_code:
        raise ValueError("Mã CTĐT của sinh viên không khớp CTĐT đối chiếu")
    official: set[tuple[str, str]] = set()
    for group in curriculum["subjectGroups"]:
        if not isinstance(group, dict):
            continue
        gid = _identifier(group.get("id"))
        details = group.get("details")
        if gid is None or not isinstance(details, list):
            continue
        for detail in details:
            subject = detail.get("subject") if isinstance(detail, dict) else None
            code = _identifier(subject.get("code")) if isinstance(subject, dict) else None
            if code:
                official.add((gid, code.upper()))

    personal: set[tuple[str, str]] = set()
    missing_course_code = 0
    free_elective_requirement_rows = 0
    for group in progress["groups"]:
        for row in group["rows"]:
            if row["kind"] == "free_elective_requirement":
                free_elective_requirement_rows += 1
                continue
            code = _identifier(row["course"].get("mamonhoc"))
            if code:
                personal.add((group["source_group_id"], code.upper()))
            else:
                missing_course_code += 1
    return {
        "matched": sorted(personal & official),
        "only_in_progress": sorted(personal - official),
        "only_in_public_curriculum": sorted(official - personal),
        "progress_rows_without_group_id": len(progress["rows_without_group_id"]),
        "progress_rows_without_course_code": missing_course_code,
        "free_elective_requirement_rows": free_elective_requirement_rows,
        "interpretation": "comparison_only_not_a_graduation_decision",
    }
