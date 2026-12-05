import unittest

from pods.dependency_closure import expand_dependencies


def catalog():
    return {"courses": [{"code": c, "credits": 3} for c in ("A", "B", "C", "D")],
            "relations": [{"course": "C", "related_course": "B", "source_relation_type": "prerequisite", "verification_status": "unverified"},
                          {"course": "B", "related_course": "A", "source_relation_type": "corequisite", "verification_status": "verified"},
                          {"course": "C", "related_course": "D", "source_relation_type": "recommended", "verification_status": "unverified"}]}


class DependencyClosureTest(unittest.TestCase):
    def test_adds_transitive_dependencies_without_making_them_unconditionally_mandatory(self):
        result = expand_dependencies(catalog(), [{"code": "C", "mandatory": True}], [])
        self.assertEqual(result["selection"], [{"code": "C", "mandatory": True},
                                               {"code": "B", "mandatory": False},
                                               {"code": "A", "mandatory": False}])
        self.assertEqual(len(result["added_dependencies"]), 2)
        self.assertEqual(len(result["unverified_relations"]), 1)
        self.assertEqual(len(result["advisory"]), 1)
        self.assertEqual(result["blockers"], [])

    def test_passed_dependency_is_not_rescheduled(self):
        result = expand_dependencies(catalog(), [{"code": "C", "mandatory": True}], ["B"])
        self.assertEqual(result["selection"], [{"code": "C", "mandatory": True}])

    def test_missing_dependency_is_a_blocker_not_a_silent_omission(self):
        data = catalog()
        data["courses"] = [c for c in data["courses"] if c["code"] != "B"]
        result = expand_dependencies(data, [{"code": "C", "mandatory": True}], [])
        self.assertEqual(result["blockers"][0]["reason"], "dependency_not_in_catalog")

    def test_prior_requires_explicit_enable_and_does_not_satisfy_prerequisite(self):
        data = catalog()
        data["relations"][0]["source_relation_type"] = "prior"
        result = expand_dependencies(data, [{"code": "C", "mandatory": True}], [])
        self.assertEqual(result["blockers"][0]["reason"], "relation_type_not_enabled")
        result = expand_dependencies(data, [{"code": "C", "mandatory": True}], [], include_prior=True, assumed_prior_evidence=["B"])
        self.assertEqual(len(result["selection"]), 1)
        data["relations"][0]["source_relation_type"] = "prerequisite"
        result = expand_dependencies(data, [{"code": "C", "mandatory": True}], [], include_prior=True, assumed_prior_evidence=["B"])
        self.assertIn({"code": "B", "mandatory": False}, result["selection"])

    def test_cycle_does_not_loop_forever(self):
        data = catalog()
        data["relations"].append({"course": "A", "related_course": "C", "source_relation_type": "prerequisite", "verification_status": "unverified"})
        result = expand_dependencies(data, [{"code": "C", "mandatory": True}], [])
        self.assertEqual(len(result["selection"]), 3)
