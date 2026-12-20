import { screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RecommendationsPage from '@/pages/recommendations';
import type { PlanResult } from '@/types';
import { CURRICULUM_ID, curriculum, curriculumCourses, groups, myCourses, planResult, profile, relations } from '@/test/fixtures';
import { api, fail, ok, renderPage } from '@/test/render';
import { server } from '@/test/server';

type SolveReply = { result: PlanResult } | { status: number; message: string; code?: string };

/** Prepared Backend for the planning page; counts solve requests so tests can tell a local edit from a solve. */
function prepareBackend(reply: SolveReply, settings: { status?: number } = {}) {
    const solves: unknown[] = [];
    server.use(
        api.get('/student-profiles/me', () => ok(profile)),
        api.get(`/curricula/${CURRICULUM_ID}`, () => ok(curriculum)),
        api.get(`/curricula/${CURRICULUM_ID}/courses`, () => ok(curriculumCourses)),
        api.get(`/curricula/${CURRICULUM_ID}/groups`, () => ok(groups)),
        api.get(`/curricula/${CURRICULUM_ID}/relations`, () => ok(relations)),
        api.get('/student-courses/me', () => ok(myCourses)),
        api.get('/plans/settings', () => (settings.status ? fail(settings.status, 'Lỗi máy chủ') : ok({ settings: null }))),
        api.put('/plans/settings', async ({ request }) => ok({ ...(await request.json() as object), revision: 'r-next' })),
        api.post('/plans/solve', async ({ request }) => {
            solves.push(await request.json());
            return 'result' in reply ? ok(reply.result) : fail(reply.status, reply.message, reply.code);
        }),
    );
    return solves;
}

async function solveOnce(reply: SolveReply) {
    const solves = prepareBackend(reply);
    const view = renderPage(<RecommendationsPage />);
    await screen.findByText('Chưa có lộ trình');
    await view.user.click(screen.getAllByRole('button', { name: 'Giải' })[0]);
    await waitFor(() => expect(solves).toHaveLength(1));
    return { ...view, solves };
}

const MESSAGES = {
    validated: 'Đã giải · tốt nhất',
    conflict: 'Không có lộ trình với các lựa chọn hiện tại',
    timeout: 'Hết thời gian mà chưa tìm được lộ trình. Thử lại hoặc chọn bộ giải CP-SAT',
    failure: 'Bộ giải đang bận hoặc chưa phản hồi. Vui lòng thử lại sau.',
};
const ADJUSTMENTS = 'Cách gỡ (bấm là sửa và giải lại):';
const fix = { kind: 'unpin' as const, label: 'Bỏ ghim SY3001 ở 262', course: 'SY3001', semester: '262' };
const otherMessages = (own: keyof typeof MESSAGES) =>
    Object.entries(MESSAGES).filter(([key]) => key !== own).map(([, text]) => text);

beforeEach(() => {
    // Fixed "today" (semester 261); only Date is faked so msw and user-event keep real timers.
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-10-01T08:00:00Z'));
});
afterEach(() => vi.useRealTimers());

describe('Solving outcomes (planning page)', () => {
    it('a validated roadmap shows the schedule and no adjustments', async () => {
        await solveOnce({ result: planResult() });
        expect(await screen.findByText(MESSAGES.validated)).toBeInTheDocument();
        expect(screen.getByText('Bảng học kỳ')).toBeInTheDocument();
        for (const text of otherMessages('validated')) expect(screen.queryByText(text)).not.toBeInTheDocument();
        expect(screen.queryByText(ADJUSTMENTS)).not.toBeInTheDocument();
    });

    it('a proven conflict explains why and offers adjustments', async () => {
        await solveOnce({ result: planResult({
            status: 'UNSAT', semesters: [], graduation_semester: null,
            infeasible_reason: 'SY3001 được ghim vào 262 trước môn tiên quyết SY2001.', infeasible_fixes: [fix],
        }) });
        expect(await screen.findByText(MESSAGES.conflict)).toBeInTheDocument();
        expect(screen.getByText('SY3001 được ghim vào 262 trước môn tiên quyết SY2001.')).toBeInTheDocument();
        expect(screen.getByText(ADJUSTMENTS)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: fix.label })).toBeInTheDocument();
        for (const text of otherMessages('conflict')) expect(screen.queryByText(text)).not.toBeInTheDocument();
        expect(screen.queryByText('Bảng học kỳ')).not.toBeInTheDocument();
    });

    it('a time limit says no roadmap was found yet and offers no adjustments', async () => {
        // Even if a time-limited result carried fixes, they are not offered: nothing was proven.
        await solveOnce({ result: planResult({ status: 'TIMEOUT', semesters: [], graduation_semester: null, infeasible_fixes: [fix] }) });
        expect(await screen.findByText(MESSAGES.timeout)).toBeInTheDocument();
        for (const text of otherMessages('timeout')) expect(screen.queryByText(text)).not.toBeInTheDocument();
        expect(screen.queryByText(ADJUSTMENTS)).not.toBeInTheDocument();
        expect(screen.queryByRole('button', { name: fix.label })).not.toBeInTheDocument();
    });

    it('a service failure is a temporary problem the student can retry', async () => {
        const { user, solves } = await solveOnce({ status: 503, message: 'E5 · Bộ giải đang bận hoặc không phản hồi.', code: 'E5' });
        const alert = (await screen.findByText(MESSAGES.failure)).closest('.ant-alert') as HTMLElement;
        for (const text of otherMessages('failure')) expect(screen.queryByText(text)).not.toBeInTheDocument();
        expect(screen.queryByText(ADJUSTMENTS)).not.toBeInTheDocument();
        expect(screen.getByText('Chưa giải')).toBeInTheDocument();
        await user.click(within(alert).getByRole('button', { name: 'Thử lại' }));
        await waitFor(() => expect(solves).toHaveLength(2));
    });
});

