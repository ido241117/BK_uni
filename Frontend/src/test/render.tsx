import type { ReactElement } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse, type JsonBodyType } from 'msw';
import { MemoryRouter, Route, Routes } from 'react-router';

/** Backend envelope `{ error, data, message }` as returned by TransformResponseInterceptor. */
export const ok = (data: unknown) => HttpResponse.json({ error: false, data, message: 'Thành công' } as JsonBodyType);
export const fail = (status: number, message: string, code?: string) =>
    HttpResponse.json({ error: true, message, ...(code ? { code } : {}) }, { status });

/** Handlers for `/api/...` regardless of the jsdom origin. */
export const api = {
    get: (path: string, resolver: Parameters<typeof http.get>[1]) => http.get(`*/api${path}`, resolver),
    post: (path: string, resolver: Parameters<typeof http.post>[1]) => http.post(`*/api${path}`, resolver),
    put: (path: string, resolver: Parameters<typeof http.put>[1]) => http.put(`*/api${path}`, resolver),
};

/** Renders a page with a fresh React Query cache (no retries) inside a memory router. */
export function renderPage(ui: ReactElement, { route = '/', path = '*' }: { route?: string; path?: string } = {}) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity }, mutations: { retry: false } } });
    const user = userEvent.setup();
    const view = render(
        <QueryClientProvider client={client}>
            <MemoryRouter initialEntries={[route]}>
                <Routes>
                    <Route path={path} element={ui} />
                    <Route path="*" element={<div>other page</div>} />
                </Routes>
            </MemoryRouter>
        </QueryClientProvider>,
    );
    return { ...view, user, client };
}
