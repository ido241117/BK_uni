"""Kho tài khoản Pods (G3): người dùng Google, tiến độ, phương án đã lưu, xóa dữ liệu.

Postgres lấy từ PODS_STORE_URL (Supabase riêng của Pods). Trống thì không có kho: đăng nhập Google tắt,
Pods vẫn chạy như phiên tạm 30 phút. Test dùng MemoryStore.

Mỗi tài khoản một dòng pods_progress, hai cột:
- data: tiến độ gọn cho bộ giải {"curriculum_code", "curriculum_name", "admission_year", "current_semester",
  "completed": [mã], "failed": [mã], "in_progress": [mã], "unknown_codes": [mã]}
- view (07/12): nguyên màn hình Tổng quan lúc vừa đồng bộ/dán (có họ tên, MSSV, GPA, bảng điểm theo người dùng
  chốt), để vào lại thấy y như cũ. Không bao giờ lưu mật khẩu SSO.
"""
from __future__ import annotations

import json
import os
import sys
import itertools
import threading
import uuid
from pathlib import Path
from typing import Any, Protocol

from . import core_input as ci

SCHEMAS = [Path(__file__).resolve().parents[1] / "sql" / name for name in ("pods_store_001.sql", "pods_store_002.sql", "pods_store_003.sql", "pods_store_004.sql",
                                                                         "pods_store_005.sql")]
MAX_PLANS = 20


def compact_progress(student: dict[str, Any]) -> dict[str, Any]:
    """core_student → dạng lưu DB: chỉ mã môn theo trạng thái."""
    base = student.get("imported_courses", student["student_courses"])
    by = lambda status: sorted(r["course"]["code"] for r in base if r["status"] == status)  # noqa: E731
    in_progress = student.get("in_progress")
    if in_progress is None:
        in_progress = [r["course"]["code"] for r in student["student_courses"] if r["status"] == "in-progress"]
    return {"curriculum_code": student["curriculum_code"], "curriculum_name": student.get("curriculum_name"),
            "requested_program": student.get("requested_program"), "curriculum_mode": student.get("curriculum_mode"),
            "admission_year": student.get("admission_year"), "current_semester": student.get("current_semester"),
            "completed": by("completed"), "failed": by("failed"), "in_progress": sorted(in_progress),
            "in_progress_blocks": dict(student.get("in_progress_blocks") or {}),
            "unknown_codes": list(student.get("unknown_codes") or [])}


def restore_progress(data: dict[str, Any]) -> dict[str, Any]:
    """Dạng DB → core_student (như phiên dán/PDF), dựng lại môn từ danh mục."""
    rows = []
    for status in ("completed", "failed"):
        for code in data.get(status) or []:
            course = ci.course_by_code(code)
            if course:
                rows.append({"course": course, "status": status, "passed_before": status == "completed"})
    student = {"curriculum_code": data["curriculum_code"], "curriculum_name": data.get("curriculum_name"),
               "requested_program": data.get("requested_program"), "curriculum_mode": data.get("curriculum_mode"),
               "admission_year": data.get("admission_year"), "imported_courses": rows, "student_courses": rows,
               "in_progress": [], "unknown_codes": data.get("unknown_codes") or [],
               "current_semester": data.get("current_semester") or ci.current_semester()}
    from . import core
    core.set_in_progress(student, data.get("in_progress") or [], data.get("in_progress_blocks") or {})
    return student


class Store(Protocol):
    def upsert_user(self, google_sub: str, email: str) -> str: ...
    def get_progress(self, user_id: str) -> dict[str, Any] | None: ...
    def get_view(self, user_id: str) -> dict[str, Any] | None: ...
    def load_progress(self, user_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]: ...
    def save_progress(self, user_id: str, data: dict[str, Any], view: dict[str, Any] | None = None) -> None: ...
    def note_missing_program(self, code: str) -> None: ...
    def get_settings(self, user_id: str) -> dict[str, Any] | None: ...
    def course_detail(self, code: str) -> dict[str, Any] | None: ...
    def save_settings(self, user_id: str, settings: dict[str, Any]) -> None: ...
    def list_plans(self, user_id: str) -> list[dict[str, Any]]: ...
    def add_plan(self, user_id: str, name: str, scenario: dict[str, Any], result: dict[str, Any]) -> str: ...
    def get_plan(self, user_id: str, plan_id: str) -> dict[str, Any] | None: ...
    def delete_plan(self, user_id: str, plan_id: str) -> bool: ...
    def delete_user(self, user_id: str) -> None: ...


