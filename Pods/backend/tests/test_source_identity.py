import json
import unittest

from pods.source_identity import check_mybk_source_identity


def response(data):
    return {"code": "200", "data": data}


class SourceIdentityTest(unittest.TestCase):
    def setUp(self):
        self.student = response({"id": 123, "code": "STUDENT-PRIVATE", "curriculum": {"code": "CTDT"}})

    def test_consistent_fields_do_not_claim_authentication(self):
        result = check_mybk_source_identity(self.student, response([{"sinhVienId": 123}]),
            response([{"mssv": "STUDENT-PRIVATE"}]), response([{"khoikienthucid": 7}]))
        self.assertEqual(result["grades"]["status"], "matching_fields")
        self.assertEqual(result["schedule"]["status"], "matching_fields")
        self.assertEqual(result["progress"]["status"], "unverified_no_embedded_identifier")
        self.assertFalse(result["authentication_verified"])
        self.assertNotIn("STUDENT-PRIVATE", json.dumps(result))
        self.assertNotIn("123", json.dumps(result))

    def test_mixed_students_and_missing_rows_do_not_look_verified(self):
        result = check_mybk_source_identity(self.student,
            response([{"sinhVienId": 123}, {"sinhVienId": 999}]),
            response([{"mssv": "STUDENT-PRIVATE"}, {}]), None)
        self.assertEqual(result["grades"]["status"], "mismatch")
        self.assertEqual(result["schedule"]["status"], "partial_match")
        self.assertEqual(result["progress"]["status"], "not_provided")

    def test_empty_and_missing_identifier_are_unknown(self):
        result = check_mybk_source_identity(self.student, response([]), response([{}]), response([]))
        self.assertEqual(result["grades"]["status"], "unknown")
        self.assertEqual(result["schedule"]["status"], "unknown")

    def test_progress_identifier_is_not_assumed_interpretable(self):
        result = check_mybk_source_identity(self.student, None, None, response([{"mssv": "STUDENT-PRIVATE"}]))
        self.assertEqual(result["progress"]["status"], "unverified_uninterpreted_identifiers")

    def test_failed_or_malformed_response_is_rejected(self):
        with self.assertRaises(ValueError):
            check_mybk_source_identity(self.student, {"code": "401", "data": []}, None, None)
        with self.assertRaises(ValueError):
            check_mybk_source_identity(self.student, response([None]), None, None)


if __name__ == "__main__":
    unittest.main()
