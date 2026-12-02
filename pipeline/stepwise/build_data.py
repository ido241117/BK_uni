r"""Sinh dữ liệu mẫu cho stepwise/data từ instances/ (dữ liệu bịa hoặc công khai, không có dữ liệu thật).

    .venv\Scripts\python.exe -m stepwise.build_data

Muốn thêm một ca đúng 100% dạng web: bật backend với PLANNER_DUMP_DIR=<thư mục>, bấm Giải trên
trang Gợi ý bằng tài khoản thử, rồi chép file JSON vừa ghi vào stepwise/data/<tên-ca>/input.json.
Không chép file có dữ liệu sinh viên thật vào repo.
"""

from __future__ import annotations

import json
from pathlib import Path

from planner.model.input import KHMT, TOY, load_fixture

DATA = Path(__file__).resolve().parent / "data"


def request(path: Path, scenario: dict) -> dict:
    fixture = load_fixture(path)
    fixture.pop("scenarios")
    return {**fixture, "scenario": scenario}


def cases() -> dict[str, dict]:
    khmt_base = load_fixture(KHMT)["scenarios"][0]
    return {
        "toy-base": request(TOY, {"in_progress_results": {"CS201": "pass", "CS202": "pass"}}),
        "toy-rot-cs201": request(TOY, {"in_progress_results": {"CS201": "fail", "CS202": "pass"}}),
        "toy-ghim-sai": request(TOY, {"in_progress_results": {"CS201": "pass", "CS202": "pass"},
                                      "locked": [{"course_code": "XX999", "semester_code": "262"}]}),
        "khmt-base": request(KHMT, {k: v for k, v in khmt_base.items() if k not in ("id", "label")}),
    }


def main() -> None:
    for name, payload in cases().items():
        folder = DATA / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "input.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"ghi {folder / 'input.json'}")


if __name__ == "__main__":
    main()
