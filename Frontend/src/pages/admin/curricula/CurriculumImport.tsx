import { Alert, Button, Card, Modal, Space, Table, Typography } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { useApiMutation } from '@/hooks';
import { queryMethod } from '@/config/query-method';

const labels: Record<string, string> = {
    curriculum: 'Thông tin CTĐT',
    courses: 'Môn trong CTĐT',
    knowledge_blocks: 'Khối kiến thức',
    elective_groups: 'Nhóm lựa chọn',
    specializations: 'Chuyên ngành',
    relations: 'Quan hệ môn',
    catalog: 'Danh mục dùng chung',
};

type ChangeSet = { added: string[]; changed: string[]; removed: string[] };
type Preview = { revision: string; code: string; warnings: string[]; changes: Record<string, ChangeSet> };
type Pending = { document: unknown; preview: Preview };

export default function CurriculumImport() {
    const input = useRef<HTMLInputElement>(null);
    const queryClient = useQueryClient();
    const [pending, setPending] = useState<Pending | null>(null);
    const [result, setResult] = useState<Preview | null>(null);
    const preview = useApiMutation<Pending, File>({
        mutationFn: async (file) => {
            if (file.size > 5 * 1024 * 1024) throw new Error('Tệp vượt quá 5 MB.');
            let document: unknown;
            try {
                document = JSON.parse((await file.text()).replace(/^\uFEFF/, '')) as unknown;
            } catch {
                throw new Error('Tệp phải là JSON hợp lệ.');
            }
            return { document, preview: await queryMethod.post<Preview>('/curricula/import/preview', document) };
        },
        onSuccess: setPending,
    });
    const commit = useApiMutation<Preview, Pending>({
        mutationFn: ({ document, preview: data }) =>
            queryMethod.post<Preview>('/curricula/import/commit', { document, revision: data.revision }),
        onSuccess: async (data) => {
            setPending(null);
            setResult(data);
            await queryClient.invalidateQueries();
        },
    });
    const view = pending?.preview ?? result;
    const rows = Object.entries(view?.changes ?? {}).map(([section, changes]) => ({
        section, ...changes,
    }));
    const hasChanges = rows.some(row => row.added.length || row.changed.length || row.removed.length);
    const summary = (items: string[]) => items.length ? (
        <details>
            <summary>{items.length}</summary>
            <ul style={{ maxHeight: 220, overflowY: 'auto', paddingInlineStart: 20 }}>
                {items.map(item => <li key={item}>{item}</li>)}
            </ul>
        </details>
    ) : '0';

    return (
        <>
            <Button type="primary" loading={preview.isPending} onClick={() => input.current?.click()}>Nhập CTĐT</Button>
            <input ref={input} type="file" accept=".json,application/json" hidden onChange={event => {
                const file = event.target.files?.[0];
                event.target.value = '';
                if (file) preview.mutate(file);
            }} />
            <Modal
                open={!!view}
                title={(pending ? 'Xem trước CTĐT ' : 'Kết quả nhập CTĐT ') + (view?.code ?? '')}
                width={850}
                okText={hasChanges ? 'Xác nhận nhập' : 'Đóng'}
                cancelText="Hủy"
                confirmLoading={commit.isPending}
                closable={!commit.isPending}
                mask={{ closable: !commit.isPending }}
                cancelButtonProps={{ disabled: commit.isPending }}
                onCancel={() => { if (!commit.isPending) { setPending(null); setResult(null); } }}
                onOk={() => {
                    if (pending && hasChanges) commit.mutate(pending);
                    else { setPending(null); setResult(null); }
                }}
                footer={result && !pending ? <Button onClick={() => setResult(null)}>Đóng</Button> : undefined}
            >
                <Space orientation="vertical" style={{ width: '100%' }}>
                    {view?.warnings.length ? (
                        <Card size="small" title="Cảnh báo">
                            <ul style={{ maxHeight: 180, overflowY: 'auto', paddingInlineStart: 20 }}>
                                {view.warnings.map(warning => <li key={warning}>{warning}</li>)}
                            </ul>
                        </Card>
                    ) : null}
                    {!hasChanges && <Alert type="info" title="Tệp không làm thay đổi dữ liệu." />}
                    <Table
                        size="small"
                        rowKey="section"
                        pagination={false}
                        dataSource={rows}
                        columns={[
                            { title: 'Dữ liệu', dataIndex: 'section', render: (key: string) => <Typography.Text strong>{labels[key] ?? key}</Typography.Text> },
                            { title: 'Thêm', dataIndex: 'added', render: summary },
                            { title: 'Sửa', dataIndex: 'changed', render: summary },
                            { title: 'Bỏ khỏi CTĐT', dataIndex: 'removed', render: summary },
                        ]}
                    />
                </Space>
            </Modal>
        </>
    );
}
