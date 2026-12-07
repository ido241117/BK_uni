"""Đề cương môn (bk_uni.course_outlines.content) → các mục chữ để trang Pods hiện, theo CourseOutlineSection của BK_uni."""
from __future__ import annotations

from typing import Any

COMPONENT_LABEL = {
    "theory": "Lý thuyết", "exercise": "Bài tập / thực hành", "lab": "Thí nghiệm", "assignment": "Bài tập lớn / tiểu luận",
    "project": "Đồ án", "thesis": "Luận văn", "thesis_proposal": "Tiểu luận TN / đề cương LV", "internship": "Thực tập ngoài trường",
    "field_trip": "Tham quan", "self_study": "Tự học", "other": "Khác", "midterm": "Kiểm tra giữa kỳ", "final_exam": "Thi cuối kỳ",
    "theory_other": "Lý thuyết khác",
}
RELATION_LABEL = {"prior": "Học trước", "prerequisite": "Tiên quyết", "corequisite": "Song hành", "recommended": "Khuyến nghị"}


def text(value: Any) -> str | None:
    if isinstance(value, dict):
        return value.get("vi") or value.get("en")
    return value if isinstance(value, str) and value.strip() else None


def sections(content: dict[str, Any]) -> list[list[str]]:
    out: list[list[str]] = []

    def add(label: str, body: str | None) -> None:
        if body and body.strip():
            out.append([label, body.strip()])

    add("Tóm tắt", text(content.get("summary")))
    add("Mục tiêu", text(content.get("objectives")))
    outcomes = [f"{o.get('code', '')}: {text(o.get('name')) or ''}" for o in content.get("learning_outcomes") or []
                if (o.get("level") or 1) == 1]
    add("Chuẩn đầu ra", "\n".join(outcomes))
    weights = ((content.get("assessment") or {}).get("weights") or {})
    add("Đánh giá", "\n".join(f"{COMPONENT_LABEL.get(k, k)}: {v}%" for k, v in weights.items() if v))
    hours = ((content.get("hours") or {}).get("breakdown") or {})
    add("Số tiết", "\n".join(f"{COMPONENT_LABEL.get(k, k)}: {v}" for k, v in hours.items() if v))
    prereq = [f"{RELATION_LABEL.get(p.get('type'), p.get('type') or '')}: {p.get('course_code')} {text(p.get('course_name')) or ''}"
              for p in content.get("prerequisites") or []]
    add("Điều kiện môn học", "\n".join(prereq))
    add("Hướng dẫn học", text(content.get("study_guide")))
    add("Tài liệu", text(content.get("references")))
    return out
