import unittest

from pods.group_experiment import prepare_credit_group, prepare_required_group
from test_requirement_preview import draft


class GroupExperimentTest(unittest.TestCase):
    def test_passed_current_course_reduces_shortfall_without_adding_it_again(self):
        result = prepare_credit_group(draft("pass"), "1")
        self.assertEqual(result["selection"], [])
        self.assertEqual(result["groups"][0]["remaining_credits"], "3")
        self.assertIn("caller_selected_listed_group_rule", result["limitations"])

    def test_failed_current_course_remains_candidate(self):
        result = prepare_credit_group(draft("fail"), "1")
        self.assertEqual(result["selection"], [{"code": "A", "mandatory": False}])
        self.assertEqual(result["groups"][0]["remaining_credits"], "6")

    def test_free_credits_and_outside_courses_are_not_listed_groups(self):
        for group in ("2", "0"):
            with self.assertRaises(ValueError):
                prepare_credit_group(draft(), group)

    def test_course_count_is_projected_only_for_conditional_pass(self):
        passed, failed = draft("pass"), draft("fail")
        passed["student"]["group_progress_summary"]["groups"][0]["reported_remaining_courses"] = "2"
        failed["student"]["group_progress_summary"]["groups"][0]["reported_remaining_courses"] = "2"
        self.assertEqual(prepare_credit_group(passed, "1")["groups"][0]["remaining_courses"], 1)
        self.assertEqual(prepare_credit_group(failed, "1")["groups"][0]["remaining_courses"], 2)

    def test_missing_course_count_is_not_treated_as_zero(self):
        data = draft()
        data["student"]["group_progress_summary"]["groups"][0]["reported_remaining_courses"] = None
        with self.assertRaises(ValueError):
            prepare_credit_group(data, "1")

    def test_unknown_previous_result_is_not_assigned_to_group_automatically(self):
        data = draft()
        data["student"]["conditional_progress_preview"]["course_checks"][0]["status"] = "earlier_grade_unknown_requires_review"
        with self.assertRaises(ValueError):
            prepare_credit_group(data, "1")

    def test_matched_mandatory_candidate_requires_each_remaining_course(self):
        rule = {"source_group_id": "1", "status": "candidate", "candidate_rule": "all_listed_courses", "source_type": "MAIN"}
        result = prepare_required_group(draft("fail"), rule)
        self.assertEqual(result["selection"], [{"code": "A", "mandatory": True}])
        self.assertIn("mandatory_rule_is_candidate_not_verified", result["limitations"])

    def test_unmatched_rule_or_certificates_are_not_guessed_as_course_requirements(self):
        rule = {"source_group_id": "1", "status": "needs_review", "candidate_rule": "all_listed_courses", "source_type": "MAIN"}
        with self.assertRaises(ValueError):
            prepare_required_group(draft(), rule)
        rule["status"] = "candidate"
        rule["source_type"] = "CC_GDTC"
        with self.assertRaises(ValueError):
            prepare_required_group(draft(), rule)
