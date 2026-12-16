"""Reports derived from a planner result, without calling a solver.

The optimized ASP encoding only searches for a plan. GPA, tuition, specialization and external
requirements are calculated here from the normalized input and that plan, matching the legacy
report's policy semantics without adding legacy history objects to the optimization model.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from instances.policy import fee_tiers
from planner.model.allocation import allocate_groups, effective_members
from planner.model.calendar import Calendar
from planner.model.facts import is_summer
from planner.model.surplus import Points, counted_courses, passed_courses

PIPELINE = Path(__file__).resolve().parents[2]
ALIASES_FILE = PIPELINE / "instances" / "importers" / "hcmut" / "mybk-code-aliases.json"
NO_PLAN = {"UNSAT", "TIMEOUT", "INFEASIBLE", "NO_PLAN"}


def _scaled(value: Any, precision: int = 2) -> int:
    """Return a decimal value in fixed-point units, rounded half-up."""
    quantum = Decimal(1).scaleb(-precision)
    return int((Decimal(str(value)) / quantum).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _rounded(numerator: int, denominator: int) -> float:
    """Credit-weighted fixed-point mean, rounded half-up to two decimals."""
    return float(Decimal((2 * numerator + denominator) // (2 * denominator)) / 100)


def _ceil_div(numerator: int, denominator: int) -> int:
    return -((-numerator) // denominator)


def _parse_score(value: Any) -> int | None:
    """Parse a ten-point score into fixed-point units, or return None."""
    if value is None:
        return None
    try:
        score = float(str(value).strip().replace(",", "."))
    except ValueError:
        return None
    return round(score * 100) if 0 <= score <= 10 else None


def _grade_bands(grading: dict[str, Any]) -> dict[str, dict[str, Any]]:
    bands = {}
    for row in grading["grade_scale"]:
        midpoint = (Decimal(str(row["min_score"])) + Decimal(str(row["max_score"]))) / 2
        bands[row["grade"]] = {
            "min_score": _scaled(row["min_score"]),
            "score": _scaled(midpoint),
            "gpa": _scaled(row["points"]),
            "passing": bool(row.get("passing")),
            "in_gpa": bool(row.get("in_gpa")),
        }
    return bands


def _band_for_score(score: int, bands: dict[str, dict[str, Any]]) -> str | None:
    eligible = [(row["min_score"], letter) for letter, row in bands.items() if row["min_score"] <= score]
    return max(eligible)[1] if eligible else None


@dataclass(frozen=True)
class _Attempt:
    course: str
    number: int
    status: str
    grade: str | None
    raw_score: int | None
    comparison: int


def _attempt(
    course: str,
    number: int,
    grade: str | None,
    raw_score: int | None,
    result: str | None,
    bands: dict[str, dict[str, Any]],
) -> _Attempt:
    """Translate one record entry using score-first grading and explicit-result precedence."""
    if raw_score is not None:
        grade = _band_for_score(raw_score, bands)
    row = bands.get(grade or "")
    status = {"completed": "passed", "passed": "passed", "failed": "failed",
              "in_progress": "pending"}.get(result or "")
    if status is None:
        status = "pending" if grade is None else "passed" if row and row["passing"] else "failed"
    comparison = raw_score if raw_score is not None else row["score"] if row else 0
    return _Attempt(course, number, status, grade if row else None, raw_score, comparison)


def _record_attempts(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    calendar: Calendar,
    warnings: list[str],
) -> list[_Attempt]:
    """Build the recorded attempts used only by reports, not by optimized planning."""
    student = fixture["student"]
    grading = (fixture.get("policy") or {}).get("grading")
    if not grading:
        return []
    bands = _grade_bands(grading)
    members = {course for group in fixture["course_groups"] for course in effective_members(group)}
    current = calendar.index(student["current_semester"])
    results = scenario.get("in_progress_results", {})
    if student.get("attempts"):
        by_course: dict[str, list[tuple[int, int, dict[str, Any]]]] = {}
        for position, row in enumerate(student["attempts"]):
            code = row["course_code"]
            term = calendar.index(row["semester_code"]) if row.get("semester_code") else current
            if code in members and term <= current:
                by_course.setdefault(code, []).append((max(1, term), position, row))
        attempts = []
        for code, rows in by_course.items():
            rows.sort(key=lambda item: item[0])
            for number, (_, _, row) in enumerate(rows, start=1):
                result = row.get("result")
                if number == len(rows) and result == "in_progress" and results.get(code) == "fail":
                    result = "failed"
                attempts.append(_attempt(code, number, row.get("grade"), None, result, bands))
        return attempts

    statuses = {row["course_code"]: row["status"] for row in student["student_courses"]}
    scores = {row["code"]: row for row in student.get("scores") or []}
    attempts = []
    unknown_letters = set()
    for code in sorted(members):
        status = statuses.get(code, "not-started")
        row = scores.get(code, {})
        raw_score = _parse_score(row.get("score"))
        letter = row.get("letter")
        if status == "not-started" and not (raw_score is not None and raw_score < 400):
            continue
        if status == "in-progress":
            result = "failed" if results.get(code) == "fail" else "in_progress"
            attempts.append(_attempt(code, 1, None, None, result, bands))
            continue
        if letter and letter not in bands:
            unknown_letters.add(str(letter))
        result = None if raw_score is not None or letter in bands else status
        attempts.append(_attempt(code, 1, letter, raw_score, result, bands))
    if unknown_letters:
        warnings.append("Letter grades not in the grading policy, left out of the GPA: "
                        + ", ".join(sorted(unknown_letters)))
    return attempts


def _counted_attempts(attempts: list[_Attempt]) -> list[_Attempt]:
    """Best passed attempt, else latest pending, else highest failed attempt (later wins ties)."""
    by_course: dict[str, list[_Attempt]] = {}
    for attempt in attempts:
        by_course.setdefault(attempt.course, []).append(attempt)
    counted = []
    for rows in by_course.values():
        for status in ("passed", "pending", "failed"):
            candidates = [row for row in rows if row.status == status]
            if candidates:
                key = (lambda row: row.number) if status == "pending" else \
                    (lambda row: (row.comparison, row.number))
                counted.append(max(candidates, key=key))
                break
    return counted


def course_points(fixture: dict[str, Any], scenario: dict[str, Any]) -> Points:
    """Grades of the passed courses that enter the GPA (empty without a grading policy)."""
    grading = (fixture.get("policy") or {}).get("grading")
    if not grading:
        return {}
    bands = _grade_bands(grading)
    out = {}
    for attempt in _counted_attempts(_record_attempts(fixture, scenario, Calendar(fixture["semesters"]), [])):
        band = bands.get(attempt.grade or "")
        if attempt.status == "passed" and band and band["in_gpa"]:
            score = attempt.raw_score if attempt.raw_score is not None else band["score"]
            out[attempt.course] = (band["gpa"], score)
    return out


def _gpa_report(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    plan: dict[str, str],
    warnings: list[str],
) -> dict[str, Any]:
    grading = (fixture.get("policy") or {}).get("grading")
    if not grading:
        warnings.append("No grading policy in the input: GPA is not computed.")
        return {"gpa": {}}
    bands = _grade_bands(grading)
    calendar = Calendar(fixture["semesters"])
    attempts = _record_attempts(fixture, scenario, calendar, warnings)
    # Surplus electives do not enter the GPA (QD 285 art. 20.1; planner.model.surplus).
    done = passed_courses(fixture, scenario) | set(plan)
    surplus = done - counted_courses(fixture, scenario, plan, course_points(fixture, scenario))
    counted = [row for row in _counted_attempts(attempts) if row.course not in surplus]
    credits = {row["code"]: row["credits"] for row in fixture["courses"]}

    def rows(scale: str) -> list[tuple[str, int, int]]:
        out = []
        for attempt in counted:
            band = bands.get(attempt.grade or "")
            if not band or not band["in_gpa"]:
                continue
            band_points = "score" if scale == "score_10" else "gpa"
            points = attempt.raw_score if scale == "score_10" and attempt.raw_score is not None \
                else band[band_points]
            out.append((attempt.course, credits[attempt.course], points))
        return out

    report: dict[str, Any] = {"gpa": {}}
    for scale in ("score_10", "gpa_4"):
        values = rows(scale)
        denominator = sum(credit for _, credit, _ in values)
        if denominator:
            numerator = sum(credit * points for _, credit, points in values)
            report["gpa"][scale] = _rounded(numerator, denominator)

    values = rows("gpa")
    minimum_value = (grading.get("gpa") or {}).get("graduation_min")
    if not values or minimum_value is None:
        return report
    minimum = _scaled(minimum_value)
    optimistic = (set(plan) | {row.course for row in attempts if row.status == "pending"}) - surplus
    max_points = max((row["gpa"] for row in bands.values() if row["in_gpa"]), default=None)
    if max_points is None:
        return report
    kept = [(course, credit, points) for course, credit, points in values if course not in optimistic]
    kept_num = sum(credit * points for _, credit, points in kept)
    kept_den = sum(credit for _, credit, _ in kept)
    future_den = sum(credits[course] for course in optimistic if course in credits)
    best_den = kept_den + future_den
    if not best_den:
        return report
    best_num = kept_num + future_den * max_points
    report["gpa_best_case"] = _rounded(best_num, best_den)
    if report["gpa_best_case"] < minimum / 100:
        report["gpa_requirement_impossible"] = True
    if future_den:
        needed = _ceil_div((2 * minimum - 1) * best_den, 2)
        required = _ceil_div(needed - kept_num, future_den)
        report["gpa_required_avg"] = max(0, required) / 100
        if required <= 0:
            report["gpa_already_satisfied"] = True
    elif report["gpa_best_case"] >= minimum / 100:
        report["gpa_already_satisfied"] = True
        report["gpa_required_avg"] = 0.0
    return report


def _credited_courses(fixture: dict[str, Any], scenario: dict[str, Any], plan: dict[str, str]) -> set[str]:
    passed = {
        row["course_code"]
        for row in fixture["student"]["student_courses"]
        if row["status"] == "completed"
        or (row["status"] == "in-progress" and scenario["in_progress_results"].get(row["course_code"]) == "pass")
    }
    return passed | set(plan)


def _degree_complete(fixture: dict[str, Any], credited: set[str]) -> bool:
    # The report re-derives the allocation instead of trusting solver-produced eta facts.
    return allocate_groups(fixture, credited) is not None


def _majors(fixture: dict[str, Any], credited: set[str], warnings: list[str]) -> list[dict[str, Any]]:
    credits = {row["code"]: row["credits"] for row in fixture["courses"]}
    members = {course for group in fixture["course_groups"] for course in group["members"]}
    majors = []
    for specialization in fixture.get("_specializations", []):
        earned_credits = sum(credits[course] for course in specialization["members"]
                             if course in members and course in credited)
        required = specialization["required_credits"]
        if required is None:
            warnings.append(f"Specialization {specialization['code']} has no required credits: "
                            "the report cannot decide whether it is earned.")
        majors.append({"code": specialization["code"], "credits": earned_credits,
                       "earned": required is not None and earned_credits >= required})
    return majors


def _fees(fixture: dict[str, Any], result: dict[str, Any], warnings: list[str]) -> dict[str, int]:
    policy = fixture.get("policy") or {}
    tuition = policy.get("tuition")
    program = fixture["curriculum"].get("program")
    if not tuition:
        return {}
    if not program:
        warnings.append("The curriculum has no 'program', so no tuition rule applies: tuition is not computed.")
        return {}
    tiers = fee_tiers(tuition, program)
    fees = {}
    for semester in result["semesters"]:
        load = semester["credits"]
        if load <= 0:
            continue
        term_type = "summer" if is_summer(semester["semester_code"]) else "regular"
        for low, high, base, rate, over in tiers[term_type]:
            if low <= load <= high:
                amount = _scaled(base, 3) + _scaled(rate, 3) * max(0, load - over)
                fees[semester["semester_code"]] = amount
                break
    return fees


def _applies(requirement: dict[str, Any], cohort: int | None) -> bool:
    span = requirement.get("cohorts") or {}
    return cohort is None or (
        (span.get("from") is None or cohort >= span["from"])
        and (span.get("to") is None or cohort <= span["to"])
    )


def _external_report(
    fixture: dict[str, Any],
    calendar: Calendar,
    warnings: list[str],
) -> dict[str, Any]:
    student = fixture["student"]
    cohort = fixture["curriculum"].get("cohort")
    external = (fixture.get("policy") or {}).get("external") or {}
    requirements = [dict(row) for row in external.get("requirements", []) if _applies(row, cohort)]
    aliases = json.loads(ALIASES_FILE.read_text(encoding="utf-8")).get("aliases", {}) \
        if ALIASES_FILE.exists() else {}
    passed = {code for code, status in (fixture.get("_condition_statuses") or {}).items()
              if status == "completed"}
    for row in student.get("graduation_conditions") or []:
        if row.get("passed"):
            passed.update({row["code"], aliases.get(row["code"], row["code"])})
    current = calendar.index(student["current_semester"])
    progress: list[tuple[str, int, int]] = []
    covered = set()
    known = {row["id"] for row in requirements}
    for requirement in requirements:
        courses = requirement.get("satisfied_by_courses") or []
        covered.update(courses)
        amount = sum(course in passed for course in courses)
        if amount:
            progress.append((requirement["id"], current, amount))
    unknown = set()
    for row in student.get("external_progress") or []:
        requirement = row["requirement"]
        if requirement not in known:
            unknown.add(requirement)
            continue
        term = calendar.index(row["semester_code"]) if row.get("semester_code") else current
        if term <= current:
            progress.append((requirement, max(0, term), int(row["amount"])))
    if unknown:
        warnings.append("External progress for requirements not in the policy (or not for this cohort), left out: "
                        + ", ".join(sorted(unknown)))
    for code in fixture.get("conditions", []):
        if code in covered:
            continue
        requirements.append({"id": code, "enforcement": "blocking",
                             "milestones": [{"deadline": {"type": "graduation"}, "min": 1}]})
        if code in passed:
            progress.append((code, current, 1))

    def have(requirement: str, through: int) -> int:
        return sum(amount for rid, term, amount in progress if rid == requirement and term <= through)

    missed, pending, blocked = [], [], []
    for requirement in requirements:
        if requirement["enforcement"] != "blocking":
            continue
        rid = requirement["id"]
        for milestone in requirement["milestones"]:
            deadline = milestone["deadline"]
            minimum = milestone["min"]
            if deadline["type"] == "graduation":
                if have(rid, current) < minimum:
                    blocked.append(rid)
                continue
            year = deadline["year"]
            term = 3 * year - (calendar.enroll_part - 1)
            amount = have(rid, min(term, current))
            if amount >= minimum:
                continue
            if term <= current:
                missed.append({"requirement": rid, "year": year})
            else:
                pending.append({"requirement": rid, "year": year, "missing": minimum - amount})
    return {"graduation_blocked": sorted(set(blocked)), "external_missed": missed,
            "external_pending": pending}


def build_student_report(
    fixture: dict[str, Any],
    scenario: dict[str, Any],
    result: dict[str, Any],
    objective: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Return legacy-style derived fields and warnings for a normalized planner result.

    This function performs no optimization. Callers supply the engine's decoded objective separately
    because priority/cost values and the optimality proof are solver metadata, not plan-derived data.
    """
    report: dict[str, Any] = {"objective": objective or [], "gpa": {}, "majors": [], "fees": {},
                              "graduation_blocked": [], "external_missed": [], "external_pending": [],
                              "degree_complete": False, "ready_to_graduate": False}
    warnings: list[str] = []
    if result["status"] in NO_PLAN:
        policy = fixture.get("policy") or {}
        if not policy.get("grading"):
            warnings.append("No grading policy in the input: GPA is not computed.")
        if policy.get("tuition") and not fixture["curriculum"].get("program"):
            warnings.append("The curriculum has no 'program', so no tuition rule applies: tuition is not computed.")
        return report, warnings
    plan = {course: semester["semester_code"] for semester in result["semesters"]
            for course in semester["courses"]}
    report.update(_gpa_report(fixture, scenario, plan, warnings))
    credited = _credited_courses(fixture, scenario, plan)
    report["degree_complete"] = _degree_complete(fixture, credited)
    report["majors"] = _majors(fixture, credited, warnings)
    report["fees"] = _fees(fixture, result, warnings)
    report.update(_external_report(fixture, Calendar(fixture["semesters"]), warnings))
    report["ready_to_graduate"] = (report["degree_complete"] and not report["graduation_blocked"]
                                   and not report["external_missed"]
                                   and not report.get("gpa_requirement_impossible", False))
    for requirement in report["graduation_blocked"]:
        warnings.append(f"External requirement {requirement} is not met yet (with the data available).")
    return report, warnings
