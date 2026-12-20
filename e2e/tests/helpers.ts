import { expect, type APIRequestContext, type Page } from '@playwright/test';
import { E2E } from '../e2e.config.mjs';
import { buildWorkbook } from '../fixtures/workbook.mjs';
import { readFileSync } from 'node:fs';

/** State-changing requests must carry an allowed Origin (Backend origin check). */
export const ORIGIN = new URL(E2E.baseURL).origin;
export const headers = { Origin: ORIGIN };
export const CURRICULUM = JSON.parse(readFileSync(new URL('../fixtures/curriculum.json', import.meta.url), 'utf8')) as {
    curriculum: { code: string; name: string };
    courses: { code: string; name: string; credits: number; recommended_year: number; recommended_term: number }[];
    knowledge_blocks: { name: string; code: string; course_codes: string[] }[];
    [key: string]: unknown;
};
export const PASSWORD = 'e2e-student-password';

type Envelope<T> = { error: boolean; data: T; message: string };
export async function data<T>(response: Awaited<ReturnType<APIRequestContext['get']>>): Promise<T> {
    expect(response.ok(), `${response.url()} -> ${response.status()} ${await response.text()}`).toBeTruthy();
    return ((await response.json()) as Envelope<T>).data;
}

/** Switches the solver stub to the next prepared outcome. */
export async function stubMode(mode: 'schedule' | 'unsat' | 'timeout' | 'hang') {
    const response = await fetch(`${E2E.stubURL}/__stub/mode`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode }),
    });
    expect(response.ok).toBeTruthy();
}
export async function stubState(): Promise<{ mode: string; solves: number }> {
    return (await fetch(`${E2E.stubURL}/__stub/state`)).json() as Promise<{ mode: string; solves: number }>;
}

export async function curriculumId(request: APIRequestContext): Promise<string> {
    const list = await data<{ id: string; code: string }[]>(await request.get('/api/curricula', { params: { take: 100 } }));
    const found = list.find(item => item.code === CURRICULUM.curriculum.code);
    expect(found, 'synthetic curriculum seeded by global-setup').toBeTruthy();
    return found!.id;
}

export const uniqueEmail = (prefix: string) => `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@e2e.test`;

/**
 * A new synthetic student, signed in in this browser context, who has chosen the synthetic curriculum.
 * Account creation and the curriculum choice go through the API: they are set-up steps, not what the test checks.
 */
export async function signedInStudent(page: Page) {
    const email = uniqueEmail('student');
    await data(await page.request.post('/api/auth/register', { headers, data: { email, password: PASSWORD } }));
    await data(await page.request.post('/api/auth/login', { headers, data: { email, password: PASSWORD } }));
    const id = await curriculumId(page.request);
    await data(await page.request.patch('/api/student-profiles/me', { headers, data: { curriculum_id: id } }));
    return { email, curriculumId: id };
}

/** Imports the synthetic myBK workbook through the API (used where the import itself is not under test). */
export async function importWorkbookViaApi(page: Page, curriculum: string) {
    const file = { name: 'mybk.xlsx', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: await buildWorkbook() };
    await data(await page.request.post('/api/student-courses/me/mybk/preview', { headers, multipart: { file } }));
    await data(await page.request.post('/api/student-courses/me/mybk/import', { headers, multipart: { file, curriculum_id: curriculum } }));
}

export async function workbookFile() {
    return { name: 'mybk.xlsx', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: await buildWorkbook() };
}

type StoredPlanning = {
    scenario?: { maxCredits?: number };
    solved?: { maxCredits?: number };
    plans?: { name: string; scenario: { maxCredits?: number }; result: { graduation_semester: string | null } }[];
};

/** Planning page helpers. */
export const planning = {
    async open(page: Page) {
        await page.goto('/recommendations');
        await expect(page.getByRole('heading', { name: 'Gợi ý học phần' })).toBeVisible();
    },
    async setCreditCap(page: Page, credits: number) {
        const input = page.getByLabel('Trần tín chỉ mỗi kỳ');
        await input.fill(String(credits));
        await input.blur();
    },
    async solve(page: Page) {
        const response = page.waitForResponse(r => r.url().includes('/api/plans/solve'));
        await page.getByRole('button', { name: 'Giải', exact: true }).first().click();
        return response;
    },
    graduation(page: Page) {
        return page.getByText('Ra trường', { exact: true }).locator('xpath=following-sibling::div[1]/span[1]');
    },
    /** The planning state the Backend has stored for the signed-in student (the page autosaves it). */
    async stored(page: Page): Promise<StoredPlanning> {
        return (await data<{ settings: StoredPlanning | null }>(await page.request.get('/api/plans/settings'))).settings ?? {};
    },
    async saveAs(page: Page, name: string) {
        await page.getByRole('button', { name: /Lưu thành bản/ }).click();
        const dialog = page.getByRole('dialog', { name: 'Lưu thành bản' });
        await dialog.getByLabel('Tên bản lộ trình').fill(name);
        await dialog.getByRole('button', { name: 'Lưu', exact: true }).click();
        await expect.poll(async () => (await planning.stored(page)).plans?.map(plan => plan.name) ?? [], { timeout: 15_000 })
            .toContain(name);
    },
    async openSaved(page: Page, name: string) {
        await page.getByRole('tab', { name: /Bản đã lưu & So sánh/ }).click();
        const card = page.locator('div', { has: page.getByText(name, { exact: true }) })
            .filter({ has: page.getByRole('button', { name: 'Mở', exact: true }) }).last();
        await card.getByRole('button', { name: 'Mở', exact: true }).click();
        await expect(page.getByRole('tab', { name: 'Lộ trình' })).toHaveAttribute('aria-selected', 'true');
    },
};

/** Progress page: search opens every block so a course row is visible. */
export async function progressRow(page: Page, code: string) {
    await page.getByLabel('Tìm môn trong các khối').fill(code);
    return page.locator('tr', { hasText: code });
}
