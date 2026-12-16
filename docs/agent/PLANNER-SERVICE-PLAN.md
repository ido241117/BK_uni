# Planner Service Plan

Last updated: 2026-12-16
Status: proposed, nothing implemented. Based on branch `feature/asp-planner` at `477c0dd`.

## 1. Goal

Run the planner as a separate, stateless HTTP service. The Backend builds the problem JSON from its own data, sends it to the service, and receives the roadmap JSON.

Call it the **solver service**, not a microservice. The report chooses a "modular monolith + separate solver service" and explicitly rejects microservices (`Latex/contents/3-System-Design.tex:128,132,143`).

## 2. Scope

| In scope | Out of scope |
|---|---|
| New `SolverService/` that loads the existing `Planner` package | Solver rules, goals and encodings |
| Replacing the Backend's solver call with an HTTP client | The Frontend's use of `POST /api/plans/solve` |
| Tests, configuration and setup docs | CI/CD and hosting |
| Report corrections once the code exists | myBK import |

**myBK boundary:** myBK data belongs to the Backend. The service never receives a myBK file; it only sees the JSON that the Backend builds. The Backend currently parses those files by starting `python -m Planner.mybk`. This plan leaves that call unchanged (see section 8).

## 3. Current state

- `Backend/src/planner/planner.runner.ts` starts `python -m Planner.cli` for every solve, sends JSON through stdin and reads JSON from stdout. It kills the process after 60 s.
- Nothing limits concurrent solves. The only limit is 20 requests per minute (`planner.controller.ts:25`).
- `Planner/cli.py` already has the right boundary: `run(payload, solver, time_limit, snapshot)` takes and returns a dictionary and does not use the database.
- `SolverService/`, described in sections 3 and 4 of the report, was not found on any locally available branch.

Measured on 2026-12-16, one run each, on `Planner/tests/fixtures/khmt2023.json` (96 courses):

| Solver | New process per request | Solver already loaded |
|---|---|---|
| CP-SAT | 2.52 s | 0.52 s |
| Clingo | 3.61 s | 1.22 s |

Both ways returned the same semester plans. The second column excludes HTTP and worker-pipe overhead, which is not measured yet.

## 4. Target design

```
Frontend -> Backend -> POST /v1/solve -> SolverService -> worker 1 (Planner)
               |                                       -> worker 2 (Planner)
           PostgreSQL
```

### 4.1 Files

| File | Role |
|---|---|
| `SolverService/app/main.py` | Endpoints and token check |
| `SolverService/app/contract.py` | Pydantic request and result schemas (contract v1) |
| `SolverService/app/pool.py` | Gives out free workers; kills and replaces stuck or dead ones |
| `SolverService/app/worker.py` | Loads the solvers and relation snapshot once, then solves in a loop |
| `SolverService/app/config.py` | Reads and validates settings |
| `SolverService/tests/` | Tests with a fake solver |
| `SolverService/requirements.txt`, `.env.example`, `README.md` | Setup |

### 4.2 API

| Endpoint | Behavior |
|---|---|
| `POST /v1/solve` | Requires the service token and returns the planner result |
| `GET /health` | Ready workers, contract version and loaded solvers |
| `GET /docs` | Development only |

Request body:

```json
{ "contract_version": 1, "solver": "cpsat", "time_limit_s": 20, "problem": {} }
```

`problem` is the unchanged output of `buildPlannerInput`. Pydantic checks the request fields and the required top-level keys of `problem`. Detailed checks stay in the planner's `facts.py` files, so the rules are not duplicated.

The problem contains grades (`student.scores`) but no name, email or student number. Request bodies must not be logged.

### 4.3 Outcomes

| Service answer | Backend response |
|---|---|
| 200 with a planner result, including `UNSAT`, `TIMEOUT` and `INPUT_ERROR` | 200, same JSON as today |
| 503 busy, connection refused, or no answer within 65 s | 503 with a "try again" message |
| 401, 422, 500 or an unreadable body | 502; details only in the Backend log |

### 4.4 Workers and time limits

- Use 2 separate worker **processes**, not threads, because a stuck process can be killed.
- If both are busy, return 503 immediately without queuing.
- Time limits: 20 s (CP-SAT) or 30 s (Clingo) per solver call, 60 s per request in the service, and 65 s in the Backend.
- The per-call limit is not a total. Explaining an impossible plan makes several solver calls, so it can reach the 60 s limit and return `TIMEOUT`. The current code has the same limitation.
- Run Uvicorn with one server process. Each extra server process would create its own pool and break the concurrency limit.
- Windows starts workers by re-importing the module, so worker code must be importable and have no import side effects.

