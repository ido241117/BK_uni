"""Run Pods with either an existing solver or a private local process."""
import os
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def solver():
    if os.environ.get("SOLVER_API_URL"):
        if not os.environ.get("SOLVER_API_KEY"):
            raise RuntimeError("Set SOLVER_API_KEY for the configured solver")
        yield
        return
    url = "http://127.0.0.1:8766"
    key = secrets.token_hex()
    os.environ.update(SOLVER_API_URL=url, SOLVER_API_KEY=key)
    with subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8766"],
        cwd=ROOT / "solver", env={**os.environ, "SOLVER_API_KEY": key},
    ) as process:
        try:
            with httpx.Client(timeout=1, trust_env=False) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("Solver failed to start")
                    try:
                        response = client.get(url + "/api/v1/solvers", headers={"X-API-Key": key})
                        response.raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("Solver startup timed out")
            yield
        finally:
            process.terminate()


if __name__ == "__main__":
    import uvicorn

    with solver():
        sys.path.insert(0, str(ROOT / "backend"))
        uvicorn.run("pods.local_web:app", host="127.0.0.1", port=8765, access_log=False)
