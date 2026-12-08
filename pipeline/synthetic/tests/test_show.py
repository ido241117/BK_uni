"""Tests for synthetic.show: the readable record of one student."""

from __future__ import annotations

from synthetic.show import record_of, render, render_latex


def test_render_shows_every_term_and_transfer():
    _, _, _, sems, _ = record_of(97)
    md = render(97)
    assert "| before entry | 0 | LA1003 T; LA1005 T; LA1007 T; LA1009 T |" in md
    for r in sems:
        assert f"| {r['semester']} |" in md
    tex = render_latex(97)
    assert tex.count(r"\\") == len(sems) + 2   # header, transfer row, one row per term
    assert "ELECTIVE\\_1" in tex and "_1" not in tex.replace("\\_1", "")
