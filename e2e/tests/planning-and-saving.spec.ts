import { expect, test } from '@playwright/test';
import { planning, signedInStudent, stubMode } from './helpers';

test.beforeEach(() => stubMode('schedule'));

test('a saved plan keeps its schedule and inputs after the scenario changes', async ({ page }) => {
    await signedInStudent(page);
    await planning.open(page);
    await expect(page.getByText('Chưa có lộ trình')).toBeVisible();

    // Scenario A: at most 3 credits (one course) per semester, so graduation is late.
    await planning.setCreditCap(page, 3);
    expect((await planning.solve(page)).ok()).toBeTruthy();
    await expect(page.getByText('Đã giải · tốt nhất')).toBeVisible();
    const graduationA = (await planning.graduation(page).textContent())!.trim();
    await planning.saveAs(page, 'E2E plan A');

    // Scenario B: 12 credits per semester gives an earlier graduation.
    await planning.setCreditCap(page, 12);
    await expect(page.getByText('Đã sửa 1 chỗ, chưa kiểm')).toBeVisible();
    expect((await planning.solve(page)).ok()).toBeTruthy();
    await expect(page.getByText('Đã giải · tốt nhất')).toBeVisible();
    await expect(planning.graduation(page)).not.toHaveText(graduationA);
    await expect.poll(async () => (await planning.stored(page)).solved?.maxCredits, { timeout: 15_000 }).toBe(12);
    // The stored copy of plan A kept its own scenario.
    const stored = (await planning.stored(page)).plans?.find(plan => plan.name === 'E2E plan A');
    expect(stored?.scenario.maxCredits).toBe(3);

    // The saved plan is stored by the Backend: reload, reopen it, and it still has scenario A.
    await page.reload();
    await expect(page.getByLabel('Trần tín chỉ mỗi kỳ')).toHaveValue('12');
    await planning.openSaved(page, 'E2E plan A');
    await expect(planning.graduation(page)).toHaveText(graduationA);
    await expect(page.getByLabel('Trần tín chỉ mỗi kỳ')).toHaveValue('3');
    await expect(page.getByText('Đã giải · tốt nhất')).toBeVisible();
});
