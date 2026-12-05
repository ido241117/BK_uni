"""So sánh lựa chọn trong hai phương án, chưa so sánh kết quả solver."""
from __future__ import annotations

from typing import Any

from .scenario import normalize_scenario


def compare_scenarios(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    a, b = normalize_scenario(before), normalize_scenario(after)
    changes = []

    def compare_map(kind: str, left: dict[str, Any], right: dict[str, Any]) -> None:
        for key in sorted(left.keys() | right.keys()):
            old, new = left.get(key), right.get(key)
            if old != new:
                changes.append({"kind": kind, "key": key, "before": old, "after": new})

    compare_map("term", {x["code"]: x for x in a["terms"]}, {x["code"]: x for x in b["terms"]})
    compare_map("current_course_assumption", a["current_course_assumptions"], b["current_course_assumptions"])
    compare_map("course_move", {x["course_code"]: x["term_code"] for x in a["course_moves"]},
                {x["course_code"]: x["term_code"] for x in b["course_moves"]})
    if a["graduation_term"] != b["graduation_term"]:
        changes.append({"kind": "graduation_term", "key": None,
                        "before": a["graduation_term"], "after": b["graduation_term"]})
    return {"changes": changes, "before_issues": a["issues"], "after_issues": b["issues"],
            "comparison_scope": "scenario_choices_only"}
