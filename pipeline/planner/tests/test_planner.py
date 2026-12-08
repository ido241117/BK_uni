"""Doi chieu hai bo giai (engine ASP va CP-SAT) tren du lieu sinh ngau nhien.

Same input, rules and goals (docs/PLANNER-PARITY.md). The ASP engine's own tests are in
test_solve_asp.py and test_parity.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_compare_runs_both_solvers_on_synthetic(seed):
    from evaluation.solver_comparison.compare import agree, run_pair, synthetic

    data = synthetic(20, 8, seed)
    rows = run_pair(data, data["scenarios"][0], None, 30.0)
    assert agree(rows) in ("KHOP", "LECH", "khong ket luan (co bo giai het gio)")
    assert rows[1]["valid"]
