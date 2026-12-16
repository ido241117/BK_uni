import { useState } from 'react';
import { Alert, Button, Descriptions, Modal, Space, Table, Typography } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { queryMethod } from '@/config/query-method';

type Issue = { index: number; course_code: string | null; version: string | null; errors: string[] };
type Summary = {
    received: number; created: number; updated: number; unchanged: number; skipped: number; issues: Issue[];
};
type Document = { format: string; format_version: number; outlines: unknown[] };

export default function OutlineImport() {
    const cache = useQueryClient();
    const [open, setOpen] = useState(false);
    const [file, setFile] = useState<File>();
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [result, setResult] = useState<Summary>();

    function choose(next?: File) {
        setFile(next);
        setError('');
        setResult(undefined);
    }

    async function submit() {
        if (!file || busy) return;
        setBusy(true);
        setError('');
        try {
            if (file.size > 25 * 1024 * 1024) throw new Error('Tệp vượt quá 25 MB.');
            const doc: Document = JSON.parse((await file.text()).replace(/^\uFEFF/, ''));
            if (doc?.format !== 'bkuni.course-outlines' || doc.format_version !== 1 ||
                !Array.isArray(doc.outlines) || !doc.outlines.length || doc.outlines.length > 5000) {
                throw new Error('Cần tệp bkuni.course-outlines phiên bản 1 chứa từ 1 đến 5.000 đề cương.');
            }
            const summary = await queryMethod.post<Summary>('/course-outlines/import', doc, {
                timeout: 120000, suppressGlobalErrorToast: true,
            });
            setResult(summary);
            void cache.invalidateQueries();
        } catch (err) {
            setError(err instanceof SyntaxError ? 'Tệp JSON không hợp lệ.' :
                err instanceof Error ? err.message : 'Không thể nhập đề cương.');
        } finally {
            setBusy(false);
        }
    }

    return <>
        <Button onClick={() => { choose(); setOpen(true); }}>Nhập đề cương</Button>
        <Modal title="Nhập đề cương môn học" open={open} width={760} destroyOnHidden
            onCancel={() => !busy && setOpen(false)} closable={!busy} mask={{ closable: false }}
            onOk={submit} confirmLoading={busy} okButtonProps={{ disabled: !file || !!result }}
            okText="Nhập tệp" cancelText="Đóng" cancelButtonProps={{ disabled: busy }}>
            <Space orientation="vertical" size={14} style={{ width: '100%' }}>
                <Typography.Text>
                    Chọn tệp JSON bkuni.course-outlines v1 (tối đa 25 MB). Hệ thống thêm hoặc cập nhật theo
                    mã môn và phiên bản, giữ nguyên đề cương ngoài tệp. Kết quả chỉ hiện trong cửa sổ này.
                </Typography.Text>
                <input type="file" aria-label="Tệp đề cương JSON" accept=".json,application/json"
                    disabled={busy} onChange={event => choose(event.target.files?.[0])} />
                {error && <Alert type="error" showIcon title={error} />}
                {result && <>
                    <Alert type={result.issues.length ? 'warning' : 'success'} showIcon
                        title={result.issues.length ? 'Đã xử lý tệp. Kiểm tra các dòng bên dưới.' : 'Đã nhập đề cương.'} />
                    <Descriptions size="small" bordered column={{ xs: 1, sm: 2, md: 3 }}>
                        <Descriptions.Item label="Đã nhận">{result.received}</Descriptions.Item>
                        <Descriptions.Item label="Thêm mới">{result.created}</Descriptions.Item>
                        <Descriptions.Item label="Cập nhật">{result.updated}</Descriptions.Item>
                        <Descriptions.Item label="Giữ nguyên">{result.unchanged}</Descriptions.Item>
                        <Descriptions.Item label="Bỏ qua">{result.skipped}</Descriptions.Item>
                    </Descriptions>
                    {!!result.issues.length && <Table size="small" dataSource={result.issues}
                        rowKey={issue => JSON.stringify(issue)} pagination={{ pageSize: 6 }}
                        columns={[
                            { title: 'STT', render: (_, issue) => issue.index + 1 },
                            { title: 'Mã môn', dataIndex: 'course_code' },
                            { title: 'Phiên bản', dataIndex: 'version' },
                            { title: 'Lý do', render: (_, issue) => issue.errors.join(' · ') },
                        ]} />}
                </>}
            </Space>
        </Modal>
    </>;
}
