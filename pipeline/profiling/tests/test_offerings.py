"""profiling.offerings against hand-computed answers on a small invented history."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PIPELINE))

from profiling.offerings import figures, render, snapshot  # noqa: E402


def raw():
    # Two curricula share course B; C has no history; D's only summer is 213.
    return {
        "X": {"courses": [{"id": "a", "code": "A"}, {"id": "b", "code": "B"}, {"id": "c", "code": "C"}],
              "opened": [["a", "201"], ["a", "202"], ["a", "203"], ["b", "201"], ["b", "211"]]},
        "Y": {"courses": [{"id": "b2", "code": "B"}, {"id": "d", "code": "D"}],
              "opened": [["b2", "201"], ["b2", "211"], ["d", "213"], ["d", "212"]]},
    }


def test_snapshot_merges_curricula_per_course():
    snap = snapshot(raw(), "2026-12-06")
    assert snap["curricula"] == {"X": ["A", "B", "C"], "Y": ["B", "D"]}
    assert snap["history"] == {"A": ["201", "202", "203"], "B": ["201", "211"], "D": ["212", "213"]}


def test_snapshot_rejects_a_history_that_differs_between_curricula():
    r = raw()
    r["Y"]["opened"].append(["b2", "212"])  # B now ran in 212 for Y only
    with pytest.raises(ValueError, match="differs"):
        snapshot(r, "2026-12-06")


def test_snapshot_rejects_an_offering_outside_the_curriculum():
    r = raw()
    r["X"]["opened"].append(["zz", "201"])
    with pytest.raises(ValueError, match="outside"):
        snapshot(r, "2026-12-06")


def test_figures_by_hand():
    f = figures(snapshot(raw(), "2026-12-06"), focus="X")
    assert (f["curricula"], f["codes"], f["with_history"], f["without_history"]) == (2, 4, 3, 1)
    assert f["window"] == ["201", "202", "203", "211", "212", "213"]
    assert f["terms_by_type"] == {"1": 2, "2": 2, "3": 2}
    assert f["per_term"] == {"201": 2, "202": 1, "203": 1, "211": 1, "212": 1, "213": 1}
    assert f["at_most"] == {1: 0, 2: 2, 3: 3, 4: 3, 5: 3, 6: 3}  # totals: A 3, B 2, D 2
    assert f["by_type"]["3"] == {0: 1, 1: 2}  # B no summer; A (203) and D (213) one each
    # 203 and 213 both list one course; max() keeps the first of the ties, 203
    assert f["biggest_summer"] == "203"
    assert f["only_summer"] == {"203": 1, "213": 1}
    assert (f["any_summer"], f["any_summer_but_biggest"]) == (2, 1)
    assert f["focus"]["courses"] == 3 and f["focus"]["without_history"] == 1
    assert f["focus"]["at_most"][2] == 1 and f["focus"]["any_summer"] == 1
    assert f["focus"]["any_summer_but_biggest"] == 0


def test_render_runs_and_quotes_the_counts():
    text = "\n".join(render(figures(snapshot(raw(), "2026-12-06"), focus="X"), "2026-12-06"))
    assert "Curricula 2; distinct course codes 4; with an offering history 3; without any 1" in text
    assert "Summer 203 lists 1 courses" in text
