import unittest

from pods.academic import normalize_academic_data
from pods.progress import normalize_progress
from pods.solver_input import build_solver_input
from pods.group_matching import compare_groups
from pods.source_identity import check_mybk_source_identity


def catalog():
    return {"version": {"id": "version", "source_code": "C2023", "verification_status": "unverified"},
            "courses": [{"code": "A"}], "groups": [], "group_courses": [], "relations": [
                {"course": "B", "related_course": "A", "source_relation_type": "prerequisite", "verification_status": "unverified"}],
            "specializations": [], "requirements": [], "categories": [], "category_courses": []}


class SolverInputTest(unittest.TestCase):
    def test_missing_sources_not_treated_as_empty_and_summer_defaults_off(self):
        out = build_solver_input(catalog(), None, None, None, {"terms": [
            {"code": "261", "kind": "main"}, {"code": "263", "kind": "summer"}]})
        self.assertFalse(out["ready_to_solve"])
        self.assertIsNone(out["student"]["academic_courses"])
        self.assertFalse(out["student"]["progress_available"])
        self.assertEqual([t["enabled"] for t in out["scenario"]["terms"]], [True, False])
        self.assertIn("course_relations_unverified", [i["code"] for i in out["issues"]])

    def test_scenario_does_not_replace_actual_passed_attempt(self):
        academic = normalize_academic_data(
            [{"maMonHoc": "A", "maHocKy": "20241", "diemDat": "1", "diemChu": "A"}],
            [{"subject": {"code": "A"}, "semesterYearCode": "20261"}], "20261")
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 5, "mamonhoc": "A", "diemso": 9.2, "diemchu": "A"}]})
        result = build_solver_input(catalog(), progress, "C2023", academic,
                                    {"terms": [], "current_course_assumptions": {"A": "fail"}})
        self.assertEqual(result["student"]["academic_courses"][0]["attempts"][0]["result"], "passed")
        self.assertEqual(result["scenario"]["current_course_assumptions"]["A"], "fail")
        self.assertNotIn("9.2", str(result))
        self.assertIn("course_assumptions_not_applied", [x["code"] for x in result["issues"]])

    def test_other_curriculum_and_unsupported_preferences_are_rejected(self):
        progress = normalize_progress({"code": "200", "data": []})
        with self.assertRaises(ValueError):
            build_solver_input(catalog(), progress, "OTHER", None, {"terms": []})
        with self.assertRaises(ValueError):
            build_solver_input(catalog(), None, None, None, {"terms": [], "lock_course": "A"})
        with self.assertRaises(ValueError):
            build_solver_input(catalog(), None, None, None, {"terms": [{"code": "1", "kind": "main", "max_credits": 10}]})

    def test_preserves_unmapped_progress_rows(self):
        progress = normalize_progress({"code": "200", "data": [{"mamonhoc": "A"}]})
        result = build_solver_input(catalog(), progress, "C2023", None, {"terms": []})
        self.assertEqual(result["student"]["rows_without_group_id"][0]["course_code"], "A")
        self.assertIn("student_progress_needs_review", [x["code"] for x in result["issues"]])

    def test_candidate_mapping_never_marks_input_ready(self):
        cat = catalog()
        progress = normalize_progress({"code": "200", "data": [{"khoikienthucid": 1, "mamonhoc": "A"}]})
        comparison = compare_groups(cat, {"code": "C2023", "subjectGroups": [
            {"id": 1, "details": [], "type": {"code": "X"}}]})
        result = build_solver_input(cat, progress, "C2023", None, {"terms": []}, comparison)
        self.assertEqual(result["student"]["group_mapping_candidates"][0]["status"], "unverified")
        self.assertFalse(result["ready_to_solve"])
        comparison["curriculum_version_id"] = "different"
        with self.assertRaises(ValueError):
            build_solver_input(cat, progress, "C2023", None, {"terms": []}, comparison)

    def test_partial_academic_sync_and_unmatched_assumption_are_visible(self):
        academic = normalize_academic_data([], None, "20261")
        result = build_solver_input(catalog(), None, None, academic,
                                    {"terms": [], "current_course_assumptions": {"A": "pass"}})
        self.assertEqual(result["student"]["academic_current_semester"], "20261")
        self.assertEqual(result["student"]["academic_source_availability"], {"grades": True, "schedule": False})
        issues = {x["code"] for x in result["issues"]}
        self.assertIn("schedule_missing", issues)
        self.assertIn("assumption_course_not_confirmed_in_schedule", issues)
        self.assertNotIn("current_enrollment_needs_confirmation", issues)

    def test_draft_moves_and_credit_preferences_are_not_claimed_as_applied(self):
        result = build_solver_input(catalog(), None, None, None, {
            "terms": [{"code": "263", "kind": "summer", "credit_preference": {"desired": 6}}],
            "course_moves": [{"course_code": "A", "term_code": "263"}], "graduation_term": "263"})
        issues = {x["code"] for x in result["issues"]}
        self.assertTrue({"course_move_term_disabled", "graduation_term_disabled", "course_moves_not_applied",
                         "credit_preferences_not_applied", "graduation_target_not_applied"}.issubset(issues))
        self.assertEqual(result["scenario"]["course_moves"][0]["term_code"], "263")
        self.assertFalse(result["ready_to_solve"])

    def test_preview_keeps_reported_and_hypothetical_progress_separate(self):
        progress = normalize_progress({"code": "200", "data": [{
            "khoikienthucid": 1, "mamonhoc": "A", "sotc": 3, "diemdat": "0",
            "loainhomkhoikienthuc": "CHUYENNGANH", "tcyeucau": 9, "tcdat": 3,
            "mhyeucau": 0, "mhdat": 0}]})
        academic = normalize_academic_data([], [{"subject": {"code": "A"}, "semesterYearCode": "20261"}], "20261")
        result = build_solver_input(catalog(), progress, "C2023", academic, {"terms": []})
        preview = result["student"]["conditional_progress_preview"]
        self.assertEqual(preview["groups"][0]["reported_remaining_credits"], "6")
        self.assertEqual(preview["groups"][0]["projected_remaining_if_counted"], "3")
        self.assertIn("student_identity_not_verified", preview["limitations"])
        self.assertIn("progress_preview_is_conditional", [x["code"] for x in result["issues"]])
        self.assertFalse(result["ready_to_solve"])

    def test_identity_field_mismatch_is_flagged_without_personal_ids(self):
        student = {"code": "200", "data": {"id": 123, "code": "PRIVATE", "curriculum": {"code": "C2023"}}}
        report = check_mybk_source_identity(student, {"code": "200", "data": [{"sinhVienId": 999}]}, None, None)
        progress = normalize_progress({"code": "200", "data": []})
        academic = normalize_academic_data([], [], "20261")
        out = build_solver_input(catalog(), progress, "C2023", academic, {"terms": []}, identity_report=report)
        self.assertIn("student_identity_fields_mismatch", [i["code"] for i in out["issues"]])
        self.assertIn("student_source_identity_not_verified", [i["code"] for i in out["issues"]])
        self.assertIsNone(out["student"]["conditional_progress_preview"])
        self.assertNotIn("PRIVATE", str(out))
        self.assertFalse(out["ready_to_solve"])


if __name__ == "__main__":
    unittest.main()
