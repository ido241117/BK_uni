import { Alert, Empty, Spin } from 'antd';
import { getDirectCourseRelations } from '@/apis/curriculum';
import { useApiQuery } from '@/hooks';
import ChainGraph from './ChainGraph';

interface PrerequisitesTabProps {
    code: string;
    courseId?: string;
    curriculumId?: string;
    profileLoading: boolean;
    profileError: boolean;
    studiedCodes?: ReadonlySet<string>;
}

export const PrerequisitesTab = ({ code, courseId, curriculumId, profileLoading, profileError, studiedCodes }: PrerequisitesTabProps) => {
    const root = code.toUpperCase();
    const relations = useApiQuery(
        ['curriculum-direct-relations', curriculumId, courseId],
        () => getDirectCourseRelations(curriculumId!, courseId!),
        { enabled: Boolean(curriculumId && courseId) },
    );

    if (profileLoading) return <Spin />;
    if (profileError) return <Alert type="error" showIcon title="Không tải được hồ sơ học tập." />;
    if (!curriculumId) return <Empty description="Chọn chương trình đào tạo trong hồ sơ để xem điều kiện môn." />;
    if (!courseId) return <Empty description="Môn này nằm ngoài chương trình đào tạo của bạn." />;
    if (relations.isPending) return <Spin />;
    if (!relations.data) return <Alert type="error" showIcon title="Không tải được điều kiện môn." />;
    const { in_curriculum, edges, names } = relations.data;
    if (!in_curriculum) return <Empty description="Môn này nằm ngoài chương trình đào tạo của bạn." />;
    if (!edges.length) return <Empty description="Chương trình chưa ghi điều kiện cho môn này." />;
    return <ChainGraph root={root} edges={edges} names={names} studiedCodes={studiedCodes} />;
};
