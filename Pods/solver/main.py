"""Stateless planner API. Run one Uvicorn worker per container."""
import json
import os
import secrets
import subprocess
import sys
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

LIMITS = {"greedy": 5, "cpsat": 40, "clingo": 30}
slot = threading.BoundedSemaphore(1)
app = FastAPI(title="Pods Solver", version="1.0.0")
header = APIKeyHeader(name="X-API-Key", auto_error=False)


def authorize(key: Annotated[str | None, Security(header)]):
    expected = os.getenv("SOLVER_API_KEY")
    if not expected:
        raise HTTPException(503, "Solver key not configured")
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(401, "Invalid API key")


class PlannerInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    student: dict
    courses: list[dict]
    semesters: list[str]
    curriculum_courses: list[dict]
    scenario: dict = Field(default_factory=dict)


class SolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input: PlannerInput
    time_limit: float | None = Field(default=None, gt=0, le=40)


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/solvers", dependencies=[Depends(authorize)])
def solvers():
    return {"max_seconds": LIMITS}


@app.post("/api/v1/solve/{solver}", dependencies=[Depends(authorize)])
def solve(solver: Literal["greedy", "cpsat", "clingo"], request: SolveRequest):
    limit = min(request.time_limit or LIMITS[solver], LIMITS[solver])
    payload = json.dumps({"solver": solver, "time_limit": limit, "input": request.input.model_dump()})
    if len(payload) > 8_000_000:
        raise HTTPException(413, "Planner input too large")
    if not slot.acquire(blocking=False):
        raise HTTPException(429, "Solver busy", headers={"Retry-After": "2"})
    try:
        process = subprocess.run(
            [sys.executable, "-E", "worker.py"], cwd=Path(__file__).resolve().parent,
            input=payload.encode(), stdout=subprocess.PIPE, timeout=limit + 5, check=True,
        )
        result = json.loads(process.stdout)
        result["solver"] = solver
        # A greedy schedule carries no optimality proof.
        if solver == "greedy" and result["status"] == "OPTIMAL":
            result["status"] = "FEASIBLE"
        return result
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "solver": solver, "semesters": [],
                "graduation_semester": None, "violations": []}
    except (subprocess.CalledProcessError, ValueError):
        raise HTTPException(500, "Solver execution failed") from None
    finally:
        slot.release()
