"""Read historical course-term records without predicting future offerings."""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def _term_code(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("Mã học kỳ không hợp lệ")
    text = value.strip()
    if len(text) == 5 and text.isascii() and text.isdigit() and 2000 <= int(text[:4]) <= 2099:
        text = text[2:]
    if len(text) != 3 or not text.isascii() or not text.isdigit() or text[-1] not in "123":
        raise ValueError("Mã học kỳ không hợp lệ")
    return text


def previous_terms(target_term: str, count: int = 6) -> list[str]:
    """Return consecutive preceding terms, newest first, without inventing data."""
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 30:
        raise ValueError("Số kỳ lịch sử không hợp lệ")
    term = _term_code(target_term)
    year, phase = int(term[:2]), int(term[2])
    result = []
    for _ in range(count):
        if phase == 1:
            if year == 0:
                raise ValueError("Kỳ trước nằm ngoài phạm vi mã hỗ trợ")
            year, phase = year - 1, 3
        else:
            phase -= 1
        result.append(f"{year:02}{phase}")
    return result


def history_for_course(course_code: str, target_term: str, courses: list[dict[str, Any]],
                       records: list[dict[str, Any]], count: int = 6) -> dict[str, Any]:
    """Report records vs absent records; absence does not mean closed."""
    if not isinstance(course_code, str) or not course_code.strip() or not isinstance(courses, list) or not isinstance(records, list):
        raise ValueError("Dữ liệu lịch sử không hợp lệ")
    code = course_code.strip().upper()
    periods = previous_terms(target_term, count)
    ids = {str(row["id"]) for row in courses if isinstance(row, dict) and
           isinstance(row.get("code"), str) and row["code"].strip().upper() == code and row.get("id")}
    coverage = set()
    by_id: dict[str, set[str]] = defaultdict(set)
    for row in records:
        if not isinstance(row, dict) or row.get("course_id") is None:
            raise ValueError("Dòng lịch sử môn không hợp lệ")
        term = _term_code(row.get("semester_code"))
        coverage.add(term)
        by_id[str(row["course_id"])].add(term)
    status = "matched" if len(ids) == 1 else "course_not_found" if not ids else "ambiguous_course_code"
    history = by_id[next(iter(ids))] if len(ids) == 1 else set()
    result = []
    for term in periods:
        if status != "matched":
            state = status
        elif term not in coverage:
            state = "term_not_in_dataset"
        elif term in history:
            state = "recorded"
        else:
            state = "not_recorded"
        result.append({"term": term, "status": state})
    return {"course_code": code, "target_term": _term_code(target_term), "source_status": status,
            "history": result, "scope": "historical_records_not_future_availability"}


def soft_penalties_from_history(windows: list[dict[str, Any]], verified_complete_terms: list[str]) -> list[dict[str, Any]]:
    """Create internal penalties only from explicitly verified complete periods.

    Count missing records only for previous periods of the same type and only
    when all such periods in the window have verified source coverage. Unknown
    coverage yields no score, not a claim that the course was closed.
    """
    if not isinstance(windows, list) or not isinstance(verified_complete_terms, list):
        raise ValueError("Dữ liệu lịch sử hoặc xác nhận độ phủ không hợp lệ")
    verified = {_term_code(term) for term in verified_complete_terms}
    result = []
    seen = set()
    for item in windows:
        if not isinstance(item, dict) or set(item) != {"course_code", "plan_term", "window"}:
            raise ValueError("Cửa sổ lịch sử không hợp lệ")
        code, plan, window = item["course_code"], item["plan_term"], item["window"]
        if not isinstance(code, str) or not code.strip() or not isinstance(plan, str) or not plan.strip() or not isinstance(window, dict):
            raise ValueError("Cửa sổ lịch sử thiếu mã")
        code, plan = code.strip().upper(), plan.strip()
        compact = _term_code(plan)
        key = (code, plan)
        if key in seen:
            raise ValueError("Trùng cửa sổ lịch sử")
        seen.add(key)
        if window.get("course_code") != code or window.get("target_term") != compact or window.get("scope") != "historical_records_not_future_availability":
            raise ValueError("Cửa sổ lịch sử không khớp môn hoặc kỳ")
        rows = window.get("history")
        if not isinstance(rows, list) or len(rows) != 6:
            raise ValueError("Cần đúng sáu kỳ lịch sử")
        expected = previous_terms(compact, 6)
        if [row.get("term") if isinstance(row, dict) else None for row in rows] != expected:
            raise ValueError("Thứ tự hoặc mã kỳ lịch sử không khớp")
        same_kind = [row for row in rows if row["term"][-1] == compact[-1]]
        if not same_kind or any(row["term"] not in verified or row.get("status") not in {"recorded", "not_recorded"} for row in same_kind):
            continue
        result.append({"course_code": code, "term_code": plan,
                       "penalty": sum(row["status"] == "not_recorded" for row in same_kind)})
    return result
