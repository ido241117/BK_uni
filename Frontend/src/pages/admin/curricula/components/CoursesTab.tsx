import { Alert, Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { LuPlus } from 'react-icons/lu';
import { listCourses } from '@/apis/course';
import {
    listCurriculumCategories,
    listCurriculumCourses,
    removeCurriculumCourse,
    replaceCourseCategories,
    upsertCurriculumCourse,
} from '@/apis/curriculum';
import { ISolidBtn } from '@/components';
import { queryMethod } from '@/config/query-method';
import { useApiMutation, useApiQuery, useDebounce } from '@/hooks';
import type { CurriculumCourse } from '@/types';

type EditValues = { recommended_year: number | null; recommended_term: number | null; category_ids: string[] };
type AddValues = EditValues & { course_id: string };

export default function CoursesTab({ curriculumId }: { curriculumId: string }) {
    const queryClient = useQueryClient();
    const [editing, setEditing] = useState<CurriculumCourse | null>(null);
    const [adding, setAdding] = useState(false);
    const [search, setSearch] = useState('');
    const [catalogSearch, setCatalogSearch] = useState('');
    const catalogKeyword = useDebounce(catalogSearch.trim(), 300);
    const [form] = Form.useForm<EditValues>();
    const [addForm] = Form.useForm<AddValues>();
    const assignments = useApiQuery(['curriculum-courses', curriculumId], () => listCurriculumCourses(curriculumId));
    const categories = useApiQuery(['curriculum-categories', curriculumId], () => listCurriculumCategories(curriculumId));
    const catalogue = useApiQuery(['courses', 'curriculum-add', catalogKeyword],
        () => listCourses({ search: catalogKeyword, take: 30 }), { enabled: adding && catalogKeyword.length >= 2 });
    const ordinaryBlocks = (categories.data ?? []).filter(block => block.kind !== 'graduation_condition');
    const blockOptions = ordinaryBlocks.map(block => ({ value: block.id, label: block.name }));
    const blocksFor = (courseId: string) => ordinaryBlocks.filter(block =>
        block.members.some(member => member.course_id === courseId));
    const assigned = new Set((assignments.data ?? []).map(row => row.course_id));
    const refresh = () => queryClient.invalidateQueries();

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
            await refresh();
        },
    });

    const add = useApiMutation<unknown, AddValues>({
        mutationFn: async values => {
            await upsertCurriculumCourse(curriculumId, {
                course_id: values.course_id,
                recommended_year: values.recommended_year ?? null,
                recommended_term: values.recommended_term ?? null,
            });
            if (values.category_ids?.length) await replaceCourseCategories(curriculumId, values.course_id, values.category_ids);
        },
        successMessage: 'Đã thêm môn vào CTĐT.',
        onSuccess: async () => {
            setAdding(false);
            addForm.resetFields();
            setCatalogSearch('');
            await refresh();
        },
        // Môn có thể đã vào CTĐT dù bước gán khối lỗi.
        onError: () => void refresh(),
    });

    const remove = useApiMutation<unknown, string>({
        mutationFn: courseId => removeCurriculumCourse(curriculumId, courseId),
        successMessage: 'Đã bỏ môn khỏi CTĐT.',
        onSuccess: () => refresh(),
    });

    const keyword = search.trim().toLocaleLowerCase('vi');
    const rows = (assignments.data ?? []).filter(({ course }) =>
        (course.code + ' ' + course.name).toLocaleLowerCase('vi').includes(keyword));

    const scheduleFields = (
        <Space>
            <Form.Item name="recommended_year" label="Năm khuyến nghị"><InputNumber min={1} max={8} precision={0} /></Form.Item>
            <Form.Item
                name="recommended_term"
                label="Kỳ khuyến nghị"
                dependencies={['recommended_year']}
                rules={[({ getFieldValue }) => ({
                    validator: (_rule, value: number | null) => ((value == null) === (getFieldValue('recommended_year') == null)
                        ? Promise.resolve()
                        : Promise.reject(new Error('Nhập cả năm và kỳ, hoặc bỏ trống cả hai.'))),
                })]}
            >
                <InputNumber min={1} max={2} precision={0} />
            </Form.Item>
        </Space>
    );

    return (
        <Space orientation="vertical" style={{ width: '100%' }}>
            <Space wrap style={{ width: '100%', justifyContent: 'space-between' }}>
                <Input.Search value={search} onChange={event => setSearch(event.target.value)} placeholder="Tìm môn trong CTĐT" style={{ minWidth: 280 }} />
                <ISolidBtn icon={<LuPlus />} disabled={!categories.isSuccess} onClick={() => setAdding(true)}>Thêm môn vào CTĐT</ISolidBtn>
            </Space>
            {(assignments.isError || categories.isError) && <Alert type="error" title="Không tải được môn hoặc khối kiến thức." />}
            <Table
                rowKey="course_id"
                loading={assignments.isFetching || categories.isFetching}
                dataSource={rows}
                pagination={{ pageSize: 20, showSizeChanger: true }}
                columns={[
                    { title: 'Môn học', render: (_value, row) => row.course.code + ' · ' + row.course.name },
                    { title: 'TC', width: 60, align: 'center', render: (_value, row) => row.course.credits },
                    { title: 'Kỳ khuyến nghị', render: (_value, row) => row.recommended_year
                        ? 'Năm ' + row.recommended_year + ', kỳ ' + row.recommended_term : '—' },
                    { title: 'Khối kiến thức', render: (_value, row) => blocksFor(row.course_id).map(block => block.name).join(', ') || '—' },
                    { title: 'Thao tác', render: (_value, row) => (
                        <Space>
                            <Button disabled={!categories.isSuccess} onClick={() => {
                                form.setFieldsValue({
                                    recommended_year: row.recommended_year, recommended_term: row.recommended_term,
                                    category_ids: blocksFor(row.course_id).map(block => block.id),
                                });
                                setEditing(row);
                            }}>Sửa</Button>
                            <Popconfirm
                                title={'Bỏ ' + row.course.code + ' khỏi CTĐT?'}
                                description="Môn cũng bị gỡ khỏi các khối, nhóm và quan hệ của CTĐT này. Môn trong danh mục chung vẫn giữ."
                                okText="Bỏ"
                                cancelText="Huỷ"
                                okButtonProps={{ danger: true }}
                                onConfirm={() => remove.mutateAsync(row.course_id)}
                            >
                                <Button danger loading={remove.isPending && remove.variables === row.course_id}>Bỏ</Button>
                            </Popconfirm>
                        </Space>
                    ) },
                ]}
            />
            <Modal open={!!editing} title={'Sửa môn ' + (editing?.course.code ?? '')} okText="Lưu" cancelText="Hủy"
                confirmLoading={save.isPending} onCancel={() => setEditing(null)} onOk={() => form.submit()}>
                <Form name="curriculum-course-edit" form={form} layout="vertical" onFinish={values => save.mutate(values)}>
                    {scheduleFields}
                    <Form.Item name="category_ids" label="Khối kiến thức">
                        <Select mode="multiple" allowClear showSearch={{ optionFilterProp: 'label' }} options={blockOptions} />
                    </Form.Item>
                </Form>
            </Modal>
            <Modal open={adding} title="Thêm môn vào CTĐT" okText="Thêm" cancelText="Hủy" destroyOnHidden
                confirmLoading={add.isPending} onCancel={() => setAdding(false)} onOk={() => addForm.submit()}>
                <Form name="curriculum-course-add" form={addForm} layout="vertical" preserve={false} initialValues={{ category_ids: [] }} onFinish={values => add.mutate(values)}>
                    <Form.Item
                        name="course_id"
                        label="Môn trong danh mục"
                        extra="Gõ ít nhất 2 ký tự mã hoặc tên. Chưa có môn? Tạo ở trang Quản lý môn học."
                        rules={[{ required: true, message: 'Chọn môn.' }]}
                    >
                        <Select
                            showSearch={{ filterOption: false, onSearch: setCatalogSearch }}
                            placeholder="Tìm theo mã hoặc tên môn"
                            loading={catalogue.isFetching}
                            notFoundContent={catalogKeyword.length < 2 ? 'Gõ để tìm môn' : 'Không có môn phù hợp'}
                            options={(catalogue.data?.items ?? []).map(course => ({
                                value: course.id,
                                label: `${course.code} · ${course.name} (${course.credits} TC)`,
                                disabled: assigned.has(course.id),
                            }))}
                        />
                    </Form.Item>
                    {scheduleFields}
                    <Form.Item name="category_ids" label="Khối kiến thức">
                        <Select mode="multiple" allowClear showSearch={{ optionFilterProp: 'label' }} options={blockOptions} />
                    </Form.Item>
                </Form>
            </Modal>
        </Space>
    );
}
