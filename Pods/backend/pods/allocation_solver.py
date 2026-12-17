"""Experimental CP-SAT selection with exclusive course-to-group allocation.

Inputs must already represent remaining requirements. This does not infer
graduation rules, verify school data, or create a personal graduation plan.
"""
from __future__ import annotations

from typing import Any
from .whole_credits import whole_units as _units
from .toy_moves import normalize_fixed_courses
from .credit_preferences import normalize_preferences, describe_preferences
from .course_offerings import normalize_offerings, describe_offerings, normalize_offering_penalties


def solve_allocation_experiment(data: dict[str, Any]) -> dict[str, Any]:
    from ortools.sat.python import cp_model

    required_fields = {"courses", "groups", "terms", "relations", "completed", "free_credits", "moves"}
    if not isinstance(data, dict) or not required_fields.issubset(data) or set(data) - (required_fields | {"prior_completed", "credit_preferences", "target_term", "offerings", "offering_penalties", "balance_before_finish"}):
        raise ValueError("Bài toán phân bổ thiếu trường hoặc có trường chưa hỗ trợ")
    if not isinstance(data.get("balance_before_finish", False), bool):
        raise ValueError("Thứ tự ưu tiên không hợp lệ")
    def code(value: Any) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Mã môn không hợp lệ")
        return value.strip().upper()
    if not isinstance(data["courses"], list) or not isinstance(data["terms"], list):
        raise ValueError("Danh sách môn hoặc kỳ không hợp lệ")
    courses: dict[str, dict[str, Any]] = {}
    for item in data["courses"]:
        if not isinstance(item, dict) or set(item) != {"code", "credits", "mandatory"} or not isinstance(item["mandatory"], bool):
            raise ValueError("Môn cần mã, tín chỉ và trạng thái bắt buộc rõ ràng")
        key = code(item["code"])
        if key in courses:
            raise ValueError("Trùng mã môn")
        courses[key] = {"credits": _units(item["credits"]), "mandatory": item["mandatory"]}
    terms: dict[str, int] = {}
    for term in data["terms"]:
        if not isinstance(term, dict) or set(term) != {"code", "enabled", "max_credits"} or not isinstance(term["enabled"], bool):
            raise ValueError("Kỳ không hợp lệ")
        name = term["code"]
        if not isinstance(name, str) or not name.strip() or name.strip() in terms:
            raise ValueError("Mã kỳ trùng hoặc không hợp lệ")
        # Keep disabled terms in the input but never create placements for them.
        terms[name.strip()] = _units(term["max_credits"]) if term["enabled"] else -1
    enabled = [term for term, maximum in terms.items() if maximum >= 0]
    if not enabled:
        raise ValueError("Không có kỳ được bật")
    preferences = normalize_preferences(data.get("credit_preferences"), enabled)
    target_term = data.get("target_term")
    if target_term is not None and (not isinstance(target_term, str) or target_term not in enabled):
        raise ValueError("Kỳ mục tiêu không thuộc các kỳ được bật")
    fixed = normalize_fixed_courses(data["moves"], list(courses), enabled)
    offerings = normalize_offerings(data.get("offerings"), list(courses), list(terms))
    offering_penalties = normalize_offering_penalties(data.get("offering_penalties"), list(courses), enabled)
    if not isinstance(data["completed"], list):
        raise ValueError("Danh sách môn đã đạt không hợp lệ")
    done_list = [code(x) for x in data["completed"]]
    done = set(done_list)
    if len(done) != len(done_list) or done.intersection(courses):
        raise ValueError("Môn đã đạt bị trùng hoặc còn trong danh sách xếp")
    raw_prior = data.get("prior_completed", [])
    if not isinstance(raw_prior, list):
        raise ValueError("Danh sách bằng chứng học trước không hợp lệ")
    prior_list = [code(x) for x in raw_prior]
    prior_done = set(prior_list)
    if len(prior_done) != len(prior_list):
        raise ValueError("Trùng môn đã có bằng chứng học trước")
    if not isinstance(data["groups"], list) or not isinstance(data["relations"], list):
        raise ValueError("Danh sách khối hoặc quan hệ không hợp lệ")
    groups: dict[str, dict[str, Any]] = {}
    for group in data["groups"]:
        if not isinstance(group, dict) or not {"id", "courses", "remaining_credits"}.issubset(group) or set(group) - {"id", "courses", "remaining_credits", "remaining_courses"}:
            raise ValueError("Khối không hợp lệ")
        gid = group["id"]
        if not isinstance(gid, str) or not gid.strip() or gid.strip() in groups or not isinstance(group["courses"], list):
            raise ValueError("ID hoặc danh sách môn của khối không hợp lệ")
        members = [code(c) for c in group["courses"]]
        if len(members) != len(set(members)) or not set(members).issubset(courses):
            raise ValueError("Môn khối trùng hoặc không có trong danh sách")
        count = group.get("remaining_courses", 0)
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError("Số môn còn thiếu phải là số nguyên không âm")
        groups[gid.strip()] = {"courses": members, "remaining": _units(group["remaining_credits"]), "remaining_courses": count}
    edges = []
    for edge in data["relations"]:
        if not isinstance(edge, dict) or set(edge) != {"course", "related_course", "type"}:
            raise ValueError("Quan hệ không hợp lệ")
        target, dependency, kind = code(edge["course"]), code(edge["related_course"]), edge["type"]
        eligible_dependencies = set(courses) | done | (prior_done if kind == "prior" else set())
        if target not in courses or dependency not in eligible_dependencies or target == dependency or kind not in {"prerequisite", "corequisite", "prior"}:
            raise ValueError("Quan hệ chưa hỗ trợ hoặc thiếu môn")
        edges.append((target, dependency, kind))
    free = _units(data["free_credits"])
    free_step = 1000
    model = cp_model.CpModel()
    chosen = {c: model.new_bool_var(f"chosen_{c}") for c in courses}
    placement = {(c, i): model.new_bool_var(f"placement_{c}_{i}") for c in courses for i in range(len(enabled))}
    positions = {c: model.new_int_var(0, len(enabled)-1, f"position_{c}") for c in courses}
    for c, item in courses.items():
        model.add(sum(placement[c, i] for i in range(len(enabled))) == chosen[c])
        model.add(positions[c] == sum(i * placement[c, i] for i in range(len(enabled))))
        if item["mandatory"]:
            model.add(chosen[c] == 1)
    for c, term in fixed.items():
        model.add(placement[c, enabled.index(term)] == 1)
    for (course, term), status in offerings.items():
        if status == "confirmed_closed" and term in enabled:
            model.add(placement[course, enabled.index(term)] == 0)
    for target, dependency, kind in edges:
        if dependency in done or (kind == "prior" and dependency in prior_done):
            continue
        model.add(chosen[target] <= chosen[dependency])
        if kind in {"prerequisite", "prior"}:
            model.add(positions[dependency] < positions[target]).only_enforce_if(chosen[target])
        else:
            model.add(positions[dependency] <= positions[target]).only_enforce_if(chosen[target])
    allocation = {(gid, c): model.new_bool_var(f"allocation_{gid}_{c}")
                  for gid, group in groups.items() for c in group["courses"]}
    for c in courses:
        slots = [allocation[gid, c] for gid, group in groups.items() if c in group["courses"]]
        if slots:
            model.add(sum(slots) <= chosen[c])
    for gid, group in groups.items():
        model.add(sum(courses[c]["credits"] * allocation[gid, c] for c in group["courses"]) >= group["remaining"])
        model.add(sum(allocation[gid, c] for c in group["courses"]) >= group["remaining_courses"])
    free_by_term = [model.new_int_var(0, free // free_step, f"free_units_{i}") for i in range(len(enabled))]
    model.add(sum(free_by_term) == free // free_step)
    totals = {}
    for i, term in enumerate(enabled):
        total = model.new_int_var(0, terms[term], f"credits_{i}")
        model.add(total == sum(courses[c]["credits"] * placement[c, i] for c in courses) + free_step * free_by_term[i])
        totals[term] = total
    # Priorities apply only to the modeled work, not graduation eligibility.
    last = model.new_int_var(0, len(enabled) - 1, "last_modeled_term")
    for c in courses:
        for i in range(len(enabled)):
            model.add(last >= i).only_enforce_if(placement[c, i])
    for i, value in enumerate(free_by_term):
        active = model.new_bool_var(f"free_active_{i}")
        model.add(value > 0).only_enforce_if(active)
        model.add(value == 0).only_enforce_if(active.Not())
        model.add(last >= i).only_enforce_if(active)
    penalties = []
    penalty_bound = 0
    for index, (term, pref) in enumerate(preferences.items()):
        actual, maximum = totals[term], terms[term]
        if pref["minimum"] is not None:
            bound = pref["minimum"]
            deviation = model.new_int_var(0, bound, f"below_min_{index}")
            model.add_max_equality(deviation, [0, pref["minimum"] - actual])
            penalties.append(deviation)
            penalty_bound += bound
        if pref["desired"] is not None:
            bound = max(pref["desired"], max(0, maximum - pref["desired"]))
            deviation = model.new_int_var(0, bound, f"desired_delta_{index}")
            model.add_abs_equality(deviation, actual - pref["desired"])
            penalties.append(deviation)
            penalty_bound += bound
        if pref["maximum"] is not None:
            bound = max(0, maximum - pref["maximum"])
            deviation = model.new_int_var(0, bound, f"above_max_{index}")
            model.add_max_equality(deviation, [0, actual - pref["maximum"]])
            penalties.append(deviation)
            penalty_bound += bound
    selection_weight = len(courses) + 1
    offering_bound = sum(max((offering_penalties.get((c, term), 0) for term in enabled), default=0) for c in courses)
    offering_cost = sum(offering_penalties.get((c, term), 0) * placement[c, i]
                        for c in courses for i, term in enumerate(enabled))
    if data.get("balance_before_finish", False) and target_term is None:
        # Do not add elective courses merely to fill the preferred credit band.
        finish_weight = offering_bound + 1
        preference_weight = len(enabled) * finish_weight
        selection_priority = (penalty_bound + 1) * preference_weight
        objective = (sum(chosen.values()) * selection_priority + sum(penalties) * preference_weight
                     + last * finish_weight + offering_cost)
        objective_bound = (len(courses) * selection_priority + penalty_bound * preference_weight
                           + (len(enabled) - 1) * finish_weight + offering_bound)
    elif target_term is None:
        credit_weight = (offering_bound + 1) * selection_weight
        last_weight = (penalty_bound + 1) * credit_weight
        objective = last * last_weight + sum(penalties) * credit_weight + offering_cost * selection_weight + sum(chosen.values())
        objective_bound = (len(enabled) - 1) * last_weight + penalty_bound * credit_weight + offering_bound * selection_weight + len(courses)
    else:
        # By the target, prefer meeting credit preferences before finishing
        # earlier; if the target is missed, first minimize how late it is.
        late = model.new_int_var(0, len(enabled) - 1, "target_lateness")
        model.add_max_equality(late, [0, last - enabled.index(target_term)])
        offering_weight = len(enabled) * selection_weight
        credit_weight = (offering_bound + 1) * offering_weight
        late_weight = (penalty_bound + 1) * credit_weight
        objective = late * late_weight + sum(penalties) * credit_weight + offering_cost * offering_weight + last * selection_weight + sum(chosen.values())
        objective_bound = (len(enabled) - 1) * late_weight + penalty_bound * credit_weight + offering_bound * offering_weight + (len(enabled) - 1) * selection_weight + len(courses)
    if objective_bound >= 2**62:
        raise ValueError("Mong muốn tín chỉ vượt giới hạn của bài toán")
    model.minimize(objective)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5
    status = solver.solve(model)
    names = {cp_model.OPTIMAL: "optimal", cp_model.FEASIBLE: "feasible", cp_model.INFEASIBLE: "infeasible",
             cp_model.UNKNOWN: "unknown", cp_model.MODEL_INVALID: "model_invalid"}
    result: dict[str, Any] = {"scope": "allocation_experiment_not_graduation_plan", "status": names.get(status, "unknown"),
                              "terms": None, "allocations": None, "preference_results": None, "offering_assessments": None}
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        result["terms"] = [{"code": term, "courses": [c for c in courses if solver.value(placement[c, i])],
                            "free_credits_thousandths": solver.value(free_by_term[i]) * free_step} for i, term in enumerate(enabled)]
        result["allocations"] = {gid: [c for c in group["courses"] if solver.value(allocation[gid, c])]
                                 for gid, group in groups.items()}
        result["preference_results"] = describe_preferences(preferences, {term: solver.value(total) for term, total in totals.items()}, terms)
        result["offering_assessments"] = describe_offerings(offerings, result["terms"])
    return result
