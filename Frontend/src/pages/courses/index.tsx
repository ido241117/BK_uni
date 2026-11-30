import { Alert, Space } from 'antd';
import { Link } from 'react-router';
import { ISolidBtn, PageHeader, TablePageSkeleton } from '@/components';
import { getMyProfile } from '@/apis/student';
import { useApiQuery, useCurrentRole } from '@/hooks';
import { ROLE } from '@/types';
import CourseCatalog from './CourseCatalog';
import { MybkProgressCard, MybkUploadButton } from './components/MybkProgress';

/**
 * Trang Môn học.
 * - Sinh viên: tiến độ đọc từ PDF myBK + Hiệu chỉnh; chưa nhập myBK thì bảng dựng từ chương trình chọn ở Hồ sơ (30/11). Mã môn trong bảng là link tới `/courses/:code`.
 *   (28/11: đã gỡ tab "Chương trình" (bảng thẻ, sơ đồ điều kiện) và trang `/courses/analysis`.)
 * - Quản trị: `CourseCatalog` tra cứu danh mục môn.
 */
const CoursesPage = () => {
    const role = useCurrentRole();
    return role === ROLE.STUDENT ? <MybkTab /> : <CourseCatalog />;
};

/** Tiến độ đọc từ PDF myBK (người duyệt 21/11 bỏ hàng thống kê, bảng tóm tắt theo kỳ và bảng môn bên dưới). */
const MybkTab = () => {
    const profileQuery = useApiQuery(['my-profile'], getMyProfile);
    const hasCurriculum = Boolean(profileQuery.data?.curriculum_id);

    if (profileQuery.isLoading) return <TablePageSkeleton />;

    return (
        <section>
            <PageHeader
                title="Môn học & kế hoạch"
                subtitle='Trạng thái học tập lấy từ myBK (file PDF hoặc nội dung trang dán vào), hoặc tự khai theo chương trình đào tạo đã chọn ở Hồ sơ.'
                extra={(
                    <Space wrap>
                        <MybkUploadButton />
                    </Space>
                )}
            />

            <div className="stack">
                {!hasCurriculum && (
                    <Alert
                        type="info"
                        showIcon
                        title="Chưa có chương trình đào tạo"
                        description='Chọn chương trình ở trang Hồ sơ rồi tự khai trạng thái môn, hoặc nhập tiến độ từ myBK (web nhận chương trình theo mã CTĐT).'
                        action={<Link to="/profile"><ISolidBtn size="small">Chọn ở Hồ sơ</ISolidBtn></Link>}
                    />
                )}

                <MybkProgressCard />
            </div>
        </section>
    );
};

export default CoursesPage;
