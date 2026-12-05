import copy
import importlib.util
import unittest

from pods.allocation_solver import solve_allocation_experiment
from pods.allocation_validator import validate_allocation_experiment
from pods.allocation_pipeline import solve_and_validate_allocation


def example():
    return {"courses": [{"code": c, "credits": 3, "mandatory": False} for c in ("A", "B", "C")],
            "groups": [{"id": "G1", "courses": ["A", "B"], "remaining_credits": 3},
                       {"id": "G2", "courses": ["A", "C"], "remaining_credits": 3}],
            "terms": [{"code": "T1", "enabled": True, "max_credits": 6},
                      {"code": "S", "enabled": False, "max_credits": 6},
                      {"code": "T2", "enabled": True, "max_credits": 6}],
            "relations": [], "completed": [], "free_credits": 0, "moves": []}


@unittest.skipUnless(importlib.util.find_spec("ortools"), "OR-Tools unavailable")
class AllocationTest(unittest.TestCase):
    def test_overlap_does_not_double_count_and_uses_minimum_courses(self):
        data = example()
        result = solve_allocation_experiment(data)
        self.assertEqual(result["status"], "optimal")
        self.assertTrue(validate_allocation_experiment(data, result)["valid"])
        allocated = sum(result["allocations"].values(), [])
        self.assertEqual(len(allocated), 2)
        self.assertEqual(len(set(allocated)), 2)
        self.assertEqual(sum(len(t["courses"]) for t in result["terms"]), 2)
        self.assertNotIn("S", [t["code"] for t in result["terms"]])

    def test_same_single_course_cannot_fulfill_two_groups(self):
        data = example()
        data["groups"][0]["courses"] = ["A"]
        data["groups"][1]["courses"] = ["A"]
        result = solve_allocation_experiment(data)
        self.assertEqual(result["status"], "infeasible")
        self.assertIsNone(validate_allocation_experiment(data, result)["valid"])

    def test_validator_rejects_double_allocation(self):
        data = example()
        result = solve_allocation_experiment(data)
        bad = copy.deepcopy(result)
        bad["allocations"] = {"G1": ["A"], "G2": ["A"]}
        check = validate_allocation_experiment(data, bad)
        self.assertFalse(check["valid"])
        self.assertIn("course_allocated_multiple_times", [x["code"] for x in check["issues"]])

    def test_free_credits_count_against_capacity(self):
        data = example()
        data["free_credits"] = 6
        result = solve_allocation_experiment(data)
        self.assertTrue(validate_allocation_experiment(data, result)["valid"])
        self.assertEqual(sum(t["free_credits_thousandths"] for t in result["terms"]), 6000)

    def test_group_minimum_course_count_is_enforced_alongside_credits(self):
        data = example()
        data["groups"] = [{"id": "G", "courses": ["A", "B", "C"], "remaining_credits": 3, "remaining_courses": 2}]
        result = solve_and_validate_allocation(data)
        self.assertTrue(result["schedule_accepted"])
        self.assertGreaterEqual(len(result["result"]["allocations"]["G"]), 2)
        bad = copy.deepcopy(result["result"])
        bad["allocations"]["G"] = bad["allocations"]["G"][:1]
        check = validate_allocation_experiment(data, bad)
        self.assertIn("group_course_count_shortfall", [x["code"] for x in check["issues"]])

    def test_invalid_minimum_course_count_is_rejected(self):
        for value in (-1, 1.5, True, "2"):
            data = example()
            data["groups"][0]["remaining_courses"] = value
            with self.assertRaises(ValueError):
                solve_allocation_experiment(data)

    def test_relation_and_fixed_move_are_enforced(self):
        data = example()
        data["relations"] = [{"course": "C", "related_course": "A", "type": "prerequisite"}]
        data["moves"] = [{"course_code": "C", "term_code": "T1"}]
        result = solve_allocation_experiment(data)
        self.assertEqual(result["status"], "infeasible")

    def test_missing_relation_is_rejected(self):
        data = example()
        data["relations"] = [{"course": "A", "related_course": "UNKNOWN", "type": "prerequisite"}]
        with self.assertRaises(ValueError):
            solve_allocation_experiment(data)

    def test_pipeline_only_accepts_independently_validated_schedule(self):
        data = example()
        result = solve_and_validate_allocation(data)
        self.assertTrue(result["schedule_accepted"])
        data["groups"][0]["courses"] = ["A"]
        data["groups"][1]["courses"] = ["A"]
        result = solve_and_validate_allocation(data)
        self.assertFalse(result["schedule_accepted"])
        self.assertIsNone(result["validation"]["valid"])

    def test_prior_evidence_may_be_failed_course_and_not_a_pass(self):
        data = example()
        data["courses"] = [{"code": "B", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["relations"] = [{"course": "B", "related_course": "A", "type": "prior"}]
        data["prior_completed"] = ["A"]
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        data["relations"][0]["type"] = "prerequisite"
        with self.assertRaises(ValueError):
            solve_and_validate_allocation(data)

    def test_future_prior_must_be_strictly_earlier(self):
        data = example()
        data["groups"] = []
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True},
                           {"code": "B", "credits": 3, "mandatory": True}]
        data["relations"] = [{"course": "B", "related_course": "A", "type": "prior"}]
        data["moves"] = [{"course_code": "A", "term_code": "T1"}, {"course_code": "B", "term_code": "T1"}]
        self.assertEqual(solve_allocation_experiment(data)["status"], "infeasible")
        data["moves"][1]["term_code"] = "T2"
        self.assertTrue(solve_and_validate_allocation(data)["schedule_accepted"])

    def test_finish_earlier_takes_priority_over_fewer_courses(self):
        data = example()
        data["courses"] = [{"code": "D", "credits": 0, "mandatory": True},
                           {"code": "A", "credits": 6, "mandatory": False},
                           {"code": "B", "credits": 3, "mandatory": False},
                           {"code": "C", "credits": 3, "mandatory": False}]
        data["groups"] = [{"id": "G", "courses": ["A", "B", "C"], "remaining_credits": 6}]
        data["relations"] = [{"course": "A", "related_course": "D", "type": "prerequisite"}]
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        terms = out["result"]["terms"]
        self.assertEqual(set(terms[0]["courses"]), {"B", "C", "D"})
        self.assertEqual(terms[1]["courses"], [])

    def test_soft_credit_preferences_balance_when_finish_term_is_the_same(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True},
                           {"code": "B", "credits": 3, "mandatory": True},
                           {"code": "C", "credits": 3, "mandatory": True},
                           {"code": "D", "credits": 0, "mandatory": True}]
        data["groups"] = []
        data["relations"] = [{"course": "A", "related_course": "D", "type": "prerequisite"}]
        data["credit_preferences"] = {"T1": {"desired": 6}, "T2": {"desired": 3}}
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        reports = {row["term"]: row for row in out["result"]["preference_results"]}
        self.assertEqual(reports["T1"]["actual_thousandths"], 6000)
        self.assertEqual(reports["T2"]["actual_thousandths"], 3000)
        self.assertEqual(reports["T1"]["desired_difference_thousandths"], 0)

    def test_soft_preference_violation_does_not_make_schedule_infeasible(self):
        data = example()
        data["credit_preferences"] = {"T1": {"minimum": 9, "desired": 9}}
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(out["result"]["preference_results"][0]["below_minimum_thousandths"], 3000)
        self.assertIn("hard_credit_limit_below_preferred_minimum", out["result"]["preference_results"][0]["direct_reasons"])
        self.assertFalse(out["result"]["preference_results"][0]["explanation_complete"])

    def test_target_allows_spreading_work_to_meet_credit_preferences(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True},
                           {"code": "B", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["credit_preferences"] = {"T1": {"desired": 3}, "T2": {"desired": 3}}
        early = solve_and_validate_allocation(data)
        self.assertEqual(len(early["result"]["terms"][0]["courses"]), 2)
        data["target_term"] = "T2"
        target = solve_and_validate_allocation(data)
        self.assertTrue(target["schedule_accepted"])
        self.assertEqual([len(t["courses"]) for t in target["result"]["terms"]], [1, 1])

    def test_target_lateness_takes_priority_over_credit_preferences(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True},
                           {"code": "B", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["target_term"] = "T1"
        data["credit_preferences"] = {"T1": {"desired": 3}, "T2": {"desired": 3}}
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(len(out["result"]["terms"][0]["courses"]), 2)

    def test_validator_detects_misreported_preference(self):
        data = example()
        data["credit_preferences"] = {"T1": {"desired": 3}}
        out = solve_and_validate_allocation(data)
        bad = copy.deepcopy(out["result"])
        bad["preference_results"][0]["actual_thousandths"] += 1000
        check = validate_allocation_experiment(data, bad)
        self.assertIn("credit_preference_report_mismatch", [x["code"] for x in check["issues"]])

    def test_free_elective_without_listed_course_can_be_planned(self):
        data = example()
        data["courses"] = []
        data["groups"] = []
        data["free_credits"] = 3
        data["credit_preferences"] = {"T1": {"desired": 3}}
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(out["result"]["terms"][0]["free_credits_thousandths"], 3000)

    def test_unknown_offering_is_not_treated_as_closed(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(out["result"]["offering_assessments"][0]["status"], "unknown")

    def test_confirmed_closed_term_is_avoided_and_unknown_is_preserved(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["offerings"] = [{"course_code": "A", "term_code": "T1", "status": "confirmed_closed"}]
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(out["result"]["terms"][1]["courses"], ["A"])
        self.assertEqual(out["result"]["offering_assessments"][0]["status"], "unknown")

    def test_move_to_confirmed_closed_term_is_diagnosed(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["moves"] = [{"course_code": "A", "term_code": "T1"}]
        data["offerings"] = [{"course_code": "A", "term_code": "T1", "status": "confirmed_closed"}]
        out = solve_and_validate_allocation(data)
        self.assertEqual(out["result"]["status"], "infeasible")
        self.assertEqual(out["diagnostics"]["findings"][0]["code"], "fixed_course_confirmed_closed")
        self.assertFalse(out["diagnostics"]["complete_explanation"])

    def test_validator_catches_closed_course_and_falsified_offering_assessment(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        out = solve_and_validate_allocation(data)
        data["offerings"] = [{"course_code": "A", "term_code": "T1", "status": "confirmed_closed"}]
        check = validate_allocation_experiment(data, out["result"])
        self.assertIn("course_confirmed_closed", [x["code"] for x in check["issues"]])
        self.assertIn("offering_assessment_mismatch", [x["code"] for x in check["issues"]])

    def test_duplicate_or_bad_offering_is_rejected(self):
        data = example()
        data["offerings"] = [{"course_code": "A", "term_code": "T1", "status": "unknown"}] * 2
        with self.assertRaises(ValueError):
            solve_allocation_experiment(data)
        data["offerings"] = [{"course_code": "A", "term_code": "T1", "status": "historically_closed"}]
        with self.assertRaises(ValueError):
            solve_allocation_experiment(data)

    def test_history_preference_is_soft_and_can_be_overridden_by_a_move(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["target_term"] = "T2"
        data["offering_penalties"] = [{"course_code": "A", "term_code": "T1", "penalty": 2}]
        preferred = solve_and_validate_allocation(data)
        self.assertTrue(preferred["schedule_accepted"])
        self.assertEqual(preferred["result"]["terms"][1]["courses"], ["A"])
        data["moves"] = [{"course_code": "A", "term_code": "T1"}]
        moved = solve_and_validate_allocation(data)
        self.assertTrue(moved["schedule_accepted"])
        self.assertEqual(moved["result"]["terms"][0]["courses"], ["A"])

    def test_missing_history_contributes_no_invented_penalty(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["target_term"] = "T2"
        data["offering_penalties"] = []
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(out["result"]["terms"][0]["courses"], ["A"])

    def test_credit_preference_takes_priority_over_offering_history(self):
        data = example()
        data["courses"] = [{"code": "A", "credits": 3, "mandatory": True}]
        data["groups"] = []
        data["target_term"] = "T2"
        data["credit_preferences"] = {"T1": {"desired": 3}, "T2": {"desired": 0}}
        data["offering_penalties"] = [{"course_code": "A", "term_code": "T1", "penalty": 100}]
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertEqual(out["result"]["terms"][0]["courses"], ["A"])

    def test_free_credit_is_not_split_into_thousandths_to_fit_preferences(self):
        data = example()
        data["courses"] = []
        data["groups"] = []
        data["free_credits"] = 3
        data["target_term"] = "T2"
        data["credit_preferences"] = {"T1": {"desired": 1}, "T2": {"desired": 2}}
        out = solve_and_validate_allocation(data)
        self.assertTrue(out["schedule_accepted"])
        self.assertTrue(all(t["free_credits_thousandths"] % 1000 == 0 for t in out["result"]["terms"]))
        self.assertEqual([t["free_credits_thousandths"] for t in out["result"]["terms"]], [1000, 2000])

    def test_fractional_free_total_is_rejected(self):
        data = example()
        data["courses"] = []
        data["groups"] = []
        data["free_credits"] = "1.5"
        with self.assertRaises(ValueError):
            solve_allocation_experiment(data)

    def test_fractional_course_group_cap_and_preference_are_rejected(self):
        for field in ("course", "group", "cap", "preference"):
            data = example()
            if field == "course":
                data["courses"][0]["credits"] = "1.5"
            elif field == "group":
                data["groups"][0]["remaining_credits"] = "1.5"
            elif field == "cap":
                data["terms"][0]["max_credits"] = "1.5"
            else:
                data["credit_preferences"] = {"T1": {"desired": "1.5"}}
            with self.subTest(field=field), self.assertRaises(ValueError):
                solve_allocation_experiment(data)

    def test_validator_rejects_wrong_free_credit_step(self):
        data = example()
        data["courses"] = []
        data["groups"] = []
        data["free_credits"] = 3
        out = solve_and_validate_allocation(data)
        bad = copy.deepcopy(out["result"])
        bad["terms"][0]["free_credits_thousandths"] = 1500
        bad["terms"][1]["free_credits_thousandths"] = 1500
        check = validate_allocation_experiment(data, bad)
        self.assertIn("free_credit_step_mismatch", [x["code"] for x in check["issues"]])