class MemoryStore:
    """Kho trong RAM cho test và chạy local không có DB."""
    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.progress: dict[str, dict[str, Any]] = {}
        self.views: dict[str, dict[str, Any]] = {}
        self.missing_programs: dict[str, int] = {}
        self.settings: dict[str, dict[str, Any]] = {}
        self.course_details: dict[str, dict[str, Any]] = {}  # test tự nạp
        self.plans: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._seq = itertools.count()

    def upsert_user(self, google_sub: str, email: str) -> str:
        with self._lock:
            for uid, u in self.users.items():
                if u["google_sub"] == google_sub:
                    u["email"] = email
                    return uid
            uid = str(uuid.uuid4())
            self.users[uid] = {"google_sub": google_sub, "email": email}
            return uid

    def get_progress(self, user_id: str) -> dict[str, Any] | None:
        return self.progress.get(user_id)

    def load_progress(self, user_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        return self.progress.get(user_id), self.views.get(user_id)

    def get_view(self, user_id: str) -> dict[str, Any] | None:
        return self.views.get(user_id)

    def save_progress(self, user_id: str, data: dict[str, Any], view: dict[str, Any] | None = None) -> None:
        self.progress[user_id] = json.loads(json.dumps(data))
        if view is not None:  # None = giữ màn hình đã lưu (vd chỉ đổi môn đang học)
            self.views[user_id] = json.loads(json.dumps(view))

    def note_missing_program(self, code: str) -> None:
        self.missing_programs[code] = self.missing_programs.get(code, 0) + 1

    def get_settings(self, user_id: str) -> dict[str, Any] | None:
        return self.settings.get(user_id)

    def course_detail(self, code: str) -> dict[str, Any] | None:
        return self.course_details.get(code)

    def save_settings(self, user_id: str, settings: dict[str, Any]) -> None:
        self.settings[user_id] = json.loads(json.dumps(settings))

    def list_plans(self, user_id: str) -> list[dict[str, Any]]:
        mine = [p for p in self.plans.values() if p["user_id"] == user_id]
        return [{k: p[k] for k in ("id", "name", "created_at")} for p in sorted(mine, key=lambda p: p["seq"], reverse=True)]

    def add_plan(self, user_id: str, name: str, scenario: dict[str, Any], result: dict[str, Any]) -> str:
        with self._lock:
            mine = sorted((p for p in self.plans.values() if p["user_id"] == user_id), key=lambda p: p["seq"])
            for old in mine[: max(0, len(mine) - MAX_PLANS + 1)]:
                self.plans.pop(old["id"])
            pid = str(uuid.uuid4())
            self.plans[pid] = {"id": pid, "user_id": user_id, "name": name, "scenario": scenario, "result": result,
                               "created_at": "", "seq": next(self._seq)}
            return pid

    def get_plan(self, user_id: str, plan_id: str) -> dict[str, Any] | None:
        p = self.plans.get(plan_id)
        return {k: p[k] for k in ("id", "name", "scenario", "result", "created_at")} if p and p["user_id"] == user_id else None

    def delete_plan(self, user_id: str, plan_id: str) -> bool:
        p = self.plans.get(plan_id)
        if p and p["user_id"] == user_id:
            del self.plans[plan_id]
            return True
        return False

    def delete_user(self, user_id: str) -> None:
        self.users.pop(user_id, None)
        self.progress.pop(user_id, None)
        self.views.pop(user_id, None)
        self.settings.pop(user_id, None)
        for pid in [k for k, p in self.plans.items() if p["user_id"] == user_id]:
            del self.plans[pid]


class PostgresStore:
    """Supabase qua session pooler, dùng pool kết nối (07/12).

    - Pool giữ sẵn kết nối: trước đây mỗi lời gọi mở kết nối mới tốn ~0,47 s (TLS tới Singapore), truy vấn chỉ ~0,05 s.
    - Mỗi `with self._tx() as conn` là MỘT transaction: thoát bình thường thì COMMIT, có lỗi thì ROLLBACK
      (psycopg_pool tự làm). Thao tác nhiều câu lệnh (lưu phương án + cắt bớt bản cũ) vì vậy hoặc xong hết hoặc không gì.
    - statement_timeout 8 s mỗi kết nối: DB treo thì request báo lỗi, không giữ luồng máy chủ mãi.
    """
    def __init__(self, url: str, max_size: int = 4) -> None:
        from psycopg_pool import ConnectionPool
        self._pool = ConnectionPool(url, min_size=1, max_size=max_size, timeout=10, max_idle=300,
                                    kwargs={"connect_timeout": 8}, configure=self._configure,
                                    check=ConnectionPool.check_connection, open=False, name="pods-store")
        self._pool.open(wait=False)  # không chặn lúc khởi động nếu DB chậm; lời gọi đầu tiên sẽ chờ

    @staticmethod
    def _configure(conn) -> None:
        conn.execute("SET statement_timeout = '8s'")
        conn.execute("SET idle_in_transaction_session_timeout = '15s'")
        conn.commit()

    def _tx(self):
        return self._pool.connection()

    def close(self) -> None:
        self._pool.close()

    def init_schema(self) -> list[str]:
        """Chạy các file SQL chưa chạy, theo thứ tự; mỗi file một transaction, lỗi thì rollback file đó và dừng.
        Khóa advisory để hai máy chủ khởi động cùng lúc không chạy chồng. Trả về tên file vừa chạy."""
        ran = []
        with self._tx() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('pods_schema_migrations'))")
            conn.execute("CREATE TABLE IF NOT EXISTS pods_schema_migrations "
                         "(name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            done = {r[0] for r in conn.execute("SELECT name FROM pods_schema_migrations")}
            for schema in SCHEMAS:
                if schema.name in done:
                    continue
                with conn.transaction():  # SAVEPOINT: file lỗi thì chỉ file đó lùi lại, rồi ném lỗi ra ngoài
                    conn.execute(schema.read_text(encoding="utf-8"))
                    conn.execute("INSERT INTO pods_schema_migrations (name) VALUES (%s)", (schema.name,))
                ran.append(schema.name)
        return ran

    def upsert_user(self, google_sub: str, email: str) -> str:
        with self._tx() as conn:
            row = conn.execute(
                "INSERT INTO pods_users (google_sub, email) VALUES (%s, %s) "
                "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email, last_login = now() RETURNING id",
                (google_sub, email)).fetchone()
            return str(row[0])

    def load_progress(self, user_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Tiến độ + màn hình đã lưu trong một lượt (trước là hai kết nối)."""
        with self._tx() as conn:
            row = conn.execute("SELECT data, view FROM pods_progress WHERE user_id = %s", (user_id,)).fetchone()
            return (row[0], row[1]) if row else (None, None)

    def get_progress(self, user_id: str) -> dict[str, Any] | None:
        return self.load_progress(user_id)[0]

    def get_view(self, user_id: str) -> dict[str, Any] | None:
        return self.load_progress(user_id)[1]

    def save_progress(self, user_id: str, data: dict[str, Any], view: dict[str, Any] | None = None) -> None:
        from psycopg.types.json import Jsonb
        with self._tx() as conn:
            # view NULL = giữ màn hình đã lưu (vd chỉ đổi môn đang học ở trang Lộ trình).
            conn.execute("INSERT INTO pods_progress (user_id, data, view) VALUES (%s, %s, %s) "
                         "ON CONFLICT (user_id) DO UPDATE SET data = EXCLUDED.data, "
                         "view = COALESCE(EXCLUDED.view, pods_progress.view), updated_at = now()",
                         (user_id, Jsonb(data), Jsonb(view) if view is not None else None))

    def note_missing_program(self, code: str) -> None:
        with self._tx() as conn:
            conn.execute("INSERT INTO pods_missing_programs (code) VALUES (%s) ON CONFLICT (code) DO UPDATE "
                         "SET hits = pods_missing_programs.hits + 1, last_seen = now()", (code,))

    def course_detail(self, code: str) -> dict[str, Any] | None:
        """Đề cương mới nhất + các kỳ đã mở, đọc từ schema bk_uni (chép từ DB BK_uni, tools/sao-chep-db-bkuni.py).
        So mã bằng lower(code) để dùng index UQ_courses_code_lower; đề cương dùng IDX_course_outline_code."""
        try:
            with self._tx() as conn:
                row = conn.execute("SELECT version, applies_from, content FROM bk_uni.course_outlines WHERE course_code = %s "
                                   "ORDER BY applies_from DESC NULLS LAST, version DESC LIMIT 1", (code,)).fetchone()
                opened = [r[0] for r in conn.execute(
                    "SELECT o.semester_code FROM bk_uni.course_opened_semesters o JOIN bk_uni.courses c ON c.id = o.course_id "
                    "WHERE lower(c.code) = lower(%s) ORDER BY o.semester_code", (code,))]
        except Exception:  # schema bk_uni chưa chép: chỉ không có chi tiết
            return None
        if not row and not opened:
            return None
        return {"opened": opened, "outline": {"version": row[0], "applies_from": row[1], "content": row[2]} if row else None}

    def get_settings(self, user_id: str) -> dict[str, Any] | None:
        with self._tx() as conn:
            row = conn.execute("SELECT settings FROM pods_planner_settings WHERE user_id = %s", (user_id,)).fetchone()
            return row[0] if row else None

    def save_settings(self, user_id: str, settings: dict[str, Any]) -> None:
        from psycopg.types.json import Jsonb
        with self._tx() as conn:
            conn.execute("INSERT INTO pods_planner_settings (user_id, settings) VALUES (%s, %s) ON CONFLICT (user_id) "
                         "DO UPDATE SET settings = EXCLUDED.settings, updated_at = now()", (user_id, Jsonb(settings)))

    def list_plans(self, user_id: str) -> list[dict[str, Any]]:
        with self._tx() as conn:
            rows = conn.execute("SELECT id, name, created_at FROM pods_plans WHERE user_id = %s "
                                "ORDER BY created_at DESC", (user_id,)).fetchall()
            return [{"id": str(r[0]), "name": r[1], "created_at": r[2].isoformat()} for r in rows]

    def add_plan(self, user_id: str, name: str, scenario: dict[str, Any], result: dict[str, Any]) -> str:
        """Một transaction: khóa dòng tài khoản (hai tab lưu cùng lúc thì lần lượt), thêm, cắt còn MAX_PLANS bản.
        Lỗi ở bất kỳ bước nào thì ROLLBACK, không mất phương án cũ."""
        from psycopg.types.json import Jsonb
        with self._tx() as conn:
            if conn.execute("SELECT 1 FROM pods_users WHERE id = %s FOR UPDATE", (user_id,)).fetchone() is None:
                raise LookupError("Tài khoản không còn.")
            row = conn.execute("INSERT INTO pods_plans (user_id, name, scenario, result) VALUES (%s, %s, %s, %s) "
                               "RETURNING id", (user_id, name, Jsonb(scenario), Jsonb(result))).fetchone()
            conn.execute("DELETE FROM pods_plans WHERE user_id = %s AND id NOT IN (SELECT id FROM pods_plans "
                         "WHERE user_id = %s ORDER BY created_at DESC, id LIMIT %s)", (user_id, user_id, MAX_PLANS))
            return str(row[0])

    def get_plan(self, user_id: str, plan_id: str) -> dict[str, Any] | None:
        with self._tx() as conn:
            row = conn.execute("SELECT id, name, scenario, result, created_at FROM pods_plans "
                               "WHERE user_id = %s AND id = %s", (user_id, plan_id)).fetchone()
            return {"id": str(row[0]), "name": row[1], "scenario": row[2], "result": row[3],
                    "created_at": row[4].isoformat()} if row else None

    def delete_plan(self, user_id: str, plan_id: str) -> bool:
        with self._tx() as conn:
            return conn.execute("DELETE FROM pods_plans WHERE user_id = %s AND id = %s",
                                (user_id, plan_id)).rowcount > 0

    def delete_user(self, user_id: str) -> None:
        with self._tx() as conn:
            conn.execute("DELETE FROM pods_users WHERE id = %s", (user_id,))  # CASCADE xóa tiến độ, phương án, cài đặt


def from_env() -> Store | None:
    url = os.environ.get("PODS_STORE_URL", "").strip()
    return PostgresStore(url) if url else None


if __name__ == "__main__":  # python -m pods.store --init : tạo bảng trên Supabase (đọc PODS_STORE_URL)
    store = from_env()
    if store is None or sys.argv[1:] != ["--init"]:
        sys.exit("Dùng: PODS_STORE_URL=... python -m pods.store --init")
    try:
        ran = store.init_schema()
    finally:
        store.close()
    print("Đã chạy: " + (", ".join(ran) if ran else "không có file mới (DB đã đủ)."))
