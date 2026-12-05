import unittest

from pods.scenario import normalize_scenario


class ScenarioTest(unittest.TestCase):
    def test_summer_off_by_default_and_can_be_enabled(self):
        plan = normalize_scenario({"terms": [{"code": "261", "kind": "main"},
                                             {"code": "263", "kind": "summer"},
                                             {"code": "273", "kind": "summer", "enabled": True}]})
        self.assertEqual([t["enabled"] for t in plan["terms"]], [True, False, True])

    def test_move_into_disabled_summer_stays_in_draft_with_reason(self):
        plan = normalize_scenario({"terms": [{"code": "263", "kind": "summer"}],
                                   "course_moves": [{"course_code": "co2001", "term_code": "263"}]})
        self.assertEqual(plan["course_moves"], [{"course_code": "CO2001", "term_code": "263"}])
        self.assertIn("course_move_term_disabled", [i["code"] for i in plan["issues"]])

    def test_conflicting_credit_preferences_are_kept_and_explained(self):
        plan = normalize_scenario({"terms": [{"code": "261", "kind": "main", "credit_preference":
                                             {"minimum": 18, "desired": 10, "maximum": 12}}]})
        self.assertEqual(plan["terms"][0]["credit_preference"]["minimum"], "18")
        self.assertEqual({x["code"] for x in plan["issues"]},
                         {"credit_minimum_above_maximum", "desired_credits_outside_range"})

    def test_two_drafts_remain_independent(self):
        source = {"terms": [{"code": "263", "kind": "summer"}], "current_course_assumptions": {"A": "pass"}}
        a = normalize_scenario(source)
        b = normalize_scenario(source)
        a["terms"][0]["enabled"] = True
        a["current_course_assumptions"]["A"] = "fail"
        self.assertFalse(b["terms"][0]["enabled"])
        self.assertEqual(b["current_course_assumptions"]["A"], "pass")
        self.assertNotIn("enabled", source["terms"][0])

    def test_graduation_target_and_move_unknown_term_are_kept(self):
        plan = normalize_scenario({"terms": [{"code": "261", "kind": "main"}], "graduation_term": "262",
                                   "course_moves": [{"course_code": "A", "term_code": "262"}]})
        self.assertEqual(plan["graduation_term"], "262")
        self.assertEqual(plan["course_moves"][0]["term_code"], "262")
        self.assertEqual({x["code"] for x in plan["issues"]}, {"graduation_term_missing", "course_move_term_missing"})

    def test_bad_values_and_unsupported_fields_are_rejected(self):
        for value in (-1, "NaN", True, "1.5"):
            with self.assertRaises(ValueError):
                normalize_scenario({"terms": [{"code": "261", "kind": "main", "credit_preference": {"desired": value}}]})
        with self.assertRaises(ValueError):
            normalize_scenario({"terms": [], "course_moves": [{"course_code": "A", "term_code": "1"}, {"course_code": "a", "term_code": "2"}]})


if __name__ == "__main__":
    unittest.main()
