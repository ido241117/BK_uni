"""Expand candidate courses with the catalog's known hard dependencies.

The output describes the selected data set only: missing rows in a source are
not proof that a course has no other conditions.
"""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any


def expand_dependencies(catalog: dict[str, Any], selection: list[dict[str, Any]],
                        completed: list[str], *, include_prior: bool = False,
                        assumed_prior_evidence: list[str] | None = None) -> dict[str, Any]:
    def code(raw: Any) -> str:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Mã môn không hợp lệ")
        return raw.strip().upper()
    if not isinstance(catalog, dict) or not isinstance(catalog.get("courses"), list) or not isinstance(catalog.get("relations"), list):
        raise ValueError("Danh mục môn hoặc quan hệ không hợp lệ")
    if not isinstance(selection, list) or not isinstance(completed, list) or not isinstance(include_prior, bool):
        raise ValueError("Tập môn hoặc chính sách không hợp lệ")
    if assumed_prior_evidence is not None and not isinstance(assumed_prior_evidence, list):
        raise ValueError("Giả định học trước không hợp lệ")
    course_map = {}
    for row in catalog["courses"]:
        c = code(row.get("code"))
        if c in course_map:
            raise ValueError("Mã môn trùng trong danh mục")
        course_map[c] = row
    done_list = [code(c) for c in completed]
    prior_list = [code(c) for c in (assumed_prior_evidence or [])]
    if len(set(done_list)) != len(done_list) or len(set(prior_list)) != len(prior_list):
        raise ValueError("Trùng môn đã đạt hoặc bằng chứng học trước")
    done, prior_done = set(done_list), set(prior_list)
    if prior_done and not include_prior:
        raise ValueError("Chưa bật chính sách học trước thử nghiệm")
    selected: dict[str, bool] = {}
    for item in selection:
        if not isinstance(item, dict) or set(item) != {"code", "mandatory"} or not isinstance(item["mandatory"], bool):
            raise ValueError("Môn chọn không hợp lệ")
        c = code(item["code"])
        if c in selected or c in done or c not in course_map:
            raise ValueError("Môn chọn trùng, đã đạt hoặc không có trong danh mục")
        selected[c] = item["mandatory"]
    edges: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for relation in catalog["relations"]:
        if not isinstance(relation, dict):
            raise ValueError("Dòng quan hệ không hợp lệ")
        edges[code(relation.get("course"))].append(relation)
    pending = deque(selected)
    inspected = set()
    added, blocked, advisory, unverified = [], [], [], []
    while pending:
        target = pending.popleft()
        if target in inspected:
            continue
        inspected.add(target)
        for relation in edges[target]:
            dependency = code(relation.get("related_course"))
            kind = relation.get("source_relation_type")
            detail = {"course": target, "related_course": dependency, "type": kind}
            if dependency == target:
                blocked.append({**detail, "reason": "self_relation"})
                continue
            if kind == "recommended":
                advisory.append(detail)
                continue
            if kind not in {"prerequisite", "corequisite", "prior"} or (kind == "prior" and not include_prior):
                blocked.append({**detail, "reason": "relation_type_not_enabled"})
                continue
            if relation.get("verification_status") != "verified":
                unverified.append(detail)
            if dependency in done or (kind == "prior" and dependency in prior_done):
                continue
            if dependency not in course_map:
                blocked.append({**detail, "reason": "dependency_not_in_catalog"})
                continue
            if course_map[dependency].get("credits") is None:
                blocked.append({**detail, "reason": "dependency_credits_missing"})
                continue
            if dependency not in selected:
                # Added dependencies are optional on their own; the solver must
                # select them when it selects the dependent course.
                selected[dependency] = False
                added.append(detail)
                pending.append(dependency)
    return {"scope": "known_relations_only_not_completeness_proof",
            "selection": [{"code": c, "mandatory": mandatory} for c, mandatory in selected.items()],
            "added_dependencies": added, "blockers": blocked, "advisory": advisory,
            "unverified_relations": unverified}