describe('Draft editing (semester board)', () => {
    it('moving a course marks the move as pending, suggests suitable semesters and never claims validity', async () => {
        const { user, solves } = await solveOnce({ result: planResult() });
        expect(await screen.findByText(MESSAGES.validated)).toBeInTheDocument();

        // The board uses a "move to semester" menu on each course card (no drag and drop).
        await user.click(screen.getByText('SY3001'));
        const move = await screen.findByRole('combobox', { name: 'Chuyển SY3001 sang kỳ' });
        await user.click(move);
        const options = await waitFor(() => {
            const items = [...document.querySelectorAll<HTMLElement>('.ant-select-item-option')];
            expect(items.length).toBeGreaterThan(0);
            return items;
        });
        const option = (semester: string) => options.find(item => item.textContent?.startsWith(semester))!;
        const disabled = (item: HTMLElement) => item.classList.contains('ant-select-item-option-disabled');
        // Unsuitable semesters are disabled with the rule they break; suitable ones stay selectable.
        expect(option('262').textContent).toBe('262 · Cần xong SY2001 trước');
        expect(disabled(option('262'))).toBe(true);
        expect(option('271').textContent).toBe('271 · Cần xong SY2001 trước');
        expect(disabled(option('271'))).toBe(true);
        expect(option('263').textContent).toBe('263 (hè) · Chưa bật học hè kỳ này');
        expect(disabled(option('263'))).toBe(true);
        expect(option('281').textContent).toBe('281');
        expect(disabled(option('281'))).toBe(false);
        // A suggestion is a local check only: no option calls the move valid.
        for (const item of options) expect(item.textContent).not.toMatch(/hợp lệ|tốt nhất|Đã giải/);

        await user.click(option('281'));
        expect(await screen.findByText('Đã sửa 1 chỗ, chưa kiểm')).toBeInTheDocument();
        expect(screen.getByText('Thay đổi chưa giải (1)')).toBeInTheDocument();
        expect(screen.getByTitle('Đã chuyển, chưa giải')).toBeInTheDocument();
        expect(screen.queryByText(MESSAGES.validated)).not.toBeInTheDocument();
        // Moving is a draft edit: the solver was not called again.
        expect(solves).toHaveLength(1);
    });
});

describe('Request states (planning page)', () => {
    it('shows a placeholder while the saved plan is loading and an error with retry when it fails', async () => {
        prepareBackend({ result: planResult() }, { status: 500 });
        const { container } = renderPage(<RecommendationsPage />);
        expect(container.querySelector('.ant-skeleton')).not.toBeNull();
        expect(await screen.findByText('Không tải được kế hoạch đã lưu')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Thử lại' })).toBeInTheDocument();
        expect(screen.queryByText('Chưa có lộ trình')).not.toBeInTheDocument();
    });

    it('shows an empty board before the first solve', async () => {
        const solves = prepareBackend({ result: planResult() });
        renderPage(<RecommendationsPage />);
        expect(await screen.findByText('Chưa có lộ trình')).toBeInTheDocument();
        expect(screen.queryByText('Không tải được kế hoạch đã lưu')).not.toBeInTheDocument();
        expect(solves).toHaveLength(0);
    });
});
