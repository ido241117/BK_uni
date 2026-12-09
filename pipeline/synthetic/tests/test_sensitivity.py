"""Tests for synthetic.sensitivity (seed variability): outputs on hand data, reproducible runs."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from synthetic.curriculum import load_config
from synthetic.sensitivity import METRICS, _job, pool_metrics, seed_table, student_outputs


def hand_records():
    """Student 0: graduated in 8 main semesters, one warning; 1: graduated in 10; 2: withdrawn
    after warnings; 3: withdrawn at the duration limit."""
    o = pd.DataFrame({
        "student": [0, 1, 2, 3], "status": ["graduated", "graduated", "withdrawn", "withdrawn"],
        "reason": [None, None, "warned>2_consecutive", "max_duration"],
        "main_semesters": [8, 10, 5, 12], "summers_used": [1, 0, 0, 2],
        "cost": [100.0, 120.0, 60.0, 150.0], "cpa": [3.0, 2.5, 1.2, 1.9], "warnings": [1, 0, 3, 2]})
    s = pd.DataFrame({
        "student": [0, 0, 0, 1, 3, 3],
        "semester": ["231", "232", "233", "231", "231", "232"],
        "event": ["studied"] * 6,
        "source": ["ranked", "drop_hardest", "summer", "ranked", "all_left", "ranked"]})
    t = pd.DataFrame({
        "student": [0, 0, 0, 1, 2, 2, 0],
        "attempt": [1, 1, 2, 1, 1, 1, 0],
        "passed": [True, False, True, True, False, False, True]})
    return o, s, t


def test_student_outputs_known_answer():
    d = student_outputs(*hand_records())
    assert d["graduated"].tolist() == [1, 1, 0, 0]
    assert d["on_time"].tolist() == [1, 0, 0, 0]
    assert d["withdrawn_warnings"].tolist() == [0, 0, 1, 0]
    assert d["withdrawn_other"].tolist() == [0, 0, 0, 1]
    assert d["semesters_graduates"].tolist()[:2] == [8, 10] and d["semesters_graduates"].iloc[2:].isna().all()
    # first attempts only (attempt 0 = transfer, attempt 2 = retake are left out)
    assert d.loc[0, "first_fail_rate"] == 0.5 and d.loc[2, "first_fail_rate"] == 1.0
    assert np.isnan(d.loc[3, "first_fail_rate"])
    # bundle shares over main semesters (the summer 233 is left out)
    assert d.loc[0, "share_drop_hardest"] == 0.5


def test_pool_metrics_pool_the_attempts():
    m = pool_metrics(*hand_records())
    assert set(m) == set(METRICS)
    assert m["graduated"] == 0.5 and m["on_time"] == 0.25
    assert m["first_fail_rate"] == pytest.approx(3 / 5)      # 3 failed of 5 first attempts
    assert m["share_drop_hardest"] == pytest.approx(1 / 5)   # main semesters 231, 232, 231, 231, 232
    assert m["semesters_graduates"] == 9.0 and m["cost_graduates"] == 110.0


def test_seed_table_spread():
    runs = pd.DataFrame([{"seed": k, "n": 10, **{m: v for m in METRICS}} for k, v in ((1, 0.4), (2, 0.6))])
    t = seed_table(runs).set_index("metric")
    assert t.loc["graduated", "mean"] == pytest.approx(0.5)
    assert t.loc["graduated", "sd"] == pytest.approx(np.std([0.4, 0.6], ddof=1))
    assert t.loc["graduated", "seeds"] == 2


def test_a_seed_run_is_reproducible():
    cfg = load_config()
    a, b = _job((cfg, 4, 3)), _job((cfg, 4, 3))
    assert {m: a[m] for m in METRICS} == {m: b[m] for m in METRICS}
