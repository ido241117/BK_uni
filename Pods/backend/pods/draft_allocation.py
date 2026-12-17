"""Explicit hypothetical allocation of eligible current courses to free credits."""
from decimal import Decimal
from typing import Any

from .whole_credits import whole_units


def move_current_courses_to_free(draft: dict[str, Any], comparison: dict[str, Any], codes: list[str]) -> int:
    """Change only this draft; return whole credits provisionally assigned to free choice."""
    if not isinstance(codes, list) or any(not isinstance(c, str) or not c.strip() for c in codes):
        raise ValueError("Danh sách môn không hợp lệ")
    normalized = [c.strip().upper() for c in codes]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Môn chuyển khối bị trùng")
    if not normalized:
        return 0
    rules = comparison["groups"]
    free = [r for r in rules if r.get("status") == "candidate" and r.get("candidate_rule") == "free_credits_only"]
    if len(free) != 1:
        raise ValueError("Chưa xác định được khối tự chọn tự do")
    selectable_groups = {r["source_group_id"] for r in rules if r.get("status") == "candidate" and r.get("candidate_rule") == "select_from_list"}
    preview = draft["student"].get("conditional_progress_preview")
    if not preview:
        raise ValueError("Chưa có tiến độ giả định")
    checks = preview["course_checks"]
    groups = {g["source_group_id"]: g for g in preview["groups"]}
    chosen = []
    for code in normalized:
        matches = [c for c in checks if c.get("course_code") == code]
        if len(matches) != 1 or matches[0].get("status") != "conditional_credit_candidate" or matches[0].get("source_group_id") not in selectable_groups:
            raise ValueError("Môn chưa đủ dữ liệu để thử phân bổ tự do")
        check = matches[0]
        units = whole_units(check.get("hypothetical_credits"))
        if units <= 0 or check["source_group_id"] not in groups:
            raise ValueError("Thiếu tín chỉ hoặc khối nguồn")
        chosen.append((check, units // 1000))
    total = 0
    for check, credits in chosen:
        group = groups[check["source_group_id"]]
        hypothetical = Decimal(group["hypothetical_credits_if_counted"]) - credits
        remaining = Decimal(group["reported_remaining_credits"])
        if hypothetical < 0:
            raise ValueError("Tín chỉ khối nguồn không hợp lệ")
        group["hypothetical_credits_if_counted"] = str(hypothetical)
        group["projected_remaining_if_counted"] = str(max(Decimal(0), remaining - hypothetical))
        check["status"] = "allocated_to_free_electives"
        total += credits
    return total
