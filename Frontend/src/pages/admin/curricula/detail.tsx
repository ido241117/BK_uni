import { Alert, Card, Popconfirm, Space, Tabs } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router';
import { LuPencil, LuTrash2 } from 'react-icons/lu';
import { deleteCurriculum, getCurriculum } from '@/apis/curriculum';
import { IOutLinedBtn, PageHeader, TablePageSkeleton } from '@/components';
import { useApiMutation, useApiQuery } from '@/hooks';
import CoursesTab from './components/CoursesTab';
import CategoriesTab from './components/CategoriesTab';
import GroupsTab from './components/GroupsTab';
import SpecializationsTab from './components/SpecializationsTab';
import RelationsTab from './components/RelationsTab';
import GraduationConditionsTab from './components/GraduationConditionsTab';
import OutlineDiscrepanciesTab from './components/OutlineDiscrepanciesTab';
import CurriculumFormModal from './components/CurriculumFormModal';

export default function CurriculumDetailPage() {
    const curriculumId = useParams<{ id: string }>().id ?? '';
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const [params, setParams] = useSearchParams();
    const [editing, setEditing] = useState(false);
    const query = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId), { enabled: !!curriculumId });
    const remove = useApiMutation<unknown, void>({
        mutationFn: () => deleteCurriculum(curriculumId),
        successMessage: 'Đã xoá CTĐT.',
        onSuccess: async () => {
            await queryClient.invalidateQueries({ queryKey: ['curricula'] });
            navigate('/admin/curricula', { replace: true });
        },
    });
    const curriculum = query.data;
    if (query.isLoading) return <TablePageSkeleton />;
    if (!curriculum) return <Alert type="error" title={query.error?.message ?? 'Không tìm thấy CTĐT.'} />;

    const tabs = [
        { key: 'courses', label: 'Môn trong CTĐT', children: <CoursesTab curriculumId={curriculumId} /> },
        { key: 'blocks', label: 'Khối kiến thức', children: <CategoriesTab curriculumId={curriculumId} /> },
        { key: 'groups', label: 'Nhóm tự chọn', children: <GroupsTab curriculumId={curriculumId} /> },
        { key: 'specializations', label: 'Chuyên ngành', children: <SpecializationsTab curriculumId={curriculumId} /> },
        { key: 'relations', label: 'Quan hệ môn', children: <RelationsTab curriculumId={curriculumId} /> },
        { key: 'conditions', label: 'Điều kiện tốt nghiệp', children: <GraduationConditionsTab curriculumId={curriculumId} /> },
        { key: 'outlines', label: 'Đối chiếu đề cương', children: <OutlineDiscrepanciesTab curriculumId={curriculumId} /> },
    ];
    const activeTab = tabs.some(tab => tab.key === params.get('tab')) ? params.get('tab')! : 'courses';

    return (
        <section className="stack">
            <PageHeader
                title={curriculum.name}
                subtitle={`${curriculum.code} · Khóa ${curriculum.cohort} · ${curriculum.duration_years} năm · `
                    + `${curriculum.min_semester_credits}–${curriculum.max_semester_credits} TC/kỳ`
                    + (curriculum.specialization_required ? ' · Bắt buộc chọn chuyên ngành' : '')}
                extra={(
                    <Space wrap>
                        <Link to="/admin/curricula"><IOutLinedBtn>Danh sách CTĐT</IOutLinedBtn></Link>
                        <IOutLinedBtn icon={<LuPencil />} onClick={() => setEditing(true)}>Sửa thông tin</IOutLinedBtn>
                        <Popconfirm
                            title={`Xoá CTĐT ${curriculum.code}?`}
                            description="Xoá cả môn, khối, nhóm, chuyên ngành, quan hệ của CTĐT. Không hoàn tác được."
                            okText="Xoá"
                            cancelText="Huỷ"
                            okButtonProps={{ danger: true }}
                            onConfirm={() => remove.mutateAsync()}
                        >
                            <IOutLinedBtn color="danger" icon={<LuTrash2 />} loading={remove.isPending}>Xoá CTĐT</IOutLinedBtn>
                        </Popconfirm>
                    </Space>
                )}
            />
            <Card>
                <Tabs
                    activeKey={activeTab}
                    onChange={key => setParams({ tab: key }, { replace: true })}
                    destroyOnHidden
                    items={tabs}
                />
            </Card>
            <CurriculumFormModal open={editing} curriculum={curriculum} onClose={() => setEditing(false)} />
        </section>
    );
}
