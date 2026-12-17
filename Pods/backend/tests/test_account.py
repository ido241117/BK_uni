"""G3: đăng nhập Google, lưu tiến độ/phương án, xóa dữ liệu. Kho trong RAM, Google giả, dữ liệu bịa."""
import os
import sys
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fastapi.testclient import TestClient  # noqa: E402

from pods import auth, store as store_mod  # noqa: E402
from pods.local_web import create_app  # noqa: E402
from test_core import KHMT, fake_khmt_paste  # noqa: E402

CLIENT = "test-client.apps.googleusercontent.com"


def fake_verify(credential, client):
    if credential.startswith("good-"):
        return {"sub": credential[5:], "email": f"{credential[5:]}@example.com"}
    raise auth.AuthError("Google không xác nhận phiên đăng nhập này.")


class AccountTest(unittest.TestCase):
    def setUp(self):
        self.env = unittest.mock.patch.dict(os.environ, {"PODS_GOOGLE_CLIENT_ID": CLIENT})
        self.env.start()
        self.store = store_mod.MemoryStore()
        self.client = TestClient(create_app(allow_test_client=True, store=self.store, google_verify=fake_verify))
        self.h = {"origin": "http://testserver"}

    def tearDown(self):
        self.env.stop()

    def login(self, who="sv1"):
        return self.client.post("/api/auth/google", headers=self.h, json={"credential": f"good-{who}" + "x" * 20})

    def test_config_and_me(self):
        self.assertEqual(self.client.get("/api/config").json()["google_client_id"], CLIENT)
        self.assertEqual(self.client.get("/api/me").json(), {"logged_in": False, "login_available": True})
        self.assertEqual(self.login().status_code, 200)
        self.assertTrue(self.client.get("/api/me").json()["logged_in"])

    def test_bad_token_rejected(self):
        r = self.client.post("/api/auth/google", headers=self.h, json={"credential": "bad-" + "x" * 30})
        self.assertEqual(r.status_code, 401)
        self.assertFalse(self.client.get("/api/me").json()["logged_in"])

    def test_progress_saved_without_grades_and_restored(self):
        self.login()
        self.assertTrue(self.client.post("/api/import", headers=self.h, json={"text": fake_khmt_paste()}).json()["saved"])
        self.client.put("/api/core-student", headers=self.h, json={"in_progress": ["CO3001"]})
        uid = next(iter(self.store.users))
        saved = self.store.progress[uid]
        self.assertEqual((saved["curriculum_code"], saved["in_progress"]), (KHMT, ["CO3001"]))
        self.assertIn("CO1005", saved["completed"])
        text = str(saved)
        for secret in ("SINH VIEN BIA", "2399999", "B+", "score", "letter"):
            self.assertNotIn(secret, text)
        # Phiên tạm hết (xóa cookie phiên), vẫn còn cookie đăng nhập: nạp lại tiến độ từ kho.
        self.client.cookies.delete("pods_local_session")
        student = self.client.get("/api/core-student").json()
        self.assertEqual((student["curriculum_code"], student["in_progress"]), (KHMT, ["CO3001"]))
        self.assertTrue(self.client.get("/api/session").json()["connected"])
        plan = self.client.post("/api/core-plan", headers=self.h, json={}).json()
        self.assertEqual(plan["result"]["status"], "FEASIBLE")
        self.assertTrue(plan["result"]["semesters"])

    def test_saved_view_is_shown_unchanged_after_session_ends(self):
        # 07/12: vào lại thấy y nguyên màn hình lúc vừa dán; đổi môn đang học không làm mất màn hình đã lưu.
        self.login()
        fresh = self.client.post("/api/import", headers=self.h, json={"text": fake_khmt_paste()}).json()["data"]
        self.client.put("/api/core-student", headers=self.h, json={"in_progress": ["CO3001"]})
        self.client.cookies.delete("pods_local_session")
        restored = self.client.get("/api/session").json()["data"]
        self.assertIn("saved_at", restored)
        # Popup "Môn đang học" giờ ghi vào cùng danh sách hiệu chỉnh (07/12): khác đúng ở overrides (+ số gốc myBK).
        self.assertEqual(restored["overrides"], {"CO3001": "in-progress"})
        skip = {"saved_at", "overrides", "base"}
        self.assertEqual({k: v for k, v in restored.items() if k not in skip}, {k: v for k, v in fresh.items() if k not in skip})
        uid = next(iter(self.store.users))
        self.client.delete("/api/me", headers=self.h)
        self.assertNotIn(uid, self.store.views)

    def test_missing_program_counted_without_account_link(self):
        self.login()
        self.client.post("/api/import", headers=self.h, json={"text": fake_khmt_paste().replace(KHMT, "DH_CLC_MT_KHM_2023")})
        self.assertEqual(self.store.missing_programs, {"DH_CLC_MT_KHM_2023": 1})
        saved = next(iter(self.store.progress.values()))
        self.assertEqual((saved["curriculum_code"], saved["curriculum_mode"]), (KHMT, "closest"))

    def test_paste_before_login_is_saved_on_login(self):
        self.client.post("/api/import", headers=self.h, json={"text": fake_khmt_paste()})
        self.assertTrue(self.login().json()["saved"])
        self.assertEqual(len(self.store.progress), 1)

    def test_plans_are_per_user_and_deletable(self):
        self.login("sv1")
        pid = self.client.post("/api/plans", headers=self.h,
                               json={"name": "Học hè 263", "scenario": {"summer_opt_in": ["263"]},
                                     "result": {"status": "OPTIMAL"}}).json()["id"]
        self.assertEqual([p["name"] for p in self.client.get("/api/plans").json()["plans"]], ["Học hè 263"])
        self.assertEqual(self.client.get(f"/api/plans/{pid}").json()["scenario"]["summer_opt_in"], ["263"])
        self.client.post("/api/auth/logout", headers=self.h)
        self.login("sv2")  # người khác không thấy, không xóa được
        self.assertEqual(self.client.get("/api/plans").json()["plans"], [])
        self.assertEqual(self.client.get(f"/api/plans/{pid}").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/plans/{pid}", headers=self.h).status_code, 404)
        self.client.post("/api/auth/logout", headers=self.h)
        self.login("sv1")
        self.assertEqual(self.client.delete(f"/api/plans/{pid}", headers=self.h).status_code, 200)

    def test_plan_rejects_bad_scenario_and_needs_login(self):
        self.assertEqual(self.client.get("/api/plans").status_code, 401)
        self.login()
        r = self.client.post("/api/plans", headers=self.h, json={"name": "x", "scenario": {"hack": 1}, "result": {}})
        self.assertEqual(r.status_code, 422)

    def test_planner_settings_per_account(self):
        self.assertEqual(self.client.get("/api/planner-settings").status_code, 401)
        self.login("sv1")
        self.assertIsNone(self.client.get("/api/planner-settings").json()["settings"])
        body = {"settings": {"scenario": {"locked": [{"course_code": "CO3001", "semester_code": "271"}]}, "priorities": []}}
        self.assertEqual(self.client.put("/api/planner-settings", headers=self.h, json=body).status_code, 200)
        self.assertEqual(self.client.get("/api/planner-settings").json()["settings"], body["settings"])
        self.client.post("/api/auth/logout", headers=self.h)
        self.login("sv2")  # người khác không thấy
        self.assertIsNone(self.client.get("/api/planner-settings").json()["settings"])
        self.client.request("DELETE", "/api/me", headers=self.h)
        self.login("sv1")
        self.client.request("DELETE", "/api/me", headers=self.h)
        self.assertEqual(self.store.settings, {})

    def test_course_detail_from_store(self):
        self.store.course_details["CO3001"] = {"opened": ["251", "252"], "outline": {"version": "14.1", "applies_from": "261",
            "content": {"summary": {"vi": "Tóm tắt"}, "assessment": {"weights": {"final_exam": 50}}}}}
        body = self.client.get("/api/course-detail/co3001").json()
        self.assertEqual(body["opened"], ["251", "252"])
        self.assertIn(["Tóm tắt", "Tóm tắt"], body["outline"]["sections"])
        self.assertIn(["Đánh giá", "Thi cuối kỳ: 50%"], body["outline"]["sections"])
        self.assertIsNone(self.client.get("/api/course-detail/XX9999").json()["outline"])
        self.assertEqual(self.client.get("/api/course-detail/bad;code").status_code, 422)
        # 07/12: tra môn bất kỳ từ Tổng quan: có tên, TC; chưa có phiên thì chưa có khối/quan hệ theo CTĐT.
        self.assertEqual((body["name"][:6], body["credits"]), ("Công n", 3))
        self.assertEqual((body["block"], body["relations"]), (None, {"needs": {}, "needed_by": {}}))

    def test_course_relations_follow_curriculum(self):
        from pods import core
        rel = core.course_relations("DH_CQ_MT_KHM_2023", "CO2003")
        self.assertIn("CO3135", rel["needed_by"]["prerequisite"])  # môn cần CO2003 làm tiên quyết
        self.assertTrue(rel["needs"])
        self.assertEqual(core.course_relations(None, "CO2003"), {"needs": {}, "needed_by": {}})
        self.assertEqual(core.course_relations("DH_CQ_MT_KHM_2023", "XX9999"), {"needs": {}, "needed_by": {}})

    def test_delete_me_removes_everything(self):
        self.login()
        self.client.post("/api/import", headers=self.h, json={"text": fake_khmt_paste()})
        self.client.post("/api/plans", headers=self.h, json={"name": "a", "scenario": {}, "result": {}})
        self.assertEqual(self.client.request("DELETE", "/api/me", headers=self.h).json(), {"deleted": True})
        self.assertEqual((self.store.users, self.store.progress, self.store.plans), ({}, {}, {}))
        self.assertFalse(self.client.get("/api/session").json()["connected"])
        self.assertFalse(self.client.get("/api/me").json()["logged_in"])

    def test_no_store_means_no_login(self):
        client = TestClient(create_app(allow_test_client=True, store=None, google_verify=fake_verify))
        self.assertIsNone(client.get("/api/config").json()["google_client_id"])
        r = client.post("/api/auth/google", headers=self.h, json={"credential": "good-sv1" + "x" * 20})
        self.assertEqual(r.status_code, 404)


class CookieTest(unittest.TestCase):
    def test_signed_and_expiring(self):
        value = auth.make_cookie("u1", "a@example.com")
        self.assertEqual(auth.read_cookie(value), {"user_id": "u1", "email": "a@example.com"})
        payload, sig = value.split(".")
        self.assertIsNone(auth.read_cookie(payload + "." + sig[:-1] + ("A" if sig[-1] != "A" else "B")))
        self.assertIsNone(auth.read_cookie(value, now=time.time() + auth.TTL_SECONDS + 10))
        self.assertIsNone(auth.read_cookie("rac"))

    def test_verify_google_checks_audience_and_issuer(self):
        good = {"aud": CLIENT, "iss": "https://accounts.google.com", "email_verified": "true",
                "email": "a@example.com", "sub": "1", "exp": str(int(time.time()) + 60)}
        self.assertEqual(auth.verify_google("t", CLIENT, lambda _: good), {"sub": "1", "email": "a@example.com"})
        for bad in ({"aud": "khac"}, {"iss": "evil"}, {"email_verified": "false"}, {"exp": "1"}):
            with self.assertRaises(auth.AuthError):
                auth.verify_google("t", CLIENT, lambda _: {**good, **bad})


if __name__ == "__main__":
    unittest.main()
