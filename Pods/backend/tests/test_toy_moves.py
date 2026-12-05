import importlib.util
import unittest

from pods.toy_pipeline import solve_and_validate_toy
from pods.toy_validator import validate_toy_schedule


@unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools unavailable")
class CourseMovesTest(unittest.TestCase):
    def setUp(self):
        self.terms = [{"code": "T1", "enabled": True}, {"code": "S", "enabled": False},
                      {"code": "T2", "enabled": True}, {"code": "T3", "enabled": True}]
        self.relations = [{"course": "B", "related_course": "A", "type": "prerequisite"}]

    def test_move_is_preserved_and_prerequisite_is_rescheduled(self):
        result = solve_and_validate_toy(["A", "B"], self.terms, self.relations,
                                        fixed_courses=[{"course_code": "B", "term_code": "T3"}])
        self.assertTrue(result["schedule_accepted"])
        placements = {course: term["code"] for term in result["solver_result"]["terms"] for course in term["courses"]}
        self.assertEqual(placements["B"], "T3")
        self.assertIn(placements["A"], ("T1", "T2"))

    def test_impossible_move_is_not_silently_ignored(self):
        result = solve_and_validate_toy(["A", "B"], self.terms, self.relations,
                                        fixed_courses=[{"course_code": "B", "term_code": "T1"}])
        self.assertEqual(result["solver_result"]["status"], "infeasible")
        self.assertFalse(result["schedule_accepted"])
        self.assertIsNone(result["validation"]["valid"])
        self.assertEqual(result["diagnostics"]["findings"][0]["code"], "no_earlier_enabled_term")
        self.assertFalse(result["diagnostics"]["complete_explanation"])

    def test_reports_direct_fixed_relation_conflict(self):
        moves = [{"course_code": "A", "term_code": "T3"}, {"course_code": "B", "term_code": "T2"}]
        result = solve_and_validate_toy(["A", "B"], self.terms, self.relations, fixed_courses=moves)
        self.assertEqual(result["diagnostics"]["findings"][0]["code"], "fixed_relation_conflict")

    def test_reports_fixed_credit_conflict(self):
        credit = {"course_credits": {"A": 3, "B": 3}, "max_per_term": {"T1": 3, "T2": 6, "T3": 6}}
        moves = [{"course_code": "A", "term_code": "T1"}, {"course_code": "B", "term_code": "T1"}]
        result = solve_and_validate_toy(["A", "B"], self.terms, [], fixed_courses=moves, credit_constraints=credit)
        self.assertEqual(result["diagnostics"]["findings"][0]["code"], "fixed_courses_exceed_credit_limit")

    def test_disabled_term_and_unknown_course_are_rejected(self):
        for move in ({"course_code": "A", "term_code": "S"}, {"course_code": "X", "term_code": "T1"}):
            with self.assertRaises(ValueError):
                solve_and_validate_toy(["A", "B"], self.terms, self.relations, fixed_courses=[move])

    def test_independent_validator_detects_ignored_move(self):
        result = {"scope": "synthetic_prototype_not_graduation_plan", "status": "feasible",
                  "terms": [{"code": "T1", "courses": ["A"]}, {"code": "T2", "courses": ["B"]}]}
        validation = validate_toy_schedule(["A", "B"], self.terms, self.relations, None, result,
                                           fixed_courses=[{"course_code": "B", "term_code": "T3"}])
        self.assertFalse(validation["valid"])
        self.assertIn("fixed_course_not_respected", [x["code"] for x in validation["issues"]])

    def test_moving_optional_course_selects_it(self):
        credits = {"course_credits": {"A": 3, "B": 3}, "max_per_term": {"T1": 6, "T2": 6, "T3": 6}}
        groups = {"optional_courses": ["B"], "listed_groups": [], "free_elective_credits": 0}
        result = solve_and_validate_toy(["A", "B"], self.terms, [], credit_constraints=credits,
                                        group_constraints=groups, fixed_courses=[{"course_code": "B", "term_code": "T2"}])
        self.assertTrue(result["schedule_accepted"])
        self.assertIn("B", result["solver_result"]["terms"][1]["courses"])
