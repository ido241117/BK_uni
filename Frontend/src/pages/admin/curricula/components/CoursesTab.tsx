import { Alert, Button, Form, Input, InputNumber, Modal, Select, Space, Table } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { listCurriculumCategories, listCurriculumCourses } from '@/apis/curriculum';
import { queryMethod } from '@/config/query-method';
import { useApiMutation, useApiQuery } from '@/hooks';
import type { CurriculumCourse } from '@/types';

type EditValues = { recommended_year: number | null; recommended_term: number | null; category_ids: string[] };

export default function CoursesTab({ curriculumId }: { curriculumId: string }) {
    const queryClient = useQueryClient();
    const [editing, setEditing] = useState<CurriculumCourse | null>(null);
    const [search, setSearch] = useState('');
    const [form] = Form.useForm<EditValues>();
    const assignments = useApiQuery(['curriculum-courses', curriculumId], () => listCurriculumCourses(curriculumId));
    const categories = useApiQuery(['curriculum-categories', curriculumId], () => listCurriculumCategories(curriculumId));
    const ordinaryBlocks = (categories.data ?? []).filter(block => block.kind !== 'graduation_condition');
    const blocksFor = (courseId: string) => ordinaryBlocks.filter(block =>
        block.members.some(member => member.course_id === courseId));
    const save = useApiMutation<CurriculumCourse, EditValues>({
        mutationFn: values => queryMethod.patch<CurriculumCourse>(
            '/curricula/' + curriculumId + '/courses/' + editing!.course_id + '/reference', {
                recommended_year: values.recommended_year ?? null,
                recommended_term: values.recommended_term ?? null,
                category_ids: values.category_ids,
            },
        ),
        successMessage: 'Đã lưu môn trong CTĐT.',
        onSuccess: async () => {
            setEditing(null);
            await queryClient.invalidateQueries();
        },
    });
    const keyword = search.trim().toLocaleLowerCase('vi');
    const rows = (assignments.data ?? []).filter(({ course }) =>
        (course.code + ' ' + course.name).toLocaleLowerCase('vi').includes(keyword));

    return (
        <Space orientation="vertical" style={{ width: '100%' }}>
            <Input.Search value={search} onChange={event => setSearch(event.target.value)} placeholder="Tìm môn trong CTĐT" />
            {(assignments.isError || categories.isError) && <Alert type="error" title="Không tải được môn hoặc khối kiến thức." />}
            <Table
                rowKey="course_id"
                loading={assignments.isFetching || categories.isFetching}
                dataSource={rows}
                pagination={{ pageSize: 20, showSizeChanger: true }}
                columns={[
                    { title: 'Môn học', render: (_value, row) => row.course.code + ' · ' + row.course.name },
                    { title: 'Kỳ khuyến nghị', render: (_value, row) => row.recommended_year
                        ? 'Năm ' + row.recommended_year + ', kỳ ' + row.recommended_term : '—' },
                    { title: 'Khối kiến thức', render: (_value, row) => blocksFor(row.course_id).map(block => block.name).join(', ') || '—' },
                    { title: 'Thao tác', render: (_value, row) => (
                        <Button disabled={!categories.isSuccess} onClick={() => {
                            form.setFieldsValue({
                                recommended_year: row.recommended_year, recommended_term: row.recommended_term,
                                category_ids: blocksFor(row.course_id).map(block => block.id),
                            });
                            setEditing(row);
                        }}>Sửa</Button>
                    ) },
                ]}
            />
            <Modal open={!!editing} title={'Sửa môn ' + (editing?.course.code ?? '')} okText="Lưu" cancelText="Hủy"
                confirmLoading={save.isPending} onCancel={() => setEditing(null)} onOk={() => form.submit()}>
                <Form form={form} layout="vertical" onFinish={values => save.mutate(values)}>
                    <Space>
                        <Form.Item name="recommended_year" label="Năm khuyến nghị"><InputNumber min={1} max={8} /></Form.Item>
                        <Form.Item name="recommended_term" label="Kỳ khuyến nghị"><InputNumber min={1} max={2} /></Form.Item>
                    </Space>
                    <Form.Item name="category_ids" label="Khối kiến thức">
                        <Select mode="multiple" allowClear options={ordinaryBlocks.map(block => ({ value: block.id, label: block.name }))} />
                    </Form.Item>
                </Form>
            </Modal>
        </Space>
    );
}
