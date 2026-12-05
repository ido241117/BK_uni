"""Compare a student's source groups with their public curriculum version.

The inferred labels are evidence-backed candidates for the experimental model,
not a verified graduation rule or a claim about other curriculum versions.
"""
from __future__ import annotations

from typing import Any


def compare_source_group_rules(progress: dict[str, Any], public: dict[str, Any], curriculum_code: str) -> dict[str, Any]:
    if not isinstance(progress, dict) or not isinstance(progress.get("groups"), list):
        raise ValueError("Tiến độ chưa chuẩn hóa")
    if not isinstance(public, dict) or not curriculum_code or public.get("code") != curriculum_code:
        raise ValueError("Mã chương trình không khớp")
    if not isinstance(public.get("subjectGroups"), list):
        raise ValueError("Chương trình thiếu danh sách khối")
    by_id = {}
    for group in public["subjectGroups"]:
        gid = str(group.get("id") or "").strip() if isinstance(group, dict) else ""
        if not gid or gid in by_id:
            raise ValueError("ID khối công khai thiếu hoặc trùng")
        by_id[gid] = group
    result = []
    for group in progress["groups"]:
        gid = group["source_group_id"]
        rows = group["rows"]
        public_group = by_id.get(gid)
        types = {r["group"].get("loainhomkhoikienthuc") for r in rows}
        flags = {str(r["group"].get("khoikienthucbatbuoc")) for r in rows}
        source_codes = []
        incomplete = False
        for row in rows:
            raw = row["course"].get("mamonhoc")
            if not isinstance(raw, str) or not raw.strip():
                if row["kind"] != "free_elective_requirement":
                    incomplete = True
            else:
                source_codes.append(raw.strip().upper())
        entry = {"source_group_id": gid, "status": "needs_review", "reason": None,
                 "candidate_rule": None, "source_type": next(iter(types)) if len(types) == 1 else None,
                 "course_count": len(source_codes), "public_required_type": None}
        if entry["source_type"] == "NGOAICTDT":
            entry.update(status="separate_outside_curriculum", reason="outside_curriculum")
        elif public_group is None:
            entry["reason"] = "public_group_not_found"
        elif len(types) != 1 or len(flags) != 1:
            entry["reason"] = "conflicting_progress_group_fields"
        elif not isinstance(public_group.get("details"), list):
            entry["reason"] = "public_group_details_missing"
        elif not isinstance(public_group.get("type"), dict) or public_group["type"].get("code") != entry["source_type"]:
            entry["reason"] = "group_types_differ_or_missing"
        else:
            public_codes = []
            for detail in public_group["details"]:
                subject = detail.get("subject") if isinstance(detail, dict) else None
                c = subject.get("code") if isinstance(subject, dict) else None
                if not isinstance(c, str) or not c.strip():
                    incomplete = True
                else:
                    public_codes.append(c.strip().upper())
            entry["public_required_type"] = public_group.get("requiredType")
            if incomplete or len(set(source_codes)) != len(source_codes) or len(set(public_codes)) != len(public_codes):
                entry["reason"] = "missing_or_duplicate_course_code"
            elif set(source_codes) != set(public_codes):
                entry["reason"] = "course_membership_differs"
            elif entry["source_type"] == "TUCHON_TUDO" and not source_codes and flags == {"0"} and public_group.get("requiredType") == "C":
                entry.update(status="candidate", candidate_rule="free_credits_only", reason="same_group_and_empty_free_pool")
            elif not source_codes:
                entry["reason"] = "empty_group_not_enough_evidence"
            elif flags == {"1"} and public_group.get("requiredType") == "B":
                entry.update(status="candidate", candidate_rule="all_listed_courses", reason="matching_group_and_mandatory_indicators")
            elif flags == {"0"} and public_group.get("requiredType") == "C":
                entry.update(status="candidate", candidate_rule="select_from_list", reason="matching_group_and_elective_indicators")
            else:
                entry["reason"] = "mandatory_indicators_conflict_or_unknown"
        result.append(entry)
    return {"scope": "candidate_source_group_rules_not_verified", "curriculum_code": curriculum_code,
            "groups": result,
            "limitations": ["one_student_sample_does_not_prove_rule", "certificates_and_noncourse_conditions_require_review",
                            "specialization_and_equivalences_not_resolved", "public_version_not_proven_for_student"]}
