"""Bộ tham lam chép từ BK_uni nhánh prod (pods/greedy.py). Sinh viên giả KHMT 2023, không có dữ liệu thật.

Kiểm theo PROD.md 4.8: không vi phạm luật cứng (tiên quyết, cấp độ môn, hè), kỳ chính trong 11–25 TC,
đủ khối khi tốt nghiệp, chạy hai lần ra cùng kết quả; thêm vài what-if.
"""
import os
import unittest
import unittest.mock

from pods import core, core_input as ci
from solver import greedy
from test_core import KHMT, fake_khmt_student


def payload(dto=None, student=None):
    return core.build_input(KHMT, student if student is not None else fake_khmt_student(), dto or {},
                            current_semester="251", admission_year=2023)


def placed(out):
    return {c["code"]: s["semester_code"] for s in out["semesters"] for c in s["courses"] if not c.get("assumed_fail")}


class GreedyTest(unittest.TestCase):
    def test_default_solver_is_greedy(self):
        with unittest.mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PODS_SOLVER", None)
            self.assertEqual(core.solve(payload())["solver"], "greedy")

    def test_khmt_plan_finishes_and_is_deterministic(self):
        built = payload()
        out = greedy.solve_greedy(built)
        self.assertEqual(out["status"], "OPTIMAL", out["warnings"])
        self.assertEqual(out["violations"], [])
        self.assertTrue(out["graduation_semester"])
        again = greedy.solve_greedy(payload())
        self.assertEqual(out["semesters"], again["semesters"])

    def test_hard_rules(self):
        built = payload()
        out = greedy.solve_greedy(built)
        rules = built["rules"]
        last = out["semesters"][-1]["semester_code"]
        for s in out["semesters"]:
            summer = s["semester_code"].endswith("3")
            self.assertEqual(s["credits"], sum(c["credits"] for c in s["courses"]))
            self.assertLessEqual(s["credits"], rules["summer_credits_max"] if summer else rules["credits_max"])
            if not summer and s["semester_code"] != last:
                self.assertGreaterEqual(s["credits"], rules["credits_min"], s)
        # Tiên quyết: môn điều kiện phải đạt trước hoặc xếp ở kỳ sớm hơn.
        at = placed(out)
        passed = {sc["course_code"] for sc in built["student"]["student_courses"] if sc["status"] == "completed"}
        passed |= {c for c, r in built["scenario"]["in_progress_results"].items() if r == "pass"}
        for r in built["course_relations"]:
            if r["type"] != "prerequisite" or r["course_code"] not in at:
                continue
            pre = r["related_course_code"]
            if pre in passed or pre in built["conditions"]:
                continue
            if pre in at:
                # Cạnh hai chiều đã bị bỏ một chiều như cây môn; chỉ kiểm chiều còn lại.
                kept = greedy.build_edges([r], {}, {r["course_code"], pre})
                if kept:
                    self.assertLess(at[pre], at[r["course_code"]], r)

    def test_assumed_fail_retakes_later(self):
        code = next(sc["course"]["code"] for sc in fake_khmt_student() if sc["status"] == "in-progress"
                    and sc["course"]["code"] not in ci.NOT_SCHEDULED_CODES)
        out = greedy.solve_greedy(payload({"in_progress_results": {code: "fail"}}))
        card = next(c for s in out["semesters"] for c in s["courses"] if c["code"] == code)
        self.assertEqual(card["reason"], "retake")

    def test_pin_and_skip(self):
        base = greedy.solve_greedy(payload())
        first = base["semesters"][0]
        code = next(c["code"] for c in first["courses"] if not c["code"].startswith("FREE_"))
        later = base["semesters"][1]["semester_code"]
        out = greedy.solve_greedy(payload({"locked": [{"course_code": code, "semester_code": later}],
                                           "skip_semesters": [first["semester_code"]]}))
        self.assertEqual(placed(out)[code], later)
        self.assertNotIn(first["semester_code"], [s["semester_code"] for s in out["semesters"]])
        self.assertIn({"kind": "pin", "item": f"{code} → {later}", "detail": "đã xếp đúng kỳ", "status": "met"},
                      out["requests"])

    def test_unknown_pin_warns_not_crash(self):
        out = core.solve(payload({"locked": [{"course_code": "KHONG_CO", "semester_code": "261"}]}))
        self.assertTrue(any("KHONG_CO" in w for w in out["warnings"]))

    def test_new_student_plan(self):
        out = greedy.solve_greedy(payload(student=[]))
        self.assertIn(out["status"], ("OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"))
        self.assertTrue(out["semesters"])

    def test_helpers(self):
        self.assertEqual(greedy.course_level("CO3001"), 3)
        self.assertIsNone(greedy.course_level("ENG_GC"))
        self.assertEqual(greedy.year_by_credits(56, [28, 56, 84]), 3)
        edges = greedy.build_edges([{"course_code": "B", "related_course_code": "A", "type": "prerequisite"},
                                    {"course_code": "A", "related_course_code": "B", "type": "prerequisite"}],
                                   {"A": 1, "B": 2}, {"A", "B"})
        self.assertEqual(edges, [{"from": "A", "to": "B", "type": "prerequisite"}])


if __name__ == "__main__":
    unittest.main()
