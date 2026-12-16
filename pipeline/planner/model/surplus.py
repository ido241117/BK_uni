"""Which courses of a record and a plan count, and what the student can do about surplus ones.

QD 285, art. 20.1: of an elective group only the required credits accumulate, and the courses that
enter the cumulative GPA are those that fill the requirement with the highest GPA. The solvers only
need some allocation (``planner.model.allocation``); the report picks this one. A planned course has
no grade, so a passed course is preferred to it.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any

from planner.model.allocation import allocations, compulsory_courses, effective_members
from planner.model.facts import requested_courses
from planner.model.normalize import UNUSED, normalize

Points = dict[str, tuple[int, int]]  # course -> (4-point grade, 10-point score), passed and graded only


def best_allocation(fixture: dict[str, Any], done: set[str], prior: set[str], passed: set[str],
                    points: Points | None = None) -> dict[str, int] | None:
    """The allocation {course: group index} with the most passed credits, then the highest GPA, then
    courses in their own group; ``None`` when the courses do not complete every group."""
    points = points or {}
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    fixed = compulsory_courses(fixture) & passed
    own = {c: k for k, g in enumerate(fixture["course_groups"]) if g["kind"] == "elective" for c in g["members"]}

    def rank(found: dict[str, int]) -> tuple:
        graded = [c for c in (fixed | set(found)) if c in points]
        total = sum(credits[c] for c in graded)
        averages = tuple(Fraction(sum(credits[c] * points[c][i] for c in graded), total) if total else Fraction(0)
                         for i in (0, 1))
        return (sum(credits[c] for c in found if c in passed), *averages,
                sum(own.get(c) == k for c, k in found.items()))

    best, best_rank = None, None
    for found in allocations(fixture, done, prior, same=lambda c: (c in passed, points.get(c))):
        value = rank(found)
        if best_rank is None or value > best_rank:
            best, best_rank = found, value
    return best


def passed_courses(fixture: dict[str, Any], scenario: dict[str, Any]) -> set[str]:
    results = scenario.get("in_progress_results") or {}
    return {sc["course_code"] for sc in fixture["student"]["student_courses"]
            if sc["status"] == "completed"
            or (sc["status"] == "in-progress" and results.get(sc["course_code"]) == "pass")}


def plan_allocation(fixture: dict[str, Any], scenario: dict[str, Any], plan: dict[str, str],
                    points: Points | None = None) -> dict[str, int] | None:
    """``best_allocation`` of the record plus ``plan`` (normalized fixture)."""
    passed = passed_courses(fixture, scenario)
    return best_allocation(fixture, passed | set(plan), passed | requested_courses(fixture, scenario), passed, points)


def counted_courses(fixture: dict[str, Any], scenario: dict[str, Any], plan: dict[str, str],
                    points: Points | None = None) -> set[str]:
    """Passed and planned courses whose credits accumulate. While the groups are incomplete, every
    course that belongs to a group."""
    done = passed_courses(fixture, scenario) | set(plan)
    found = plan_allocation(fixture, scenario, plan, points)
    if found is None:
        return done & {c for g in fixture["course_groups"] for c in effective_members(g)}
    return done & compulsory_courses(fixture) | set(found)


def surplus_items(fixture: dict[str, Any], scenario: dict[str, Any], plan: dict[str, str],
                  points: Points | None = None) -> list[dict[str, Any]]:
    """Warnings about surplus courses (passed or requested) and about the student's own choices.

    ``options`` of a ``surplus`` item are the student's answers: each carries the
    ``student.block_overrides`` entries that apply it when the plan is solved again.
    """
    out: list[dict[str, Any]] = []
    groups = fixture["course_groups"]
    choices = {o["course"]: o for o in fixture.get("_overrides") or []}
    done = passed_courses(fixture, scenario) | set(plan)
    for o in choices.values():
        if not o["eligible"] and o["course"] in done:
            source = f" của khối '{o['from']}'" if o["from"] else ""
            out.append({
                "kind": "surplus_ineligible", "course": o["course"],
                "text": f"{o['course']}{source} không được tính vào khối '{o['to']}' theo quy định của chương "
                        "trình; vẫn tính theo lựa chọn của bạn",
                "message": f"Môn này thường không được tính vào '{o['to']}'. Vẫn xếp theo ý bạn, "
                           "nhớ hỏi phòng đào tạo nhé.",
            })
    found = plan_allocation(fixture, scenario, plan, points)
    if found is None:
        return out
    compulsory = compulsory_courses(fixture)
    prior = passed_courses(fixture, scenario) | requested_courses(fixture, scenario)
    electives = [(k, g) for k, g in enumerate(groups) if g["kind"] == "elective"]
    for c in sorted(done & prior - compulsory - set(choices)):
        home = next((k for k, g in electives if c in g["members"]), None)
        k = found.get(c)
        if k is not None and (k == home or home is None) or c.startswith("FREE_"):
            continue
        own = groups[home] if home is not None else None
        options = [{"label": f"Không tính {c}", "overrides": {c: UNUSED}}] if k is None else []
        if own is not None:
            options += [{"label": f"Tính {c} cho '{own['_block']}' thay cho {other}",
                         "overrides": {other: UNUSED}}
                        for other, j in sorted(found.items()) if j == home and other in prior]
        accepts = own["_surplus_to"] if own is not None else [g["_block"] for _, g in electives if g.get("_free_slots") and "_block" in g]
        for j, g in electives:
            if j != home and j != k and g.get("_block") and (g["required_credits"] or 0):
                options.append({"label": f"Tính {c} vào '{g['_block']}'", "overrides": {c: g["_block"]},
                                "eligible": g["_block"] in accepts})
        where = f"được tính vào '{groups[k]['_block']}'" if k is not None else \
            "không được tính tín chỉ tích lũy và điểm trung bình"
        origin = f"khối '{own['_block']}' đã đủ {own['required_credits']} TC" if own is not None \
            else "các khối tự chọn đã đủ"
        out.append({
            "kind": "surplus", "course": c, "counts_in": groups[k]["_block"] if k is not None else None,
            "options": options,
            "text": f"{c}: {origin}, môn này {where} (QĐ 285 Điều 20.1)",
            "message": f"Môn này dư so với yêu cầu: {origin}. Hiện môn {where}. Bạn muốn tính vào khối khác "
                       "hay thay cho một môn cùng khối?",
        })
    if choices and points:
        automatic = normalize(fixture["_automatic"], scenario)
        mine, best = (_gpa(fx, plan_allocation(fx, scenario, plan, points), scenario, points)
                      for fx in (fixture, automatic))
        if mine is not None and best is not None and mine < best:
            out.append({
                "kind": "surplus_gpa",
                "text": f"Cách chọn môn tính điểm của bạn cho điểm trung bình {float(mine) / 100:.2f}, thấp hơn "
                        f"{float(best) / 100:.2f} khi chọn tự động; QĐ 285 Điều 20.1 chọn các môn cho điểm cao nhất",
                "message": f"Lựa chọn của bạn cho điểm trung bình {float(mine) / 100:.2f}, thấp hơn "
                           f"{float(best) / 100:.2f}. Trường sẽ chọn các môn cho điểm cao nhất.",
            })
    return out


def _gpa(fixture: dict[str, Any], found: dict[str, int] | None, scenario: dict[str, Any],
         points: Points) -> Fraction | None:
    if found is None:
        return None
    credits = {c["code"]: c["credits"] for c in fixture["courses"]}
    graded = [c for c in compulsory_courses(fixture) & passed_courses(fixture, scenario) | set(found) if c in points]
    total = sum(credits[c] for c in graded)
    return Fraction(sum(credits[c] * points[c][0] for c in graded), total) if total else None
