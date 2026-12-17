import unittest

from pods.academic import normalize_academic_data
from pods.progress import normalize_progress
from pods.progress_preview import preview_progress_if_passed


def row(group_id=1, code="A", credits=3, pass_flag="0", group_type="CHUYENNGANH"):
    return {"khoikienthucid": group_id, "loainhomkhoikienthuc": group_type,
            "tcyeucau": 9, "tcdat": 3, "mhyeucau": 0, "mhdat": 1,
            "mamonhoc": code, "sotc": credits, "diemdat": pass_flag}


def academic(grades=None, codes=("A",)):
    return normalize_academic_data([] if grades is None else grades,
        [{"subject": {"code": code}, "semesterYearCode": "20261"} for code in codes], "20261")


class ProgressPreviewTest(unittest.TestCase):
    def test_pass_and_fail_change_only_hypothetical_result(self):
        progress = normalize_progress({"code": "200", "data": [row()]})
        passed = preview_progress_if_passed(progress, academic(), {"A": "pass"})
        failed = preview_progress_if_passed(progress, academic(), {"A": "fail"})
        self.assertEqual(passed["groups"][0]["reported_remaining_credits"], "6")
        self.assertEqual(passed["groups"][0]["projected_remaining_if_counted"], "3")
        self.assertEqual(failed["groups"][0]["projected_remaining_if_counted"], "6")
        self.assertEqual(passed["scope"], "conditional_preview_not_official_not_applied")
        self.assertTrue(passed["course_checks"][0]["enrollment_requires_confirmation"])
        self.assertEqual(progress["groups"][0]["rows"][0]["group"]["tcdat"], 3)

    def test_already_passed_course_is_not_counted_twice(self):
        progress = normalize_progress({"code": "200", "data": [row()]})
        history = [{"maMonHoc": "A", "maHocKy": "20241", "diemDat": "1", "diemChu": "A"}]
        result = preview_progress_if_passed(progress, academic(history), {"A": "fail"})
        self.assertEqual(result["course_checks"][0]["status"], "previous_or_recorded_pass_requires_review")
        self.assertEqual(result["groups"][0]["projected_remaining_if_counted"], "6")

    def test_ambiguous_group_is_not_counted_twice(self):
        progress = normalize_progress({"code": "200", "data": [row(1), row(2)]})
        result = preview_progress_if_passed(progress, academic(), {})
        self.assertEqual(result["course_checks"][0]["status"], "group_assignment_ambiguous")
        self.assertTrue(all(g["hypothetical_credits_if_counted"] == "0" for g in result["groups"]))

    def test_outside_course_is_not_automatically_assigned_to_free_elective(self):
        progress = normalize_progress({"code": "200", "data": [row(0, group_type="NGOAICTDT"),
            {"khoikienthucid": 5, "loainhomkhoikienthuc": "TUCHON_TUDO", "tcyeucau": 9, "tcdat": 3,
             "mhyeucau": 0, "mhdat": 0, "mamonhoc": None}]})
        result = preview_progress_if_passed(progress, academic(), {})
        self.assertEqual(result["course_checks"][0]["status"], "outside_curriculum_allocation_unknown")
        self.assertEqual(result["groups"][1]["projected_remaining_if_counted"], "6")

    def test_missing_or_unknown_previous_grades_do_not_assume_no_previous_pass(self):
        progress = normalize_progress({"code": "200", "data": [row()]})
        no_grades = normalize_academic_data(None, [{"subject": {"code": "A"}, "semesterYearCode": "20261"}], "20261")
        result = preview_progress_if_passed(progress, no_grades, {})
        self.assertEqual(result["course_checks"][0]["status"], "grade_history_unavailable")
        previous_unknown = academic([{"maMonHoc": "A", "maHocKy": "20241", "diemDat": None}])
        result = preview_progress_if_passed(progress, previous_unknown, {})
        self.assertEqual(result["course_checks"][0]["status"], "earlier_grade_unknown_requires_review")

    def test_unmatched_assumption_is_preserved_without_effect(self):
        progress = normalize_progress({"code": "200", "data": [row()]})
        result = preview_progress_if_passed(progress, academic(), {"B": "fail"})
        self.assertEqual(result["unmatched_assumptions"], {"B": "fail"})


if __name__ == "__main__":
    unittest.main()
