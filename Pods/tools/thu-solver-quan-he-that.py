"""Run a limited CP-SAT experiment against a local curriculum relation snapshot.

This is not a graduation plan: the selected courses and terms are illustrative,
and relations outside the selection are counted but not modeled.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from pods.toy_pipeline import solve_and_validate_toy

source = json.loads((root / "data/bkuni-quan-he-tham-khao/snapshot.json").read_text(encoding="utf-8"))
curriculum = "DH_CQ_MT_KHM_2023"
courses = ["CO3335", "CO4029", "CO4337"]
selected = set(courses)
records = [r for r in source["relations"] if r["source_code"] == curriculum and r["course_code"] in selected]
internal = [r for r in records if r["related_code"] in selected]
if not internal or any(r["type"] not in {"prerequisite", "corequisite"} for r in internal):
    raise SystemExit("No supported internal relations for the selected courses")
relations = [{"course": r["course_code"], "related_course": r["related_code"], "type": r["type"]} for r in internal]
terms = [{"code": code, "enabled": True} for code in ("term_1", "term_2", "term_3")]
result = solve_and_validate_toy(courses, terms, relations)
early_move = solve_and_validate_toy(courses, terms, relations,
                                   fixed_courses=[{"course_code": "CO4337", "term_code": "term_1"}])
print(json.dumps({"curriculum": curriculum, "scope": "partial_experiment_not_graduation_plan",
                  "relation_source": "local_bkuni_snapshot_unverified",
                  "relations_used": relations, "external_relations_not_modeled": len(records) - len(internal),
                  "result": result, "early_move_test": early_move}, ensure_ascii=True, indent=2))
if not result["schedule_accepted"] or early_move["solver_result"]["status"] != "infeasible" or not early_move["diagnostics"]["findings"]:
    raise SystemExit(1)
