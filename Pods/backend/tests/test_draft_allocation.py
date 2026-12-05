import unittest

from pods.draft_allocation import move_current_courses_to_free
from pods.problem_builder import build_experimental_problem
from test_problem_builder import rules
from test_requirement_preview import draft


def comparison():
    result = rules()
    result["groups"][0]["candidate_rule"] = "select_from_list"
    return result


class DraftAllocationTest(unittest.TestCase):
    def test_move_removes_source_contribution_and_retains_source_data(self):
        data = draft("pass")
        before = data["student"]["groups"][0]["rows"][0]["source_pass_flag"]
        credits = move_current_courses_to_free(data, comparison(), ["A"])
        self.assertEqual(credits, 3)
        groups = data["student"]["conditional_progress_preview"]["groups"]
        self.assertEqual(groups[0]["projected_remaining_if_counted"], "6")
        self.assertEqual(groups[0]["hypothetical_credits_if_counted"], "0")
        self.assertEqual(data["student"]["groups"][0]["rows"][0]["source_pass_flag"], before)
        problem = build_experimental_problem(data, comparison())
        self.assertEqual(problem["status"], "ready_for_experiment")
        self.assertEqual(problem["groups"][0]["remaining_credits"], "6")
        self.assertEqual(problem["free_credits"], "6")
        self.assertEqual(max(0, int(problem["free_credits"]) - credits), 3)

    def test_failing_duplicate_or_unverified_course_cannot_be_counted(self):
        for data, codes in ((draft("fail"), ["A"]), (draft("pass"), ["A", "A"]), (draft("pass"), ["B"])):
            with self.assertRaises(ValueError):
                move_current_courses_to_free(data, comparison(), codes)
        bad = comparison()
        bad["groups"][0]["candidate_rule"] = "all_listed_courses"
        with self.assertRaises(ValueError):
            move_current_courses_to_free(draft("pass"), bad, ["A"])


if __name__ == "__main__":
    unittest.main()
