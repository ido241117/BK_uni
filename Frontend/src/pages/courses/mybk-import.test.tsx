import { screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { MybkExcelPreview } from '@/apis/student';
import { MybkUploadButton } from '@/pages/courses/components/MybkProgress';
import { CURRICULUM_ID } from '@/test/fixtures';
import { api, ok, renderPage } from '@/test/render';
import { server } from '@/test/server';

const preview: MybkExcelPreview = {
    curriculum_id: CURRICULUM_ID,
    warnings: [],
    changes: [
        { code: 'SY1002', previous_status: 'in-progress', status: 'completed', score: '7.5', letter_grade: 'B' },
        { code: 'SY2001', previous_status: 'not-started', status: 'failed', score: '3.0', letter_grade: 'F' },
    ],
};

/** Records every request that reaches the prepared Backend. */
function prepareBackend() {
    const calls: string[] = [];
    server.use(
        api.post('/student-courses/me/mybk/preview', ({ request }) => { calls.push('preview ' + request.method); return ok(preview); }),
        api.post('/student-courses/me/mybk/import', () => { calls.push('import'); return ok({ written_courses: 2, warnings: [] }); }),
    );
    return calls;
}

const workbook = () => new File([new Uint8Array([0x50, 0x4b, 0x03, 0x04])], 'mybk.xlsx', {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
});

async function openPreview() {
    const view = renderPage(<MybkUploadButton />);
    await view.user.click(screen.getByRole('button', { name: 'Nhập Excel myBK' }));
    const input = document.querySelector<HTMLInputElement>('input[type="file"]')!;
    await view.user.upload(input, workbook());
    const dialog = await screen.findByRole('dialog', { name: 'Xem trước kết quả myBK' });
    return { ...view, dialog };
}

describe('Import preview (myBK workbook)', () => {
    it('places each recorded result beside the incoming one', async () => {
        const calls = prepareBackend();
        const { dialog } = await openPreview();
        const headers = within(dialog).getAllByRole('columnheader').map(cell => cell.textContent);
        expect(headers).toEqual(['Mã môn', 'Trạng thái hiện tại', 'Kết quả nhập', 'Điểm']);

        const row = (code: string) => within(dialog).getByText(code).closest('tr')!;
        expect([...row('SY1002').querySelectorAll('td')].map(cell => cell.textContent))
            .toEqual(['SY1002', 'Đang học', 'Đã hoàn thành', '7.5']);
        expect([...row('SY2001').querySelectorAll('td')].map(cell => cell.textContent))
            .toEqual(['SY2001', 'Chưa học', 'Trượt môn', '3.0']);
        expect(calls).toEqual(['preview POST']);
    });

    it('sends no save request when the preview is cancelled', async () => {
        const calls = prepareBackend();
        const { dialog, user } = await openPreview();
        await user.click(within(dialog).getByRole('button', { name: 'Hủy' }));
        // Reopening starts from the guide again: the cancelled preview was discarded, not kept for saving.
        await user.click(screen.getByRole('button', { name: 'Nhập Excel myBK' }));
        await waitFor(() => expect(screen.getByRole('dialog', { name: 'Nhập Excel myBK' })).toBeInTheDocument());
        expect(screen.getByRole('button', { name: 'Chọn tệp Excel' })).toBeInTheDocument();
        await new Promise(resolve => setTimeout(resolve, 50));
        expect(calls).toEqual(['preview POST']);
    });

    it('saves only after the student confirms the preview', async () => {
        const calls = prepareBackend();
        const { dialog, user } = await openPreview();
        await user.click(within(dialog).getByRole('button', { name: 'Xác nhận và lưu' }));
        expect(await screen.findByText('Tiến độ đã cập nhật')).toBeInTheDocument();
        expect(calls).toEqual(['preview POST', 'import']);
    });
});
