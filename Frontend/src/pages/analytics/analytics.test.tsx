import { screen, within } from '@testing-library/react';
import { delay } from 'msw';
import { describe, expect, it } from 'vitest';
import AnalyticsPage from '@/pages/analytics';
import { analytics } from '@/test/fixtures';
import { api, fail, ok, renderPage } from '@/test/render';
import { server } from '@/test/server';

describe('Progress summary (analytics page)', () => {
    it('shows the credits earned next to the programme requirement', async () => {
        server.use(api.get('/analytics/me', () => ok(analytics())));
        renderPage(<AnalyticsPage />);
        const label = await screen.findByText('Tín chỉ tích lũy');
        const tile = label.closest('.ant-card') as HTMLElement;
        expect(within(tile).getByText('45')).toBeInTheDocument();
        expect(within(tile).getByText('/ 128')).toBeInTheDocument();
        expect(within(tile).getByLabelText('Tỷ lệ tín chỉ tích lũy')).toBeInTheDocument();
    });

    it('does not invent a requirement when the programme declares none', async () => {
        server.use(api.get('/analytics/me', () => ok(analytics({
            credits: { ...analytics().credits, required: null },
        }))));
        renderPage(<AnalyticsPage />);
        const tile = (await screen.findByText('Tín chỉ tích lũy')).closest('.ant-card') as HTMLElement;
        expect(within(tile).getByText('45')).toBeInTheDocument();
        expect(within(tile).queryByText(/^\/ /)).not.toBeInTheDocument();
        expect(within(tile).getByText('15 môn đã đạt')).toBeInTheDocument();
    });
});

describe('Request states (analytics page)', () => {
    it('shows a placeholder while the request is pending', async () => {
        server.use(api.get('/analytics/me', async () => { await delay('infinite'); return ok(null); }));
        const { container } = renderPage(<AnalyticsPage />);
        expect(container.querySelector('.ant-skeleton')).not.toBeNull();
        expect(screen.queryByText('Chưa có dữ liệu môn học')).not.toBeInTheDocument();
        expect(screen.queryByText('Không tải được dữ liệu phân tích')).not.toBeInTheDocument();
    });

    it('shows an empty state when the student has no courses yet', async () => {
        server.use(api.get('/analytics/me', () => ok(analytics({ has_courses: false }))));
        const { container } = renderPage(<AnalyticsPage />);
        expect(await screen.findByText('Chưa có dữ liệu môn học')).toBeInTheDocument();
        expect(container.querySelector('.ant-skeleton')).toBeNull();
        expect(screen.queryByText('Không tải được dữ liệu phân tích')).not.toBeInTheDocument();
        expect(screen.queryByText('Tín chỉ tích lũy')).not.toBeInTheDocument();
    });

    it('shows an error when the request fails', async () => {
        server.use(api.get('/analytics/me', () => fail(500, 'Lỗi máy chủ')));
        const { container } = renderPage(<AnalyticsPage />);
        expect(await screen.findByText('Không tải được dữ liệu phân tích')).toBeInTheDocument();
        expect(container.querySelector('.ant-skeleton')).toBeNull();
        expect(screen.queryByText('Chưa có dữ liệu môn học')).not.toBeInTheDocument();
    });
});
