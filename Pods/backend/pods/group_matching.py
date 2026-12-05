"""Đề xuất đối chiếu khối nguồn; không xác nhận hay tự phân bổ môn."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


def _same_number(left: Any, right: Any) -> bool:
    if left is None or right is None or isinstance(left, bool) or isinstance(right, bool):
        return False
    try:
        a, b = Decimal(str(left)), Decimal(str(right))
        return a.is_finite() and b.is_finite() and a == b
    except (InvalidOperation, ValueError):
        return False


def compare_groups(catalog: dict[str, Any], public: dict[str, Any]) -> dict[str, Any]:
    """Tìm khối gốc có danh sách môn trùng hoặc khối tự do cùng ngưỡng.

    Cặp trả về chỉ là ứng viên: dữ liệu có thể khác phiên bản hoặc có ý nghĩa
    khác dù cùng môn/ngưỡng. Không xét tên như khóa; không tự áp vào solver.
    """
    version = catalog.get("version") if isinstance(catalog, dict) else None
    if not isinstance(version, dict) or not version.get("id") or not version.get("source_code"):
        raise ValueError("Thiếu phiên bản CTĐT Pods")
    if not isinstance(public, dict) or public.get("code") != version["source_code"]:
        raise ValueError("Mã CTĐT nguồn không khớp")
    if not isinstance(public.get("subjectGroups"), list) or not isinstance(catalog.get("groups"), list) or not isinstance(catalog.get("group_courses"), list):
        raise ValueError("Thiếu danh sách khối hoặc thành viên")

    by_group: dict[str, set[str]] = {}
    roots = []
    for group in catalog["groups"]:
        gid = group.get("id")
        if not isinstance(gid, str) or not gid or gid in by_group:
            raise ValueError("ID khối Pods thiếu hoặc trùng")
        by_group[gid] = set()
        if group.get("parent_id") is None and group.get("specialization_id") is None:
            roots.append(group)
    for membership in catalog["group_courses"]:
        gid, code = membership.get("group_id"), membership.get("code")
        if gid not in by_group or not isinstance(code, str) or not code.strip():
            raise ValueError("Liên kết môn–khối Pods không hợp lệ")
        by_group[gid].add(code.strip().upper())

    public_groups = []
    seen: set[str] = set()
    for group in public["subjectGroups"]:
        if not isinstance(group, dict) or group.get("id") is None or not isinstance(group.get("details"), list):
            raise ValueError("Khối myBK thiếu ID hoặc danh sách môn")
        gid = str(group["id"]).strip()
        if not gid or gid in seen:
            raise ValueError("ID khối myBK trống hoặc trùng")
        seen.add(gid)
        codes: set[str] = set()
        incomplete = False
        for detail in group["details"]:
            subject = detail.get("subject") if isinstance(detail, dict) else None
            code = subject.get("code") if isinstance(subject, dict) else None
            if not isinstance(code, str) or not code.strip():
                incomplete = True
            else:
                normalized = code.strip().upper()
                if normalized in codes:
                    incomplete = True
                codes.add(normalized)
        public_groups.append((gid, group, codes, incomplete))

    candidates = []
    for root in roots:
        root_codes = by_group[root["id"]]
        for gid, group, public_codes, incomplete in public_groups:
            if incomplete:
                continue
            credits_equal = _same_number(root.get("required_credits"), group.get("numOfCreditsMin"))
            if root_codes and root_codes == public_codes:
                reason = "same_listed_courses"
            elif (not root_codes and not public_codes and root.get("source_pool_scope") == "any"
                  and isinstance(group.get("type"), dict)
                  and group["type"].get("code") == "TUCHON_TUDO" and credits_equal):
                reason = "free_elective_type_and_credits"
            else:
                continue
            candidates.append({"catalog_group_id": root["id"], "mybk_group_id": gid,
                               "reason": reason, "course_count": len(root_codes),
                               "credits_equal": credits_equal, "status": "candidate"})
    return {"curriculum_version_id": version["id"], "curriculum_code": version["source_code"],
            "candidates": candidates,
            "unmatched_catalog_root_ids": [g["id"] for g in roots if not any(c["catalog_group_id"] == g["id"] for c in candidates)],
            "unmatched_mybk_group_ids": [gid for gid, _, _, _ in public_groups if not any(c["mybk_group_id"] == gid for c in candidates)],
            "source_child_group_count": len(by_group) - len(roots),
            "status": "unverified_candidates_only"}


def progress_group_candidates(
    progress: dict[str, Any], comparison: dict[str, Any], progress_curriculum_code: str
) -> list[dict[str, Any]]:
    """Gắn ID khối trong tiến độ với các ứng viên đã đối chiếu, không xác nhận."""
    if comparison.get("status") != "unverified_candidates_only" or not isinstance(progress.get("groups"), list):
        raise ValueError("Thiếu kết quả đối chiếu hoặc tiến độ")
    if not progress_curriculum_code or progress_curriculum_code != comparison.get("curriculum_code"):
        raise ValueError("Mã CTĐT của tiến độ không khớp bản đối chiếu")
    return [{"mybk_group_id": group["source_group_id"],
             "catalog_candidates": [c["catalog_group_id"] for c in comparison["candidates"]
                                    if c["mybk_group_id"] == group["source_group_id"]],
             "status": "unverified"} for group in progress["groups"]]
