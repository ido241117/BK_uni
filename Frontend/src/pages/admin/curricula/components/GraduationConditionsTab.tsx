import { Alert, Button, Popconfirm, Select, Space, Table } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { listCourses } from '@/apis/course';
import { listCurriculumCategories } from '@/apis/curriculum';
import { queryMethod } from '@/config/query-method';
import { useApiMutation, useApiQuery, useDebounce } from '@/hooks';

type Change = { blockId: string; courseId: string; remove?: boolean; replaceCourseId?: string };

export default function GraduationConditionsTab({ curriculumId }: { curriculumId: string }) {
    const client = useQueryClient();
    const [selectedBlock, setSelectedBlock] = useState<string>();
    const [courseId, setCourseId] = useState<string>();
    const [replacing, setReplacing] = useState<{ id: string; name: string }>();
    const [search, setSearch] = useState('');
    const keyword = useDebounce(search.trim(), 250);
    const categories = useApiQuery(['curriculum-categories', curriculumId], () => listCurriculumCategories(curriculumId));
    const catalogue = useApiQuery(['courses', 'graduation-condition', keyword],
        () => listCourses({ search: keyword, take: 30 }), { enabled: keyword.length >= 2 });
    const blocks = (categories.data ?? []).filter(block => block.kind === 'graduation_condition' && block.code !== 'CC_GDTC');
    const block = blocks.find(item => item.id === selectedBlock) ?? blocks[0];
    const prefix = '/curricula/' + curriculumId + '/graduation-conditions/';
    const mutation = useApiMutation<null, Change>({
        mutationFn: change => change.remove
            ? queryMethod.delete(prefix + change.blockId + '/' + change.courseId)
            : queryMethod.put<null>(prefix + change.blockId, {
                course_id: change.courseId, replace_course_id: change.replaceCourseId,
            }),
        successMessage: 'Đã cập nhật điều kiện tốt nghiệp.',
        onSuccess: async () => { setCourseId(undefined); setReplacing(undefined); await client.invalidateQueries(); },
    });

    const options = (catalogue.data?.items ?? []).filter(item => item.credits === 0
        && !block?.members.some(member => member.course_id === item.id));
    if (categories.isError) return <Alert type="error" title={categories.error.message} />;
    if (!block && categories.isSuccess) return <Alert type="info" title="CTĐT chưa có khối điều kiện tốt nghiệp." />;

    return (
        <Space orientation="vertical" style={{ width: '100%' }}>
            <Select
                aria-label="Khối điều kiện tốt nghiệp"
                value={block?.id}
                onChange={value => { setSelectedBlock(value); setCourseId(undefined); setReplacing(undefined); }}
                options={blocks.map(item => ({ value: item.id, label: item.name }))}
                style={{ minWidth: 220 }}
            />
            {replacing && <Alert type="info" title={'Thay điều kiện ' + replacing.name}
                action={<Button onClick={() => setReplacing(undefined)}>Hủy thay</Button>} />}
            <Space wrap>
                <Select
                    aria-label="Tìm môn 0 tín chỉ"
                    value={courseId}
                    onChange={setCourseId}
                    showSearch={{ filterOption: false, onSearch: setSearch }}
                    placeholder="Tìm theo mã hoặc tên môn 0 tín chỉ"
                    loading={catalogue.isFetching}
                    options={options.map(item => ({ value: item.id, label: item.code + ' · ' + item.name }))}
                    style={{ minWidth: 300 }}
                />
                <Button type="primary" disabled={!block || !courseId || mutation.isPending}
                    onClick={() => block && courseId && mutation.mutate({ blockId: block.id, courseId, replaceCourseId: replacing?.id })}>
                    {replacing ? 'Lưu điều kiện thay thế' : 'Thêm điều kiện'}
                </Button>
            </Space>
            <Table
                rowKey="course_id"
                dataSource={block?.members ?? []}
                loading={categories.isFetching}
                pagination={{ pageSize: 15 }}
                columns={[
                    { title: 'Mã môn', render: (_value, row) => row.course.code },
                    { title: 'Điều kiện', render: (_value, row) => row.course.name },
                    { title: 'Thao tác', render: (_value, row) => (
                        <Space>
                            <Button disabled={mutation.isPending}
                                onClick={() => { setReplacing({ id: row.course_id, name: row.course.name }); setCourseId(undefined); }}>
                                Thay
                            </Button>
                            <Popconfirm title="Bỏ môn khỏi khối điều kiện này?" okText="Bỏ" cancelText="Hủy"
                                onConfirm={() => block && mutation.mutate({ blockId: block.id, courseId: row.course_id, remove: true })}>
                                <Button danger disabled={mutation.isPending}>Bỏ</Button>
                            </Popconfirm>
                        </Space>
                    ) },
                ]}
            />
        </Space>
    );
}
