import base64
import json
import unittest
from urllib.parse import parse_qs, urlencode, urlsplit

from pods.mybk_client import MyBKSourceError
from pods.mybk_sso import MyBKSSOError, _authenticate, login_and_read_mybk
from pods.student_snapshot import prepare_student_snapshot


def fake_token(subject="FAKE_STUDENT"):
    def part(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")
    return part({"alg": "HS512"}) + "." + part({"sub": subject}) + ".fake_signature"


def api_response(data):
    return json.dumps({"code": "200", "data": data}).encode()


class FakeSSO:
    def __init__(self):
        self.calls = []
        self.form_host = "sso.hcmut.edu.vn"
        self.redirect = "https://mybk.hcmut.edu.vn/app/login/cas?ticket=ST-FAKE"
        self.login_status = 302
        self.subject = "FAKE_STUDENT"

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, body))
        parsed = urlsplit(url)
        if parsed.hostname == "sso.hcmut.edu.vn" and method == "GET":
            query = urlencode({"service": "https://mybk.hcmut.edu.vn/app/login/cas"})
            action = f"https://{self.form_host}/cas/login?{query}"
            html = f'<form action="{action}" id="fm1"><input value="FAKE_LT" name="lt"><input name="execution" value="FAKE_EXEC"></form>'
            return 200, {}, html.encode()
        if parsed.hostname == "sso.hcmut.edu.vn" and method == "POST":
            return self.login_status, {"Location": self.redirect}, b""
        if parsed.hostname == "mybk.hcmut.edu.vn" and parsed.path == "/app/login/cas":
            return 302, {"Location": "/app/"}, b""
        if parsed.hostname == "mybk.hcmut.edu.vn" and parsed.path == "/app/":
            return 200, {}, f'<input value="{fake_token(self.subject)}" id="hid_Token">'.encode()
        raise AssertionError("unexpected fake request")


class FakeAPI:
    def __init__(self, profile_code="FAKE_STUDENT"):
        self.calls = []
        self.profile_code = profile_code

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url))
        path = urlsplit(url).path
        if path.endswith("get-student-info"):
            return 200, api_response({"id": 123, "code": self.profile_code, "curriculum": {"code": "CTDT"}})
        if path.endswith("semester-year/short"):
            return 200, api_response([{"code": 20261, "isCurrent": True}])
        if path.endswith("thong-tin-mo-ta-ctdt/v2"):
            return 200, api_response({"masv": self.profile_code, "mactdt": "CTDT", "sotctl": "40/120", "tbtlhe10": "8/10", "tbtlhe4": "3/4"})
        if path.endswith("danh-sach-diem-hoc-ky-mon-hoc/v2"):
            return 200, api_response([{"sinhVienId": 123, "maMonHoc": "A"}])
        if path.endswith("danh-sach-mon-hoc-ctdt/v2"):
            return 200, api_response([{"khoikienthucid": 1, "mamonhoc": "A"}])
        if path.endswith("student/schedule"):
            return 200, api_response([{"mssv": self.profile_code, "semesterYearCode": "20261", "subject": {"code": "A"}}])
        return 404, b""


class MyBKSSOTest(unittest.TestCase):
    def test_sso_posts_only_to_school_and_reads_student_data(self):
        sso, api = FakeSSO(), FakeAPI()
        snapshot = login_and_read_mybk("fake-user", "fake-pass", "20261", sso_transport=sso, api_transport=api)
        posts = [c for c in sso.calls if c[0] == "POST"]
        self.assertEqual(len(posts), 1)
        self.assertEqual(urlsplit(posts[0][1]).hostname, "sso.hcmut.edu.vn")
        self.assertEqual(parse_qs(posts[0][2].decode())["password"], ["fake-pass"])
        self.assertEqual(snapshot["sources"]["grades"]["status"], "success")
        self.assertEqual(snapshot["identity_field_check"]["grades"]["status"], "matching_fields")
        self.assertFalse(snapshot["authentication_verified_by_pods"])
        self.assertNotIn("fake-pass", str(snapshot))
        self.assertNotIn(fake_token(), str(snapshot))
        prepared = prepare_student_snapshot(snapshot)
        self.assertEqual(prepared["source_curriculum_code"], "CTDT")
        self.assertEqual(prepared["identity_status"], "unverified")
        self.assertNotIn("fake-pass", str(prepared))
        self.assertNotIn(fake_token(), str(prepared))

    def test_untrusted_form_action_or_redirect_is_rejected(self):
        sso = FakeSSO()
        sso.form_host = "attacker.invalid"
        with self.assertRaises(MyBKSSOError):
            _authenticate("user", "password", transport=sso)
        self.assertFalse(any(call[0] == "POST" for call in sso.calls))
        sso = FakeSSO()
        sso.redirect = "https://attacker.invalid/app/login/cas?ticket=ST-FAKE"
        with self.assertRaises(MyBKSSOError):
            _authenticate("user", "password", transport=sso)
        self.assertFalse(any(urlsplit(c[1]).hostname == "attacker.invalid" for c in sso.calls))

    def test_http_redirect_is_upgraded_before_ticket_is_sent(self):
        sso = FakeSSO()
        sso.redirect = "http://mybk.hcmut.edu.vn/app/login/cas?ticket=ST-FAKE"
        _authenticate("user", "password", transport=sso)
        self.assertTrue(all(urlsplit(c[1]).scheme == "https" for c in sso.calls))

    def test_login_failure_and_guest_token_are_not_reported_as_success(self):
        sso = FakeSSO()
        sso.login_status = 200
        with self.assertRaises(MyBKSSOError) as caught:
            _authenticate("user", "password", transport=sso)
        self.assertEqual(caught.exception.reason, "authentication_not_completed")
        sso = FakeSSO()
        sso.subject = "UGUEST"
        with self.assertRaises(MyBKSSOError):
            _authenticate("user", "password", transport=sso)

    def test_token_subject_must_match_profile_before_reading_grades(self):
        sso, api = FakeSSO(), FakeAPI(profile_code="OTHER_STUDENT")
        with self.assertRaises(MyBKSourceError) as caught:
            login_and_read_mybk("user", "password", "20261", sso_transport=sso, api_transport=api)
        self.assertEqual(caught.exception.reason, "student_mismatch")
        self.assertEqual(len(api.calls), 1)

    def test_invalid_semester_and_network_error_do_not_expose_secrets(self):
        sso = FakeSSO()
        with self.assertRaises(ValueError):
            login_and_read_mybk("user", "fake-pass", "invalid", sso_transport=sso)
        self.assertEqual(sso.calls, [])
        def broken(*args):
            raise OSError("fake-pass and ticket must stay private")
        with self.assertRaises(MyBKSSOError) as caught:
            _authenticate("user", "fake-pass", transport=broken)
        self.assertEqual(caught.exception.reason, "network_error")
        self.assertNotIn("fake-pass", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
