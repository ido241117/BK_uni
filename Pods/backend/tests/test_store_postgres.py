"""Kho Pods trên Postgres thật (Postgres local cổng 25432 của Pods, schema riêng, xóa sau khi chạy).

Kiểm: migration chạy một lần và ghi lại; mỗi thao tác là một transaction (lỗi thì rollback, không còn dữ liệu dở);
lưu phương án cắt còn MAX_PLANS bản kể cả khi hai luồng lưu cùng lúc; ràng buộc CHECK chặn dữ liệu hỏng;
xóa tài khoản xóa hết dữ liệu theo. Không có Postgres local thì bỏ qua.
"""
from __future__ import annotations

import threading
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _local_url() -> str | None:
    pw = ROOT / ".runtime" / "password"
    if not pw.exists():
        return None
    return f"host=127.0.0.1 port=25432 dbname=pods_local user=pods password={pw.read_text(encoding='utf-8').strip()}"


class PostgresStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        base = _local_url()
        if base is None:
            raise unittest.SkipTest("Chưa có Postgres local của Pods")
        try:
            cls.admin = psycopg.connect(base, connect_timeout=3, autocommit=True)
        except psycopg.OperationalError:
            raise unittest.SkipTest("Postgres local của Pods chưa chạy (tools/postgres-local.ps1 start)")
        cls.schema = "pods_store_test_" + uuid.uuid4().hex[:8]
        cls.admin.execute(f"CREATE SCHEMA {cls.schema}")
        from pods import store as store_mod
        cls.mod = store_mod
        cls.store = store_mod.PostgresStore(f"{base} options='-c search_path={cls.schema},public'")
        cls.ran = cls.store.init_schema()

    @classmethod
    def tearDownClass(cls):
        cls.store.close()
        cls.admin.execute(f"DROP SCHEMA {cls.schema} CASCADE")
        cls.admin.close()

    def count(self, sql, *args):
        return self.admin.execute(sql.replace("{s}", self.schema), args).fetchone()[0]

    def test_migrations_run_once_and_are_recorded(self):
        self.assertEqual(self.ran, [p.name for p in self.mod.SCHEMAS])
        self.assertEqual(self.store.init_schema(), [])  # lần hai: không chạy lại gì
        self.assertEqual(self.count("SELECT count(*) FROM {s}.pods_schema_migrations"), len(self.mod.SCHEMAS))

    def test_progress_roundtrip_in_one_read(self):
        uid = self.store.upsert_user("sub-progress", "a@example.com")
        self.assertEqual(self.store.upsert_user("sub-progress", "b@example.com"), uid)  # cùng Google sub → cùng tài khoản
        self.store.save_progress(uid, {"completed": ["CO1005"]}, {"profile": {}})
        self.store.save_progress(uid, {"completed": ["CO1005", "CO2003"]})  # view None: giữ màn hình cũ
        self.assertEqual(self.store.load_progress(uid), ({"completed": ["CO1005", "CO2003"]}, {"profile": {}}))

    def test_failed_write_rolls_back_whole_transaction(self):
        uid = self.store.upsert_user("sub-rollback", "r@example.com")
        with self.assertRaises(Exception):
            with self.store._tx() as conn:  # câu đầu thành công, câu sau lỗi → cả hai lùi lại
                conn.execute("INSERT INTO pods_plans (user_id, name, scenario, result) VALUES (%s, 'x', '{}', '{}')", (uid,))
                conn.execute("INSERT INTO pods_plans (user_id, name, scenario, result) VALUES (%s, '', '{}', '{}')", (uid,))
        self.assertEqual(self.store.list_plans(uid), [])

    def test_check_constraints_reject_bad_rows(self):
        import psycopg
        uid = self.store.upsert_user("sub-check", "c@example.com")
        for bad in ([1, 2], "text"):
            with self.assertRaises(psycopg.errors.CheckViolation):
                self.store.save_settings(uid, bad)  # type: ignore[arg-type]
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.store.add_plan(uid, "   ", {}, {})
        self.assertEqual(self.store.list_plans(uid), [])  # lỗi giữa chừng không để lại phương án dở
        self.assertIsNone(self.store.get_settings(uid))

    def test_add_plan_trims_to_max_even_when_concurrent(self):
        uid = self.store.upsert_user("sub-plans", "p@example.com")
        errors = []

        def save(i):
            try:
                self.store.add_plan(uid, f"pa {i}", {"i": i}, {"ok": True})
            except Exception as e:  # pragma: no cover - chỉ để báo lỗi
                errors.append(e)

        threads = [threading.Thread(target=save, args=(i,)) for i in range(self.mod.MAX_PLANS + 6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.store.list_plans(uid)), self.mod.MAX_PLANS)

    def test_add_plan_for_deleted_user_fails_cleanly(self):
        with self.assertRaises(LookupError):
            self.store.add_plan(str(uuid.uuid4()), "x", {}, {})

    def test_delete_user_removes_everything(self):
        uid = self.store.upsert_user("sub-delete", "d@example.com")
        self.store.save_progress(uid, {"completed": []}, {"v": 1})
        self.store.save_settings(uid, {"scenario": {}})
        pid = self.store.add_plan(uid, "giữ", {}, {})
        self.store.delete_user(uid)
        self.assertEqual(self.store.load_progress(uid), (None, None))
        self.assertIsNone(self.store.get_settings(uid))
        self.assertIsNone(self.store.get_plan(uid, pid))
        self.assertEqual(self.count("SELECT count(*) FROM {s}.pods_users WHERE id = %s", uid), 0)


if __name__ == "__main__":
    unittest.main()
