import unittest

from pods.academic import normalize_academic_data
from pods.progress import normalize_progress
from pods.remaining import describe_current_course_assumptions, summarize_group_progress


class RemainingTest(unittest.TestCase):
    def test_free_elective_shortfall_is_source_report_not_allocation(self):
        progress = normalize_progress({"code": "200", "data": [{"khoikienthucid": 90241,
            "loainhomkhoikienthuc": "TUCHON_TUDO", "tcyeucau": 9, "tcdat": 3,
            "mhyeucau": 0, "mhdat": 0, "mamonhoc": None}]})
        group = summarize_group_progress(progress)["groups"][0]
        self.assertEqual(group["reported_remaining_credits"], "6")
        self.assertEqual(group["course_rows"][0]["kind"], "free_elective_requirement")
        self.assertIsNone(group["course_rows"][0]["course_code"])

    def test_conflicting_or_missing_counts_are_unknown(self):
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "tcyeucau": 9, "tcdat": 3, "mhyeucau": 0, "mhdat": 1},
            {"khoikienthucid": 1, "tcyeucau": 12, "tcdat": None, "mhyeucau": 0, "mhdat": 1},
        ]})
        summary = summarize_group_progress(progress)
        self.assertIsNone(summary["groups"][0]["reported_remaining_credits"])
        self.assertIn("conflicting_group_values", [x["code"] for x in summary["issues"]])
        self.assertIn("group_number_missing_or_unknown", [x["code"] for x in summary["issues"]])

    def test_invalid_numbers_do_not_create_a_completion(self):
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "tcyeucau": 3, "tcdat": -1, "mhyeucau": "NaN", "mhdat": 0}]})
        summary = summarize_group_progress(progress)
        self.assertIsNone(summary["groups"][0]["reported_remaining_credits"])
        self.assertEqual(len([x for x in summary["issues"] if x["code"] == "invalid_group_number"]), 2)

    def test_more_reported_credits_than_required_does_not_give_negative_remaining(self):
        progress = normalize_progress({"code": "200", "data": [{"khoikienthucid": 1,
            "tcyeucau": 9, "tcdat": 14, "mhyeucau": 0, "mhdat": 0}]})
        group = summarize_group_progress(progress)["groups"][0]
        self.assertEqual(group["reported_earned_credits"], "14")
        self.assertEqual(group["reported_remaining_credits"], "0")

    def test_assumed_fail_does_not_remove_a_previous_pass(self):
        academic = normalize_academic_data(
            [{"maMonHoc": "A", "maHocKy": "20241", "diemDat": "1", "diemChu": "A"}],
            [{"subject": {"code": "A"}, "semesterYearCode": "20261"}], "20261")
        result = describe_current_course_assumptions(academic, {"A": "fail"})
        self.assertEqual(result["courses"][0]["recorded_attempts"][0]["result"], "passed")
        self.assertEqual(result["courses"][0]["assumption"], "fail")
        self.assertTrue(result["courses"][0]["requires_enrollment_confirmation"])

    def test_default_pass_is_an_unapplied_assumption_and_unknown_course_is_preserved(self):
        academic = normalize_academic_data([], [{"subject": {"code": "A"}, "semesterYearCode": "20261"}], "20261")
        result = describe_current_course_assumptions(academic, {"B": "fail"})
        self.assertEqual((result["courses"][0]["assumption"], result["courses"][0]["assumption_source"]), ("pass", "default"))
        self.assertEqual(result["unmatched_assumptions"], {"B": "fail"})
        self.assertEqual(result["scope"], "assumptions_not_applied")


if __name__ == "__main__":
    unittest.main()
