"""SSO CAS thử nghiệm: mật khẩu và token chỉ dùng trong bộ nhớ của lần gọi.

Luồng này nhận thông tin đăng nhập tại Pods để chuyển đến CAS của trường; đây
không phải đăng nhập qua redirect trên trình duyệt hay tích hợp CAS chính thức.
Không log body, cookie, ticket, mật khẩu hoặc token. Chưa có endpoint sản phẩm.
"""
from __future__ import annotations

import base64
import json
import re
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

from .mybk_client import MyBKReadClient, MyBKSourceError, Transport

_SERVICE = "https://mybk.hcmut.edu.vn/app/login/cas"
_LOGIN = "https://sso.hcmut.edu.vn/cas/login?" + urlencode({"service": _SERVICE})
_MAX_HTML = 2 * 1024 * 1024
_REDIRECTS = {301, 302, 303, 307, 308}


class MyBKSSOError(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"myBK SSO: {reason}")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


class _HTMLFields(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.action: str | None = None
        self.inside_login = False
        self.hidden: dict[str, str] = {}
        self.token: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag.lower() == "form" and values.get("id") == "fm1":
            self.inside_login = True
            self.action = values.get("action")
        if tag.lower() == "input":
            if self.inside_login and values.get("name") in ("lt", "execution") and values.get("value") is not None:
                self.hidden[values["name"]] = values["value"]
            input_id = values.get("id")
            if isinstance(input_id, str) and input_id.lower() == "hid_token" and values.get("value") is not None:
                self.token = values["value"]

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "form":
            self.inside_login = False


SSOTransport = Callable[[str, str, dict[str, str], bytes | None, float], tuple[int, dict[str, str], bytes]]


def _new_transport() -> SSOTransport:
    # One fresh cookie jar per connection; never shared across students.
    opener = build_opener(HTTPCookieProcessor(CookieJar()), _NoRedirect())

    def request(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> tuple[int, dict[str, str], bytes]:
        try:
            with opener.open(Request(url, data=body, headers=headers, method=method), timeout=timeout) as response:
                return response.status, dict(response.headers.items()), response.read(_MAX_HTML + 1)
        except HTTPError as error:
            # Redirects are processed manually. Do not read authentication error pages.
            return error.code, dict(error.headers.items()), b""
    return request


def _url(url: str, host: str, path_kind: str, *, allow_https_upgrade: bool = False) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise MyBKSSOError("unexpected_redirect") from None
    if parts.username is not None or parts.password is not None or parts.hostname != host or parts.fragment:
        raise MyBKSSOError("unexpected_redirect")
    try:
        port = parts.port
    except ValueError:
        raise MyBKSSOError("unexpected_redirect") from None
    if parts.scheme == "http" and allow_https_upgrade and port in (None, 80):
        parts = parts._replace(scheme="https", netloc=host)
    elif parts.scheme != "https" or port not in (None, 443):
        raise MyBKSSOError("unexpected_redirect")
    if path_kind == "cas" and not (parts.path == "/cas/login" or parts.path.startswith("/cas/login;")):
        raise MyBKSSOError("unexpected_redirect")
    if path_kind == "mybk" and not (parts.path == "/app" or parts.path.startswith("/app/")):
        raise MyBKSSOError("unexpected_redirect")
    return urlunsplit(parts)


def _html(body: bytes) -> _HTMLFields:
    if not isinstance(body, bytes) or len(body) > _MAX_HTML:
        raise MyBKSSOError("invalid_response_size")
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise MyBKSSOError("invalid_html") from None
    fields = _HTMLFields()
    try:
        fields.feed(text)
    except Exception:
        raise MyBKSSOError("invalid_html") from None
    return fields


def _join(base: str, location: str) -> str:
    try:
        return urljoin(base, location)
    except ValueError:
        raise MyBKSSOError("unexpected_redirect") from None


def _jwt_subject(token: str) -> str:
    """Đọc sub để đối chiếu hồ sơ; không coi đây là xác minh chữ ký JWT."""
    if not isinstance(token, str) or len(token) > 10000 or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
        raise MyBKSSOError("invalid_student_token")
    try:
        part = token.split(".")[1]
        payload = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        raise MyBKSSOError("invalid_student_token") from None
    subject = payload.get("sub") if isinstance(payload, dict) else None
    if not isinstance(subject, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", subject) or subject.upper() == "UGUEST":
        raise MyBKSSOError("invalid_student_token")
    return subject


def _authenticate(username: str, password: str, *, transport: SSOTransport | None = None) -> tuple[str, str]:
    if not isinstance(username, str) or not username.strip() or len(username) > 256 or not isinstance(password, str) or not password or len(password) > 1024:
        raise ValueError("Cần tài khoản và mật khẩu SSO hợp lệ")
    request = transport or _new_transport()
    headers = {"user-agent": "Pods/0.1 myBK connector", "accept": "text/html"}

    def send(method: str, url: str, body: bytes | None = None) -> tuple[int, dict[str, str], bytes]:
        local_headers = dict(headers)
        if method == "POST":
            local_headers["content-type"] = "application/x-www-form-urlencoded"
        try:
            status, response_headers, payload = request(method, url, local_headers, body, 15.0)
        except Exception:
            raise MyBKSSOError("network_error") from None
        return status, {str(k).lower(): v for k, v in response_headers.items()}, payload

    status, _, body = send("GET", _LOGIN)
    if status != 200:
        raise MyBKSSOError("login_page_unavailable")
    form = _html(body)
    if not form.action or not form.hidden.get("lt") or not form.hidden.get("execution"):
        raise MyBKSSOError("login_form_unrecognized")
    action = _url(_join(_LOGIN, form.action), "sso.hcmut.edu.vn", "cas")
    parts = urlsplit(action)
    services = parse_qs(parts.query, keep_blank_values=True).get("service", [])
    if services != [_SERVICE]:
        raise MyBKSSOError("login_service_mismatch")
    form_data = urlencode({"username": username.strip(), "password": password, "lt": form.hidden["lt"],
                           "execution": form.hidden["execution"], "_eventId": "submit", "submit": "Login"}).encode("utf-8")
    status, response_headers, _ = send("POST", action, form_data)
    del form_data, password
    location = response_headers.get("location")
    if status not in _REDIRECTS or not isinstance(location, str):
        raise MyBKSSOError("authentication_not_completed")
    next_url = _url(_join(action, location), "mybk.hcmut.edu.vn", "mybk", allow_https_upgrade=True)
    parts = urlsplit(next_url)
    tickets = parse_qs(parts.query, keep_blank_values=True).get("ticket", [])
    if parts.path != "/app/login/cas" or len(tickets) != 1 or not tickets[0]:
        raise MyBKSSOError("service_ticket_missing")
    for _ in range(5):
        status, response_headers, body = send("GET", next_url)
        if status in _REDIRECTS:
            location = response_headers.get("location")
            if not isinstance(location, str):
                raise MyBKSSOError("mybk_redirect_missing")
            next_url = _url(_join(next_url, location), "mybk.hcmut.edu.vn", "mybk", allow_https_upgrade=True)
            continue
        if status != 200:
            raise MyBKSSOError("mybk_session_failed")
        token = _html(body).token
        if token:
            return token.strip(), _jwt_subject(token.strip())
        # A successful intermediate page without token is not an authenticated session.
        if urlsplit(next_url).path not in ("/app", "/app/"):
            next_url = "https://mybk.hcmut.edu.vn/app/"
            continue
        raise MyBKSSOError("student_token_missing")
    raise MyBKSSOError("too_many_redirects")


def login_and_read_mybk(
    username: str, password: str, semester: str | None = None, *,
    sso_transport: SSOTransport | None = None, api_transport: Transport | None = None,
) -> dict[str, Any]:
    """Đăng nhập SSO và lấy snapshot trong bộ nhớ; chưa lưu hay đăng nhập Pods."""
    # Reject a bad semester before ever sending credentials.
    if semester is not None and (not isinstance(semester, str) or not re.fullmatch(r"[0-9]{5}", semester)):
        raise ValueError("Mã kỳ phải gồm 5 chữ số")
    token, subject = _authenticate(username, password, transport=sso_transport)
    del username, password
    try:
        client = MyBKReadClient(token, transport=api_transport)
        return client.read_snapshot(semester, expected_student_code=subject)
    except MyBKSourceError:
        raise
