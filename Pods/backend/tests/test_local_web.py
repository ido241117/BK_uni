import unittest
import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from pods.local_web import Sessions, create_app, make_planning_context, planning_readiness
from pods.mybk_sso import login_and_read_mybk
from test_mybk_sso import FakeAPI, FakeSSO, fake_token
from test_solver_input import catalog


def fake_connect(username, password, semester):
    return login_and_read_mybk(username, password, semester, sso_transport=FakeSSO(), api_transport=FakeAPI())


class LocalWebTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(connect=fake_connect, catalog_lookup=lambda code: {"status": "matched", "name": "Chương trình thử"},
                              history_lookup=lambda code, term: {"course_code": code, "target_term": term, "history": []}, allow_test_client=True)
        self.client = TestClient(self.app)
        self.origin = {"origin": "http://testserver"}

    def test_fake_login_view_and_disconnect_are_session_scoped(self):
        self.assertFalse(self.client.get("/api/session").json()["connected"])
        response = self.client.post("/api/connect", headers=self.origin,
            json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["connected"])
        self.assertEqual(response.json()["data"]["curriculum_code"], "CTDT")
        self.assertEqual(response.json()["data"]["academic_summary"]["credits"], "40/120")
        self.assertEqual(response.json()["data"]["academic_summary"]["gpa_10"], "8/10")
        self.assertFalse(response.json()["data"]["plan_available"])
        self.assertNotIn("fake-pass", response.text)
        self.assertNotIn(fake_token(), response.text)
        self.assertNotIn("FAKE_STUDENT", response.text)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertTrue(self.client.get("/api/session").json()["connected"])
        with TestClient(self.app) as stranger:
            self.assertFalse(stranger.get("/api/session").json()["connected"])
        self.assertFalse(self.client.post("/api/disconnect", headers=self.origin).json()["connected"])
        self.assertFalse(self.client.get("/api/session").json()["connected"])

    def test_roadmap_is_a_separate_page_with_safe_local_headers(self):
        response = self.client.get("/roadmap")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Lộ trình học tập", response.text)
        self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_course_history_requires_session_and_valid_input(self):
        self.assertEqual(self.client.get("/api/course-history/A?target_term=262").status_code, 401)
        self.client.post("/api/connect", headers=self.origin, json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})
        response = self.client.get("/api/course-history/co2003?target_term=20262")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["course_code"], "CO2003")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.client.get("/api/course-history/invalid-code?target_term=262").status_code, 422)
        self.assertEqual(self.client.get("/api/course-history/A?target_term=bad").status_code, 422)
        self.client.post("/api/disconnect", headers=self.origin)
        self.assertEqual(self.client.get("/api/course-history/A?target_term=262").status_code, 401)

    def test_cross_origin_and_wrong_host_are_blocked(self):
        body = {"username": "fake-user", "password": "fake-pass", "semester": "20261"}
        self.assertEqual(self.client.post("/api/connect", json=body).status_code, 403)
        self.assertEqual(self.client.post("/api/connect", headers={"origin": "https://other.invalid"}, json=body).status_code, 403)
        self.assertEqual(self.client.get("/api/session", headers={"host": "other.invalid"}).status_code, 403)

    def test_login_automatically_uses_school_current_semester(self):
        response = self.client.post("/api/connect", headers=self.origin,
            json={"username": "fake-user", "password": "fake-pass", "semester": None})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["semester"], "20261")
        self.assertEqual(response.json()["data"]["semester_source"], "mybk_current")

    def test_validation_or_unexpected_error_never_echo_credentials(self):
        response = self.client.post("/api/connect", headers=self.origin,
            json={"username": "fake-user", "password": "fake-pass", "semester": "bad"})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("fake-pass", response.text)
        def broken(*_args):
            raise RuntimeError("fake-pass should never be exposed")
        client = TestClient(create_app(connect=broken, catalog_lookup=lambda _: {}, allow_test_client=True))
        response = client.post("/api/connect", headers=self.origin,
            json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("fake-pass", response.text)

    def test_expired_sessions_drop_data_from_memory(self):
        sessions = Sessions()
        with patch("pods.local_web.TTL_SECONDS", 0.03):
            key = sessions.put({"private": "synthetic"}, None)
            deadline = time.monotonic() + 2
            while sessions._items and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertIsNone(sessions.get(key))
            self.assertFalse(sessions._items)

    def test_readiness_uses_private_session_and_blocks_unresolved_group(self):
        cat = catalog()
        cat["version"]["source_code"] = "CTDT"
        public = {"code": "CTDT", "subjectGroups": []}
        client = TestClient(create_app(connect=fake_connect, catalog_lookup=lambda _: {},
            planning_catalog=lambda _: cat, public_curriculum=lambda _: public, allow_test_client=True))
        self.assertEqual(client.get("/api/planning-readiness").status_code, 401)
        client.post("/api/connect", headers=self.origin,
                    json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})
        result = client.get("/api/planning-readiness")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["status"], "blocked")
        self.assertIn("group_rule_unresolved", [b["code"] for b in result.json()["blockers"]])
        self.assertNotIn("FAKE_STUDENT", result.text)
        self.assertNotIn("fake-pass", result.text)
        with TestClient(client.app) as other:
            self.assertEqual(other.get("/api/planning-readiness").status_code, 401)
        client.post("/api/disconnect", headers=self.origin)
        self.assertEqual(client.get("/api/planning-readiness").status_code, 401)

    def test_private_context_keeps_results_but_not_grade_values(self):
        snapshot = fake_connect("fake-user", "fake-pass", "20261")
        snapshot["sources"]["grades"]["response"]["data"][0].update({"diemSo": 9.75, "diemChu": "A", "diemDat": 1})
        snapshot["sources"]["progress"]["response"]["data"][0].update({"diemso": 9.75, "diemchu": "A"})
        context = make_planning_context(snapshot)
        self.assertNotIn("9.75", str(context))
        self.assertNotIn("fake-pass", str(context))
        self.assertNotIn("FAKE_STUDENT", str(context))
        self.assertEqual(context["academic"]["courses"][0]["attempts"][0]["result"], "passed")
        context["academic"]["source_availability"]["schedule"] = False
        self.assertEqual(planning_readiness(context, {}, {})["missing"], ["schedule"])

    def test_experiment_requires_session_and_origin_and_validates_input(self):
        body = {"terms": [{"code": "20262", "enabled": True, "max_credits": 15}], "assumptions": {}}
        self.assertEqual(self.client.post("/api/experimental-plan", headers=self.origin, json=body).status_code, 401)
        self.client.post("/api/connect", headers=self.origin,
                         json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})
        self.assertEqual(self.client.post("/api/experimental-plan", json=body).status_code, 403)
        bad = {"terms": [{"code": "20262", "enabled": True, "max_credits": 2.5}], "assumptions": {}}
        self.assertEqual(self.client.post("/api/experimental-plan", headers=self.origin, json=bad).status_code, 422)
        with patch("pods.local_web.solve_session_experiment", return_value={"status": "input_blocked"}) as solve:
            app = create_app(connect=fake_connect, catalog_lookup=lambda _: {}, planning_catalog=lambda _: {},
                             public_curriculum=lambda _: {}, allow_test_client=True)
            client = TestClient(app)
            client.post("/api/connect", headers=self.origin,
                        json={"username": "fake-user", "password": "fake-pass", "semester": "20261"})
            response = client.post("/api/experimental-plan", headers=self.origin, json=body)
            self.assertEqual(response.json(), {"status": "input_blocked"})
            self.assertEqual(solve.call_args.args[3], body["terms"])
            self.assertNotIn("fake-pass", response.text)


if __name__ == "__main__":
    unittest.main()
