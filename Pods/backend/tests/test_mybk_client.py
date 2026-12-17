import json
import unittest
from urllib.parse import parse_qs, urlsplit

from pods.mybk_client import MyBKReadClient, MyBKSourceError


def payload(data):
    return json.dumps({"code": "200", "data": data}).encode("utf-8")


class FakeTransport:
    def __init__(self):
        self.calls = []
        self.failed_source = None
        self.semester_rows = [{"code": 20261, "isCurrent": True}, {"code": 20262, "isCurrent": False}]
        self.summary_student = "FAKE_STUDENT"

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, headers, body))
        path = urlsplit(url).path
        if path.endswith("get-student-info"):
            return 200, payload({"id": 123, "code": "FAKE_STUDENT", "curriculum": {"code": "FAKE_C"}})
        if path.endswith("semester-year/short"):
            return 200, payload(self.semester_rows)
        if path.endswith("thong-tin-mo-ta-ctdt/v2"):
            return 200, payload({"masv": self.summary_student, "mactdt": "FAKE_C", "sotctl": "40/120", "tbtlhe10": "8/10", "tbtlhe4": "3/4"})
        if path.endswith("danh-sach-diem-hoc-ky-mon-hoc/v2"):
            if self.failed_source == "grades":
                raise OSError("sensitive fake error must not be exposed")
            return 200, payload([{"sinhVienId": 123, "maMonHoc": "A"}])
        if path.endswith("danh-sach-mon-hoc-ctdt/v2"):
            return 200, payload([{"khoikienthucid": 1, "mamonhoc": "A"}])
        if path.endswith("student/schedule"):
            return 200, payload([{"mssv": "FAKE_STUDENT", "semesterYearCode": "20261", "subject": {"code": "A"}}])
        return 404, b""


class MyBKReadClientTest(unittest.TestCase):
    def test_reads_only_expected_endpoints_for_profile_student(self):
        transport = FakeTransport()
        client = MyBKReadClient("fake-token", transport=transport)
        result = client.read_snapshot("20261")
        self.assertEqual([c[0] for c in transport.calls], ["GET", "POST", "POST", "POST", "GET"])
        self.assertTrue(all(urlsplit(c[1]).hostname == "mybk.hcmut.edu.vn" for c in transport.calls))
        self.assertEqual(json.loads(transport.calls[1][3]), "MYSEF")
        self.assertEqual(json.loads(transport.calls[2][3]), "FAKE_STUDENT")
        self.assertEqual(json.loads(transport.calls[3][3]), "FAKE_STUDENT")
        self.assertEqual(parse_qs(urlsplit(transport.calls[4][1]).query), {"studentId": ["123"], "semesterYear": ["20261"]})
        self.assertEqual(result["sources"]["curriculum_summary"]["status"], "success")
        self.assertEqual(result["identity_field_check"]["grades"]["status"], "matching_fields")
        self.assertEqual(result["identity_field_check"]["progress"]["status"], "unverified_no_embedded_identifier")
        self.assertFalse(result["authentication_verified_by_pods"])
        self.assertNotIn("fake-token", repr(client))
        self.assertNotIn("fake-token", str(result))

    def test_partial_failure_is_not_empty_success_and_error_is_redacted(self):
        transport = FakeTransport()
        transport.failed_source = "grades"
        result = MyBKReadClient("fake-token", transport=transport).read_snapshot("20261")
        self.assertEqual(result["sources"]["grades"], {"status": "failed", "reason": "network_error", "response": None})
        self.assertEqual(result["sources"]["progress"]["status"], "success")
        self.assertNotIn("sensitive fake error", str(result))
        self.assertEqual(result["identity_field_check"]["grades"]["status"], "not_provided")

    def test_invalid_profile_or_semester_never_triggers_other_requests(self):
        transport = FakeTransport()
        client = MyBKReadClient("fake-token", transport=transport)
        with self.assertRaises(ValueError):
            client.read_snapshot("../../20261")
        self.assertEqual(len(transport.calls), 0)
        def invalid_profile(*args):
            return 200, payload({"id": "1&studentId=2", "code": "FAKE"})
        with self.assertRaises(MyBKSourceError) as caught:
            MyBKReadClient("fake-token", transport=invalid_profile).read_snapshot("20261")
        self.assertEqual(caught.exception.reason, "invalid_student_id")

    def test_redirect_and_bad_response_are_rejected_without_exposing_token(self):
        for status, body, reason in ((302, b"", "redirect_rejected"), (200, b"<html>", "invalid_json"),
                                     (401, b"", "authorization_failed"), (200, payload([None]), "invalid_response")):
            with self.subTest(reason=reason):
                client = MyBKReadClient("fake-token", transport=lambda *args: (status, body))
                with self.assertRaises(MyBKSourceError) as caught:
                    client._fetch("fake_source", "/fixed-path")
                self.assertEqual(caught.exception.reason, reason)
                self.assertNotIn("fake-token", str(caught.exception))

    def test_header_injection_is_rejected(self):
        with self.assertRaises(ValueError):
            MyBKReadClient("fake-token\r\nInjected: value", transport=FakeTransport())

    def test_current_semester_is_taken_from_mybk_not_guessed(self):
        transport = FakeTransport()
        result = MyBKReadClient("fake-token", transport=transport).read_snapshot()
        self.assertEqual(result["semester"], "20261")
        self.assertEqual(result["semester_source"], "mybk_current")
        schedule_call = next(c for c in transport.calls if urlsplit(c[1]).path.endswith("student/schedule"))
        self.assertEqual(parse_qs(urlsplit(schedule_call[1]).query)["semesterYear"], ["20261"])

    def test_summary_with_wrong_student_is_not_exposed(self):
        transport = FakeTransport()
        transport.summary_student = "OTHER"
        result = MyBKReadClient("fake-token", transport=transport).read_snapshot("20261")
        self.assertEqual(result["sources"]["curriculum_summary"]["status"], "failed")
        self.assertIsNone(result["sources"]["curriculum_summary"]["response"])
        self.assertEqual(result["sources"]["grades"]["status"], "success")

    def test_ambiguous_or_missing_current_semester_never_guessed(self):
        for rows in ([], [{"code": 20261, "isCurrent": True}, {"code": 20262, "isCurrent": True}],
                     [{"code": "invalid", "isCurrent": True}]):
            transport = FakeTransport()
            transport.semester_rows = rows
            with self.subTest(rows=rows), self.assertRaises(MyBKSourceError) as caught:
                MyBKReadClient("fake-token", transport=transport).read_snapshot()
            self.assertEqual(caught.exception.reason, "current_semester_unavailable")
            self.assertFalse(any(urlsplit(c[1]).path.endswith("student/schedule") for c in transport.calls))


if __name__ == "__main__":
    unittest.main()
