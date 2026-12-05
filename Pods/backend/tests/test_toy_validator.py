import importlib.util
import unittest
from unittest.mock import patch

from pods.toy_validator import validate_toy_schedule


TERMS = [{"code": "T1", "enabled": True}, {"code": "S", "enabled": False}, {"code": "T2", "enabled": True}]
RELATIONS = [{"course": "B", "related_course": "A", "type": "prerequisite"},
             {"course": "C", "related_course": "B", "type": "corequisite"}]


def result(terms, status="feasible"):
    return {"scope": "synthetic_prototype_not_graduation_plan", "status": status, "terms": terms}


class ToyValidatorTest(unittest.TestCase):
    def test_valid_schedule_and_completed_prerequisite(self):
        plan = result([{"code": "T1", "courses": ["A"]}, {"code": "T2", "courses": ["B", "C"]}])
        self.assertTrue(validate_toy_schedule(["A", "B", "C"], TERMS, RELATIONS, None, plan)["valid"])
        passed = result([{"code": "T1", "courses": ["B", "C"]}])
        self.assertTrue(validate_toy_schedule(["B", "C"], TERMS, RELATIONS, ["A"], passed)["valid"])

    def test_detects_bad_prerequisite_and_corequisite_order(self):
        plan = result([{"code": "T1", "courses": ["B", "C"]}, {"code": "T2", "courses": ["A"]}])
        actual = validate_toy_schedule(["A", "B", "C"], TERMS, RELATIONS, None, plan)
        self.assertFalse(actual["valid"])
        self.assertEqual([x["relation_type"] for x in actual["issues"] if x["code"] == "relation_order_violation"], ["prerequisite"])
        plan = result([{"code": "T1", "courses": ["A", "C"]}, {"code": "T2", "courses": ["B"]}])
        actual = validate_toy_schedule(["A", "B", "C"], TERMS, RELATIONS, None, plan)
        self.assertIn("corequisite", [x["relation_type"] for x in actual["issues"] if x["code"] == "relation_order_violation"])

    def test_missing_duplicate_unexpected_and_disabled_are_reported(self):
        plan = result([{"code": "T1", "courses": ["A", "A", "EXTRA"]}, {"code": "S", "courses": ["B"]}])
        actual = validate_toy_schedule(["A", "B", "C"], TERMS, RELATIONS, None, plan)
        self.assertTrue({"course_scheduled_multiple_times", "missing_course", "unexpected_course", "disabled_term"}
                        .issubset({issue["code"] for issue in actual["issues"]}))

    def test_infeasible_or_unknown_does_not_get_validated_as_a_plan(self):
        for status in ("unknown", "infeasible"):
            actual = validate_toy_schedule(["A"], TERMS, [], None, result(None, status))
            self.assertIsNone(actual["valid"])
            self.assertEqual(actual["reason"], "no_schedule_to_validate")

    def test_unrecognized_relation_or_wrong_scope_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_toy_schedule(["A", "B"], TERMS,
                                  [{"course": "B", "related_course": "A", "type": "prior"}], None,
                                  result([]))
        with self.assertRaises(ValueError):
            validate_toy_schedule(["A"], TERMS, [], None, {"status": "feasible", "terms": []})

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools chưa cài trong Python này")
    def test_generated_solver_plan_passes_independent_validator(self):
        from pods.toy_solver import solve_toy
        plan = solve_toy(["A", "B", "C"], TERMS, RELATIONS)
        self.assertTrue(validate_toy_schedule(["A", "B", "C"], TERMS, RELATIONS, None, plan)["valid"])

    def test_pipeline_does_not_accept_invalid_or_missing_solution(self):
        from pods.toy_pipeline import solve_and_validate_toy
        wrong = result([{"code": "T1", "courses": ["A", "B", "C"]}])
        with patch("pods.toy_pipeline.solve_toy", return_value=wrong):
            output = solve_and_validate_toy(["A", "B", "C"], TERMS, RELATIONS)
            self.assertFalse(output["schedule_accepted"])
            self.assertFalse(output["validation"]["valid"])
        with patch("pods.toy_pipeline.solve_toy", return_value=result(None, "unknown")):
            output = solve_and_validate_toy(["A", "B", "C"], TERMS, RELATIONS)
            self.assertFalse(output["schedule_accepted"])
            self.assertIsNone(output["validation"]["valid"])


if __name__ == "__main__":
    unittest.main()
