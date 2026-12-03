import { Alert, Col, Row, Space } from 'antd';
import { Link } from 'react-router';
import { ISolidBtn } from '@/components';
import type { AnalyticsResult } from '@/types';
import {
    AttentionSection, CourseCountTile, CreditTile, CurrentTermTile, SpecializationHint, StatTile,
    ThresholdSection, TypeSection, WorkloadSection,
} from './sections';

/**
 * Trường hợp 1: có môn nhưng chưa có điểm (chưa nhập PDF myBK, hoặc chỉ khai trạng thái ở Hiệu chỉnh).
 * Không có GPA và phân bố điểm; tập trung vào tín chỉ, kỳ đang học và môn cần chú ý.
 */
const CoursesOnlyView = ({ data, embedded = false }: { data: AnalyticsResult; embedded?: boolean }) => (
    <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
        <Alert
            type="info"
            showIcon
            title="Chưa có điểm môn học"
            description="Trang đang hiện tiến độ theo trạng thái môn. Nhập file PDF tiến độ myBK để xem GPA và phân bố điểm."
            action={<Link to="/courses"><ISolidBtn size="small">Nhập ở trang Môn học</ISolidBtn></Link>}
        />
        <Row gutter={[16, 16]}>
            <Col xs={12} lg={6}><CreditTile data={data} /></Col>
            <Col xs={12} lg={6}><CourseCountTile data={data} /></Col>
            <Col xs={12} lg={6}><CurrentTermTile data={data} /></Col>
            <Col xs={12} lg={6}>
                <StatTile label="Môn còn nợ kế hoạch" value={data.backlog.length} unit="môn"
                    foot={data.retakes.failed.length ? `${data.retakes.failed.length} môn rớt trong chương trình` : undefined} />
            </Col>
        </Row>
        <TypeSection data={data} />
        <ThresholdSection data={data} />
        <WorkloadSection data={data} />
        <AttentionSection data={data} />
        {/* Trong trang chuyên ngành, không cần nhắc chọn chuyên ngành. */}
        {!embedded && <SpecializationHint data={data} />}
    </Space>
);

export default CoursesOnlyView;
