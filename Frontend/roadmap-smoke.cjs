// Run after npm run build with Playwright installed. Fixtures never reach the live API.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
async function run() {
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge' });
  const page = await browser.newPage();
  const errors = [];
  page.setDefaultTimeout(6000);
  page.on('pageerror', (err) => errors.push(err.message));
  let state = { settings: null },
    saves = 0;
  const user = randomUUID();
  const api = {
    '/api/auth/me': { id: user, role: 'STUDENT', email: 'demo@example.test' },
    '/api/student-profiles/me': { user_id: user, curriculum_id: 'demo', current_semester: '261' },
    '/api/curricula/demo': { id: 'demo', code: 'CS', cohort: 2026, name: 'Demo', duration_years: 4 },
  };
  await page.route('**/*', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.origin !== 'http://localhost:5199') return route.abort();
    const key = url.pathname;
    if (key.startsWith('/api/')) {
      if (key === '/api/plans/settings') {
        if (req.method() === 'PUT') {
          const payload = req.postDataJSON();
          if (payload.revision !== state.revision) errors.push('stale revision');
          state = { settings: payload.settings, revision: randomUUID() };
          saves++;
        }
        return route.fulfill({ json: state });
      }
      if (key === '/api/plans/solve') {
        const { solver, target_semester_credits, max_credits } = req.postDataJSON();
        if (target_semester_credits !== 17 || max_credits !== 21) errors.push('credit targets missing');
        return route.fulfill({
          json: {
            status: 'OPTIMAL',
            solver,
            semesters: [
              {
                semester_code: '262',
                credits: 3,
                courses: [{ code: 'CS101', credits: 3, reason: 'required', locked: false }],
              },
            ],
            graduation_semester: '262',
            violations: [],
          },
        });
      }
      return route.fulfill({ json: api[key] ?? [] });
    }
    const file = key.startsWith('/assets/') ? key.slice(1) : 'index.html';
    return route.fulfill({ path: path.join(__dirname, 'dist', file) });
  });
  try {
    await page.goto('http://localhost:5199/recommendations');
    await page.getByLabel('Mục tiêu kỳ chính').fill('17');
    await page.getByLabel('Trần tín chỉ mỗi kỳ').fill('21');
    await page.getByText('CP-SAT', { exact: true }).first().click();
    await page.getByText('Clingo', { exact: true }).last().click();
    await page.getByRole('button', { name: 'Giải', exact: true }).first().click();
    await page
      .getByRole('button', { name: /Lưu thành bản/ })
      .first()
      .click();
    await page.getByLabel('Tên bản lộ trình').fill('Kế hoạch thử');
    await page.getByRole('button', { name: 'Lưu', exact: true }).click();
    await page.waitForTimeout(950);
    assert.equal(state.settings.plans[0].result.solver, 'clingo');
    assert.equal(state.settings.plans[0].scenario.solver, 'clingo');
    const count = saves;
    await page.reload();
    await page
      .getByText(/Bản đã lưu & So sánh \(1\)/)
      .first()
      .click();
    await page.getByText('Kế hoạch thử', { exact: true }).first().waitFor();
    await page.waitForTimeout(750);
    assert.equal(saves, count);
    await page.getByLabel('Đặt làm mốc').click();
    await page.waitForTimeout(950);
    assert.equal(state.settings.plans[0].starred, true);
    assert.deepEqual(errors, []);
    console.log('Roadmap UI passed');
  } catch (err) {
    console.error(errors, (await page.locator('body').innerText()).slice(0, 650));
    throw err;
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
