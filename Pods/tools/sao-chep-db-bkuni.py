"""Sao dữ liệu học vụ từ DB BK_uni (Supabase chung, CHỈ ĐỌC) sang DB Pods (Supabase riêng), cùng schema `bk_uni`.

07/12/2026, theo người dùng: "bưng nguyên database bên BK_uni qua, chạy migration lại bên Pods cho giống BK_uni".
- Schema: chạy đúng các migration TypeORM của BK_uni lên DB Pods (`--migrate`), nên bảng/cột giống hệt.
- Dữ liệu: chỉ các bảng học vụ (CTĐT, môn, khối, quan hệ, lịch mở, đề cương...). Bảng tài khoản/sinh viên của
  BK_uni KHÔNG chép (dữ liệu cá nhân người khác): giữ bảng rỗng.
- Nguồn mở phiên read-only; không in mật khẩu.

Chạy (từ thư mục Pods):
  .venv/Scripts/python tools/sao-chep-db-bkuni.py --list       # xem bảng, số dòng, migration ở nguồn
  .venv/Scripts/python tools/sao-chep-db-bkuni.py --migrate    # chạy migration BK_uni lên DB Pods
  .venv/Scripts/python tools/sao-chep-db-bkuni.py --copy       # chép dữ liệu học vụ (xóa dữ liệu cũ của các bảng đó ở đích)
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "bk_uni"
# Bảng có dữ liệu cá nhân / tài khoản của BK_uni: không chép.
PRIVATE = {"users", "sessions", "auth_sessions", "user_sessions", "refresh_tokens", "student_profiles", "student_progress_imports",
           "student_courses", "student_course_statuses", "student_plans", "plans", "plan_settings", "audit_logs",
           "audit_log", "advisor_conversations", "advisor_messages", "students", "student_course_records",
           "student_semester_records", "student_gpa", "migrations", "typeorm_metadata"}
PRIVATE_PREFIX = ("student_", "user_", "advisor_", "audit")


def env_file(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def source_conn():
    e = env_file(ROOT / "Backend" / ".env")
    conn = psycopg.connect(host=e["DB_HOST"], port=int(e.get("DB_PORT", 5432)), user=e["DB_USERNAME"],
                           password=e["DB_PASSWORD"], dbname=e["DB_NAME"], sslmode="require", connect_timeout=10,
                           prepare_threshold=None)
    conn.execute("SET default_transaction_read_only = on")
    conn.commit()
    return conn


def target_url() -> str:
    return (ROOT / "Pods" / ".runtime" / "supabase-url").read_text(encoding="utf-8").strip()


def target_conn():
    return psycopg.connect(target_url(), connect_timeout=10, prepare_threshold=None)


def is_private(table: str) -> bool:
    return table in PRIVATE or table.startswith(PRIVATE_PREFIX)


def tables(conn) -> list[str]:
    rows = conn.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s AND table_type = 'BASE TABLE' "
                        "ORDER BY table_name", (SCHEMA,)).fetchall()
    return [r[0] for r in rows]


def cmd_list() -> None:
    with source_conn() as src:
        for t in tables(src):
            n = src.execute(sql.SQL("SELECT count(*) FROM {}.{}").format(sql.Identifier(SCHEMA), sql.Identifier(t))).fetchone()[0]
            print(f"{'BỎ (cá nhân)' if is_private(t) else 'chép':13} {t:45} {n}")
        try:
            names = [r[0] for r in src.execute(sql.SQL("SELECT name FROM {}.migrations ORDER BY id").format(sql.Identifier(SCHEMA)))]
            print("Migration đã chạy ở nguồn:", len(names), "| cuối:", names[-1] if names else "-")
        except Exception as error:  # noqa: BLE001
            print("Không đọc được bảng migrations:", type(error).__name__)


def cmd_migrate() -> None:
    u = urlparse(target_url())
    with target_conn() as conn:
        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(SCHEMA)))
        conn.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    env = {**os.environ, "DB_HOST": u.hostname, "DB_PORT": str(u.port or 5432), "DB_USERNAME": unquote(u.username),
           "DB_PASSWORD": unquote(u.password), "DB_NAME": (u.path or "/postgres").lstrip("/") or "postgres",
           "DB_SCHEMA": SCHEMA, "DB_SSL_MODE": "require"}
    npm = "npm.cmd" if os.name == "nt" else "npm"
    done = subprocess.run([npm, "--prefix", str(ROOT / "Backend"), "run", "migration:run"], env=env, text=True,
                          capture_output=True, encoding="utf-8", errors="replace")
    tail = "\n".join(line for line in (done.stdout + done.stderr).splitlines()
                     if "password" not in line.lower())[-3000:]
    print(tail)
    if done.returncode:
        sys.exit(done.returncode)


def columns(conn, table: str) -> list[str]:
    return [r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND "
                                       "table_name = %s ORDER BY ordinal_position", (SCHEMA, table))]


def cmd_copy() -> None:
    with source_conn() as src, target_conn() as dst:
        wanted = [t for t in tables(src) if not is_private(t)]
        have = set(tables(dst))
        missing = [t for t in wanted if t not in have]
        if missing:
            sys.exit(f"Đích thiếu bảng {missing}: chạy --migrate trước.")
        dst.execute("SET session_replication_role = replica")  # tạm tắt khóa ngoại khi nạp
        dst.execute(sql.SQL("TRUNCATE {} CASCADE").format(sql.SQL(", ").join(
            sql.Identifier(SCHEMA, t) for t in wanted)))
        for t in wanted:
            cols = [c for c in columns(src, t) if c in set(columns(dst, t))]
            ident = sql.SQL(", ").join(map(sql.Identifier, cols))
            copy_out = sql.SQL("COPY (SELECT {} FROM {}) TO STDOUT").format(ident, sql.Identifier(SCHEMA, t))
            copy_in = sql.SQL("COPY {} ({}) FROM STDIN").format(sql.Identifier(SCHEMA, t), ident)
            n = 0
            with src.cursor().copy(copy_out) as out, dst.cursor().copy(copy_in) as inp:
                for chunk in out:
                    inp.write(chunk)
                    n += len(chunk)
            rows = dst.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(SCHEMA, t))).fetchone()[0]
            print(f"{t:45} {rows} dòng ({n / 1e6:.1f} MB)")
        dst.execute("SET session_replication_role = origin")
        dst.commit()


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "--list"
    {"--list": cmd_list, "--migrate": cmd_migrate, "--copy": cmd_copy}[arg]()
