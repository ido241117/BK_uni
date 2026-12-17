import unittest

from pods.academic import normalize_academic_data
from pods.candidate_preview import describe_planning_candidates
from pods.progress import normalize_progress
from pods.solver_input import build_solver_input
from test_solver_input import catalog


class CandidatePreviewTest(unittest.TestCase):
    def make_draft(self, assumption="pass"):
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "mamonhoc": "A", "sotc": 3, "diemdat": "0"},
            {"khoikienthucid": 2, "mamonhoc": "A", "sotc": 3, "diemdat": "1"},
            {"khoikienthucid": 3, "mamonhoc": "B", "sotc": 3, "diemdat": "0"},
            {"khoikienthucid": 4, "mamonhoc": "C", "sotc": 3, "diemdat": "0"},
            {"khoikienthucid": 5, "loainhomkhoikienthuc": "TUCHON_TUDO", "mamonhoc": None},
            {"mamonhoc": "D", "diemdat": "0"},
        ]})
        academic = normalize_academic_data([
            {"maMonHoc": "B", "maHocKy": "20241", "diemDat": "1"},
            {"maMonHoc": "C", "maHocKy": "20241", "diemDat": "0", "diemSo": 2},
        ], [{"subject": {"code": "B"}, "semesterYearCode": "20261"},
            {"subject": {"code": "C"}, "semesterYearCode": "20261"}], "20261")
        return build_solver_input(catalog(), progress, "C2023", academic,
                                  {"terms": [], "current_course_assumptions": {"C": assumption}})

    def test_preserves_groups_and_does_not_collapse_conflicting_flags(self):
        preview = describe_planning_candidates(self.make_draft())
        courses = {c["course_code"]: c for c in preview["courses"]}
        self.assertEqual(courses["A"]["source_group_ids"], ["1", "2"])
        self.assertEqual(courses["A"]["status"], "conflicting_source_flags")
        self.assertEqual(courses["D"]["source_group_ids"], [None])
        self.assertEqual(preview["free_elective_group_ids"], ["5"])

    def test_recorded_pass_remains_passed_when_improving(self):
        preview = describe_planning_candidates(self.make_draft("fail"))
        courses = {c["course_code"]: c for c in preview["courses"]}
        self.assertEqual(courses["B"]["status"], "recorded_pass")
        self.assertTrue(courses["B"]["scheduled_current_semester"])
        self.assertEqual(courses["C"]["status"], "assumed_current_fail")
        self.assertTrue(courses["C"]["has_recorded_failure"])

    def test_no_academic_source_is_not_silently_treated_as_empty(self):
        draft = build_solver_input(catalog(), normalize_progress({"code": "200", "data": []}), "C2023", None, {"terms": []})
        result = describe_planning_candidates(draft)
        self.assertFalse(result["grade_history_available"])
        self.assertFalse(result["schedule_available"])