### 4.5 Settings

| Where | Variable | Default |
|---|---|---|
| Backend | `SOLVER_URL` | `http://127.0.0.1:8001` |
| Backend | `SOLVER_TOKEN` | required, at least 32 characters |
| Backend | `SOLVER_TIMEOUT_MS` | `65000` |
| Service | `SOLVER_TOKEN` | required, same value as the Backend |
| Service | `PLANNER_DIR` | required, path to `Planner/` |
| Service | `SOLVER_WORKERS` | `2` |
| Service | `SOLVER_HARD_LIMIT_S` | `60` |
| Service | `SOLVER_HOST`, `SOLVER_PORT` | `127.0.0.1`, `8001` |

## 5. Implementation steps

Each step should pass its check before the next one starts.

1. **Share the solve entry point.** Move the snapshot loading and error-to-`INPUT_ERROR` handling out of `Planner/cli.py:main()` into a function that the CLI and the worker both call.
   - Check: the Planner suite still passes (176 tests on 2026-12-16) and CLI output is unchanged apart from timing fields.
2. **Build the service with a fake solver.** Add configuration, contract, pool, worker and endpoints.
   - Check: all service tests in section 6 pass on Windows.
3. **Connect the real solvers.**
   - Check: for every scenario in both fixtures and both solvers, the service and CLI return the same JSON apart from timing fields.
4. **Switch the Backend.** Add `solver.client.ts`, use it in `planner.service.ts`, and validate the new settings in `config/environment.ts`. Remove `run()` from `planner.runner.ts` and keep `readMybk()`. Keep `PLANNER_DUMP_DIR` working.
   - Check: type-check, lint and Jest pass, then generate one roadmap per solver from the website. Confirm that the Frontend shows the busy message.
5. **Measure.** Record latency through the service, behavior with more than 2 simultaneous requests, and recovery after a killed worker.
   - Check: results are saved with the command and machine used.
6. **Update the docs and report** (section 7).

There is no permanent fallback to the old solver call. If step 4 has to be undone, revert its commit.

## 6. Tests

**Service, with a fake solver**
- A missing or wrong token is rejected.
- An unknown solver, wrong contract version or missing field returns 422, and no solver runs.
- A solver that exceeds the limit returns `TIMEOUT`; its worker is replaced and the next request works.
- With 2 workers busy, a third request gets 503 immediately and `/health` still answers.
- A crashed worker returns an error for that request only and is replaced.
- Shutting down the service leaves no worker processes behind.

**Backend, with a fake HTTP service**
- Every row in section 4.3 maps to the right response.
- The request carries the token and contains no name, email or student number.
- The real-solver test in `Backend/test/planner.spec.ts:466` calls a running service and is skipped if there is none.

## 7. Documentation and report updates

- Root `README.md`: add the service as a third process, plus the Python setup, which is currently missing.
- `Backend/README.md`: add the `SOLVER_*` settings and change port 3000 to 3210.
- `Planner/README.md`: say that the Backend calls the solver through the service.

Report statements to correct or confirm:

| Report | Code today | Action |
|---|---|---|
| The service exists (sections 3 and 4) | Not built | Becomes true after step 4; recheck every detail |
| The Backend needs no Python and reads no file in the solver directory (`4-Implementation.tex:157`) | myBK parsing starts Python; `planner.service.ts:389` reads `mybk-program-map.json` | Correct the report |
| myBK Excel files are read in the Backend (D6, `3-System-Design.tex:172`) | PDF files or pasted text, parsed by `Planner/mybk.py` | Correct the report |
| The solver only needs codes, statuses and settings (`4-Implementation.tex`, "Building the input") | Grades are also sent | Correct the report |
| The solver package is named `planner` | `Planner` | Correct the report |
| 10 solves per minute (`4-Implementation.tex:406`) | 20 per minute | Decide, then align both |
| NFR-5.2 and NFR-5.4 are not verified (`6-Evaluation.tex:357`) | Not measured | Update with step 5 results |

## 8. Open decisions

1. **Solve rate limit:** 10 per minute (report) or 20 (code)? Suggested: 10, because only 2 solves can run at once.
2. **Location of `mybk.py`:** keep it in `Planner/` for now. Moving it under `Backend/` would match the ownership in section 2, but the Backend would still need Python. This can be a separate change.
