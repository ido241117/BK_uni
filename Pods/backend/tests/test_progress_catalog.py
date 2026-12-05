import unittest

from pods.progress import normalize_progress
from pods.progress_catalog import attach_catalog_courses


def catalog():
    return {"version": {"id": "v1", "source_code": "C"},
            "courses": [{"code": "A"}, {"code": "B"}]}


class ProgressCatalogTest(unittest.TestCase):
    def test_preserves_my_bk_groups_and_courses_outside_catalog(self):
        progress = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "mamonhoc": "a", "loainhomkhoikienthuc": "BATBUOC"},
            {"khoikienthucid": 2, "mamonhoc": "A", "loainhomkhoikienthuc": "TUCHON"},
            {"khoikienthucid": 0, "mamonhoc": "OTHER", "loainhomkhoikienthuc": "NGOAICTDT"},
            {"khoikienthucid": 3, "mamonhoc": None, "loainhomkhoikienthuc": "TUCHON_TUDO", "tcyeucau": 9, "tcdat": 3},
        ]})
        result = attach_catalog_courses(progress, "C", catalog())
        self.assertEqual(result["counts"]["exact_course_code_match"], 2)
        self.assertEqual(result["rows"][0]["source_group_id"], "1")
        self.assertEqual(result["rows"][1]["source_group_id"], "2")
        self.assertEqual(result["rows"][2]["catalog_match_status"], "course_not_in_curriculum_catalog")
        self.assertEqual(result["rows"][3]["catalog_match_status"], "free_elective_requirement")
        self.assertEqual(result["rows"][3]["source_group"]["tcyeucau"], 9)

    def test_missing_group_and_code_are_preserved(self):
        progress = normalize_progress({"code": "200", "data": [{"mamonhoc": "A"}, {"khoikienthucid": 2}]})
        result = attach_catalog_courses(progress, "C", catalog())
        self.assertEqual(result["counts"]["missing_course_code"], 1)
        self.assertIsNone(next(row for row in result["rows"] if row["source_course_code"] == "A")["source_group_id"])

    def test_rejects_wrong_program_and_ambiguous_course_codes(self):
        progress = normalize_progress({"code": "200", "data": []})
        with self.assertRaises(ValueError):
            attach_catalog_courses(progress, "OTHER", catalog())
        c = catalog()
        c["courses"].append({"code": "a"})
        with self.assertRaises(ValueError):
            attach_catalog_courses(progress, "C", c)


if __name__ == "__main__":
    unittest.main()
