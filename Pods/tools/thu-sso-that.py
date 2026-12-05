"""Kiểm tra myBK từ stdin ẩn; không ghi thông tin đăng nhập hay snapshot ra file."""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from pods.mybk_client import MyBKSourceError
from pods.mybk_sso import MyBKSSOError, login_and_read_mybk
from pods.student_snapshot import prepare_student_snapshot


def main() -> int:
    username = getpass.getpass("SSO username (khong hien): ")
    password = getpass.getpass("SSO password (khong hien): ")
    semester = input("Ky can kiem tra (5 chu so): ").strip()
    try:
        snapshot = login_and_read_mybk(username, password, semester)
        del username, password
        print("Ket noi SSO va doc ho so: thanh cong")
        for name in ("student_info", "grades", "progress", "schedule"):
            source = snapshot["sources"][name]
            data = source["response"]["data"] if source["response"] is not None else None
            length = len(data) if isinstance(data, list) else None
            print(f"{name}: {source['status']}" + (f", {length} dong" if length is not None else "")
                  + (f", ly do={source['reason']}" if source["status"] == "failed" else ""))
        identity = snapshot["identity_field_check"]
        print("Doi chieu truong ID:", identity["grades"]["status"], identity["schedule"]["status"], identity["progress"]["status"])
        prepared = prepare_student_snapshot(snapshot)
        print("Du lieu toi thieu trong bo nho:", len(prepared["progress_groups"]), "khoi,",
              len(prepared["course_attempts"]), "lan hoc,", len(prepared["schedule_course_candidates"]), "ma tren lich")
        print("Khong ghi du lieu ca nhan, mat khau, cookie hay token ra file/database.")
        return 0
    except (MyBKSSOError, MyBKSourceError) as error:
        print("Khong hoan tat ket noi:", error.reason)
    except Exception:
        print("Khong hoan tat ket noi: invalid_or_unexpected_response")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
