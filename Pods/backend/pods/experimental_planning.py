"""Connect a draft to the allocation experiment using explicit subset inputs.

This is a development boundary, not a graduation or student-facing API. The
caller supplies group shortfalls and selected candidates; it never infers them.
"""
from __future__ import annotations

from typing import Any

from .allocation_pipeline import solve_and_validate_allocation
from .dependency_closure import expand_dependencies
from .pass_evidence import collect_pass_evidence


def solve_selected_subset(draft: dict[str, Any], selection: list[dict[str, Any]],
                          groups: list[dict[str, Any]], free_credits: Any,
                          term_maxima: dict[str, Any], *, assume_scheduled_enrollment: bool = False,
                          enable_historical_prior: bool = False,
                          assumed_prior_evidence: list[str] | None = None,
                          expand_known_dependencies: bool = False,
                          offerings: list[dict[str, str]] | None = None,
                          offering_penalties: list[dict[str, Any]] | None = None,
                          balance_before_finish: bool = False) -> dict[str, Any]:
    """Plan a caller-defined subset while preserving real and assumed passes.

    Group shortfalls and the candidate list must already account for completed
    or assumed-passed courses. Never interpret a partial experiment as a
    graduation decision. All dependencies of selected candidates must be known.
    """
    if not isinstance(draft, dict) or not isinstance(draft.get("student"), dict) or not isinstance(draft.get("catalog"), dict):
        raise ValueError("Thiếu đầu vào lộ trình")
    student, catalog, scenario = draft["student"], draft["catalog"], draft["scenario"]
    identity = student.get("source_identity_field_status") or {}
    if any(identity.get(source) == "mismatch" for source in ("grades", "schedule")):
        raise ValueError("Nguồn học tập không khớp thông tin sinh viên")
    availability = student.get("academic_source_availability") or {}
    if availability.get("grades") is not True or availability.get("schedule") is not True:
        raise ValueError("Cần nguồn điểm và thời khóa biểu để thử giả định")
    records = student.get("academic_courses")
    if not isinstance(records, list):
        raise ValueError("Thiếu trạng thái học tập")
    if not isinstance(assume_scheduled_enrollment, bool):
        raise ValueError("Trạng thái xác nhận lịch không hợp lệ")
    if not isinstance(enable_historical_prior, bool) or not isinstance(expand_known_dependencies, bool) or not isinstance(balance_before_finish, bool) or (assumed_prior_evidence is not None and not isinstance(assumed_prior_evidence, list)):
        raise ValueError("Giả định học trước không hợp lệ")
    if not isinstance(selection, list) or not isinstance(term_maxima, dict) or not isinstance(groups, list):
        raise ValueError("Cần môn, khối và giới hạn kỳ được chỉ định rõ")
    def normalized(raw: Any) -> str:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Mã môn không hợp lệ")
        return raw.strip().upper()
    course_catalog: dict[str, dict[str, Any]] = {}
    for course in catalog["courses"]:
        c = normalized(course.get("code"))
        if c in course_catalog:
            raise ValueError("Mã môn CTĐT trùng")
        course_catalog[c] = course
    prior_evidence = [normalized(code) for code in (assumed_prior_evidence or [])]
    if len(set(prior_evidence)) != len(prior_evidence) or not set(prior_evidence).issubset(course_catalog):
        raise ValueError("Bằng chứng học trước trùng hoặc không có môn trong CTĐT")
    if prior_evidence and not enable_historical_prior:
        raise ValueError("Cần bật mô hình học trước thử nghiệm")
    evidence = collect_pass_evidence(student)
    completed = {code for code, state in evidence.items() if state["grade_pass"] or state["progress_pass"]}
    grade_passes = {code for code, state in evidence.items() if state["grade_pass"]}
    progress_only_passes = {code for code, state in evidence.items() if state["progress_pass"] and not state["grade_pass"]}
    assumptions = scenario.get("current_course_assumptions", {})
    assumed_passes = set()
    active = set()
    for record in records:
        code = normalized(record["course_code"])
        if record["scheduled_current_semester"]:
            active.add(code)
            if assume_scheduled_enrollment and assumptions.get(code, "pass") == "pass" and code not in completed:
                assumed_passes.add(code)
    if set(assumptions) - active:
        raise ValueError("Giả định chứa môn không có trong thời khóa biểu")
    completed.update(assumed_passes)
    if active and not assume_scheduled_enrollment:
        raise ValueError("Cần xác nhận giả định dùng các môn trên lịch")
    added_dependencies = []
    if expand_known_dependencies:
        closure = expand_dependencies(catalog, selection, sorted(completed), include_prior=enable_historical_prior,
                                      assumed_prior_evidence=prior_evidence)
        if closure["blockers"]:
            raise ValueError("Không thể mở rộng đầy đủ quan hệ đã biết")
        selection = closure["selection"]
        added_dependencies = closure["added_dependencies"]
    selected = {}
    for entry in selection:
        if not isinstance(entry, dict) or set(entry) != {"code", "mandatory"} or not isinstance(entry["mandatory"], bool):
            raise ValueError("Môn chọn cần mã và trạng thái bắt buộc rõ ràng")
        code = normalized(entry["code"])
        if code in selected or code not in course_catalog or code in completed:
            raise ValueError("Môn chọn trùng, không thuộc CTĐT hoặc đã được tính hoàn thành")
        credits = course_catalog[code].get("credits")
        if credits is None:
            raise ValueError("Môn chọn thiếu số tín chỉ")
        selected[code] = {"code": code, "credits": credits, "mandatory": entry["mandatory"]}
    terms = []
    all_terms = scenario["terms"]
    enabled_codes = {t["code"] for t in all_terms if t["enabled"]}
    if set(term_maxima) != enabled_codes:
        raise ValueError("Cần giới hạn rõ cho từng kỳ bật")
    for term in all_terms:
        terms.append({"code": term["code"], "enabled": term["enabled"],
                      "max_credits": term_maxima[term["code"]] if term["enabled"] else 0})
    relations = []
    unverified = 0
    advisory = 0
    prior_count = 0
    for edge in catalog["relations"]:
        target, dependency = normalized(edge["course"]), normalized(edge["related_course"])
        if target not in selected:
            continue
        kind = edge["source_relation_type"]
        if kind == "recommended":
            advisory += 1
            continue
        if kind == "prior" and enable_historical_prior:
            prior_count += 1
        elif kind not in {"prerequisite", "corequisite"}:
            raise ValueError("Loại quan hệ môn được chọn chưa được hỗ trợ")
        if dependency not in set(selected) | completed | (set(prior_evidence) if kind == "prior" else set()):
            raise ValueError("Thiếu môn liên quan trong tập thử hoặc lịch sử đạt")
        if edge.get("verification_status") != "verified":
            unverified += 1
        relations.append({"course": target, "related_course": dependency, "type": kind})
    data = {"courses": list(selected.values()), "groups": groups, "terms": terms,
            "relations": relations, "completed": sorted(completed), "free_credits": free_credits,
            "moves": scenario["course_moves"], "prior_completed": prior_evidence,
            "offerings": offerings,
            "offering_penalties": offering_penalties,
            "balance_before_finish": balance_before_finish,
            "credit_preferences": {term["code"]: term["credit_preference"] for term in all_terms
                                   if term["enabled"] and term.get("credit_preference") is not None}}
    if scenario.get("graduation_term") in enabled_codes:
        data["target_term"] = scenario["graduation_term"]
    result = solve_and_validate_allocation(data)
    relation_outcomes = []
    if result["schedule_accepted"]:
        placement = {course: term["code"] for term in result["result"]["terms"] for course in term["courses"]}
        for edge in relations:
            target, dependency, kind = edge["course"], edge["related_course"], edge["type"]
            if target not in placement:
                continue
            if dependency in grade_passes:
                basis = "recorded_pass"
            elif dependency in progress_only_passes:
                basis = "progress_reported_pass"
            elif dependency in assumed_passes:
                basis = "assumed_current_pass"
            elif kind == "prior" and dependency in prior_evidence:
                basis = "assumed_prior_evidence"
            elif dependency in placement:
                basis = "future_nonzero_score_assumed" if kind == "prior" else "future_pass_assumed"
            else:
                raise ValueError("Không xác định được cơ sở thỏa quan hệ")
            relation_outcomes.append({**edge, "course_term": placement[target],
                                      "related_term": placement.get(dependency), "basis": basis})
    limitations = ["manual_course_and_group_subset", "group_shortfalls_provided_by_caller",
                   "exclusive_group_allocation_assumed", "not_graduation_eligibility",
                   "relation_source_completeness_not_verified", "free_credits_are_placeholder_not_actual_courses"]
    target = scenario.get("graduation_term")
    target_report = None
    if target is not None:
        if target not in enabled_codes:
            target_report = {"term": target, "status": "target_term_unavailable", "modeled_finish_term": None}
        elif not result["schedule_accepted"]:
            target_report = {"term": target, "status": "no_validated_schedule", "modeled_finish_term": None}
        else:
            scheduled = result["result"]["terms"]
            nonempty = [term["code"] for term in scheduled if term["courses"] or term["free_credits_thousandths"] > 0]
            finish = nonempty[-1] if nonempty else None
            order = {term["code"]: index for index, term in enumerate(scheduled)}
            target_report = {"term": target, "modeled_finish_term": finish,
                             "status": "no_modeled_work" if finish is None else "on_or_before_target" if order[finish] <= order[target] else "after_target"}
        limitations.append("target_applies_to_modeled_work_only_not_graduation")
    if any(not term["enabled"] and term.get("credit_preference") is not None for term in all_terms):
        limitations.append("disabled_term_credit_preferences_not_applied")
    if advisory:
        limitations.append("recommended_relations_not_applied")
    if prior_count:
        limitations.extend(["prior_rule_based_on_2012_reference_not_currently_verified",
                            "future_prior_course_assumes_nonzero_final_score",
                            "prior_evidence_assumed_by_caller"])
    if any(row["basis"] == "future_pass_assumed" for row in relation_outcomes):
        limitations.append("future_prerequisite_and_corequisite_pass_assumed")
    if progress_only_passes:
        limitations.append("progress_pass_evidence_requires_source_interpretation")
    if result["schedule_accepted"] and any(row["status"] == "unknown" for row in result["result"]["offering_assessments"]):
        limitations.append("some_course_offerings_unknown")
    if offerings:
        limitations.append("offering_information_supplied_by_caller")
    special_conditions = student.get("special_conditions")
    if special_conditions is None:
        limitations.append("special_conditions_unavailable")
    elif any(condition.get("source_status") != "reported_pass" for condition in special_conditions):
        limitations.append("special_conditions_not_all_reported_passed")
    return {"scope": "selected_subset_experiment_not_graduation_plan", "result": result,
            "assumed_current_passes": sorted(assumed_passes), "unverified_relation_count": unverified,
            "advisory_relation_count": advisory, "prior_relation_count": prior_count,
            "added_dependencies": added_dependencies,
            "relation_outcomes": relation_outcomes,
            "special_conditions": special_conditions,
            "target_report": target_report,
            "pass_evidence_notes": [{"course_code": code,
                                      "progress_conflict": state["progress_conflict"],
                                      "grade_progress_disagreement": state["grade_progress_disagreement"],
                                      "progress_pass_without_grade_pass": state["progress_pass_without_grade_pass"]}
                                     for code, state in evidence.items()
                                     if state["progress_conflict"] or state["grade_progress_disagreement"] or state["progress_pass_without_grade_pass"]],
            "limitations": limitations}
