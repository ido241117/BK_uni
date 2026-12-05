import importlib.util
import unittest

from pods.toy_credits import normalize_toy_credits
from pods.toy_validator import validate_toy_schedule


TERMS = [{"code": "T1", "enabled": True}, {"code": "T2", "enabled": True}]


class ToyCreditInputTest(unittest.TestCase):
    def test_missing_or_invalid_credits_are_not_assumed_zero(self):
        bad = [
            {"course_credits": {"A": 3}, "max_per_term": {"T1": 6}},
            {"course_credits": {"A": None}, "max_per_term": {"T1": 6, "T2": 6}},
            {"course_credits": {"A": -1}, "max_per_term": {"T1": 6, "T2": 6}},
            {"course_credits": {"A": "1.00000000000000000000000001"}, "max_per_term": {"T1": 6, "T2": 6}},
        ]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_toy_credits(value, ["A"], ["T1", "T2"])

    def test_decimal_credits_are_scaled_exactly(self):
        values = normalize_toy_credits({"course_credits": {"A": "1.5000"}, "max_per_term": {"T1": "2.125"}}, ["A"], ["T1"])
        self.assertEqual(values, ({"A": 1500}, {"T1": 2125}))

    def test_independent_validator_catches_excess_credits(self):
        result = {"scope": "synthetic_prototype_not_graduation_plan", "status": "feasible",
                  "terms": [{"code": "T1", "courses": ["A", "B"]}, {"code": "T2", "courses": []}]}
        limits = {"course_credits": {"A": 4, "B": 3}, "max_per_term": {"T1": 6, "T2": 6}}
        check = validate_toy_schedule(["A", "B"], TERMS, [], None, result, limits)
        self.assertFalse(check["valid"])
        issue = next(x for x in check["issues"] if x["code"] == "credit_maximum_exceeded")
        self.assertEqual((issue["credits_thousandths"], issue["maximum_thousandths"]), (7000, 6000))


@unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools chưa cài trong Python này")
class ToyCreditSolverTest(unittest.TestCase):
    def test_solver_splits_course_load_and_validator_accepts(self):
        from pods.toy_pipeline import solve_and_validate_toy
        limits = {"course_credits": {"A": 3, "B": 3, "C": 3}, "max_per_term": {"T1": 6, "T2": 6}}
        result = solve_and_validate_toy(["A", "B", "C"], TERMS, [], credit_constraints=limits)
        self.assertTrue(result["schedule_accepted"])
        self.assertEqual([len(x["courses"]) for x in result["solver_result"]["terms"]], [2, 1])

    def test_course_too_large_is_infeasible_in_this_model(self):
        from pods.toy_pipeline import solve_and_validate_toy
        limits = {"course_credits": {"A": 7}, "max_per_term": {"T1": 6, "T2": 6}}
        result = solve_and_validate_toy(["A"], TERMS, [], credit_constraints=limits)
        self.assertEqual(result["solver_result"]["status"], "infeasible")
        self.assertFalse(result["schedule_accepted"])
        self.assertIsNone(result["validation"]["valid"])


if __name__ == "__main__":
    unittest.main()
