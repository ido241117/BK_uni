"""G1: Pods gọi lõi BK_uni (pipeline/planner). Sinh viên giả lập, không có dữ liệu thật."""
import json
import os
import subprocess
import sys
import unittest
import unittest.mock
from pathlib import Path

from pods import core, core_input as ci

PIPELINE = Path(__file__).resolve().parents[3] / "pipeline"
PIPELINE_PY = PIPELINE / ".venv" / "Scripts" / "python.exe"
KHMT = "DH_CQ_MT_KHM_2023"


def fake_khmt_student():
    """Đã đạt mọi môn khuyến nghị năm 1-2, đang học các môn năm 3 kỳ 1."""
    src = ci.load_source(ci.find_curriculum(KHMT), [], {})
    out = []
    for it in src["items"]:
        y, t = it["recommended_year"], it["recommended_term"]
        if y in (1, 2):
            out.append({"course": it["course"], "status": "completed"})
        elif y == 3 and t == 1:
            out.append({"course": it["course"], "status": "in-progress"})
    return out


class CoreTest(unittest.TestCase):
    def payload(self, dto=None):
        return core.build_input(KHMT, fake_khmt_student(), dto or {}, current_semester="251", admission_year=2023)

    def test_khmt_plan_is_optimal_and_valid(self):
        out = core.solve(self.payload())
        self.assertEqual(out["status"], "OPTIMAL")
        self.assertEqual(out["violations"], [])
        self.assertTrue(out["graduation_semester"])

    def test_same_result_as_planner_cli(self):
        """P1: cùng đầu vào, Pods và `python -m planner.cli` (đường backend BK_uni) ra cùng lộ trình."""
        if not PIPELINE_PY.exists():
            self.skipTest("không có pipeline/.venv")
        payload = self.payload({"in_progress_results": {}, "summer_opt_in": ["253"]})
        ours = core.solve(payload)
        proc = subprocess.run([str(PIPELINE_PY), "-m", "planner.cli", "--solver", "cpsat", "--time-limit", "20"],
                              input=json.dumps(payload).encode("utf-8"), capture_output=True, cwd=PIPELINE,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=True)
        theirs = json.loads(proc.stdout.decode("utf-8"))
        for key in ("status", "graduation_semester", "semesters", "violations", "warnings"):
            self.assertEqual(ours[key], theirs[key], key)

    def test_what_if_fail_changes_plan(self):
        base = core.solve(self.payload())
        code = next(sc["course"]["code"] for sc in fake_khmt_student() if sc["status"] == "in-progress"
                    and sc["course"]["code"] not in ci.NOT_SCHEDULED_CODES)
        failed = core.solve(self.payload({"in_progress_results": {code: "fail"}}))
        self.assertEqual(failed["status"], "OPTIMAL")
        planned = {c["code"] for s in failed["semesters"] for c in s["courses"]}
        self.assertIn(code, planned)  # rớt thì môn đó phải học lại
        self.assertNotIn(code, {c["code"] for s in base["semesters"] for c in s["courses"]})

    def test_bad_input_is_input_error(self):
        out = core.solve(self.payload({"locked": [{"course_code": "KHONG_CO", "semester_code": "261"}]}))
        self.assertEqual(out["status"], "INPUT_ERROR")

    def test_import_to_student_courses(self):
        parsed = {"blocks": [{"courses": [{"code": "CO1005", "passed": True, "score": "8", "letter": "B+"},
                                          {"code": "CO2003", "passed": False},
                                          {"code": "XX9999", "passed": True}]}],
                  "graduation_conditions": [{"code": "CO1005", "passed": False}]}
        rows, unknown = core.student_courses_from_import(parsed)
        self.assertEqual([(r["course"]["code"], r["status"]) for r in rows], [("CO1005", "completed")])
        self.assertEqual(unknown, ["XX9999"])

    def test_unknown_curriculum(self):
        with self.assertRaises(ValueError):
            core.build_input("KHONG_CO", [], {})


class SsoMappingTest(unittest.TestCase):
    def test_short_semester(self):
        self.assertEqual(core.short_semester("20261"), "261")
        self.assertEqual(core.short_semester("253"), "253")
        self.assertIsNone(core.short_semester("abc"))

    def test_sso_statuses_follow_bk_uni_rules(self):
        academic = {"courses": [
            {"course_code": "CO1005", "attempts": [{"result": "passed"}], "has_passed_attempt": True, "scheduled_current_semester": False},
            {"course_code": "CO1027", "attempts": [{"result": "passed"}], "has_passed_attempt": True, "scheduled_current_semester": True},
            {"course_code": "CO2003", "attempts": [], "has_passed_attempt": False, "scheduled_current_semester": True},
            {"course_code": "MT1003", "attempts": [{"result": "failed"}], "has_passed_attempt": False, "scheduled_current_semester": False},
            {"course_code": "ZZ0000", "attempts": [{"result": "passed"}], "has_passed_attempt": True, "scheduled_current_semester": False},
        ]}
        rows, unknown = core.student_courses_from_sso(academic)
        self.assertEqual({r["course"]["code"]: r["status"] for r in rows},
                         {"CO1005": "completed", "CO1027": "completed", "CO2003": "in-progress", "MT1003": "failed"})
        self.assertEqual(unknown, ["ZZ0000"])


class CorePlanApiTest(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from pods.local_web import create_app
        sys.path.insert(0, str(Path(__file__).parent))
        from test_local_web import fake_connect
        self.client = TestClient(create_app(connect=fake_connect, catalog_lookup=lambda code: {"status": "matched"},
                                            allow_test_client=True))
        self.origin = {"origin": "http://testserver"}

    def connect(self):
        self.client.post("/api/connect", headers=self.origin,
                         json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})

    def test_requires_session(self):
        self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json={}).status_code, 401)

    def test_plan_through_api(self):
        self.connect()
        student = {"curriculum_code": KHMT, "student_courses": fake_khmt_student(), "current_semester": "251"}
        with unittest.mock.patch("pods.local_web.core_student", return_value=student):
            response = self.client.post("/api/core-plan", headers=self.origin,
                                        json={"summer_opt_in": ["253"], "graduate_by": "262"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["result"]["status"], "OPTIMAL")
        self.assertEqual(body["current_semester"], "251")
        self.assertLessEqual(body["result"]["graduation_semester"], "262")

    def test_rejects_unknown_fields_and_bad_codes(self):
        self.connect()
        for bad in ({"hack": 1}, {"graduate_by": "2026"}, {"locked": [{"course_code": "x;drop", "semester_code": "261"}]}):
            self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json=bad).status_code, 422, bad)

    def test_unknown_curriculum_is_422(self):
        self.connect()  # phiên giả có mã CTĐT "CTDT", không có trong bản chụp
        self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json={}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
