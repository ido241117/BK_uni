import { Alert, Card } from 'antd';
import { Link } from 'react-router';
import { EmptyState, ISolidBtn, PageHeader, TablePageSkeleton } from '@/components';
import { getMyAnalytics } from '@/apis/analytics';
import { useApiQuery } from '@/hooks';
import { semesterLabel } from '@/utils/semester';
import { variantOf } from './analytics-utils';
import CoursesOnlyView from './CoursesOnlyView';
import GradedView from './GradedView';
import SpecializationView from './SpecializationView';

/**
 * Trang Phân tích học tập (03/12). Chỉ đọc `GET /api/analytics/me`.
 * Nhìn quá khứ và hiện tại; tương lai (lộ trình, kỳ ra trường, học hè) ở trang Gợi ý học phần, không lặp ở đây.
 *
 * Chọn một trong ba trang theo dữ liệu (`variantOf`):
 *   ngành có chuyên ngành → SpecializationView
 *   có điểm               → GradedView
 *   chỉ có môn            → CoursesOnlyView
 * Chưa có môn nào thì chỉ một EmptyState. Trong mỗi trang, khối thiếu dữ liệu không vẽ (không có card trống).
 */
const AnalyticsPage = () => {
    const query = useApiQuery(['my-analytics'], getMyAnalytics);
    const data = query.data;

    const header = (
        <PageHeader
            title="Phân tích học tập"
            subtitle={data?.curriculum
                ? `${data.curriculum.code} · ${data.curriculum.name} · đang ở ${semesterLabel(data.current_semester)}`
                : 'Điểm, tín chỉ và kỳ đang học của bạn, tính từ trạng thái môn đã lưu.'}
        />
    );

    if (query.isLoading) return <TablePageSkeleton rows={6} />;

    let body;
    if (query.isError || !data) {
        body = <Alert type="error" showIcon title="Không tải được dữ liệu phân tích" description="Vui lòng tải lại trang để thử lại." />;
    } else if (!data.has_courses) {
        body = (
            <Card>
                <EmptyState
                    title="Chưa có dữ liệu môn học"
                    description="Nhập tiến độ từ myBK hoặc khai môn đã học ở trang Môn học, rồi quay lại đây."
                    action={<Link to="/courses"><ISolidBtn>Tới trang Môn học</ISolidBtn></Link>}
                />
            </Card>
        );
    } else {
        const variant = variantOf(data);
        if (variant === 'specialization') body = <SpecializationView data={data} />;
        else if (variant === 'graded') body = <GradedView data={data} />;
        else body = <CoursesOnlyView data={data} />;
    }

    return <section>{header}{body}</section>;
};

export default AnalyticsPage;
