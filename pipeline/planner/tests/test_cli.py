"""Lenh planner.cli: JSON stdin -> JSON stdout theo muc 4.3 cua ke hoach."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PIPELINE))

def call(payload: str | dict, solver: str | None = "cpsat") -> dict:
    data = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    cmd = [sys.executable, "-m", "planner.cli"]
    if solver is not None:
        cmd += ["--solver", solver]
    proc = subprocess.run(
        cmd, cwd=PIPELINE, input=data.encode("utf-8"), capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return json.loads(proc.stdout.decode("utf-8"))


def test_cli_bad_json_is_input_error():
    out = call("{ khong phai json")
    assert out["status"] == "INPUT_ERROR"


def test_cli_missing_field_is_input_error():
    out = call({"scenario": {}})
    assert out["status"] == "INPUT_ERROR"
