import unittest

from pods.scenario_compare import compare_scenarios


class ScenarioCompareTest(unittest.TestCase):
    def test_summer_assumption_move_and_target_changes_are_visible(self):
        before = {"terms": [{"code": "1", "kind": "main"}, {"code": "3", "kind": "summer"}],
                  "current_course_assumptions": {"A": "pass"}}
        after = {"terms": [{"code": "1", "kind": "main", "credit_preference": {"desired": 15}},
                           {"code": "3", "kind": "summer", "enabled": True}],
                 "current_course_assumptions": {"A": "fail"},
                 "course_moves": [{"course_code": "B", "term_code": "3"}], "graduation_term": "3"}
        result = compare_scenarios(before, after)
        self.assertEqual({(x["kind"], x["key"]) for x in result["changes"]},
                         {("term", "1"), ("term", "3"), ("current_course_assumption", "A"),
                          ("course_move", "B"), ("graduation_term", None)})
        self.assertEqual(result["comparison_scope"], "scenario_choices_only")

    def test_equal_choices_have_no_changes(self):
        self.assertEqual(compare_scenarios({"terms": []}, {"terms": []})["changes"], [])


if __name__ == "__main__":
    unittest.main()
