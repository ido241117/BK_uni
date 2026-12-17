"""Dữ liệu khối tự chọn của mô hình thử, không phải luật trường."""
from __future__ import annotations

from typing import Any

from .toy_credits import _units


def normalize_toy_groups(data: Any, courses: list[str], credits_present: bool) -> dict[str, Any] | None:
    if data is None:
        return None
    if not credits_present or not isinstance(data, dict) or set(data) != {"optional_courses", "listed_groups", "free_elective_credits"}:
        raise ValueError("Khối thử nghiệm cần danh sách môn, ngưỡng và dữ liệu tín chỉ")
    if not isinstance(data["optional_courses"], list) or not isinstance(data["listed_groups"], list):
        raise ValueError("Danh sách môn hoặc khối không hợp lệ")

    def normalize_codes(values: list[Any]) -> list[str]:
        if any(not isinstance(x, str) or not x.strip() for x in values):
            raise ValueError("Mã môn khối không hợp lệ")
        result = [x.strip().upper() for x in values]
        if len(set(result)) != len(result) or not set(result).issubset(courses):
            raise ValueError("Mã môn khối bị trùng hoặc không thuộc bài thử")
        return result

    optional = normalize_codes(data["optional_courses"])
    groups, seen_group_ids, grouped_courses = [], set(), set()
    for group in data["listed_groups"]:
        if not isinstance(group, dict) or set(group) != {"id", "course_codes", "minimum_credits"}:
            raise ValueError("Khối thử nghiệm không hợp lệ")
        gid = group["id"]
        if not isinstance(gid, str) or not gid.strip() or gid.strip() in seen_group_ids:
            raise ValueError("ID khối thiếu hoặc trùng")
        if not isinstance(group["course_codes"], list):
            raise ValueError("Danh sách môn khối không hợp lệ")
        code_list = normalize_codes(group["course_codes"])
        if not code_list or grouped_courses.intersection(code_list):
            raise ValueError("Bài thử chưa hỗ trợ khối rỗng hoặc môn chung nhiều khối")
        grouped_courses.update(code_list)
        seen_group_ids.add(gid.strip())
        groups.append({"id": gid.strip(), "course_codes": code_list, "minimum_units": _units(group["minimum_credits"])})
    return {"optional_courses": optional, "listed_groups": groups,
            "free_elective_units": _units(data["free_elective_credits"])}
