import { Col, Row, Space } from 'antd';
import type { AnalyticsResult } from '@/types';
import {
    AttentionSection, CreditTile, CurrentTermTile, GpaTile, GradeSection, SpecializationHint,
    ThresholdSection, TypeSection, WorkloadSection,
} from './sections';

/** Trường hợp 2: có môn và có điểm. GPA (đối chiếu myBK), phân bố điểm, rồi tín chỉ và kỳ đang học. */
const GradedView = ({ data, embedded = false }: { data: AnalyticsResult; embedded?: boolean }) => {
    const types = data.by_type.length > 0;
    return (
        <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
            <Row gutter={[16, 16]}>
                <Col xs={12} lg={6}><GpaTile data={data} scale={4} /></Col>
                <Col xs={12} lg={6}><GpaTile data={data} scale={10} /></Col>
                <Col xs={12} lg={6}><CreditTile data={data} /></Col>
                <Col xs={12} lg={6}><CurrentTermTile data={data} /></Col>
            </Row>
            <Row gutter={[16, 16]}>
                <Col xs={24} lg={types ? 10 : 24}><GradeSection data={data} /></Col>
                {types && <Col xs={24} lg={14}><TypeSection data={data} /></Col>}
            </Row>
            <ThresholdSection data={data} />
            <WorkloadSection data={data} />
            <AttentionSection data={data} />
            {!embedded && <SpecializationHint data={data} />}
        </Space>
    );
};

export default GradedView;
