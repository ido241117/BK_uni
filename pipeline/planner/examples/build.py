"""Dựng lại input.json của các ca mẫu từ dữ liệu toy (instances/toy).

    cd pipeline
    .venv/Scripts/python -m planner.examples.build

Mỗi ca = sinh viên toy + một kịch bản. Chỉ ghi ``<ca>/input.json``; ``expected.json`` viết tay
(đáp án kiểm chứng), không sinh tự động, để test không tự xác nhận chính nó.
"""

from __future__ import annotations

import json
from pathlib import Path

from planner.model.input import TOY, load_fixture

HERE = Path(__file__).resolve().parent

# CS201, CS202 đang học, giả định đậu: điểm xuất phát chung của mọi ca.
BASE = {"in_progress_results": {"CS201": "pass", "CS202": "pass"}}

CASES = {
    "toy-base": BASE,
    "toy-not-offered": {**BASE, "not_offered": [{"course_code": "CS301", "semester_code": "262"}]},
    "toy-pin-conflict": {**BASE, "locked": [{"course_code": "CS401", "semester_code": "262"}]},
}


def build() -> None:
    fixture = load_fixture(TOY)
    fixture.pop("scenarios")
    for name, scenario in CASES.items():
        folder = HERE / name
        folder.mkdir(exist_ok=True)
        payload = {**fixture, "scenario": scenario}
        (folder / "input.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
        print(f"{name}/input.json")


if __name__ == "__main__":
    build()
