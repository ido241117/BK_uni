"""Expose source-reported certificate and graduation-condition rows.

Zero credit shortfall does not decide whether a non-credit condition is met.
This module preserves myBK's source status without concluding graduation.
"""
from __future__ import annotations

from typing import Any

SPECIAL_TYPES = {"CC_GDTC", "CC_GDQP", "DIEUKIEN_TOTNGHIEP"}


def _source_status(value: Any) -> str:
    if isinstance(value, bool):
        return "unknown"
    if value in (1, "1"):
        return "reported_pass"
    if value in (0, "0"):
        return "not_reported_pass"
    return "unknown"


def extract_special_conditions(prepared: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(prepared, dict) or not isinstance(prepared.get("progress_groups"), list):
        raise ValueError("Thiếu tiến độ đã chuẩn bị")
    result = []
    for group in prepared["progress_groups"]:
        for row in group.get("rows", []):
            if row.get("source_group_type") not in SPECIAL_TYPES:
                continue
            result.append({"group_name": row.get("source_group_name"),
                           "group_type": row.get("source_group_type"),
                           "code": row.get("course_code"), "name": row.get("course_name"),
                           "source_status": _source_status(row.get("source_pass_flag")),
                           "source_group_status": _source_status(row.get("source_group_completion_flag"))})
    return result


def extract_conditions_from_progress(progress: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(progress, dict) or not isinstance(progress.get("groups"), list):
        raise ValueError("Thiếu tiến độ đã chuẩn hóa")
    result = []
    groups = [*progress["groups"], {"rows": progress.get("rows_without_group_id") or []}]
    for group in groups:
        for row in group.get("rows", []):
            info, course = row["group"], row["course"]
            if info.get("loainhomkhoikienthuc") not in SPECIAL_TYPES:
                continue
            result.append({"group_name": info.get("tenkhoikienthuc"), "group_type": info.get("loainhomkhoikienthuc"),
                           "code": course.get("mamonhoc"), "name": course.get("tenmonhoc"),
                           "source_status": _source_status(course.get("diemdat")),
                           "source_group_status": _source_status(info.get("hoanthanh"))})
    return result
