"""Inspect the local student samples in memory and print aggregate counts only.

No student identifiers, course list, grades, credentials or snapshots are
printed or written. This is an offline development check, not a plan.
"""
import collections
import json
import sys
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from pods.academic import normalize_academic_data
from pods.progress import normalize_progress
from pods.requirement_preview import preview_requirements
from pods.solver_input import build_solver_input
from pods.group_experiment import prepare_credit_group, prepare_required_group
from pods.group_rules_preview import compare_source_group_rules
from pods.experimental_planning import solve_selected_subset
from pods.problem_builder import build_experimental_problem


def find_rows(text, key):
    decoder = json.JSONDecoder()
    found = []
    for position, char in enumerate(text):
        if char != "[":
            continue
        try:
            value, _ = decoder.raw_decode(text, position)
        except (ValueError, RecursionError):
            continue
        if isinstance(value, list) and len(value) > 3 and isinstance(value[0], dict) and key in value[0]:
            found.append(value)
    if len(found) != 1:
        raise ValueError("Không xác định được duy nhất danh sách dữ liệu mẫu")
    return found[0]


program = json.loads((root / "data/mybk-chi-tiet/2512.json").read_text(encoding="utf-8"))["data"]
source = json.loads((root / "data/bkuni-quan-he-tham-khao/snapshot.json").read_text(encoding="utf-8"))
subjects = {s["code"]: s for group in program["subjectGroups"] for detail in (group.get("details") or [])
            if isinstance((s := detail.get("subject")), dict) and isinstance(s.get("code"), str)}
relations = [{"course": r["course_code"], "related_course": r["related_code"],
              "source_relation_type": r["type"], "verification_status": "unverified"}
             for r in source["relations"] if r["source_code"] == program["code"]]
catalog = {"version": {"id": "local-snapshot-experiment", "source_code": program["code"], "verification_status": "unverified"},
           "courses": [{"code": code, "credits": item.get("numOfCredits")} for code, item in subjects.items()],
           "groups": [], "group_courses": [], "relations": relations, "specializations": [], "requirements": [],
           "categories": [], "category_courses": []}
if "--postgres" in sys.argv[1:]:
    from pods.catalog_reader import read_catalog
    catalog = read_catalog(program["code"])
