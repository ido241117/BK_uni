"""Cong vao cho backend: doc JSON tu stdin, ghi JSON ket qua ra stdout.

    Planner/.venv/Scripts/python -m Planner.cli --solver cpsat < input.json

Dau vao: mot fixture (dinh dang ``tests/fixtures/toy.json``, khong can ``scenarios``)
cong them:
    "scenario":      kich ban (in_progress_results, locked, not_offered,
                     max_credits, semester_limits, graduate_by, preferences)
    "previous_plan": {ma mon: ma ky} cua lo trinh moc (khong bat buoc)
    scenario.use_inferred_relations (mac dinh false, nguoi duyet 19/11): dung quan he suy ra
    tu ban chup ``data/relations-snapshot.json`` (giai doan 3)

Dau ra: muc 4.3 cua ke hoach (docs/02-ke-hoach.md).
Du lieu sai -> status "INPUT_ERROR" kem ``error``; khong bao gio in traceback ra stdout.
Ma thoat luon la 0 khi da in duoc JSON.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from Planner.asp.run import run as run_asp
from Planner.common import FixtureError
from Planner.cp_sat.run import run as run_cpsat
from Planner.relations import load as load_snapshot

SOLVERS = {"cpsat": run_cpsat, "clingo": run_asp}
DEFAULT_SNAPSHOT = Path(__file__).with_name("data") / "relations-snapshot.json"


def run(payload: dict[str, Any], solver: str, time_limit: float,
        snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    return SOLVERS[solver](payload, time_limit, snapshot)


def input_error(message: str, solver: str) -> dict[str, Any]:
    return {"status": "INPUT_ERROR", "solver": solver, "error": message, "semesters": [],
            "graduation_semester": None, "violations": []}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bo giai lo trinh: JSON stdin -> JSON stdout")
    parser.add_argument("--solver", choices=sorted(SOLVERS), default="cpsat")
    parser.add_argument("--time-limit", type=float, default=30.0)
    parser.add_argument("--relations-snapshot", type=Path, default=DEFAULT_SNAPSHOT,
                        help="ban chup quan he mon (giai doan 3); 'none' de tat")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise FixtureError("dau vao phai la mot object JSON")
        snap_path = args.relations_snapshot
        snapshot = load_snapshot(snap_path) if snap_path and str(snap_path) != "none" and snap_path.exists() else None
        output = run(payload, args.solver, args.time_limit, snapshot)
    except json.JSONDecodeError as exc:
        output = input_error(f"JSON khong hop le: {exc}", args.solver)
    except FixtureError as exc:
        output = input_error(str(exc), args.solver)
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        output = input_error(f"thieu hoac sai truong du lieu: {type(exc).__name__}: {exc}", args.solver)
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
