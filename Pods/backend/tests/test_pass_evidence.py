import unittest

from pods.pass_evidence import collect_pass_evidence


def row(code, flag):
    return {"kind": "source_row", "course_code": code, "source_pass_flag": flag}


class PassEvidenceTest(unittest.TestCase):
    def test_progress_positive_with_unknown_grade_is_exposed_separately(self):
        student = {"academic_courses": [{"course_code": "A", "attempts": [{"result": "unknown"}]}],
                   "groups": [{"rows": [row("A", "1")]}]}
        evidence = collect_pass_evidence(student)["A"]
        self.assertTrue(evidence["progress_pass"])
        self.assertFalse(evidence["grade_pass"])
        self.assertTrue(evidence["progress_pass_without_grade_pass"])

    def test_conflicting_group_flags_do_not_invent_a_progress_pass(self):
        student = {"academic_courses": [], "groups": [{"rows": [row("A", "1"), row("A", "0")]}]}
        evidence = collect_pass_evidence(student)["A"]
        self.assertTrue(evidence["progress_conflict"])
        self.assertFalse(evidence["progress_pass"])

    def test_recorded_pass_and_progress_not_passed_are_kept_separately(self):
        student = {"academic_courses": [{"course_code": "A", "attempts": [{"result": "passed"}, {"result": "failed"}]}],
                   "groups": [{"rows": [row("A", "0")]}]}
        evidence = collect_pass_evidence(student)["A"]
        self.assertTrue(evidence["grade_pass"])
        self.assertTrue(evidence["grade_progress_disagreement"])
        self.assertFalse(evidence["progress_pass"])

    def test_unrecognized_flag_does_not_create_pass(self):
        evidence = collect_pass_evidence({"groups": [{"rows": [row("A", -1), row("B", True)]}]})
        self.assertFalse(evidence["A"]["progress_pass"])
        self.assertFalse(evidence["B"]["progress_pass"])
