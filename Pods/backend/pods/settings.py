"""Cấu hình chạy Pods: local (mặc định, như cũ) hoặc deploy, đọc từ biến môi trường.

Biến môi trường (để trống = chạy local như trước 05/12):
- PODS_DATABASE_URL: chuỗi kết nối Postgres (vd Supabase). Trống thì dùng Postgres local cổng 25432,
  mật khẩu trong Pods/.runtime/password.
- PODS_PUBLIC_ORIGIN (hoặc RENDER_EXTERNAL_URL do Render tự đặt): địa chỉ công khai, vd
  "https://bk-pods.onrender.com". Có giá trị thì bật chế độ deploy:
  nhận yêu cầu từ Internet đúng host đó, cookie chỉ gửi qua HTTPS.
- PODS_SSO_ENABLED: "0" để tắt đồng bộ SSO myBK (không nhận mật khẩu). Mặc định bật.
- PODS_STORE_URL: Postgres lưu tài khoản/tiến độ/phương án (Supabase riêng của Pods, store.py). Trống thì tắt đăng nhập.
- PODS_GOOGLE_CLIENT_ID, PODS_SESSION_SECRET: đăng nhập Google và khóa ký cookie (auth.py).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import psycopg

ROOT = Path(__file__).resolve().parents[2]
LOCAL_ORIGINS = frozenset({"http://127.0.0.1:8765", "http://localhost:8765"})
LOCAL_HOSTS = frozenset({"127.0.0.1:8765", "localhost:8765"})


def public_origin() -> str | None:
    # Render tự đặt RENDER_EXTERNAL_URL (vd https://bk-pods.onrender.com); PODS_PUBLIC_ORIGIN ghi đè nếu có.
    value = (os.environ.get("PODS_PUBLIC_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
    if not value:
        return None
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.netloc or parts.path or parts.query:
        raise ValueError("PODS_PUBLIC_ORIGIN phải có dạng https://ten-mien, không có đường dẫn")
    return value


def is_public() -> bool:
    return public_origin() is not None


def allowed_origins() -> frozenset[str]:
    origin = public_origin()
    return frozenset({origin}) if origin else LOCAL_ORIGINS


def allowed_hosts() -> frozenset[str]:
    origin = public_origin()
    return frozenset({urlsplit(origin).netloc}) if origin else LOCAL_HOSTS


def sso_enabled() -> bool:
    return os.environ.get("PODS_SSO_ENABLED", "1").strip() != "0"


def db_connect(**kwargs: Any) -> psycopg.Connection:
    """Kết nối Postgres của Pods; không ghi chuỗi kết nối hay mật khẩu ra log."""
    url = os.environ.get("PODS_DATABASE_URL", "").strip()
    if url:
        return psycopg.connect(url, connect_timeout=5, **kwargs)
    password = (ROOT / ".runtime" / "password").read_text(encoding="utf-8").strip()
    return psycopg.connect(host="127.0.0.1", port=25432, dbname="pods_local", user="pods",
                           password=password, connect_timeout=3, **kwargs)
