import { expect, test } from '@playwright/test';
import { importWorkbookViaApi, planning, progressRow, signedInStudent, stubMode, stubState } from './helpers';

test.afterEach(() => stubMode('schedule'));

test('when the solver does not respond the student sees a temporary failure and can still use progress and saved plans', async ({ page }) => {
    const { curriculumId } = await signedInStudent(page);
    await importWorkbookViaApi(page, curriculumId);

    await stubMode('schedule');
    await planning.open(page);
    await planning.solve(page);
    await expect(page.getByText('Đã giải · tốt nhất')).toBeVisible();
    const graduation = (await planning.graduation(page).textContent())!.trim();
    await planning.saveAs(page, 'E2E safe plan');

    // The stub stops answering; the Backend gives up after SOLVER_TIMEOUT_MS and reports a temporary failure.
    await stubMode('hang');
    const solves = (await stubState()).solves;
    await planning.setCreditCap(page, 9);
    const response = await planning.solve(page);
    expect(response.status()).toBe(503);
    expect(await response.json()).toMatchObject({ error: true, code: 'E5' });
    expect((await stubState()).solves).toBe(solves + 1);
    const failure = page.getByText('Bộ giải đang bận hoặc chưa phản hồi. Vui lòng thử lại sau.');
    await expect(failure).toBeVisible();
    await expect(page.getByRole('button', { name: 'Thử lại' })).toBeVisible();

    // Progress is still available.
    await page.goto('/courses');
    await expect(await progressRow(page, 'EZ1001')).toContainText('Đã hoàn thành');

    // Saved plans can still be reopened.
    await planning.open(page);
    await planning.openSaved(page, 'E2E safe plan');
    await expect(planning.graduation(page)).toHaveText(graduation);
});
