import copy
import unittest

from pods.group_rules_preview import compare_source_group_rules
from pods.progress import normalize_progress


def source():
    return normalize_progress({"code": "200", "data": [
        {"khoikienthucid": 1, "loainhomkhoikienthuc": "MAIN", "khoikienthucbatbuoc": "1", "mamonhoc": "A"},
        {"khoikienthucid": 1, "loainhomkhoikienthuc": "MAIN", "khoikienthucbatbuoc": "1", "mamonhoc": "B"},
        {"khoikienthucid": 2, "loainhomkhoikienthuc": "ELECTIVE", "khoikienthucbatbuoc": "0", "mamonhoc": "C"},
        {"khoikienthucid": 3, "loainhomkhoikienthuc": "TUCHON_TUDO", "khoikienthucbatbuoc": "0", "mamonhoc": None},
        {"khoikienthucid": 0, "loainhomkhoikienthuc": "NGOAICTDT", "khoikienthucbatbuoc": "0", "mamonhoc": "EXT"},
    ]})


def public():
    def g(gid, kind, group_type, codes):
        return {"id": gid, "requiredType": kind, "type": {"code": group_type}, "details": [{"subject": {"code": c}} for c in codes]}
    return {"code": "C2023", "subjectGroups": [g(1, "B", "MAIN", ["A", "B"]), g(2, "C", "ELECTIVE", ["C"]), g(3, "C", "TUCHON_TUDO", [])]}


class GroupRulesPreviewTest(unittest.TestCase):
    def test_matching_source_indicators_create_candidates_not_verified_rules(self):
        result = compare_source_group_rules(source(), public(), "C2023")
        self.assertEqual([g["candidate_rule"] for g in result["groups"]],
                         ["all_listed_courses", "select_from_list", "free_credits_only", None])
        self.assertEqual(result["scope"], "candidate_source_group_rules_not_verified")
        self.assertEqual(result["groups"][-1]["status"], "separate_outside_curriculum")

    def test_code_or_group_disagreement_does_not_create_rule(self):
        c = public()
        c["subjectGroups"][0]["details"].pop()
        result = compare_source_group_rules(source(), c, "C2023")
        self.assertEqual(result["groups"][0]["reason"], "course_membership_differs")
        self.assertIsNone(result["groups"][0]["candidate_rule"])
        with self.assertRaises(ValueError):
            compare_source_group_rules(source(), c, "OTHER")

    def test_conflicting_or_duplicate_indicators_are_not_collapsed(self):
        p = source()
        p["groups"][0]["rows"][1]["group"]["khoikienthucbatbuoc"] = "0"
        self.assertEqual(compare_source_group_rules(p, public(), "C2023")["groups"][0]["reason"], "conflicting_progress_group_fields")
        p = source()
        p["groups"][0]["rows"].append(copy.deepcopy(p["groups"][0]["rows"][0]))
        self.assertEqual(compare_source_group_rules(p, public(), "C2023")["groups"][0]["reason"], "missing_or_duplicate_course_code")

    def test_unmatched_and_unknown_fields_stay_unresolved(self):
        c = public()
        c["subjectGroups"][1]["requiredType"] = "?"
        result = compare_source_group_rules(source(), c, "C2023")
        self.assertEqual(result["groups"][1]["reason"], "mandatory_indicators_conflict_or_unknown")
        c["subjectGroups"].pop(1)
        result = compare_source_group_rules(source(), c, "C2023")
        self.assertEqual(result["groups"][1]["reason"], "public_group_not_found")

    def test_group_type_and_free_elective_indicator_must_match(self):
        c = public()
        c["subjectGroups"][0]["type"]["code"] = "OTHER"
        self.assertEqual(compare_source_group_rules(source(), c, "C2023")["groups"][0]["reason"], "group_types_differ_or_missing")
        c = public()
        c["subjectGroups"][2]["requiredType"] = "B"
        self.assertNotEqual(compare_source_group_rules(source(), c, "C2023")["groups"][2]["status"], "candidate")
