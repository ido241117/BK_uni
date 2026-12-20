import { request } from '@playwright/test';
import { E2E } from '../e2e.config.mjs';
import { CURRICULUM, data, headers } from './helpers';

/**
 * Runs once before the suite. It does NOT start servers: it checks that the test instances are up, then seeds
 * the synthetic curriculum through the administrator's import API (preview, then commit). Idempotent.
 */
export default async function globalSetup() {
    const stub = await fetch(`${E2E.stubURL}/__stub/reset`, { method: 'POST' }).catch(() => null);
    if (!stub?.ok) throw new Error(`Solver stub not reachable at ${E2E.stubURL}. Start it with "npm run stub" (see e2e/README.md).`);

    const api = await request.newContext({ baseURL: E2E.baseURL });
    try {
        const health = await api.get('/api/curricula').catch(() => null);
        if (!health?.ok()) {
            throw new Error(`Frontend/Backend test instance not reachable at ${E2E.baseURL}/api. Start them first (see e2e/README.md).`);
        }
        await data(await api.post('/api/auth/login', { headers, data: E2E.admin }));
        const preview = await data<{ revision: string }>(await api.post('/api/curricula/import/preview', { headers, data: CURRICULUM }));
        await data(await api.post('/api/curricula/import/commit', { headers, data: { document: CURRICULUM, revision: preview.revision } }));
        await data(await api.post('/api/auth/logout', { headers }));
    } finally {
        await api.dispose();
    }
}
