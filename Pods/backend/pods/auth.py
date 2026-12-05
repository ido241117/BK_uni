"""Đăng nhập Google (G3): xác minh ID token, cookie đăng nhập có chữ ký HMAC.

- PODS_GOOGLE_CLIENT_ID: Client ID web của Google (công khai). Trống thì tắt đăng nhập.
- PODS_SESSION_SECRET: khóa ký cookie. Trống thì sinh ngẫu nhiên mỗi lần khởi động
  (máy chủ ngủ/khởi động lại thì phải đăng nhập lại; dữ liệu trong DB vẫn còn).
ID token kiểm qua https://oauth2.googleapis.com/tokeninfo (Google tự kiểm chữ ký), rồi Pods kiểm aud, iss,
email_verified, exp. Không lưu token.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

COOKIE = "pods_user"
TTL_SECONDS = 14 * 24 * 3600
ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
_SECRET = (os.environ.get("PODS_SESSION_SECRET") or "").encode() or secrets.token_bytes(32)


class AuthError(Exception):
    pass


def client_id() -> str | None:
    return (os.environ.get("PODS_GOOGLE_CLIENT_ID") or "").strip() or None


def _tokeninfo(credential: str) -> dict[str, Any]:
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:  # noqa: S310 - URL cố định của Google
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError:
        raise AuthError("Google không xác nhận phiên đăng nhập này.") from None
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise AuthError("Chưa liên lạc được với Google. Thử lại sau nhé.") from None


def verify_google(credential: str, expected_client: str,
                  fetch: Callable[[str], dict[str, Any]] = _tokeninfo) -> dict[str, str]:
    """Trả {"sub", "email"} nếu token hợp lệ cho đúng Client ID của Pods."""
    info = fetch(credential)
    if info.get("aud") != expected_client or info.get("iss") not in ISSUERS:
        raise AuthError("Phiên đăng nhập Google không dành cho Pods.")
    if str(info.get("email_verified")).lower() != "true" or not info.get("email") or not info.get("sub"):
        raise AuthError("Tài khoản Google chưa xác minh email.")
    try:
        if int(info.get("exp", 0)) < time.time():
            raise AuthError("Phiên đăng nhập Google đã hết hạn.")
    except ValueError:
        raise AuthError("Phiên đăng nhập Google không hợp lệ.") from None
    return {"sub": str(info["sub"]), "email": str(info["email"])}


def _sign(payload: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(_SECRET, payload.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def make_cookie(user_id: str, email: str, now: float | None = None) -> str:
    expires = int((now or time.time()) + TTL_SECONDS)
    payload = base64.urlsafe_b64encode(json.dumps({"u": user_id, "e": email, "x": expires}).encode()).decode()
    return f"{payload}.{_sign(payload)}"


def read_cookie(value: str | None, now: float | None = None) -> dict[str, str] | None:
    """Cookie hợp lệ → {"user_id", "email"}; sai chữ ký hoặc hết hạn → None."""
    if not value or value.count(".") != 1:
        return None
    payload, sig = value.split(".")
    if not hmac.compare_digest(sig, _sign(payload)):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
    except ValueError:
        return None
    if int(data.get("x", 0)) < (now or time.time()):
        return None
    return {"user_id": data["u"], "email": data["e"]}
