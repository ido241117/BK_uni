"""Tests for synthetic.show: the regenerated record of one student is the record the benchmark was cut from."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from synthetic.show import record_of, render, render_latex

BENCHMARK = Path(__file__).resolve().parents[2] / "evaluation" / "benchmark" / "synthetic.json"
CASES = ("R3-s097-cut2", "B-s043-cut5-warned", "R3-s104-cut5")   # clean + summer; warned; suspended


@pytest.mark.parametrize("name", CASES)
def test_record_matches_frozen_cut(name):
    case = json.loads(BENCHMARK.read_text(encoding="utf-8"))["cases"][name]
    cur, st, _, sems, txs = record_of(case["student"])
    terms = [str(r["semester"]) for r in sems]
    upto = {cur.start} | set(terms[:terms.index(case["current"]) + 1])
    passed = {t["course"] for t in txs if str(t["semester"]) in upto and t["passed"]}
    failed = {t["course"] for t in txs if str(t["semester"]) in upto and not t["passed"]} - passed
    assert passed == set(case["passed"].split("|"))
    assert failed == set(filter(None, case["failed"].split("|")))
    assert st.specialization == case["student_traits"]["specialization"]
    assert st.summer_opt_in == case["student_traits"]["summer_opt_in"]


def test_render_shows_every_term_and_transfer():
    _, _, _, sems, _ = record_of(97)
    md = render(97)
    assert "| before entry | 0 | LA1003 T; LA1005 T; LA1007 T; LA1009 T |" in md
    for r in sems:
        assert f"| {r['semester']} |" in md
    tex = render_latex(97)
    assert tex.count(r"\\") == len(sems) + 2   # header, transfer row, one row per term
    assert "ELECTIVE\\_1" in tex and "_1" not in tex.replace("\\_1", "")
