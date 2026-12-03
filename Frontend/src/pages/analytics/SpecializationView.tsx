import { Space } from 'antd';
import type { AnalyticsResult } from '@/types';
import { hasGrades } from './analytics-utils';
import CoursesOnlyView from './CoursesOnlyView';
import GradedView from './GradedView';
import { SpecializationSection } from './sections';

/**
 * Trường hợp 3: ngành có chuyên ngành. Biểu đồ tiến độ từng chuyên ngành ở đầu trang;
 * phần dưới theo dữ liệu điểm: có điểm thì như trang có điểm, chưa có thì như trang chỉ có môn.
 */
const SpecializationView = ({ data }: { data: AnalyticsResult }) => {
    const graded = hasGrades(data);
    return (
        <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
            <SpecializationSection data={data} />
            {graded ? <GradedView data={data} embedded /> : <CoursesOnlyView data={data} embedded />}
        </Space>
    );
};

export default SpecializationView;
