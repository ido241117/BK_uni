"""Tests for synthetic.sensitivity: outputs on hand data, paired OAT differences, the regression."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from synthetic.curriculum import load_config, ranges
from synthetic.sensitivity import (METRICS, _fit, _job, oat_params, oat_table, pool_metrics,
                                   student_outputs, with_value)


def hand_records():
    """Student 0: graduated in 8 main semesters, one warning; 1: graduated in 10; 2: withdrawn
    after warnings; 3: withdrawn at the duration limit, one suspension."""
    o = pd.DataFrame({
        "student": [0, 1, 2, 3], "status": ["graduated", "graduated", "withdrawn", "withdrawn"],
        "reason": [None, None, "warned>2_consecutive", "max_duration"],
        "main_semesters": [8, 10, 5, 12], "summers_used": [1, 0, 0, 2],
        "cost": [100.0, 120.0, 60.0, 150.0], "cpa": [3.0, 2.5, 1.2, 1.9], "warnings": [1, 0, 3, 2]})
    s = pd.DataFrame({
        "student": [0, 0, 0, 1, 3, 3],
        "semester": ["231", "232", "233", "231", "231", "232"],
        "event": ["studied", "studied", "studied", "studied", "studied", "suspended"],
        "source": ["ranked", "drop_hardest", "summer", "ranked", "all_left", None]})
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
    assert d["suspensions"].tolist() == [0, 0, 0, 1]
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
    assert m["share_drop_hardest"] == pytest.approx(1 / 4)   # main semesters 231, 232, 231, 231
    assert m["semesters_graduates"] == 9.0 and m["cost_graduates"] == 110.0


def test_with_value_changes_one_parameter_only():
    cfg = load_config()
    new = with_value(cfg, "noise_sd", 1.6)
    changed = {k for k, v in ranges(new).items() if v[1] != ranges(cfg)[k][1]}
    assert changed == {"noise_sd"} and ranges(cfg)["noise_sd"][1] == 1.2   # original untouched
    assert set(oat_params(cfg)) <= {k for k, v in ranges(cfg).items()}
    assert {v[0] for v in oat_params(cfg).values()} <= {"grades", "population", "agent"}


def test_oat_table_paired_difference():
    cfg = load_config()
    rows = []
    for seed, base, lo, hi in [(1, 0.70, 0.60, 0.80), (2, 0.50, 0.45, 0.65)]:
        for param, level, g in [("base", "base", base), ("mu", "low", lo), ("mu", "high", hi)]:
            rows.append({"seed": seed, "n": 10, "param": param, "level": level,
                         **{m: g for m in METRICS}})
    t = oat_table(pd.DataFrame(rows), cfg)
    r = t[(t["param"] == "mu") & (t["metric"] == "graduated")].iloc[0]
    assert r["high_minus_low"] == pytest.approx((0.20 + 0.20) / 2)
    assert r["low_minus_base"] == pytest.approx((-0.10 - 0.05) / 2)
    assert r["high_minus_base"] == pytest.approx((0.10 + 0.15) / 2)
    assert r["hl_min"] == pytest.approx(0.20) and r["seeds"] == 2


def test_fit_recovers_standardized_coefficients():
    rng = np.random.default_rng(0)
    X = rng.uniform(0, 1, (5000, 3))
    y = 2 * X[:, 0] - 1 * X[:, 1] + 0 * X[:, 2]
    src, r2 = _fit(X, y)
    # noise-free linear model: SRC_j = b_j sd(x_j) / sd(y); sd(x) equal, so SRC ~ (2, -1, 0) / sqrt(5)
    assert src == pytest.approx(np.array([2, -1, 0]) / np.sqrt(5), abs=0.02) and r2 == pytest.approx(1.0)


def test_oat_job_common_random_numbers():
    """An OAT run whose value equals the base value reproduces the base run exactly (same seed:
    same students, course difficulties and noise), so high - low differences are paired."""
    cfg = load_config()
    base = _job((cfg, 4, 3, "base", "base", float("nan")))
    same = _job((cfg, 4, 3, "english_later", "high", ranges(cfg)["english_later"][1]))   # its own base value
    assert {m: base[m] for m in METRICS} == {m: same[m] for m in METRICS}
