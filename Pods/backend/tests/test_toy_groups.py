import importlib.util
import unittest

from pods.toy_validator import validate_toy_schedule


TERMS = [{"code": "T1", "enabled": True}, {"code": "S", "enabled": False}, {"code": "T2", "enabled": True}]
CREDITS = {"course_credits": {"A": 3, "B": 3, "C": 3}, "max_per_term": {"T1": 6, "T2": 6}}
GROUPS = {"optional_courses": ["B", "C"], "listed_groups": [
    {"id": "g", "course_codes": ["B", "C"], "minimum_credits": 3}], "free_elective_credits": 3}


def plan(terms):
    return {"scope": "synthetic_prototype_not_graduation_plan", "status": "feasible", "terms": terms}


class GroupValidationTest(unittest.TestCase):
    def test_missing_listed_group_and_free_credits_are_reported(self):
        result = plan([{"code": "T1", "courses": ["A"], "free_elective_credits_thousandths": 0},
                       {"code": "T2", "courses": [], "free_elective_credits_thousandths": 0}])
        report = validate_toy_schedule(["A", "B", "C"], TERMS, [], None, result, CREDITS, GROUPS)
        self.assertEqual({x["code"] for x in report["issues"]},
                         {"listed_group_credits_insufficient", "free_elective_credits_mismatch"})

    def test_free_credits_count_towards_term_load(self):
        result = plan([{"code": "T1", "courses": ["A", "B"], "free_elective_credits_thousandths": 3000},
                       {"code": "T2", "courses": [], "free_elective_credits_thousandths": 0}])
        report = validate_toy_schedule(["A", "B", "C"], TERMS, [], None, result, CREDITS, GROUPS)
        self.assertIn("credit_maximum_exceeded", [x["code"] for x in report["issues"]])

    def test_optional_prerequisite_required_when_dependent_selected(self):
        result = plan([{"code": "T1", "courses": ["A"], "free_elective_credits_thousandths": 0},
                       {"code": "T2", "courses": ["B"], "free_elective_credits_thousandths": 3000}])
        relations = [{"course": "B", "related_course": "C", "type": "prerequisite"}]
        report = validate_toy_schedule(["A", "B", "C"], TERMS, relations, None, result, CREDITS, GROUPS)
        self.assertIn("related_optional_course_missing", [x["code"] for x in report["issues"]])

    def test_overlapping_groups_are_rejected_not_double_counted(self):
        groups = {**GROUPS, "listed_groups": GROUPS["listed_groups"] + [
            {"id": "g2", "course_codes": ["B"], "minimum_credits": 3}]}
        with self.assertRaises(ValueError):
            validate_toy_schedule(["A", "B", "C"], TERMS, [], None, plan([]), CREDITS, groups)


@unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools chưa cài trong Python này")
class GroupSolverTest(unittest.TestCase):
    def test_selects_listed_courses_and_schedules_free_credit_placeholder(self):
        from pods.toy_pipeline import solve_and_validate_toy
        result = solve_and_validate_toy(["A", "B", "C"], TERMS, [], credit_constraints=CREDITS, group_constraints=GROUPS)
        self.assertTrue(result["schedule_accepted"])
        rows = result["solver_result"]["terms"]
        selected = {c for row in rows for c in row["courses"]}
        self.assertIn("A", selected)
        self.assertTrue(selected.intersection({"B", "C"}))
        self.assertEqual(sum(row["free_elective_credits_thousandths"] for row in rows), 3000)
        self.assertNotIn("S", [row["code"] for row in rows])

    def test_insufficient_eligible_credits_is_infeasible(self):
        from pods.toy_pipeline import solve_and_validate_toy
        groups = {**GROUPS, "listed_groups": [{"id": "g", "course_codes": ["B", "C"], "minimum_credits": 7}]}
        result = solve_and_validate_toy(["A", "B", "C"], TERMS, [], credit_constraints=CREDITS, group_constraints=groups)
        self.assertEqual(result["solver_result"]["status"], "infeasible")
        self.assertIsNone(result["validation"]["valid"])

    def test_selected_optional_course_enforces_its_prerequisite(self):
        from pods.toy_pipeline import solve_and_validate_toy
        groups = {"optional_courses": ["B", "C"], "listed_groups": [
            {"id": "g", "course_codes": ["B"], "minimum_credits": 3}], "free_elective_credits": 0}
        relation = [{"course": "B", "related_course": "C", "type": "prerequisite"}]
        result = solve_and_validate_toy(["A", "B", "C"], TERMS, relation, credit_constraints=CREDITS, group_constraints=groups)
        self.assertTrue(result["schedule_accepted"])
        positions = {c: i for i, row in enumerate(result["solver_result"]["terms"]) for c in row["courses"]}
        self.assertLess(positions["C"], positions["B"])

    def test_unused_optional_course_does_not_force_its_prerequisite(self):
        from pods.toy_pipeline import solve_and_validate_toy
        groups = {"optional_courses": ["B", "C"], "listed_groups": [], "free_elective_credits": 0}
        credits = {"course_credits": {"A": 3, "B": 3, "C": 3}, "max_per_term": {"T1": 3, "T2": 3}}
        relation = [{"course": "B", "related_course": "C", "type": "prerequisite"}]
        result = solve_and_validate_toy(["A", "B", "C"], TERMS, relation, credit_constraints=credits, group_constraints=groups)
        self.assertTrue(result["schedule_accepted"])
        selected = {c for term in result["solver_result"]["terms"] for c in term["courses"]}
        self.assertNotIn("B", selected)

    def test_free_elective_term_is_included_in_completion_objective(self):
        from pods.toy_pipeline import solve_and_validate_toy
        credits = {"course_credits": {"A": 0}, "max_per_term": {"T1": 3, "T2": 3}}
        groups = {"optional_courses": [], "listed_groups": [], "free_elective_credits": 3}
        result = solve_and_validate_toy(["A"], TERMS, [], credit_constraints=credits, group_constraints=groups)
        self.assertTrue(result["schedule_accepted"])
        self.assertEqual(result["solver_result"]["terms"][0]["free_elective_credits_thousandths"], 3000)


if __name__ == "__main__":
    unittest.main()
