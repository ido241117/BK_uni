import unittest

from pods.academic import normalize_academic_data
from pods.progress import normalize_progress
from pods.requirement_preview import preview_requirements
from pods.solver_input import build_solver_input
from test_solver_input import catalog


def draft(assumption="pass"):
    progress = normalize_progress({"code": "200", "data": [
        {"khoikienthucid": 1, "tenkhoikienthuc": "Main", "loainhomkhoikienthuc": "MAIN",
         "tcyeucau": 9, "tcdat": 3, "mhyeucau": 0, "mhdat": 0,
         "mamonhoc": "A", "sotc": 3, "diemdat": "0"},
        {"khoikienthucid": 2, "tenkhoikienthuc": "Free", "loainhomkhoikienthuc": "TUCHON_TUDO",
         "tcyeucau": 9, "tcdat": 3, "mhyeucau": 0, "mhdat": 0, "mamonhoc": None},
        {"khoikienthucid": 0, "tenkhoikienthuc": "Other", "loainhomkhoikienthuc": "NGOAICTDT",
         "tcyeucau": 0, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "EXT", "diemdat": "1"},
    ]})
    academic = normalize_academic_data([], [{"subject": {"code": "A"}, "semesterYearCode": "20261"}], "20261")
    return build_solver_input(catalog(), progress, "C2023", academic,
                              {"terms": [], "current_course_assumptions": {"A": assumption}})


class RequirementPreviewTest(unittest.TestCase):
    def test_reported_and_conditional_amounts_are_separate(self):
        pass_result = preview_requirements(draft("pass"))
        fail_result = preview_requirements(draft("fail"))
        passed = pass_result["groups"][0]
        failed = fail_result["groups"][0]
        self.assertEqual(passed["reported"]["remaining_credits"], "6")
        self.assertEqual(failed["reported"]["remaining_credits"], "6")
        self.assertEqual(passed["conditional"]["projected_remaining_if_counted"], "3")
        self.assertEqual(failed["conditional"]["projected_remaining_if_counted"], "6")
        self.assertEqual(passed["reported"]["remaining_courses"], "0")
        self.assertIn("course_count_not_projected", pass_result["limitations"])

    def test_free_and_outside_groups_are_separate(self):
        result = preview_requirements(draft())
        free, outside = result["groups"][1:]
        self.assertEqual(free["display_kind"], "free_credits")
        self.assertEqual(free["courses"], [])
        self.assertEqual(free["reported"]["remaining_credits"], "6")
        self.assertEqual(outside["display_kind"], "outside_curriculum")
        self.assertEqual(outside["courses"][0]["course_code"], "EXT")

    def test_missing_progress_cannot_be_misread_as_empty(self):
        data = build_solver_input(catalog(), None, None, None, {"terms": []})
        with self.assertRaises(ValueError):
            preview_requirements(data)
