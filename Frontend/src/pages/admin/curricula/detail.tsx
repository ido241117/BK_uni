import { Alert, Card, Tabs } from 'antd';
import { Link, useParams } from 'react-router';
import { getCurriculum } from '@/apis/curriculum';
import { IOutLinedBtn, PageHeader, TablePageSkeleton } from '@/components';
import { useApiQuery } from '@/hooks';
import CoursesTab from './components/CoursesTab';
import RelationsTab from './components/RelationsTab';
import GraduationConditionsTab from './components/GraduationConditionsTab';

export default function CurriculumDetailPage() {
    const curriculumId = useParams<{ id: string }>().id ?? '';
    const query = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId), { enabled: !!curriculumId });
    const curriculum = query.data;
    if (query.isLoading) return <TablePageSkeleton />;
    if (!curriculum) return <Alert type="error" title={query.error?.message ?? 'Không tìm thấy CTĐT.'} />;

    return (
        <section className="stack">
            <PageHeader
                title={curriculum.name}
                subtitle={curriculum.code + ' · Khóa ' + curriculum.cohort}
                extra={<Link to="/admin/curricula"><IOutLinedBtn>Danh sách CTĐT</IOutLinedBtn></Link>}
            />
            <Card>
                <Tabs items={[
                    { key: 'courses', label: 'Môn và khối kiến thức', children: <CoursesTab curriculumId={curriculumId} /> },
                    { key: 'relations', label: 'Quan hệ môn', children: <RelationsTab curriculumId={curriculumId} /> },
                    { key: 'conditions', label: 'Điều kiện tốt nghiệp', children: <GraduationConditionsTab curriculumId={curriculumId} /> },
                ]} />
            </Card>
        </section>
    );
}
