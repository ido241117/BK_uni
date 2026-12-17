import unittest

from pods.group_matching import compare_groups, progress_group_candidates
from pods.progress import normalize_progress


def catalog():
    return {"version": {"id": "v", "source_code": "C"}, "groups": [
        {"id": "root", "parent_id": None, "specialization_id": None, "source_pool_scope": "listed", "required_credits": 3},
        {"id": "child", "parent_id": "root", "specialization_id": "s", "source_pool_scope": "listed", "required_credits": 3},
        {"id": "free", "parent_id": None, "specialization_id": None, "source_pool_scope": "any", "required_credits": 9},
    ], "group_courses": [{"group_id": "root", "code": "A"}, {"group_id": "root", "code": "B"},
                         {"group_id": "child", "code": "A"}]}


def public():
    return {"code": "C", "subjectGroups": [
        {"id": 1, "numOfCreditsMin": 3, "type": {"code": "X"}, "details": [{"subject": {"code": "A"}}, {"subject": {"code": "B"}}]},
        {"id": 2, "numOfCreditsMin": 9, "type": {"code": "TUCHON_TUDO"}, "details": []},
        {"id": 3, "numOfCreditsMin": 3, "type": {"code": "X"}, "details": [{"subject": {"code": "A"}}]},
    ]}


class GroupMatchingTest(unittest.TestCase):
    def test_exact_list_and_free_pool_are_candidates_not_confirmed(self):
        result = compare_groups(catalog(), public())
        self.assertEqual({(x["catalog_group_id"], x["mybk_group_id"]) for x in result["candidates"]}, {("root", "1"), ("free", "2")})
        self.assertEqual(result["source_child_group_count"], 1)
        self.assertEqual(result["unmatched_mybk_group_ids"], ["3"])
        self.assertTrue(all(x["status"] == "candidate" for x in result["candidates"]))

    def test_ambiguity_is_preserved_and_group_name_is_not_key(self):
        data = public()
        data["subjectGroups"].append({**data["subjectGroups"][0], "id": 4})
        result = compare_groups(catalog(), data)
        matches = [x["mybk_group_id"] for x in result["candidates"] if x["catalog_group_id"] == "root"]
        self.assertEqual(matches, ["1", "4"])

    def test_missing_or_duplicate_course_is_not_exact_match(self):
        data = public()
        data["subjectGroups"][0]["details"].append({"subject": {"code": "A"}})
        result = compare_groups(catalog(), data)
        self.assertNotIn("root", [x["catalog_group_id"] for x in result["candidates"]])

    def test_progress_ids_keep_unmatched_and_never_mark_verified(self):
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "mamonhoc": "A"}, {"khoikienthucid": 0, "mamonhoc": "Z"}]})
        result = progress_group_candidates(progress, compare_groups(catalog(), public()), "C")
        self.assertEqual(result[0]["catalog_candidates"], ["root"])
        self.assertEqual(result[1]["catalog_candidates"], [])
        self.assertEqual(result[0]["status"], "unverified")
        with self.assertRaises(ValueError):
            progress_group_candidates(progress, compare_groups(catalog(), public()), "OTHER")

    def test_wrong_curriculum_is_rejected(self):
        data = public()
        data["code"] = "OTHER"
        with self.assertRaises(ValueError):
            compare_groups(catalog(), data)


if __name__ == "__main__":
    unittest.main()
