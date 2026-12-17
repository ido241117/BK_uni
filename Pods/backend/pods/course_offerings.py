"""Explicit course/term availability for an experimental plan.

History and missing data are not proof that a course will be offered. Only an
explicitly confirmed closed status is enforced by the experimental solver.
"""
from __future__ import annotations

from typing import Any


def normalize_offerings(raw: Any, courses: list[str], terms: list[str]) -> dict[tuple[str, str], str]:
    if raw is None:
        return {}
    if not isinstance(raw, list):
        raise ValueError("Danh sách thông tin mở môn không hợp lệ")
    result: dict[tuple[str, str], str] = {}
    for row in raw:
        if not isinstance(row, dict) or set(row) != {"course_code", "term_code", "status"}:
            raise ValueError("Thông tin mở môn cần mã môn, mã kỳ và trạng thái")
        course, term, status = row["course_code"], row["term_code"], row["status"]
        if not isinstance(course, str) or not course.strip() or not isinstance(term, str) or not term.strip():
            raise ValueError("Mã môn hoặc kỳ không hợp lệ")
        course, term = course.strip().upper(), term.strip()
        if course not in courses or term not in terms or not isinstance(status, str) or status not in {"confirmed_open", "confirmed_closed", "unknown"}:
            raise ValueError("Thông tin mở môn không khớp bài toán")
        key = (course, term)
        if key in result:
            raise ValueError("Trùng thông tin mở môn trong cùng kỳ")
        result[key] = status
    return result


def describe_offerings(offerings: dict[tuple[str, str], str], terms: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"course_code": course, "term_code": term["code"],
             "status": offerings.get((course, term["code"]), "unknown")}
            for term in terms for course in term["courses"]]


def normalize_offering_penalties(raw: Any, courses: list[str], terms: list[str]) -> dict[tuple[str, str], int]:
    """Optional internal soft scores; an absent score contributes no penalty."""
    if raw is None:
        return {}
    if not isinstance(raw, list):
        raise ValueError("Ưu tiên mở môn không hợp lệ")
    result = {}
    for row in raw:
        if not isinstance(row, dict) or set(row) != {"course_code", "term_code", "penalty"}:
            raise ValueError("Ưu tiên mở môn thiếu thông tin")
        course, term, penalty = row["course_code"], row["term_code"], row["penalty"]
        if not isinstance(course, str) or not course.strip() or not isinstance(term, str) or not term.strip():
            raise ValueError("Mã môn hoặc kỳ không hợp lệ")
        course, term = course.strip().upper(), term.strip()
        if course not in courses or term not in terms or not isinstance(penalty, int) or isinstance(penalty, bool) or not 0 <= penalty <= 100:
            raise ValueError("Ưu tiên mở môn không khớp bài toán")
        if (course, term) in result:
            raise ValueError("Trùng ưu tiên mở môn")
        result[course, term] = penalty
    return result
