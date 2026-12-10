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

# Các test này kiểm lõi CP-SAT (so với planner.cli); từ 10/12 mặc định của Pods là bộ tham lam (test_greedy.py).
_CPSAT = unittest.mock.patch.dict(os.environ, {"PODS_SOLVER": "cpsat"})


def setUpModule():
    _CPSAT.start()


def tearDownModule():
    _CPSAT.stop()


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

    def test_clc_program_message_is_clear(self):
        """Góp ý dùng thử 06/12: mã CLC chưa có thì báo rõ, không gãy."""
        with self.assertRaises(ValueError) as caught:
            core.build_input("DH_CLC_MT_KHM_2023", [], {})
        self.assertIn("chất lượng cao", str(caught.exception))

    def test_course_search_whole_catalog(self):
        self.assertEqual(core.search_courses("x"), [])
        hits = core.search_courses("CO3")
        self.assertTrue(hits and all("CO3" in h["code"] or "co3" in h["name"].lower() for h in hits))
        self.assertLessEqual(len(hits), 20)
        # Gõ không dấu vẫn ra môn có dấu.
        plain = [h["code"] for h in core.search_courses("giai tich")]
        self.assertEqual(plain, [h["code"] for h in core.search_courses("Giải tích")])
        self.assertIn("MT1003", plain)

    def test_free_elective_block_counts_passed_course_outside_curriculum(self):
        """08/12 (người dùng): đã đạt IM3047 (ngoài CTĐT KHMT) thì khối Tự chọn tự do còn 6/9, không phải 9/9.
        Cùng cách tính với lõi (normalize.py bước 3): lõi cũng chỉ xếp thêm 6 TC."""
        im = next(c for c in ci._tables()["courses"] if c["code"] == "IM3047")
        extra = [{"course": {k: im[k] for k in ("id", "code", "name", "credits")}, "status": "completed"}]
        for student, done in ((fake_khmt_student(), 0), (fake_khmt_student() + extra, 3)):
            built = core.build_input(KHMT, student, {}, current_semester="251", admission_year=2023)
            free = core.block_summary(built, {})["Tự chọn tự do"]
            self.assertEqual((free["required_credits"], free["done_credits"]), (9, done))
            out = core.solve(built)
            planned = sum(c["credits"] for s in out["semesters"] for c in s["courses"]
                          if c["code"].startswith("FREE_") or c.get("block") == "Tự chọn tự do")
            self.assertEqual(planned, 9 - done)

    def test_block_need_matches_core_when_elective_failed(self):
        """08/12 (người dùng: "đủ hay thiếu ở các khối phải thống nhất"): rớt IM3047 (ngoài CTĐT) + CO3017 khi nhóm C
        đang dư 3 TC. Trang (block_summary) báo Tự chọn tự do còn thiếu 3 TC; lõi phải xếp đúng 3 TC, không hơn
        (không độn cho kỳ đủ 15–18 TC), không kém (trước 08/12 cpsat H13 cộng phần dư nhóm C hai lần → 0 TC)."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("kb", Path(__file__).resolve().parents[2] / "tools" / "kich-ban-lo-trinh.py")
        kb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(kb)
        kb.results.clear()
        kb.k1()
        self.assertTrue(kb.results[-1][3], kb.results[-1][4])

    def test_free_choice_outside_curriculum_is_planned(self):
        """Môn tự chọn tự do ngoài CTĐT (danh mục toàn trường) được xếp đúng kỳ sinh viên chọn."""
        in_curriculum = {c["code"] for c in self.payload()["courses"]}
        outside = next(c for c in ci._tables()["courses"]
                       if c["code"] not in in_curriculum and c["credits"] == 3 and c["code"].startswith("IM"))
        out = core.solve(self.payload({"free_choices": [{"course_code": outside["code"], "semester_code": "261"}]}))
        self.assertEqual(out["status"], "OPTIMAL")
        placed = {c["code"]: s["semester_code"] for s in out["semesters"] for c in s["courses"]}
        self.assertEqual(placed.get(outside["code"]), "261")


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

    def test_unknown_curriculum_asks_to_choose(self):
        # 07/12: mã không có và không đoán được thì không gãy, báo để sinh viên tự chọn CTĐT.
        self.connect()  # phiên giả có mã CTĐT "CTDT", không có trong bản chụp
        response = self.client.post("/api/core-plan", headers=self.origin, json={})
        self.assertEqual((response.status_code, response.json()["status"]), (200, "curriculum_missing"))
        chosen = self.client.put("/api/curriculum", headers=self.origin, json={"code": KHMT}).json()
        self.assertEqual(chosen["data"]["curriculum_notice"]["mode"], "manual")
        self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json={}).json()["curriculum_code"], KHMT)


def fake_khmt_paste() -> str:
    """Chữ dán giả đúng định dạng trang Tiến độ myBK (như test của bộ đọc), tên và MSSV bịa."""
    done = [sc["course"] for sc in fake_khmt_student() if sc["status"] == "completed"]
    lines = ["myBk/app", "Tiến độ hoàn thành chương trình đào tạo", "Khoa Bịa",
             f"Ngành: Khoa học Máy tính - {KHMT}", "Áp dụng từ năm: 2023", "Họ và tên: SINH VIEN BIA",
             "Mã sinh viên: 2399999", "Mã lớp: XX23", f"Số tín chỉ tích lũy: {sum(c['credits'] for c in done)}/128",
             "Cập nhật cuối: 14/11/2026 21:00",
             "Stt\tMã môn học\tTên môn học\tĐiểm số\tĐiểm chữ\tTín chỉ\tĐạt\tGhi chú",
             "Khối bịa\t0/0\t\tKhối kiến thức Bắt buộc"]
    lines += [f"{i}\t{c['code']}\tMôn\t8\tB+\t{c['credits']}\t\t" for i, c in enumerate(done, 1)]
    lines.append(f"{len(done) + 1}\tCO3001\tMôn chưa học\t--\t--\t3\t\t")
    return "\n".join(lines)


class ImportApiTest(unittest.TestCase):
    """G2: dán/PDF → phiên → lõi."""
    def setUp(self):
        from fastapi.testclient import TestClient
        from pods.local_web import create_app
        self.client = TestClient(create_app(allow_test_client=True))
        self.origin = {"origin": "http://testserver"}

    def test_paste_then_plan(self):
        response = self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        self.assertEqual(response.status_code, 200, response.text)
        view = response.json()["data"]
        self.assertEqual((view["source"], view["curriculum_code"], view["admission_year"]), ("import", KHMT, 2023))
        # 07/12 (người dùng: lưu hết): Tổng quan đường dán đầy đủ như SSO, có hồ sơ, khối, điểm từng môn.
        self.assertEqual((view["profile"]["name"], view["profile"]["student_number"]), ("SINH VIEN BIA", "2399999"))
        self.assertTrue(view["groups"] and view["attempts"])
        student = self.client.get("/api/core-student").json()
        self.assertIn("CO3001", [c["code"] for c in student["remaining"]])
        self.assertNotIn("CO1005", [c["code"] for c in student["remaining"]])
        upd = self.client.put("/api/core-student", headers=self.origin,
                              json={"in_progress": ["CO3001", "CO1005"], "current_semester": "251"}).json()
        self.assertEqual((upd["in_progress"], upd["skipped"], upd["current_semester"]), (["CO3001"], ["CO1005"], "251"))
        plan = self.client.post("/api/core-plan", headers=self.origin, json={"in_progress_results": {"CO3001": "fail"}})
        self.assertEqual(plan.status_code, 200, plan.text)
        result = plan.json()["result"]
        self.assertEqual(result["status"], "OPTIMAL")
        self.assertIn("CO3001", {c["code"] for s in result["semesters"] for c in s["courses"]})

    def test_course_status_override_feeds_core(self):
        self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        put = lambda code, status: self.client.put("/api/course-status", headers=self.origin, json={"code": code, "status": status})  # noqa: E731
        self.assertEqual(put("CO3001", "completed").status_code, 200)
        self.assertNotIn("CO3001", [c["code"] for c in self.client.get("/api/core-student").json()["remaining"]])
        self.assertEqual(put("CO1005", "not-started").status_code, 200)
        self.assertIn("CO1005", [c["code"] for c in self.client.get("/api/core-student").json()["remaining"]])
        self.assertEqual(put("CO2013", "in-progress").status_code, 200)
        self.assertIn("CO2013", self.client.get("/api/core-student").json()["in_progress"])
        view = self.client.get("/api/session").json()["data"]
        flags = {c["code"]: c["source_pass_flag"] for g in view["groups"] for c in g["courses"]}
        self.assertEqual((flags["CO3001"], flags["CO1005"]), (1, 0))
        self.assertEqual(view["overrides"], {"CO3001": "completed", "CO1005": "not-started", "CO2013": "in-progress"})
        self.assertEqual(put("ZZ9999", "completed").status_code, 422)

    def test_adjust_mode_recomputes_credits_and_reverts(self):
        """07/12: Hiệu chỉnh kiểu BK_uni: lưu nhiều môn một lần, TC khối và tổng TC tính lại, "mybk" quay về gốc."""
        view0 = self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()}).json()["data"]
        total0 = int(view0["academic_summary"]["credits"].split("/")[0])
        group = next(g for g in view0["groups"] if any(c["code"] == "CO1005" for c in g["courses"]))
        co1005 = next(c for c in group["courses"] if c["code"] == "CO1005")
        self.assertEqual(co1005["source_pass_flag"], 1)
        save = lambda changes: self.client.put("/api/course-statuses", headers=self.origin, json={"changes": changes})  # noqa: E731
        body = save({"CO1005": "not-started", "CO2013": "in-progress"}).json()
        self.assertEqual(body["overrides"], {"CO1005": "not-started", "CO2013": "in-progress"})
        view = self.client.get("/api/session").json()["data"]
        self.assertEqual(int(view["academic_summary"]["credits"].split("/")[0]), total0 - co1005["credits"])
        g1 = next(g for g in view["groups"] if g["name"] == group["name"])
        self.assertEqual(g1["earned"], max(0, group["earned"] - co1005["credits"]))  # không âm
        self.assertIn("CO1005", [c["code"] for c in self.client.get("/api/core-student").json()["remaining"]])
        # Quay về myBK: TC trở lại như cũ, lõi lại coi là đạt, nhãn "Bạn sửa" mất.
        self.assertEqual(save({"CO1005": "mybk"}).json()["overrides"], {"CO2013": "in-progress"})
        view = self.client.get("/api/session").json()["data"]
        self.assertEqual(int(view["academic_summary"]["credits"].split("/")[0]), total0)
        self.assertNotIn("CO1005", [c["code"] for c in self.client.get("/api/core-student").json()["remaining"]])
        self.assertEqual(save({"bad;": "completed"}).status_code, 422)
        self.assertEqual(save({"CO1005": "rot"}).status_code, 422)

    def test_in_progress_popup_and_adjust_share_one_list(self):
        """07/12: popup "Môn đang học" (Lộ trình) và Hiệu chỉnh (Tổng quan) dùng chung overrides."""
        self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        self.client.put("/api/course-statuses", headers=self.origin, json={"changes": {"CO2013": "in-progress"}})
        # Bỏ tick CO2013, tick CO3001 trong popup → Tổng quan thấy CO3001 Đang học, CO2013 hết "Bạn sửa".
        self.client.put("/api/core-student", headers=self.origin, json={"in_progress": ["CO3001"]})
        view = self.client.get("/api/session").json()["data"]
        self.assertEqual(view["overrides"], {"CO3001": "in-progress"})
        self.assertEqual(self.client.get("/api/core-student").json()["in_progress"], ["CO3001"])

    def test_frozen_semester_keeps_free_slots_when_slot_count_shrinks(self):
        """08/12 (người dùng): khóa kỳ chụp nguyên kỳ, kể cả ô Tự chọn tự do (FREE_). Sau đó chọn thêm môn tự chọn
        ở kỳ khác làm số ô FREE_ giảm: lõi bỏ ghim ô không còn, vẫn giải được, kỳ khóa không thêm môn khác."""
        o = self.origin
        self.client.post("/api/import", headers=o, json={"text": fake_khmt_paste()})
        self.client.put("/api/course-statuses", headers=o, json={"changes": {"CO1005": "not-started"}})
        self.client.put("/api/core-student", headers=o, json={"in_progress": ["CO3001"]})
        base = {"in_progress_results": {"CO3001": "fail"}}
        r = self.client.post("/api/core-plan", headers=o, json=base).json()["result"]
        sem = next(s["semester_code"] for s in r["semesters"] if any(x["code"].startswith("FREE_") for x in s["courses"]))
        codes = sorted(x["code"] for s in r["semesters"] if s["semester_code"] == sem for x in s["courses"])
        body = {**base, "frozen_semesters": [sem], "locked": [{"course_code": c, "semester_code": sem} for c in codes]}
        r2 = self.client.post("/api/core-plan", headers=o, json=body).json()["result"]
        self.assertEqual(sorted(x["code"] for s in r2["semesters"] if s["semester_code"] == sem for x in s["courses"]), codes)
        later = r["semesters"][-1]["semester_code"]
        body["free_choices"] = [{"course_code": c, "semester_code": later} for c in ("CH2023", "CH2053", "CH2111", "CH1007")]
        r3 = self.client.post("/api/core-plan", headers=o, json=body).json()["result"]
        self.assertEqual(r3["status"], "OPTIMAL")
        kept = {x["code"] for s in r3["semesters"] if s["semester_code"] == sem for x in s["courses"]}
        self.assertLessEqual(kept, set(codes))  # không thêm môn lạ vào kỳ đã khóa
        self.assertEqual({c for c in codes if not c.startswith("FREE_")}, {c for c in kept if not c.startswith("FREE_")})

    def test_rejects_bad_input(self):
        cases = [{}, {"text": "a", "pdf_base64": "a"}, {"text": "khong phai trang myBK"},
                 {"pdf_base64": "%%%"}, {"pdf_base64": "aGVsbG8="}, {"text": "x", "extra": 1}]
        for body in cases:
            self.assertEqual(self.client.post("/api/import", headers=self.origin, json=body).status_code, 422, body)

    def test_unknown_program_lets_student_choose(self):
        text = fake_khmt_paste().replace(KHMT, "DH_CQ_XX_BIA_2023")
        view = self.client.post("/api/import", headers=self.origin, json={"text": text}).json()["data"]
        self.assertEqual((view["curriculum_code"], view["curriculum_notice"]["mode"]), (None, "missing"))
        self.assertEqual(view["curriculum_notice"]["requested"], "DH_CQ_XX_BIA_2023")
        self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json={}).json()["status"], "curriculum_missing")
        self.assertEqual(self.client.put("/api/curriculum", headers=self.origin, json={"code": "KHONG_CO"}).status_code, 422)
        self.assertIn(KHMT, {c["code"] for c in self.client.get("/api/curricula").json()["curricula"]})
        view = self.client.put("/api/curriculum", headers=self.origin, json={"code": KHMT}).json()["data"]
        self.assertEqual((view["curriculum_code"], view["curriculum_notice"]["mode"]), (KHMT, "manual"))
        self.assertEqual(view["total_earned"] is not None, True)  # giữ số liệu của lần dán
        self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json={}).json()["result"]["status"], "OPTIMAL")

    def test_pin_any_course_into_semester_with_block(self):
        # 07/12: sinh viên tự ghim môn vào kỳ; khối theo CTĐT của sinh viên, ngoài CTĐT = Tự chọn tự do.
        self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        hit = {c["code"]: c for c in self.client.get("/api/course-search?q=CO3001").json()["courses"]}["CO3001"]
        self.assertEqual(hit["block"], core.course_block_labels(KHMT)["CO3001"])
        khmt = core.ci.find_curriculum(KHMT)
        inside = {it["course"]["code"] for it in core.ci.load_source(khmt, [], {})["items"]}
        outside = next(c["code"] for c in core.ci._tables()["courses"] if c["credits"] and c["code"] not in inside)
        horizon = self.client.post("/api/core-plan", headers=self.origin, json={}).json()["horizon"]
        main = [s for s in horizon if not s.endswith("3")]
        pins = [{"course_code": "CO3001", "semester_code": main[1]}, {"course_code": outside, "semester_code": main[0]}]
        plan = self.client.post("/api/core-plan", headers=self.origin, json={"free_choices": pins}).json()["result"]
        where = {c["code"]: s["semester_code"] for s in plan["semesters"] for c in s["courses"]}
        self.assertEqual((where.get("CO3001"), where.get(outside)), (main[1], main[0]), plan.get("status"))

    def test_plan_has_block_summary_for_slots(self):
        self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        body = self.client.post("/api/core-plan", headers=self.origin, json={}).json()
        slots = {c["block"] for s in body["result"]["semesters"] for c in s["courses"] if c.get("slot")}
        self.assertTrue(slots)
        self.assertTrue(slots <= set(body["blocks"]), slots - set(body["blocks"]))
        c_group = body["blocks"]["Chuyên ngành - nhóm C (học kỳ 7 và 8)"]
        self.assertEqual(c_group["required_credits"], 15)
        self.assertTrue(body["blocks"]["Tự chọn tự do"]["any_course"])

    def test_default_order_does_not_overflow_objective(self):
        # 07/12, tìm khi bấm thử trên web: thứ tự mặc định + học hè + rớt + ghim làm tích trọng số vượt int64,
        # CP-SAT báo MODEL_INVALID và lõi hiện "Hết thời gian" sau chưa tới 1 giây.
        self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        self.client.put("/api/core-student", headers=self.origin, json={"in_progress": ["CO3001"]})
        body = {"in_progress_results": {"CO3001": "fail"}, "summer_opt_in": ["263"], "semester_targets": {"263": 6},
                "locked": [{"course_code": "SP1035", "semester_code": "292"}]}
        result = self.client.post("/api/core-plan", headers=self.origin, json=body).json()["result"]
        self.assertIn(result["status"], ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"))
        self.assertEqual(result["violations"], [])

    def test_clc_uses_closest_curriculum_with_notice(self):
        text = fake_khmt_paste().replace(KHMT, "DH_CLC_MT_KHM_2023")
        view = self.client.post("/api/import", headers=self.origin, json={"text": text}).json()["data"]
        notice = view["curriculum_notice"]
        self.assertEqual((view["curriculum_code"], notice["mode"], notice["requested"]), (KHMT, "closest", "DH_CLC_MT_KHM_2023"))
        self.assertIsInstance(notice["outside"], list)

    def test_in_progress_any_course_with_block(self):
        self.client.post("/api/import", headers=self.origin, json={"text": fake_khmt_paste()})
        student = self.client.get("/api/core-student").json()
        self.assertEqual(student["blocks"][0], {"id": "required", "name": "Bắt buộc"})
        khmt = core.ci.find_curriculum(KHMT)
        inside = {it["course"]["code"] for it in core.ci.load_source(khmt, [], {})["items"]}
        outside = next(c["code"] for c in core.ci._tables()["courses"] if c["credits"] and c["code"] not in inside)
        block = student["blocks"][-1]["id"]
        upd = self.client.put("/api/core-student", headers=self.origin,
                              json={"in_progress": ["CO3001", outside], "blocks": {outside: block, "CO3001": "khong-co"}}).json()
        self.assertEqual(upd["in_progress"], ["CO3001", outside])
        self.assertEqual(upd["in_progress_blocks"], {outside: block})  # id khối lạ: để lõi tự xếp
        again = self.client.get("/api/core-student").json()
        self.assertEqual([c["code"] for c in again["in_progress_courses"]], ["CO3001", outside])
        self.assertEqual(self.client.post("/api/core-plan", headers=self.origin, json={}).status_code, 200)

    def test_core_student_requires_session(self):
        self.assertEqual(self.client.get("/api/core-student").status_code, 401)
        self.assertEqual(self.client.put("/api/core-student", headers=self.origin, json={}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
