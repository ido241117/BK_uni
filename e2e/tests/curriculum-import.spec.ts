import { expect, test } from '@playwright/test';
import { E2E } from '../e2e.config.mjs';
import { CURRICULUM, curriculumId, data, headers } from './helpers';

test('an administrator uploads a curriculum with one invalid entry; the whole file is rejected and nothing changes', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#email').fill(E2E.admin.email);
    await page.locator('#password').fill(E2E.admin.password);
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL(/\/admin\/curricula$/);

    const id = await curriculumId(page.request);
    const snapshot = async () => ({
        curriculum: await data<{ name: string; max_semester_credits: number }>(await page.request.get(`/api/curricula/${id}`)),
        courses: (await data<{ course: { code: string } }[]>(await page.request.get(`/api/curricula/${id}/courses`)))
            .map(row => row.course.code).sort(),
        catalogue: await data<unknown[]>(await page.request.get('/api/courses', { params: { search: 'EZ9001' } })),
    });
    const before = await snapshot();
    expect(before.courses).toHaveLength(CURRICULUM.courses.length);

    // Valid changes (new name, new course) plus one invalid entry: a block that lists an unknown course.
    const invalid = structuredClone(CURRICULUM);
    invalid.curriculum.name = 'Renamed by an invalid import';
    invalid.courses.push({ code: 'EZ9001', name: 'Should not be created', credits: 3, recommended_year: 4, recommended_term: 2 });
    invalid.knowledge_blocks[0].course_codes.push('EZ9001', 'EZ9999');

    await page.getByRole('button', { name: 'Nhập CTĐT' }).click();
    await page.locator('input[type="file"][accept=".json,application/json"]').setInputFiles({
        name: 'invalid-curriculum.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(invalid)),
    });
    await expect(page.getByText(/EZ9999/).first()).toBeVisible();
    await expect(page.getByRole('dialog', { name: /Xem trước CTĐT/ })).toHaveCount(0);

    // Even a direct commit of the file is refused.
    const commit = await page.request.post('/api/curricula/import/commit', { headers, data: { document: invalid, revision: 'a'.repeat(64) } });
    expect(commit.status()).toBe(400);

    expect(await snapshot()).toEqual(before);
    await page.reload();
    await expect(page.getByText(CURRICULUM.curriculum.name).first()).toBeVisible();
    await expect(page.getByText('Renamed by an invalid import')).toHaveCount(0);
});
