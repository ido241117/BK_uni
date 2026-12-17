"""Run pass/fail scenarios on real curriculum records and a fictional student."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from pods.experimental_planning import solve_selected_subset
from pods.planning_input import prepare_planning_input
from pods.source_identity import check_mybk_source_identity

program = json.loads((root / "data/mybk-chi-tiet/2512.json").read_text(encoding="utf-8"))["data"]
source = json.loads((root / "data/bkuni-quan-he-tham-khao/snapshot.json").read_text(encoding="utf-8"))
selected = {"CO3335", "CO4029", "CO4337"}
subjects = {s["code"]: s for group in program["subjectGroups"] for detail in (group.get("details") or [])
            if isinstance((s := detail.get("subject")), dict) and s.get("code") in selected}
if set(subjects) != selected:
    raise SystemExit("Missing selected courses in public curriculum")
edges = [{"course": r["course_code"], "related_course": r["related_code"],
          "source_relation_type": r["type"], "verification_status": "unverified"}
         for r in source["relations"] if r["source_code"] == program["code"] and r["course_code"] in selected]
catalog = {"version": {"id": "local-snapshot-experiment", "source_code": program["code"], "verification_status": "unverified"},
           "courses": [{"code": c, "credits": subjects[c]["numOfCredits"]} for c in sorted(selected)],
           "groups": [], "group_courses": [], "relations": edges, "specializations": [], "requirements": [],
           "categories": [], "category_courses": []}
wrap = lambda data: {"code": "200", "data": data}
student = wrap({"id": 42, "code": "SYNTHETIC", "curriculum": {"code": program["code"]}})
grades = wrap([{"sinhVienId": 42, "maMonHoc": "CO3335", "maHocKy": "20251", "diemDat": "0", "diemSo": 2}])
schedule = wrap([{"mssv": "SYNTHETIC", "semesterYearCode": "20261", "subject": {"code": "CO3335", "numOfCredits": 2}}])
progress = wrap([])
snapshot = {"semester": "20261", "authentication_verified_by_pods": False,
            "sources": {key: {"status": "success", "response": value} for key, value in
                        (("student_info", student), ("grades", grades), ("schedule", schedule), ("progress", progress))},
            "identity_field_check": check_mybk_source_identity(student, grades, schedule, progress)}
output = {}
for assumption in ("pass", "fail"):
    scenario = {"terms": [{"code": "T1", "kind": "main"}, {"code": "S", "kind": "summer"},
                          {"code": "T2", "kind": "main"}], "current_course_assumptions": {"CO3335": assumption}}
    draft = prepare_planning_input(snapshot, catalog, scenario)
    candidates = sorted(selected - ({"CO3335"} if assumption == "pass" else set()))
    output[assumption] = solve_selected_subset(draft, [{"code": c, "mandatory": True} for c in candidates],
                                               [], 0, {"T1": 12, "T2": 12}, assume_scheduled_enrollment=True)
    if not output[assumption]["result"]["schedule_accepted"]:
        raise SystemExit("Scenario failed independent validation")
print(json.dumps({"scope": "real_curriculum_fictional_student_subset_only", "program": program["code"],
                  "cases": output}, ensure_ascii=True, indent=2))
