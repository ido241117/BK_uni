"""Prepare a multi-group *experimental* problem from matched source groups.

This keeps unresolved source data visible and does not claim that group rules,
course relations, specialty, or graduation requirements are fully verified.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from .group_experiment import prepare_credit_group, prepare_required_group
from .requirement_preview import preview_requirements
from .special_conditions import SPECIAL_TYPES


def build_experimental_problem(draft: dict[str, Any], rule_comparison: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(draft, dict) or not isinstance(draft.get("catalog"), dict):
        raise ValueError("Thiếu dữ liệu lộ trình")
    version = draft["catalog"].get("version") or {}
    if not isinstance(rule_comparison, dict) or rule_comparison.get("scope") != "candidate_source_group_rules_not_verified" or rule_comparison.get("curriculum_code") != version.get("source_code") or not isinstance(rule_comparison.get("groups"), list):
        raise ValueError("Kết quả đối chiếu không cùng chương trình")
    rules = {}
    for rule in rule_comparison["groups"]:
        gid = rule.get("source_group_id") if isinstance(rule, dict) else None
        if not isinstance(gid, str) or not gid or gid in rules:
            raise ValueError("ID khối đối chiếu thiếu hoặc trùng")
        rules[gid] = rule
    preview = preview_requirements(draft)
    blockers, groups, selection = [], [], {}
    free_amount = 0
    free_found = False
    if preview["unassigned_courses"]:
        blockers.append({"code": "progress_courses_without_group"})
    for group in preview["groups"]:
        gid, kind = group["source_group_id"], group["source_group_type"]
        if group["display_kind"] == "outside_curriculum" or kind in SPECIAL_TYPES:
            continue
        rule = rules.get(gid)
        if not rule or rule.get("status") != "candidate":
            blockers.append({"code": "group_rule_unresolved", "group_id": gid})
            continue
        if rule["candidate_rule"] == "free_credits_only":
            if free_found:
                blockers.append({"code": "multiple_free_groups_require_review", "group_id": gid})
                continue
            free_found = True
            conditional = group.get("conditional")
            amount = conditional.get("projected_remaining_if_counted") if conditional else None
            remaining_count = group["reported"]["remaining_courses"]
            if amount is None or remaining_count is None or Decimal(remaining_count) != 0:
                blockers.append({"code": "free_requirement_unresolved", "group_id": gid})
                continue
            free_amount = amount
            continue
        if rule["candidate_rule"] not in {"all_listed_courses", "select_from_list"}:
            blockers.append({"code": "group_rule_unsupported", "group_id": gid})
            continue
        if rule["candidate_rule"] == "select_from_list":
            conditional = group.get("conditional")
            amount = conditional.get("projected_remaining_if_counted") if conditional else None
            count = group["reported"]["remaining_courses"]
            if amount is not None and count is not None and Decimal(amount) == 0 and Decimal(count) == 0:
                continue
        try:
            if rule["candidate_rule"] == "all_listed_courses":
                prepared = prepare_required_group(draft, rule)
            else:
                prepared = prepare_credit_group(draft, gid)
        except ValueError:
            blockers.append({"code": "group_input_unresolved", "group_id": gid})
            continue
        groups.extend(prepared["groups"])
        for course in prepared["selection"]:
            previous = selection.get(course["code"])
            selection[course["code"]] = {"code": course["code"],
                "mandatory": course["mandatory"] or bool(previous and previous["mandatory"])}
    if preview["source_issues"]:
        blockers.append({"code": "progress_group_values_need_review"})
    limitations = ["group_rules_candidate_not_verified", "relations_not_fully_verified",
                   "specialization_and_equivalence_not_modeled", "not_graduation_eligibility",
                   "offering_history_not_automatically_applied"]
    if any(check.get("status") == "course_not_found_in_progress" for check in preview["unassigned_current_checks"]):
        limitations.append("some_scheduled_codes_not_in_progress")
    return {"scope": "multi_group_experiment_not_graduation_plan",
            "status": "blocked" if blockers else "ready_for_experiment", "blockers": blockers,
            "selection": list(selection.values()), "groups": groups, "free_credits": free_amount,
            "special_conditions": draft["student"].get("special_conditions"),
            "limitations": limitations}
