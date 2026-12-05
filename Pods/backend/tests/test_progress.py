import unittest

from pods.progress import compare_to_public_curriculum, normalize_progress


def response(rows):
    return {"code": "200", "data": rows}


class ProgressTest(unittest.TestCase):
    def test_same_name_different_ids_remain_separate_and_values_remain_raw(self):
        rows = [
            {"khoikienthucid": 10, "tenkhoikienthuc": "Tự chọn", "mamonhoc": "CO1001", "diemdat": "0"},
            {"khoikienthucid": 11, "tenkhoikienthuc": "Tự chọn", "mamonhoc": "CO1001", "diemdat": "1"},
            {"khoikienthucid": None, "tenkhoikienthuc": "Tự chọn", "mamonhoc": "CO1002"},
            {"khoikienthucid": None, "tenkhoikienthuc": "Tự chọn", "mamonhoc": "CO1003"},
        ]
        result = normalize_progress(response(rows))
        self.assertEqual(len(result["groups"]), 2)
        self.assertEqual(len(result["rows_without_group_id"]), 2)
        self.assertEqual(result["groups"][0]["rows"][0]["course"]["diemdat"], "0")

    def test_group_conflict_is_reported_not_collapsed(self):
        result = normalize_progress(response([
            {"khoikienthucid": 10, "tcyeucau": 3},
            {"khoikienthucid": 10, "tcyeucau": 6},
        ]))
        self.assertEqual([r["group"]["tcyeucau"] for r in result["groups"][0]["rows"]], [3, 6])
        self.assertTrue(any(w["kind"] == "group_field_conflict" for w in result["warnings"]))

    def test_comparison_uses_group_id_and_course_not_group_name(self):
        data = normalize_progress(response([
            {"khoikienthucid": 10, "mamonhoc": "co1001"},
            {"khoikienthucid": 11, "mamonhoc": "CO1001"},
            {"khoikienthucid": 10, "mamonhoc": None},
        ]))
        curriculum = {"code": "TEST_2023", "subjectGroups": [{"id": 10, "details": [
            {"subject": {"code": "CO1001"}}, {"subject": {"code": "CO1002"}}
        ]}]}
        comparison = compare_to_public_curriculum(data, curriculum, "TEST_2023")
        self.assertEqual(comparison["matched"], [("10", "CO1001")])
        self.assertEqual(comparison["only_in_progress"], [("11", "CO1001")])
        self.assertEqual(comparison["only_in_public_curriculum"], [("10", "CO1002")])
        self.assertEqual(comparison["progress_rows_without_course_code"], 1)

    def test_wrong_or_missing_curriculum_code_is_rejected(self):
        progress = normalize_progress(response([]))
        for code in ("OTHER", ""):
            with self.assertRaises(ValueError):
                compare_to_public_curriculum(progress, {"code": "TEST_2023", "subjectGroups": []}, code)

    def test_free_elective_requirement_is_not_an_unknown_course(self):
        progress = normalize_progress(response([{
            "khoikienthucid": 90241, "loainhomkhoikienthuc": "TUCHON_TUDO",
            "tcyeucau": 9, "tcdat": 3, "mamonhoc": None,
        }]))
        row = progress["groups"][0]["rows"][0]
        self.assertEqual(row["kind"], "free_elective_requirement")
        self.assertEqual(row["group"]["tcyeucau"], 9)
        result = compare_to_public_curriculum(progress, {"code": "TEST", "subjectGroups": []}, "TEST")
        self.assertEqual(result["free_elective_requirement_rows"], 1)
        self.assertEqual(result["progress_rows_without_course_code"], 0)

    def test_errors_are_not_silently_converted_to_empty_progress(self):
        for result in ({"code": "401", "data": []}, {"code": "200", "data": None}):
            with self.assertRaises(ValueError):
                normalize_progress(result)


if __name__ == "__main__":
    unittest.main()
