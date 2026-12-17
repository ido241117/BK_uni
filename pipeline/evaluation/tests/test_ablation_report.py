"""The ablation report on a partial run: only complete instances count, and an unproven reference is not an optimum."""
from evaluation.asp_speed_study.ablation import GOAL_SETS, complete_instances, summarize
from evaluation.asp_speed_study.version_grid import VARIANTS


def _run(inst, goals, variant, seed, value=(5,)):
    return {"instance": inst, "goals": goals, "variant": variant, "seed": seed, "invalid": [],
            "value": None if value is None else list(value), "status": "SAT_NOT_PROVEN_OPTIMAL",
            "time_to_best": 1.0, "ground_s": 1.0, "total_s": 30.0, "atoms": 1, "rules": 1, "conflicts": 1}


def _all(inst):
    return [_run(inst, g, v, s) for g in GOAL_SETS for v in VARIANTS for s in (1, 2, 3)]


def test_instance_with_a_missing_run_is_left_out():
    data = {"settings": {"seeds": [1, 2, 3]}, "asp": _all("A") + _all("B")[:-1]}
    assert complete_instances(data) == ["A"]
    assert complete_instances({**data, "asp": []}) == []


def test_reached_better_and_no_plan_are_separate():
    data = {"asp": [_run("A", "S1", "old", 1, (5,)), _run("A", "S1", "old", 2, (4,)), _run("A", "S1", "old", 3, None)],
            "cpsat": [{"instance": "A", "goals": "S1", "status": "SAT_NOT_PROVEN_OPTIMAL", "value": [5]}]}
    x = summarize(data)["S1", "old", "A"]
    assert (x["reached"], x["better_than_cpsat"], x["no_plan"], x["cpsat_proven"]) == (1, 1, 1, False)
