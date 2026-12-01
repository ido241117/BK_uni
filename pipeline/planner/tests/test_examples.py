"""Hợp đồng hộp đen: mỗi ca trong planner/examples chạy qua đúng cổng ``python -m planner.cli``
(như backend gọi) và phải khớp expected.json.

So khớp theo sự kiện (status, kỳ ra trường, môn phải/không được ở kỳ nào), không so cả lộ
trình: hai lộ trình cùng tối ưu có thể khác nhau ở môn tự chọn.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[2]
EXAMPLES = PIPELINE / "planner" / "examples"
CASES = sorted(p.name for p in EXAMPLES.iterdir() if (p / "expected.json").exists())


def solve(case: str, solver: str = "cpsat") -> dict:
    proc = subprocess.run(
        [sys.executable, "-m", "planner.cli", "--solver", solver],
        cwd=PIPELINE, input=(EXAMPLES / case / "input.json").read_bytes(), capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return json.loads(proc.stdout.decode("utf-8"))


@pytest.mark.parametrize("case", CASES)
def test_example(case):
    want = json.loads((EXAMPLES / case / "expected.json").read_text(encoding="utf-8"))
    out = solve(case)
    plan = {(c["code"], s["semester_code"]) for s in out["semesters"] for c in s["courses"]}

    assert out["status"] == want["status"]
    assert out["graduation_semester"] == want["graduation_semester"]
    assert out["violations"] == want["violations"]
    for code, sem in want["must"]:
        assert (code, sem) in plan, f"{code} phải ở kỳ {sem}"
    for code, sem in want["must_not"]:
        assert (code, sem) not in plan, f"{code} không được ở kỳ {sem}"
