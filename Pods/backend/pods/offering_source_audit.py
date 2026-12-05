"""Compare a saved myBK course-offering table with an offering snapshot.

Even a perfect match to a saved table does not prove the page was complete,
current, unpaginated, or authoritative for a future offering.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any

from .offering_history import _term_code


class _OfferingTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.table_depth = 0
        self.found_table = False
        self.in_row = False
        self.in_cell = False
        self.cells: list[str] = []
        self.text: list[str] = []
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = dict(attrs)
        if tag == "table":
            if self.table_depth:
                self.table_depth += 1
            elif fields.get("id") == "tblMonHocMoLop":
                if self.found_table:
                    raise ValueError("Có nhiều bảng môn mở lớp")
                self.found_table = True
                self.table_depth = 1
        elif self.table_depth == 1 and tag == "tr" and re.fullmatch(r"monHoc\d+", fields.get("id") or ""):
            if self.in_row:
                raise ValueError("Dòng bảng môn bị lồng")
            self.in_row, self.cells = True, []
        elif self.table_depth == 1 and self.in_row and tag == "td":
            if self.in_cell:
                raise ValueError("Ô bảng môn bị lồng")
            self.in_cell, self.text = True, []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self.table_depth:
            self.table_depth -= 1
        elif tag == "td" and self.in_cell:
            self.cells.append(" ".join("".join(self.text).split()))
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            if self.in_cell:
                raise ValueError("Dòng bảng thiếu thẻ đóng")
            self.rows.append(self.cells)
            self.in_row = False


def audit_offering_snapshot(html: str, semester: str, courses: list[dict[str, Any]],
                            records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare codes in one HTML table with one snapshot period, read-only."""
    if not isinstance(html, str) or not isinstance(courses, list) or not isinstance(records, list):
        raise ValueError("Dữ liệu đối chiếu không hợp lệ")
    term = _term_code(semester)
    parser = _OfferingTableParser()
    parser.feed(html)
    parser.close()
    if not parser.found_table or not parser.rows or parser.table_depth or parser.in_row or parser.in_cell:
        raise ValueError("Không đọc được đầy đủ bảng môn mở lớp")
    html_codes = set()
    for cells in parser.rows:
        if len(cells) < 5 or not cells[2].strip() or not cells[3].strip() or not re.fullmatch(r"\d+", cells[4]):
            raise ValueError("Dòng môn trong HTML không hợp lệ")
        code = cells[2].strip().upper()
        if code in html_codes:
            raise ValueError("Mã môn trùng trong bảng HTML")
        html_codes.add(code)
    by_id: dict[str, str] = {}
    by_code: dict[str, set[str]] = {}
    for course in courses:
        if not isinstance(course, dict) or not isinstance(course.get("code"), str) or not course["code"].strip() or not course.get("id"):
            raise ValueError("Danh mục môn không hợp lệ")
        code, source_id = course["code"].strip().upper(), str(course["id"])
        if source_id in by_id:
            raise ValueError("Trùng ID môn trong danh mục")
        by_id[source_id] = code
        by_code.setdefault(code, set()).add(source_id)
    if any(len(ids) > 1 for ids in by_code.values()):
        raise ValueError("Trùng mã môn trong danh mục")
    snapshot_codes = set()
    for record in records:
        if not isinstance(record, dict) or record.get("course_id") is None:
            raise ValueError("Dòng lịch sử không hợp lệ")
        if _term_code(record.get("semester_code")) != term:
            continue
        code = by_id.get(str(record["course_id"]))
        if code is None:
            raise ValueError("Lịch sử trỏ tới môn không có trong danh mục")
        if code in snapshot_codes:
            raise ValueError("Trùng môn và kỳ trong lịch sử")
        snapshot_codes.add(code)
    return {"term": term, "html_count": len(html_codes), "snapshot_count": len(snapshot_codes),
            "matching_count": len(html_codes & snapshot_codes), "html_only": sorted(html_codes - snapshot_codes),
            "snapshot_only": sorted(snapshot_codes - html_codes),
            "scope": "saved_html_to_snapshot_comparison_only", "source_completeness_verified": False}


def compare_schedule_observations(schedule: list[dict[str, Any]], semester: str,
                                  courses: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, Any]:
    """Return aggregate comparison only, with no student IDs or course list."""
    if not all(isinstance(value, list) for value in (schedule, courses, records)):
        raise ValueError("Dữ liệu đối chiếu không hợp lệ")
    term = _term_code(semester)
    ids_by_code: dict[str, set[str]] = {}
    for row in courses:
        if not isinstance(row, dict) or not isinstance(row.get("code"), str) or not row["code"].strip() or not row.get("id"):
            raise ValueError("Danh mục môn không hợp lệ")
        ids_by_code.setdefault(row["code"].strip().upper(), set()).add(str(row["id"]))
    recorded = set()
    for row in records:
        if not isinstance(row, dict) or row.get("course_id") is None:
            raise ValueError("Dòng lịch sử không hợp lệ")
        if _term_code(row.get("semester_code")) == term:
            recorded.add(str(row["course_id"]))
    codes, ignored = set(), 0
    for row in schedule:
        if not isinstance(row, dict):
            ignored += 1
            continue
        try:
            row_term = _term_code(row.get("semesterYearCode"))
        except ValueError:
            ignored += 1
            continue
        if row_term != term:
            ignored += 1
            continue
        subject = row.get("subject")
        code = subject.get("code") if isinstance(subject, dict) else None
        if not isinstance(code, str) or not code.strip():
            ignored += 1
            continue
        codes.add(code.strip().upper())
    counts = {"recorded": 0, "not_recorded": 0, "not_in_catalog": 0, "ambiguous_code": 0}
    for code in codes:
        ids = ids_by_code.get(code, set())
        status = "not_in_catalog" if not ids else "ambiguous_code" if len(ids) > 1 else "recorded" if next(iter(ids)) in recorded else "not_recorded"
        counts[status] += 1
    return {"scope": "single_schedule_sample_not_completeness_proof", "term": term,
            "distinct_schedule_codes": len(codes), "ignored_schedule_rows": ignored, "counts": counts,
            "source_completeness_verified": False}
