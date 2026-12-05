import json
import unittest

from pods.student_snapshot import prepare_student_snapshot


def wrap(data):
    return {"code": "200", "data": data}


def sample():
    student = wrap({"id": 123, "code": "PRIVATE_STUDENT", "firstName": "PRIVATE_NAME", "curriculum": {"code": "C"}})
    progress = wrap([
        {"khoikienthucid": 10, "tenkhoikienthuc": "Elective", "loainhomkhoikienthuc": "TUCHON_TUDO",
         "tcyeucau": 9, "tcdat": 3, "mamonhoc": None},
        {"khoikienthucid": 0, "tenkhoikienthuc": "Outside", "loainhomkhoikienthuc": "NGOAICTDT",
         "mamonhoc": "EXT", "sotc": 3, "diemdat": "1"},
    ])
    grades = wrap([
        {"sinhVienId": 123, "maMonHoc": "A", "maHocKy": "20241", "diemDat": "1", "diemSo": 8},
        {"sinhVienId": 123, "maMonHoc": "A", "maHocKy": "20261", "diemDat": "0", "diemSo": None},
    ])
    schedule = wrap([
        {"mssv": "PRIVATE_STUDENT", "semesterYearCode": "20261", "subject": {"code": "A", "numOfCredits": 3, "nameVi": "Subject A"}},
        {"mssv": "PRIVATE_STUDENT", "semesterYearCode": "20261", "subject": {"code": "A", "numOfCredits": 3, "nameVi": "Subject A"}},
    ])
    from pods.source_identity import check_mybk_source_identity
    return {"semester": "20261", "authentication_verified_by_pods": False,
            "sources": {name: {"status": "success", "response": data} for name, data in
                        (("student_info", student), ("progress", progress), ("grades", grades), ("schedule", schedule))},
            "identity_field_check": check_mybk_source_identity(student, grades, schedule, progress)}


class StudentSnapshotTest(unittest.TestCase):
    def test_minimized_data_preserves_group_attempts_and_schedule(self):
        raw = sample()
        raw["token"] = "PRIVATE_TOKEN"
        result = prepare_student_snapshot(raw)
        self.assertEqual(result["source_curriculum_code"], "C")
        self.assertEqual(result["progress_groups"][0]["rows"][0]["source_required_credits"], 9)
        self.assertIsNone(result["progress_groups"][0]["rows"][0]["course_code"])
        self.assertEqual([x["interpreted_result"] for x in result["course_attempts"]], ["passed", "unknown"])
        self.assertEqual(result["schedule_course_candidates"][0]["source_row_count"], 2)
        self.assertEqual(result["schedule_course_candidates"][0]["source_credits"], 3)
        self.assertEqual(result["identity_status"], "unverified")
        for secret in ("PRIVATE_STUDENT", "PRIVATE_NAME", "PRIVATE_TOKEN"):
            self.assertNotIn(secret, json.dumps(result))

    def test_mismatched_source_identity_is_rejected(self):
        raw = sample()
        raw["identity_field_check"]["grades"]["status"] = "mismatch"
        with self.assertRaises(ValueError):
            prepare_student_snapshot(raw)

    def test_partial_failure_is_preserved_not_fabricated_as_empty(self):
        raw = sample()
        raw["sources"]["grades"] = {"status": "failed", "reason": "secret in error", "response": None}
        raw["identity_field_check"]["grades"]["status"] = "not_provided"
        result = prepare_student_snapshot(raw)
        self.assertEqual(result["source_status"]["grades"], "failed")
        self.assertEqual(result["course_attempts"], [])
        self.assertIn({"kind": "source_failed", "source": "grades", "reason": "unknown"}, result["issues"])
        self.assertNotIn("secret in error", json.dumps(result))

    def test_conflicting_schedule_credits_are_not_silently_picked(self):
        raw = sample()
        raw["sources"]["schedule"]["response"]["data"][1]["subject"]["numOfCredits"] = 4
        result = prepare_student_snapshot(raw)
        self.assertIsNone(result["schedule_course_candidates"][0]["source_credits"])
        self.assertIn("schedule_course_credits_conflict", [x["kind"] for x in result["issues"]])

    def test_payload_objects_in_scalar_fields_are_rejected(self):
        raw = sample()
        raw["sources"]["grades"]["response"]["data"][0]["diemSo"] = {"token": "PRIVATE"}
        with self.assertRaises(ValueError):
            prepare_student_snapshot(raw)


if __name__ == "__main__":
    unittest.main()
