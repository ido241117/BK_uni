# End-to-end tests (Playwright)

A browser drives the application against a **test instance** of the Frontend, Backend and database. The
database holds a synthetic curriculum (`fixtures/curriculum.json`, seeded by `tests/global-setup.ts` through the
administrator import API) and synthetic students (each test registers its own). The Solver service is replaced
by `solver-stub/server.mjs`, which returns prepared outcomes.

Playwright does **not** start any server. Start the four processes below yourself, then run the tests.

| Process | Port | Notes |
| --- | --- | --- |
| PostgreSQL (disposable) | 55432 | Must be separate from your dev database: the Backend only accepts `DB_NAME=bk_uni_3`. |
| Solver stub | 8099 | `npm run stub` |
| Backend test instance | 3310 | built `dist/main.js` with the env below |
| Frontend test instance | 5174 | Vite, proxying `/api` to 3310 |

All values can be changed with the variables in `e2e.config.mjs` (`E2E_BASE_URL`, `E2E_STUB_URL`, `E2E_DB_*`,
`E2E_ADMIN_EMAIL`, `E2E_ADMIN_PASSWORD`, `SOLVER_TOKEN`).

## 1. One-time setup

```bash
cd e2e
npm ci
npx playwright install chromium
```

## 2. Database (disposable)

```bash
docker run --rm --name pods-e2e-db -p 55432:5432 -e POSTGRES_PASSWORD=e2e postgres:17
```

In another terminal, (re)create `bk_uni_3` from `Backend/src/database/baseline/{01,06,07}` and the E2E
administrator (`admin@e2e.test` / `e2e-admin-password`):

```bash
cd e2e
npm run db:reset          # refuses port 5432 unless E2E_DB_CONFIRM_RESET=1
```

## 3. Solver stub (terminal A)

```bash
cd e2e
npm run stub              # http://127.0.0.1:8099, SOLVER_TOKEN defaults to e2e-solver-token-0123456789abcdefghij
```

## 4. Backend test instance (terminal B)

Environment variables set here override `Backend/.env`.

```bash
cd Backend
npm run build
NODE_ENV=test PORT=3310 \
DB_HOST=localhost DB_PORT=55432 DB_USERNAME=postgres DB_PASSWORD=e2e DB_NAME=bk_uni_3 DB_SCHEMA=bk_uni DB_SSL_MODE=local \
JWT_ACCESS_SECRET=e2e-jwt-secret-with-at-least-32-characters SESSION_TTL_SECONDS=3600 \
CORS_ORIGINS=http://localhost:5174 \
SOLVER_URL=http://127.0.0.1:8099 SOLVER_TOKEN=e2e-solver-token-0123456789abcdefghij SOLVER_API_STYLE=versioned \
SOLVER_TIMEOUT_MS=5000 \
node dist/main.js
```

PowerShell:

```powershell
cd Backend; npm run build
$env:NODE_ENV='test'; $env:PORT='3310'; $env:DB_HOST='localhost'; $env:DB_PORT='55432'; $env:DB_USERNAME='postgres'
$env:DB_PASSWORD='e2e'; $env:DB_NAME='bk_uni_3'; $env:DB_SCHEMA='bk_uni'; $env:DB_SSL_MODE='local'
$env:JWT_ACCESS_SECRET='e2e-jwt-secret-with-at-least-32-characters'; $env:SESSION_TTL_SECONDS='3600'
$env:CORS_ORIGINS='http://localhost:5174'; $env:SOLVER_URL='http://127.0.0.1:8099'
$env:SOLVER_TOKEN='e2e-solver-token-0123456789abcdefghij'; $env:SOLVER_API_STYLE='versioned'; $env:SOLVER_TIMEOUT_MS='5000'
node dist/main.js
```

`SOLVER_TIMEOUT_MS=5000` keeps the "solver unavailable" test short: the stub stops answering and the Backend gives up
after 5 seconds.

## 5. Frontend test instance (terminal C)

```bash
cd Frontend
VITE_API_PROXY_TARGET=http://localhost:3310 npx vite --port 5174 --strictPort
```

PowerShell: `$env:VITE_API_PROXY_TARGET='http://localhost:3310'; npx vite --port 5174 --strictPort`

## 6. Run

```bash
cd e2e
npm test                  # playwright test (serial, one worker)
npm run test:list         # list the scenarios without running them
npm run typecheck
```

`tests/global-setup.ts` checks that the stub and the Frontend/Backend are reachable, then imports the synthetic
curriculum as the administrator (idempotent). The suite can be re-run without resetting the database; run
`npm run db:reset` for a clean start.

## Scenarios

| File | Task |
| --- | --- |
| `tests/account-access.spec.ts` | A guest is sent to sign-in, registers, signs in and signs out; afterwards personal pages and the old session are refused. The guest-browsing step is `test.fixme`: the Frontend has no public curriculum page (only the Backend catalogue API is public, which is checked). |
| `tests/import-results.spec.ts` | A student uploads a synthetic myBK workbook (`fixtures/workbook.mjs`), reviews the preview (recorded vs incoming result), confirms, and the progress page shows the results. |
| `tests/planning-and-saving.spec.ts` | A student sets a credit cap, solves, saves the plan, changes the cap and solves again; after a reload the saved plan still shows its original schedule and cap. |
| `tests/solver-unavailable.spec.ts` | The stub stops answering: the student gets the temporary-failure message with Retry, can still open progress and reopen the saved plan. |
| `tests/curriculum-import.spec.ts` | The administrator uploads a curriculum with one invalid entry (a block listing an unknown course); the whole file is rejected and the stored curriculum and catalogue are unchanged. |

## Solver stub

`POST /v1/solve` (versioned contract) and `POST /api/v1/solve/{solver}` (pods contract) check the token and return a
prepared outcome. Tests switch it with `POST /__stub/mode {"mode": "schedule" | "unsat" | "timeout" | "hang"}`;
`GET /__stub/state` returns the mode and the number of solve requests. `schedule` builds an `OPTIMAL` roadmap from
the planning input (remaining courses in recommended order, respecting prerequisites and `max_credits`).