progress = normalize_progress(json.loads((root.parent / "ctdt-ben-tien-do-mon-tra-ve-cua-tao.json").read_text(encoding="utf-8")))
rule_comparison = compare_source_group_rules(progress, program, program["code"])
rules_by_id = {group["source_group_id"]: group for group in rule_comparison["groups"]}
text = (root.parent / "docs/1soapi.md").read_text(encoding="utf-8")
grades, schedule = find_rows(text, "maHocKy"), find_rows(text, "semesterYearCode")
semester = "20261"  # Period of the supplied historical samples, not today's semester.
academic = normalize_academic_data(grades, schedule, semester)
current = [c["course_code"] for c in academic["courses"] if c["scheduled_current_semester"]]
output = {}
for outcome in ("pass", "fail"):
    scenario = {"terms": [{"code": "T1", "kind": "main"}, {"code": "T2", "kind": "main"},
                           {"code": "T3", "kind": "main"}],
                "current_course_assumptions": {code: outcome for code in current}}
    draft = build_solver_input(catalog, progress, program["code"], academic, scenario)
    result = preview_requirements(draft)
    groups = result["groups"]
    known = [g for g in groups if g["reported"]["remaining_credits"] is not None]
    projection = draft["student"]["conditional_progress_preview"]
    whole_problem = build_experimental_problem(draft, rule_comparison)
    whole_result = {"status": whole_problem["status"],
                    "blocker_codes": [entry["code"] for entry in whole_problem["blockers"]],
                    "group_count": len(whole_problem["groups"]),
                    "course_count": len(whole_problem["selection"]),
                    "limitations": whole_problem["limitations"]}
    if whole_problem["status"] == "ready_for_experiment":
        try:
            whole_solution = solve_selected_subset(draft, whole_problem["selection"], whole_problem["groups"],
                                                   whole_problem["free_credits"], {"T1": 30, "T2": 30, "T3": 30},
                                                   assume_scheduled_enrollment=True, enable_historical_prior=True,
                                                   expand_known_dependencies=True)
            whole_result.update(solver_status=whole_solution["result"]["result"]["status"],
                                independently_validated=whole_solution["result"]["schedule_accepted"],
                                unverified_relations=whole_solution["unverified_relation_count"])
        except ValueError as error:
            whole_result.update(solver_status="input_blocked", reason=str(error))
    attempts = []
    for group in groups:
        remaining = group["reported"]["remaining_credits"]
        if group["display_kind"] != "listed_group" or remaining is None or Decimal(remaining) <= 0:
            continue
        try:
            prepared = prepare_credit_group(draft, group["source_group_id"])
            if not prepared["selection"]:
                status = "no_future_candidates"
            else:
                solution = solve_selected_subset(draft, prepared["selection"], prepared["groups"], 0,
                                                  {"T1": 30, "T2": 30, "T3": 30}, assume_scheduled_enrollment=True)
                status = "validated" if solution["result"]["schedule_accepted"] else "no_validated_solution"
        except ValueError as error:
            status = str(error)
        attempts.append({"group_type": group["source_group_type"], "status": status})
        if status == "Loại quan hệ môn được chọn chưa được hỗ trợ":
            try:
                trial = solve_selected_subset(draft, prepared["selection"], prepared["groups"], 0,
                                              {"T1": 30, "T2": 30, "T3": 30}, assume_scheduled_enrollment=True,
                                              enable_historical_prior=True)
                prior_status = "validated_conditionally" if trial["result"]["schedule_accepted"] else "no_validated_solution"
            except ValueError as error:
                prior_status = str(error)
            attempts[-1]["historical_prior_trial"] = prior_status
    # Combine the same explicit credit-only assumptions into one experiment.
    # This is not evidence that every group follows that rule in reality.
    try:
        prepared_groups = []
        for group in groups:
            remaining = group["reported"]["remaining_credits"]
            if group["display_kind"] != "listed_group" or remaining is None or Decimal(remaining) <= 0:
                continue
            candidate = rules_by_id.get(group["source_group_id"], {})
            if candidate.get("status") != "candidate":
                raise ValueError("Chưa đối chiếu được quy tắc khối")
            if candidate.get("candidate_rule") == "all_listed_courses":
                prepared_groups.append(prepare_required_group(draft, candidate))
            elif candidate.get("candidate_rule") == "select_from_list":
                prepared_groups.append(prepare_credit_group(draft, group["source_group_id"]))
            else:
                raise ValueError("Loại khối không hỗ trợ trong bài thử")
        combined_selection = {}
        for item in prepared_groups:
            for course in item["selection"]:
                previous = combined_selection.get(course["code"])
                combined_selection[course["code"]] = {"code": course["code"],
                    "mandatory": course["mandatory"] or (previous is not None and previous["mandatory"])}
        free_groups = [g for g in groups if g["display_kind"] == "free_credits"]
        if len(free_groups) != 1 or free_groups[0]["conditional"] is None:
            raise ValueError("Không xác định được một khối tín chỉ tự do")
        free_credits = free_groups[0]["conditional"]["projected_remaining_if_counted"]
        combined = solve_selected_subset(draft, list(combined_selection.values()),
                                         [g for item in prepared_groups for g in item["groups"]], free_credits,
                                         {"T1": 30, "T2": 30, "T3": 30}, assume_scheduled_enrollment=True,
                                         enable_historical_prior=True, expand_known_dependencies=True)
        combined_result = {"status": combined["result"]["result"]["status"],
                           "independently_validated": combined["result"]["schedule_accepted"],
                           "group_count": len(prepared_groups),
                           "mandatory_groups": sum(item["scope"] == "candidate_required_group_experiment_not_graduation_plan" for item in prepared_groups),
                           "added_dependencies": len(combined["added_dependencies"]),
                           "prior_relations_assumed": combined["prior_relation_count"],
                           "unverified_relations": combined["unverified_relation_count"],
                           "special_condition_statuses": dict(collections.Counter(condition["source_status"] for condition in combined["special_conditions"] or [])),
                           "progress_pass_without_grade_pass_count": sum(note["progress_pass_without_grade_pass"] for note in combined["pass_evidence_notes"]),
                           "relation_outcome_basis": dict(collections.Counter(edge["basis"] for edge in combined["relation_outcomes"]))}
        preference_scenario = {"terms": [{"code": "T1", "kind": "main", "credit_preference": {"desired": 12}},
                                          {"code": "T2", "kind": "main", "credit_preference": {"desired": 9}},
                                          {"code": "T3", "kind": "main", "credit_preference": {"desired": 6}}],
                               "graduation_term": "T3", "current_course_assumptions": scenario["current_course_assumptions"]}
        preference_draft = build_solver_input(catalog, progress, program["code"], academic, preference_scenario)
        preference_run = solve_selected_subset(preference_draft, list(combined_selection.values()),
                                                [g for item in prepared_groups for g in item["groups"]], free_credits,
                                                {"T1": 30, "T2": 30, "T3": 30}, assume_scheduled_enrollment=True,
                                                enable_historical_prior=True, expand_known_dependencies=True)
        combined_result["hypothetical_preference_trial"] = {
            "status": preference_run["result"]["result"]["status"],
            "independently_validated": preference_run["result"]["schedule_accepted"],
            "target": preference_run["target_report"],
            "credits": preference_run["result"]["result"]["preference_results"]}
    except ValueError as error:
        combined_result = {"status": "input_blocked", "reason": str(error)}
    output[outcome] = {"groups": len(groups), "groups_with_known_credit_shortfall": len(known),
                       "groups_reporting_positive_shortfall": sum(Decimal(g["reported"]["remaining_credits"]) > 0 for g in known),
                       "free_elective_groups": sum(g["display_kind"] == "free_credits" for g in groups),
                       "outside_groups": sum(g["display_kind"] == "outside_curriculum" for g in groups),
                       "current_course_checks": dict(collections.Counter(c["status"] for c in projection["course_checks"])),
                       "conditional_groups_reduced": sum(Decimal(g["conditional"]["hypothetical_credits_if_counted"]) > 0 for g in groups if g["conditional"]),
                       "explicit_credit_group_experiments": attempts, "combined_experiment": combined_result,
                       "multi_group_experiment": whole_result}
print(json.dumps({"scope": "historical_local_samples_conditional_not_a_plan",
                  "catalog_source": "local_postgres" if "--postgres" in sys.argv[1:] else "local_source_snapshots",
                  "group_rule_candidates": dict(collections.Counter(group["candidate_rule"] or group["status"] for group in rule_comparison["groups"])),
                  "experimental_limit_credits": 30, "cases": output}, ensure_ascii=True))
