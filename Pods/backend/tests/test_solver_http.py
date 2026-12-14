import os
import subprocess
from unittest.mock import patch

import httpx
import pytest

from pods import core
from solver import main
from test_greedy import payload


def test_auth_and_validation():
    with httpx.Client(base_url=os.environ["SOLVER_API_URL"]) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok"}
        assert client.get("/api/v1/solvers").status_code == 401
        client.headers["X-API-Key"] = "wrong"
        assert client.post("/api/v1/solve/greedy", json={"input": payload()}).status_code == 401
        client.headers["X-API-Key"] = os.environ["SOLVER_API_KEY"]
        assert set(client.get("/api/v1/solvers").json()["max_seconds"]) == {"greedy", "cpsat", "clingo"}
        assert client.post("/api/v1/solve/cpsat", json={"input": {}}).status_code == 422
        assert client.post("/api/v1/solve/other", json={"input": payload()}).status_code == 422


@pytest.mark.parametrize("name", ["greedy", "cpsat", "clingo"])
def test_solver_http(name):
    result = core.solve(payload(), solver=name, time_limit=5)
    assert result["solver"] == name
    assert result["status"] in {"FEASIBLE", "OPTIMAL", "SAT_NOT_PROVEN_OPTIMAL"}
    assert result["semesters"]
    if name == "greedy":
        assert result["status"] == "FEASIBLE"


def test_failure_modes():
    with main.slot, pytest.raises(core.CoreBusy):
        core.solve(payload())
    with patch("solver.main.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 2)):
        assert core.solve(payload())["status"] == "TIMEOUT"
    with patch("pods.core.httpx.post", side_effect=httpx.ConnectError("offline")):
        with pytest.raises(core.SolverUnavailable):
            core.solve(payload())
