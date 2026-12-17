import { Alert, Input, Popconfirm, Space, Table } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import { LuPencil, LuPlus, LuTrash2 } from 'react-icons/lu';
import { deleteCurriculum, listCurricula } from '@/apis/curriculum';
import { IconBtn, ISolidBtn, PageHeader } from '@/components';
import { useApiMutation, useApiQuery, useDebounce } from '@/hooks';
import type { Curriculum } from '@/types';
import CurriculumImport from './CurriculumImport';
import CurriculumFormModal from './components/CurriculumFormModal';

const PAGE_SIZE = 20;
const CREATE_PATH = '/admin/curricula/create';

export default function AdminCurriculaPage() {
    const navigate = useNavigate();
    const location = useLocation();
    const queryClient = useQueryClient();
    const [search, setSearch] = useState('');
    const [page, setPage] = useState(1);
    const [editing, setEditing] = useState<Curriculum | null>(null);
    const keyword = useDebounce(search.trim(), 250);
    const query = useApiQuery(['curricula', 'admin', keyword, page],
        () => listCurricula({ search: keyword, page, take: PAGE_SIZE }));
    // Form tạo mở theo URL để `/admin/curricula/create` dùng được như một đường dẫn.
    const creating = location.pathname === CREATE_PATH;

    const remove = useApiMutation<unknown, Curriculum>({
        mutationFn: curriculum => deleteCurriculum(curriculum.id),
        successMessage: 'Đã xoá CTĐT.',
        onSuccess: () => queryClient.invalidateQueries({ queryKey: ['curricula'] }),
    });

    return (
        <section className="stack">
            <PageHeader
                title="Chương trình đào tạo"
                extra={(
                    <Space wrap>
                        <CurriculumImport />
                        <ISolidBtn icon={<LuPlus />} onClick={() => navigate(CREATE_PATH)}>Tạo CTĐT</ISolidBtn>
                    </Space>
                )}
            />
            <Input.Search
                allowClear
                value={search}
                placeholder="Tìm theo mã hoặc tên CTĐT"
                onChange={event => { setSearch(event.target.value); setPage(1); }}
            />
            {query.isError && <Alert type="error" title={query.error.message} />}
            <Table
                rowKey="id"
                loading={query.isFetching}
                dataSource={query.data?.items ?? []}
                pagination={{ current: page, pageSize: PAGE_SIZE, total: query.data?.pagination.itemCount, onChange: setPage }}
                columns={[
                    { title: 'Mã CTĐT', dataIndex: 'code' },
                    { title: 'Tên CTĐT', render: (_value, row) => <Link to={'/admin/curricula/' + row.id}>{row.name}</Link> },
                    { title: 'Khóa', dataIndex: 'cohort' },
                    {
                        title: 'Thao tác',
                        key: 'actions',
                        align: 'right',
                        width: 110,
                        render: (_value, row) => (
                            <Space size={2}>
                                <IconBtn icon={<LuPencil />} label={`Sửa CTĐT ${row.code}`} onClick={() => setEditing(row)} />
                                <Popconfirm
                                    title={`Xoá CTĐT ${row.code}?`}
                                    description="Xoá cả môn, khối, nhóm, chuyên ngành, quan hệ của CTĐT. Không hoàn tác được."
                                    okText="Xoá"
                                    cancelText="Huỷ"
                                    okButtonProps={{ danger: true }}
                                    onConfirm={() => remove.mutateAsync(row)}
                                >
                                    <IconBtn
                                        danger
                                        icon={<LuTrash2 />}
                                        label={`Xoá CTĐT ${row.code}`}
                                        loading={remove.isPending && remove.variables?.id === row.id}
                                    />
                                </Popconfirm>
                            </Space>
                        ),
                    },
                ]}
            />
            <CurriculumFormModal
                open={creating || editing !== null}
                curriculum={creating ? null : editing}
                onClose={() => { setEditing(null); if (creating) navigate('/admin/curricula', { replace: true }); }}
                onSaved={saved => { if (creating) navigate('/admin/curricula/' + saved.id); }}
            />
        </section>
    );
}
