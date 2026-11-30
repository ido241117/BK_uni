import { Alert, Card } from 'antd';
import { Link } from 'react-router';
import { IOutLinedBtn, ISolidBtn, PageHeader, TablePageSkeleton } from '@/components';
import { getMyProfile } from '@/apis/student';
import { useApiQuery } from '@/hooks';
import CurriculumOverview from './CurriculumOverview';

/**
 * Trang Chương trình đào tạo (sinh viên, thêm 30/11, tách từ card ở Hồ sơ).
 * Chỉ đọc: giới thiệu, kế hoạch giảng dạy, khối, chuyên ngành, quy định của chương trình chọn ở Hồ sơ.
 * Không thêm trạng thái môn hay nút sửa ở đây: tiến độ chỉ ghi ở trang Môn học (bài học gỡ tab "Chương trình" 28/11).
 */
const CurriculumPage = () => {
    const profileQuery = useApiQuery(['my-profile'], getMyProfile);
    const curriculumId = profileQuery.data?.curriculum_id ?? null;

    if (profileQuery.isLoading) return <TablePageSkeleton rows={5} />;

    return (
        <section>
            <PageHeader
                title="Chương trình đào tạo"
                subtitle="Chương trình bạn đang theo học: kế hoạch giảng dạy, khối kiến thức, chuyên ngành và quy định."
                extra={(
                    <Link to="/profile">
                        <IOutLinedBtn>Đổi chương trình</IOutLinedBtn>
                    </Link>
                )}
            />

            {profileQuery.isError ? (
                <Alert type="error" showIcon title="Không tải được hồ sơ" description="Vui lòng tải lại trang để thử lại." />
            ) : curriculumId ? (
                <Card>
                    <CurriculumOverview curriculumId={curriculumId} />
                </Card>
            ) : (
                <Alert
                    type="info"
                    showIcon
                    title="Chưa có chương trình đào tạo"
                    description="Chọn chương trình bạn đang theo học ở trang Hồ sơ để xem kế hoạch giảng dạy, khối kiến thức và chuyên ngành."
                    action={<Link to="/profile"><ISolidBtn size="small">Chọn ở Hồ sơ</ISolidBtn></Link>}
                />
            )}
        </section>
    );
};

export default CurriculumPage;
