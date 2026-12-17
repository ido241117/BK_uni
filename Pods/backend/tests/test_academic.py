import unittest

from pods.academic import normalize_academic_data, normalize_mybk_academic_responses


def grade(code, semester, passed, letter=None):
    return {"maMonHoc": code, "maHocKy": semester, "diemDat": passed, "diemChu": letter}


def schedule(code, semester="20261"):
    return {"subject": {"code": code}, "semesterYearCode": semester}


class AcademicDataTest(unittest.TestCase):
    def test_previous_pass_is_retained_when_course_appears_twice_in_schedule(self):
        result = normalize_academic_data(
            [grade("CO1007", "20232", "1", "C")],
            [schedule("CO1007"), schedule("CO1007")], "20261")
        course = result["courses"][0]
        self.assertTrue(course["has_passed_attempt"])
        self.assertEqual(course["active_context"], "previously_passed")
        self.assertEqual(course["schedule_rows"], 2)
        self.assertEqual(course["attempts"][0]["result"], "passed")
        self.assertTrue(result["schedule_requires_confirmation"])

    def test_failed_retaking_is_distinct_from_previously_passed(self):
        result = normalize_academic_data(
            [grade("A", "20251", "0", "F"), grade("B", "20251", "1")],
            [schedule("A"), schedule("B")], "20261")
        courses = {c["course_code"]: c for c in result["courses"]}
        self.assertEqual(courses["A"]["active_context"], "previously_failed")
        self.assertFalse(courses["A"]["has_passed_attempt"])
        self.assertEqual(courses["B"]["active_context"], "previously_passed")

    def test_unknown_result_is_not_assumed_failed_and_other_semester_is_not_active(self):
        result = normalize_academic_data(
            [grade("C", "20252", None)], [schedule("C", "20262")], "20261")
        course = result["courses"][0]
        self.assertEqual(course["attempts"][0]["result"], "unknown")
        self.assertFalse(course["scheduled_current_semester"])
        self.assertIsNone(course["active_context"])

    def test_pass_and_failure_history_are_both_preserved(self):
        result = normalize_academic_data(
            [grade("D", "20241", "1"), grade("D", "20251", "0", "F")],
            [schedule("D")], "20261")
        course = result["courses"][0]
        self.assertTrue(course["has_passed_attempt"])
        self.assertEqual([a["result"] for a in course["attempts"]], ["passed", "failed"])
        self.assertEqual(course["active_context"], "previously_passed")

    def test_requires_a_semester(self):
        with self.assertRaises(ValueError):
            normalize_academic_data([], [], "")

    def test_ungraded_zero_flag_is_unknown(self):
        result = normalize_academic_data([grade("E", "20261", "0")], [], "20261")
        self.assertEqual(result["courses"][0]["attempts"][0]["result"], "unknown")

    def test_empty_numeric_grade_does_not_make_zero_flag_a_failure(self):
        result = normalize_academic_data([{"maMonHoc": "E", "diemDat": "0", "diemSo": ""}], [], "20261")
        self.assertEqual(result["courses"][0]["attempts"][0]["result"], "unknown")

    def test_missing_source_is_distinct_from_successful_empty_source(self):
        result = normalize_mybk_academic_responses({"code": "200", "data": []}, None, "20261")
        self.assertEqual(result["source_availability"], {"grades": True, "schedule": False})
        self.assertEqual(result["courses"], [])

    def test_rejects_failed_response_and_absent_semester(self):
        with self.assertRaises(ValueError):
            normalize_mybk_academic_responses({"code": "401", "data": []}, None, "20261")
        with self.assertRaises(ValueError):
            normalize_mybk_academic_responses(None, None, None)


if __name__ == "__main__":
    unittest.main()
