import unittest

from pods.local_web import make_view
from pods.special_conditions import extract_special_conditions
from pods.progress import normalize_progress
from pods.solver_input import build_solver_input
from test_solver_input import catalog
from test_student_snapshot import sample


class SpecialConditionsTest(unittest.TestCase):
    def test_zero_credit_conditions_keep_reported_status(self):
        snapshot = sample()
        progress = snapshot["sources"]["progress"]["response"]["data"]
        progress.extend([
            {"khoikienthucid": 3, "tenkhoikienthuc": "Điều kiện tốt nghiệp", "loainhomkhoikienthuc": "DIEUKIEN_TOTNGHIEP",
             "tcyeucau": 0, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "LANG", "tenmonhoc": "Ngoại ngữ", "sotc": 0, "diemdat": "0", "hoanthanh": "0"},
            {"khoikienthucid": 4, "tenkhoikienthuc": "Chứng chỉ", "loainhomkhoikienthuc": "CC_GDTC",
             "tcyeucau": 0, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "CERT", "tenmonhoc": "Chứng chỉ", "sotc": 0, "diemdat": "1", "hoanthanh": "1"},
        ])
        view = make_view(snapshot, lambda _: {"status": "matched"})
        self.assertEqual([r["source_status"] for r in view["special_conditions"]], ["not_reported_pass", "reported_pass"])
        self.assertEqual([r["name"] for r in view["special_conditions"]], ["Ngoại ngữ", "Chứng chỉ"])
        self.assertFalse(view["plan_available"])

    def test_invalid_or_unknown_flags_are_not_called_complete_or_failed(self):
        student = {"progress_groups": [{"rows": [{"source_group_type": "CC_GDQP", "source_pass_flag": -1,
                                                     "source_group_completion_flag": True}]}]}
        result = extract_special_conditions(student)
        self.assertEqual(result[0]["source_status"], "unknown")
        self.assertEqual(result[0]["source_group_status"], "unknown")

    def test_unrelated_rows_are_not_special_conditions(self):
        result = extract_special_conditions({"progress_groups": [{"rows": [{"source_group_type": "NGOAICTDT", "source_pass_flag": "0"}]}]})
        self.assertEqual(result, [])

    def test_solver_draft_preserves_unmet_conditions_even_at_zero_credits(self):
        progress = normalize_progress({"code": "200", "data": [{
            "khoikienthucid": 3, "tenkhoikienthuc": "Graduation", "loainhomkhoikienthuc": "DIEUKIEN_TOTNGHIEP",
            "tcyeucau": 0, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "LANG", "tenmonhoc": "Language",
            "sotc": 0, "diemdat": "0", "hoanthanh": "0"}]})
        draft = build_solver_input(catalog(), progress, "C2023", None, {"terms": []})
        self.assertEqual(draft["student"]["special_conditions"][0]["source_status"], "not_reported_pass")
        self.assertFalse(draft["ready_to_solve"])
