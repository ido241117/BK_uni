import importlib.util
import unittest

from pods.toy_solver import solve_toy


@unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools chưa được cài trong Python này")
class ToySolverTest(unittest.TestCase):
    def test_prerequisite_before_and_corequisite_no_later_than_course(self):
        terms = [{"code": "T1", "enabled": True}, {"code": "S", "enabled": False}, {"code": "T2", "enabled": True}]
        result = solve_toy(["A", "B", "C"], terms, [
            {"course": "B", "related_course": "A", "type": "prerequisite"},
            {"course": "C", "related_course": "B", "type": "corequisite"},
        ])
        self.assertEqual(result["status"], "optimal")
        positions = {c: i for i, term in enumerate(result["terms"]) for c in term["courses"]}
        self.assertLess(positions["A"], positions["B"])
        self.assertLessEqual(positions["B"], positions["C"])
        self.assertNotIn("S", [term["code"] for term in result["terms"]])

    def test_conflicting_prerequisites_are_infeasible(self):
        result = solve_toy(["A", "B"], [{"code": "T1", "enabled": True}, {"code": "T2", "enabled": True}], [
            {"course": "B", "related_course": "A", "type": "prerequisite"},
            {"course": "A", "related_course": "B", "type": "prerequisite"},
        ])
        self.assertEqual(result["status"], "infeasible")
        self.assertIsNone(result["terms"])

    def test_completed_prerequisite_does_not_get_scheduled_again(self):
        result = solve_toy(["B"], [{"code": "T1", "enabled": True}],
                           [{"course": "B", "related_course": "A", "type": "prerequisite"}], completed=["A"])
        self.assertEqual(result["terms"][0]["courses"], ["B"])

    def test_unknown_or_missing_relations_are_not_silently_ignored(self):
        terms = [{"code": "T1", "enabled": True}]
        for edge in ({"course": "B", "related_course": "A", "type": "prior"},
                     {"course": "B", "related_course": "MISSING", "type": "prerequisite"}):
            with self.assertRaises(ValueError):
                solve_toy(["A", "B"], terms, [edge])


if __name__ == "__main__":
    unittest.main()
