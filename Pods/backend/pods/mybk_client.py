"""Client chỉ đọc myBK sau khi có token; chưa thực hiện đăng nhập SSO.

Các response chứa dữ liệu cá nhân và chỉ được trả cho bên gọi trong bộ nhớ.
Không log, ghi file, gửi cho solver nguyên response, hoặc lưu token tại đây.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .source_identity import check_mybk_source_identity

_BASE = "https://mybk.hcmut.edu.vn"
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class MyBKSourceError(Exception):
    def __init__(self, source: str, reason: str):
        self.source = source
        self.reason = reason
        super().__init__(f"myBK {source}: {reason}")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


def _https_transport(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> tuple[int, bytes]:
    """Chỉ gọi endpoint đã dựng sẵn; không chuyển tiếp header khi redirect."""
    request = Request(url, data=body, headers=headers, method=method)
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            payload = response.read(_MAX_RESPONSE_BYTES + 1)
            return response.status, payload
    except HTTPError as error:
        # Do not read the body: it can contain login HTML or personal information.
        return error.code, b""


Transport = Callable[[str, str, dict[str, str], bytes | None, float], tuple[int, bytes]]


class MyBKReadClient:
    """Một client gắn với một token trong bộ nhớ, không đại diện cho phiên Pods."""

    def __init__(self, token: str, *, transport: Transport | None = None, timeout: float = 15.0):
        if not isinstance(token, str) or not token or len(token) > 10000 or any(ord(c) < 33 or ord(c) > 126 for c in token):
            raise ValueError("Token myBK không hợp lệ")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 60:
            raise ValueError("Thời gian chờ không hợp lệ")
        self._token = token
        self._transport = transport or _https_transport
        self._timeout = float(timeout)

    def __repr__(self) -> str:
        return "MyBKReadClient(<redacted>)"

    def _fetch(self, source: str, path: str, *, body: Any = None, method: str = "GET", expected: type = list) -> dict[str, Any]:
        # Paths are private constants constructed in this module, never caller input.
        headers = {"accept": "application/json", "accept-language": "vi", "authorization": self._token}
        encoded = None
        if method == "POST":
            headers["content-type"] = "application/json"
            encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        try:
            status, payload = self._transport(method, _BASE + path, headers, encoded, self._timeout)
        except Exception:
            # Never forward a transport exception that may contain headers,
            # an upstream body, a token, or personal information.
            raise MyBKSourceError(source, "network_error") from None
        if 300 <= status < 400:
            raise MyBKSourceError(source, "redirect_rejected")
        if status in (401, 403):
            raise MyBKSourceError(source, "authorization_failed")
        if status != 200:
            raise MyBKSourceError(source, "http_error")
        if not isinstance(payload, bytes) or len(payload) > _MAX_RESPONSE_BYTES:
            raise MyBKSourceError(source, "invalid_response_size")
        try:
            response = json.loads(payload.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise MyBKSourceError(source, "invalid_json") from None
        if not isinstance(response, dict) or str(response.get("code")) != "200" or not isinstance(response.get("data"), expected):
            raise MyBKSourceError(source, "invalid_response")
        if expected is list and any(not isinstance(row, dict) for row in response["data"]):
            raise MyBKSourceError(source, "invalid_response")
        return response

    def read_snapshot(self, semester: str | None = None, *, expected_student_code: str | None = None) -> dict[str, Any]:
        """Đọc hồ sơ, điểm, tiến độ, lịch của chủ phiên; không đăng ký hay sửa dữ liệu.

        Nếu không chỉ định kỳ, dùng kỳ được myBK đánh dấu isCurrent. Không tự
        đoán theo ngày. Nếu một nguồn sau hồ sơ thất bại, giữ trạng thái failed.
        Dữ liệu trả về nhạy cảm; bên gọi chịu trách nhiệm kiểm soát truy cập.
        """
        if semester is not None and (not isinstance(semester, str) or not re.fullmatch(r"[0-9]{5}", semester)):
            raise ValueError("Mã kỳ phải gồm 5 chữ số")
        info = self._fetch("student_info", "/api/v1/student/get-student-info?null", expected=dict)
        student = info["data"]
        code, internal_id = student.get("code"), student.get("id")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", code):
            raise MyBKSourceError("student_info", "invalid_student_code")
        if expected_student_code is not None and code != expected_student_code:
            raise MyBKSourceError("student_info", "student_mismatch")
        if isinstance(internal_id, bool) or not isinstance(internal_id, (int, str)) or not re.fullmatch(r"[0-9]{1,20}", str(internal_id)):
            raise MyBKSourceError("student_info", "invalid_student_id")
        semester_source = "user_selected"
        if semester is None:
            try:
                semester_rows = self._fetch("current_semester", "/api/v1/semester-year/short?null")["data"]
            except MyBKSourceError:
                raise MyBKSourceError("current_semester", "current_semester_unavailable") from None
            current_rows = [row for row in semester_rows if row.get("isCurrent") is True]
            current_codes = set()
            for row in current_rows:
                value = row.get("code")
                if isinstance(value, bool) or not isinstance(value, (str, int)) or not re.fullmatch(r"[0-9]{5}", str(value)):
                    raise MyBKSourceError("current_semester", "current_semester_unavailable")
                current_codes.add(str(value))
            if len(current_codes) != 1:
                raise MyBKSourceError("current_semester", "current_semester_unavailable")
            semester = current_codes.pop()
            semester_source = "mybk_current"
        sources: dict[str, dict[str, Any]] = {"student_info": {"status": "success", "response": info}}

        def fetch_optional(name: str, path: str, *, method: str = "GET", body: Any = None) -> None:
            try:
                response = self._fetch(name, path, method=method, body=body)
                sources[name] = {"status": "success", "response": response}
            except MyBKSourceError as error:
                sources[name] = {"status": "failed", "reason": error.reason, "response": None}

        # myBK's own summary supplies overall credits and GPA. Check both
        # identifiers before exposing it; it is optional if the endpoint fails.
        try:
            summary = self._fetch("curriculum_summary", "/api/share/ket-qua-hoc-tap/thong-tin-mo-ta-ctdt/v2?tuychon=VIEWONLINE",
                                  method="POST", body="MYSEF", expected=dict)
            summary_data = summary["data"]
            curriculum = student.get("curriculum")
            curriculum_code = curriculum.get("code") if isinstance(curriculum, dict) else None
            if str(summary_data.get("masv", "")) != code or not curriculum_code or summary_data.get("mactdt") != curriculum_code:
                raise MyBKSourceError("curriculum_summary", "identity_or_curriculum_mismatch")
            sources["curriculum_summary"] = {"status": "success", "response": summary}
        except MyBKSourceError as error:
            sources["curriculum_summary"] = {"status": "failed", "reason": error.reason, "response": None}
        fetch_optional("grades", "/api/share/ket-qua-hoc-tap/danh-sach-diem-hoc-ky-mon-hoc/v2?tuychon=BANGDIEM_MONHOC", method="POST", body=code)
        fetch_optional("progress", "/api/share/ket-qua-hoc-tap/danh-sach-mon-hoc-ctdt/v2", method="POST", body=code)
        query = urlencode({"studentId": str(internal_id), "semesterYear": semester})
        fetch_optional("schedule", "/api/v1/student/schedule?" + query + "&null")
        identity = check_mybk_source_identity(info, sources["grades"]["response"], sources["schedule"]["response"], sources["progress"]["response"])
        return {"semester": semester, "semester_source": semester_source, "sources": sources, "identity_field_check": identity,
                "authentication_verified_by_pods": False}
