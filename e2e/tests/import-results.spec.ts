import { expect, test } from '@playwright/test';
import { progressRow, signedInStudent, workbookFile } from './helpers';

test('a student uploads a myBK workbook, reviews the preview, confirms, and sees the results on the progress page', async ({ page }) => {
    await signedInStudent(page);
    await page.goto('/courses');
    await page.getByRole('button', { name: 'Nhập Excel myBK' }).click();
    await page.locator('input[type="file"][accept=".xlsx"]').setInputFiles(await workbookFile());

    const dialog = page.getByRole('dialog', { name: 'Xem trước kết quả myBK' });
    await expect(dialog).toBeVisible();
    // Each recorded result is shown beside the incoming one.
    await expect(dialog.locator('tr', { hasText: 'EZ1001' }).locator('td')).toHaveText(['EZ1001', 'Chưa học', 'Đã hoàn thành', '8.5']);
    await expect(dialog.locator('tr', { hasText: 'EZ2001' }).locator('td')).toHaveText(['EZ2001', 'Chưa học', 'Trượt môn', '3.5']);
    // Nothing is saved before confirming.
    const before = await (await page.request.get('/api/student-courses/me')).json() as { data: unknown[] };
    expect(before.data).toHaveLength(0);

    await dialog.getByRole('button', { name: 'Xác nhận và lưu' }).click();
    await expect(page.getByText('Tiến độ đã cập nhật')).toBeVisible();
    await page.getByRole('button', { name: 'Xem bảng tiến độ' }).click();

    const passed = await progressRow(page, 'EZ1001');
    await expect(passed).toContainText('Điểm 8.5');
    await expect(passed).toContainText('Đã hoàn thành');
    const failed = await progressRow(page, 'EZ2001');
    await expect(failed).toContainText('Trượt môn');
    const untouched = await progressRow(page, 'EZ3001');
    await expect(untouched).toContainText('Chưa học');
});
