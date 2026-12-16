import { Alert, Space } from 'antd';
import { Navigate, useLocation } from 'react-router';
import { PageHeader, TablePageSkeleton } from '@/components';
import { getMyProfile } from '@/apis/student';
import { useApiQuery, useCurrentRole } from '@/hooks';
import { ROLE } from '@/types';
import CourseCatalog from './CourseCatalog';
import { MybkProgressCard, MybkUploadButton } from './components/MybkProgress';

/**
 * Trang Môn học.
 * - Sinh viên: tiến độ nhập từ Excel myBK + Hiệu chỉnh; chưa nhập myBK thì bảng dựng từ chương trình chọn ở Hồ sơ. Mã môn trong bảng là link tới `/courses/:code`.
 * - Quản trị: `CourseCatalog` tra cứu danh mục môn.
 */
const CoursesPage = () => {
    const role = useCurrentRole();
    return role === ROLE.STUDENT ? <MybkTab /> : <CourseCatalog />;
};

/** Tiến độ học tập theo chương trình trong hồ sơ. */
const MybkTab = () => {
    const profileQuery = useApiQuery(['my-profile'], getMyProfile);
    const { hash } = useLocation();

    if (profileQuery.isLoading) return <TablePageSkeleton />;
    if (profileQuery.isError) return <Alert type="error" showIcon title="Không tải được hồ sơ học tập." />;
    if (!profileQuery.data?.curriculum_id) return <Navigate to="/profile" replace />;

    return (
        <section>
            <PageHeader
                title="Môn học & kế hoạch"
                subtitle='Trạng thái học tập lấy từ myBK (tệp Excel), hoặc tự khai theo chương trình đào tạo đã chọn ở Hồ sơ.'
                extra={(
                    <Space wrap>
                        <MybkUploadButton focusOnMount={hash === '#mybk-import'} />
                    </Space>
                )}
            />

            <div className="stack">
                <MybkProgressCard />
            </div>
        </section>
    );
};

export default CoursesPage;
