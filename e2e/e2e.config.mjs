// One place for the E2E test instance settings. Every value can be overridden through the environment.
const env = process.env;

export const E2E = {
    /** Frontend test instance (Vite) the browser opens. */
    baseURL: env.E2E_BASE_URL ?? 'http://localhost:5174',
    /** Backend test instance (only used in the run instructions; the browser goes through the Vite proxy). */
    backendURL: env.E2E_BACKEND_URL ?? 'http://localhost:3310',
    /** Solver stub control endpoint. */
    stubURL: env.E2E_STUB_URL ?? 'http://127.0.0.1:8099',
    solverToken: env.SOLVER_TOKEN ?? 'e2e-solver-token-0123456789abcdefghij',
    db: {
        host: env.E2E_DB_HOST ?? 'localhost',
        port: Number(env.E2E_DB_PORT ?? 55432),
        user: env.E2E_DB_USER ?? 'postgres',
        password: env.E2E_DB_PASSWORD ?? 'e2e',
    },
    admin: {
        email: env.E2E_ADMIN_EMAIL ?? 'admin@e2e.test',
        password: env.E2E_ADMIN_PASSWORD ?? 'e2e-admin-password',
    },
};
