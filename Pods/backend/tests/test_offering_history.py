import unittest

from pods.offering_history import history_for_course, previous_terms, soft_penalties_from_history


class OfferingHistoryTest(unittest.TestCase):
    def test_previous_six_terms_include_summer_and_exclude_target(self):
        self.assertEqual(previous_terms("20262"), ["261", "253", "252", "251", "243", "242"])
        self.assertEqual(previous_terms("261", 2), ["253", "252"])

    def test_missing_record_and_missing_term_are_distinct(self):
        courses = [{"id": "1", "code": "A"}, {"id": "2", "code": "B"}]
        records = [{"course_id": "1", "semester_code": "261"}, {"course_id": "2", "semester_code": "253"}]
        out = history_for_course("a", "20262", courses, records, 3)
        self.assertEqual([row["status"] for row in out["history"]], ["recorded", "not_recorded", "term_not_in_dataset"])
        self.assertEqual(out["scope"], "historical_records_not_future_availability")

    def test_unknown_and_duplicate_course_codes_are_never_claimed_closed(self):
        courses = [{"id": "1", "code": "A"}, {"id": "2", "code": "A"}]
        records = [{"course_id": "1", "semester_code": "261"}]
        self.assertEqual(history_for_course("A", "262", courses, records, 1)["history"][0]["status"], "ambiguous_course_code")
        self.assertEqual(history_for_course("Z", "262", courses, records, 1)["history"][0]["status"], "course_not_found")

    def test_bad_term_does_not_wrap_century_or_assume_calendar(self):
        for term in ("2630", "264", "xx1", "19001", "001"):
            with self.subTest(term=term), self.assertRaises(ValueError):
                previous_terms(term)

    def test_soft_score_uses_same_kind_only_when_coverage_is_verified(self):
        courses = [{"id": "1", "code": "A"}, {"id": "2", "code": "B"}]
        records = [{"course_id": "1", "semester_code": "252"}, {"course_id": "2", "semester_code": "242"}]
        window = history_for_course("A", "20262", courses, records)
        items = [{"course_code": "A", "plan_term": "20262", "window": window}]
        self.assertEqual(soft_penalties_from_history(items, []), [])
        self.assertEqual(soft_penalties_from_history(items, ["252"]), [])
        self.assertEqual(soft_penalties_from_history(items, ["252", "242"]),
                         [{"course_code": "A", "term_code": "20262", "penalty": 1}])

    def test_incomplete_source_and_mismatched_window_do_not_become_constraints(self):
        courses = [{"id": "1", "code": "A"}]
        records = [{"course_id": "1", "semester_code": "252"}]
        window = history_for_course("A", "20262", courses, records)
        items = [{"course_code": "A", "plan_term": "20262", "window": window}]
        self.assertEqual(soft_penalties_from_history(items, ["252", "242"]), [])
        items[0]["plan_term"] = "20261"
        with self.assertRaises(ValueError):
            soft_penalties_from_history(items, ["252", "242"])
