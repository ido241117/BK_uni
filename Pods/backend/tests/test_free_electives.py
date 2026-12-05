import unittest
from decimal import Decimal

from pods.free_electives import free_elective_requirement, prepare_free_elective_candidates


class FreeElectiveTest(unittest.TestCase):
    def test_recommends_credit_requirement_without_specific_courses(self):
        result = free_elective_requirement("90241", 9, 3)
        self.assertEqual(result["reported_remaining_credits"], Decimal(6))
        self.assertEqual(result["recommendation_kind"], "credit_requirement")
        self.assertEqual(result["recommended_courses"], [])

    def test_missing_or_excess_credits_are_handled_without_course_allocation(self):
        self.assertIsNone(free_elective_requirement("g", 9, None)["reported_remaining_credits"])
        self.assertEqual(free_elective_requirement("g", 9, 14)["reported_remaining_credits"], Decimal(0))

    def test_more_credits_than_required_are_preserved_unallocated(self):
        candidates = [
            {"record_id": "a", "course_code": "IM3047", "credits": 3, "status": "completed"},
            {"record_id": "b", "course_code": "EX1001", "credits": 4, "status": "planned"},
            {"record_id": "c", "course_code": "EX1002", "credits": 4, "status": "planned"},
            {"record_id": "d", "course_code": "EX1003", "credits": 3, "status": "planned"},
        ]
        result = prepare_free_elective_candidates("90241", 9, candidates)
        self.assertEqual(len(result["candidates"]), 4)
        self.assertEqual(sum(item["credits"] for item in result["candidates"]), Decimal(14))
        self.assertTrue(all(item["allocation"] == "undecided" for item in result["candidates"]))
        self.assertTrue(all(item["eligibility"] == "unverified" for item in result["candidates"]))

    def test_same_course_can_have_multiple_attempts_and_unknown_credits(self):
        result = prepare_free_elective_candidates("group", None, [
            {"record_id": "attempt-1", "course_code": "A", "credits": 3, "status": "completed"},
            {"record_id": "attempt-2", "course_code": "A", "credits": None, "status": "in_progress"},
        ])
        self.assertEqual(len(result["candidates"]), 2)
        self.assertIsNone(result["candidates"][1]["credits"])
        self.assertIsNone(result["required_credits"])

    def test_rejects_duplicate_record_ids_and_invalid_credits(self):
        row = {"record_id": "a", "course_code": "A", "credits": 3, "status": "planned"}
        with self.assertRaises(ValueError):
            prepare_free_elective_candidates("g", 9, [row, row])
        with self.assertRaises(ValueError):
            prepare_free_elective_candidates("g", 9, [{**row, "credits": -1}])


if __name__ == "__main__":
    unittest.main()
