"""Validate explicit course placements for the experimental solver."""
from __future__ import annotations

from typing import Any


def normalize_fixed_courses(moves: Any, courses: list[str], enabled_terms: list[str]) -> dict[str, str]:
    if moves is None:
        return {}
    if not isinstance(moves, list):
        raise ValueError("Danh sách môn dời không hợp lệ")
    fixed: dict[str, str] = {}
    for move in moves:
        if not isinstance(move, dict) or set(move) != {"course_code", "term_code"}:
            raise ValueError("Môn dời cần mã môn và mã kỳ")
        course, term = move["course_code"], move["term_code"]
        if not isinstance(course, str) or not course.strip() or not isinstance(term, str) or not term.strip():
            raise ValueError("Mã môn hoặc kỳ dời không hợp lệ")
        course, term = course.strip().upper(), term.strip()
        if course in fixed or course not in courses or term not in enabled_terms:
            raise ValueError("Môn dời trùng, không có trong bài toán hoặc kỳ chưa bật")
        fixed[course] = term
    return fixed
