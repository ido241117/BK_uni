import { defineConfig, devices } from '@playwright/test';
import { E2E } from './e2e.config.mjs';

/**
 * End-to-end tests against a running TEST instance of Frontend, Backend and database, with the Solver
 * service replaced by solver-stub/server.mjs. Playwright does not start any server: start them first
 * (see e2e/README.md). The tests share one database and one stub, so they run serially.
 */
export default defineConfig({
    testDir: './tests',
    globalSetup: './tests/global-setup.ts',
    fullyParallel: false,
    workers: 1,
    retries: 0,
    timeout: 60_000,
    expect: { timeout: 10_000 },
    reporter: [['list'], ['html', { open: 'never' }]],
    use: {
        baseURL: E2E.baseURL,
        locale: 'vi-VN',
        trace: 'retain-on-failure',
        screenshot: 'only-on-failure',
    },
    projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
