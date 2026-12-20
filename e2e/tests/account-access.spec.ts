import { expect, test } from '@playwright/test';
import { CURRICULUM, PASSWORD, headers, uniqueEmail } from './helpers';

test.describe('Account access', () => {
    // GAP: the Frontend has no page a guest can open to browse a curriculum. /curriculum and every other
    // curriculum view sit behind sign-in (RequireAuth); only the Backend catalogue API is public.
    test.fixme('a guest browses a curriculum in the browser before registering', async ({ page }) => {
        await page.goto('/curriculum');
        await expect(page.getByText(CURRICULUM.curriculum.name)).toBeVisible();
    });

    test('the curriculum catalogue is readable without a session (Backend API)', async ({ page }) => {
        const response = await page.request.get('/api/curricula', { params: { take: 100 } });
        expect(response.status()).toBe(200);
        expect(JSON.stringify(await response.json())).toContain(CURRICULUM.curriculum.code);
    });

    test('a guest registers and signs in; after signing out the browser cannot open personal pages', async ({ page, context }) => {
        const email = uniqueEmail('account');

        // A guest is sent to sign-in instead of a personal page.
        await page.goto('/courses');
        await expect(page).toHaveURL(/\/login$/);

        await page.getByRole('link', { name: 'Tạo tài khoản' }).click();
        await page.locator('#email').fill(email);
        await page.locator('#password').fill(PASSWORD);
        await page.locator('#confirm').fill(PASSWORD);
        await page.getByRole('button', { name: 'Tạo tài khoản' }).click();
        await expect(page).toHaveURL(/\/profile$/);
        await page.getByRole('button', { name: 'Đăng xuất' }).click();
        await expect(page).toHaveURL(/\/login$/);

        await page.locator('#email').fill(email);
        await page.locator('#password').fill(PASSWORD);
        await page.getByRole('button', { name: 'Đăng nhập' }).click();
        await expect(page.getByRole('button', { name: 'Đăng xuất' })).toBeVisible();
        expect((await page.request.get('/api/auth/me')).status()).toBe(200);
        const session = (await context.cookies()).find(cookie => cookie.name === 'accessToken');
        expect(session, 'session cookie').toBeTruthy();

        await page.getByRole('button', { name: 'Đăng xuất' }).click();
        await expect(page).toHaveURL(/\/login$/);
        for (const path of ['/courses', '/recommendations', '/profile']) {
            await page.goto(path);
            await expect(page).toHaveURL(/\/login$/);
        }
        expect((await page.request.get('/api/student-profiles/me')).status()).toBe(401);

        // The old session was revoked on the server, not only forgotten by the browser.
        await context.addCookies([session!]);
        expect((await page.request.get('/api/auth/me')).status()).toBe(401);
        expect((await page.request.patch('/api/student-profiles/me', { headers, data: {} })).status()).toBe(401);
    });
});
