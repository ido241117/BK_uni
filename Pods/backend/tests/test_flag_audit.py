import unittest

from pods.academic import normalize_academic_data
from pods.flag_audit import audit_progress_pass_flags
from pods.progress import normalize_progress


class FlagAuditTest(unittest.TestCase):
    def test_inconsistencies_are_reported_not_reinterpreted(self):
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "mamonhoc": "A", "diemdat": "0"},
            {"khoikienthucid": 2, "mamonhoc": "B", "diemdat": "1"},
            {"khoikienthucid": 3, "mamonhoc": None},
        ]})
        academic = normalize_academic_data([{"maMonHoc": "A", "diemDat": "1"}], [], "20261")
        result = audit_progress_pass_flags(progress, academic)
        count = {(x["progress_flag"], x["grade_history"]): x["rows"] for x in result["counts"]}
        self.assertEqual(count[("0", "has_reported_pass")], 1)
        self.assertEqual(count[("1", "no_recorded_attempt")], 1)
        self.assertEqual(result["rows_without_course_code"], 1)
        self.assertEqual(result["scope"], "aggregate_row_comparison_not_flag_definition")

    def test_missing_grades_is_not_an_empty_transcript(self):
        progress = normalize_progress({"code": "200", "data": []})
        with self.assertRaises(ValueError):
            audit_progress_pass_flags(progress, normalize_academic_data(None, [], "20261"))


if __name__ == "__main__":
    unittest.main()
