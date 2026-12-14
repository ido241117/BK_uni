"""Exercise the real HTTP boundary without connecting to an external solver."""
import os
import secrets
import socket
import threading
import time
from unittest.mock import patch

import pytest
import uvicorn

from solver.main import app


@pytest.fixture(scope="session", autouse=True)
def local_solver():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        with patch.dict(os.environ, PODS_SOLVER="greedy", SOLVER_API_URL=url, SOLVER_API_KEY=secrets.token_hex()):
            server = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(500):
                    if server.started:
                        break
                    time.sleep(0.01)
                assert server.started
                yield
            finally:
                server.should_exit = True
                thread.join(timeout=5)
