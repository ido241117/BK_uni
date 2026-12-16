import { useState } from 'react';
import { Button, Select, Space, Typography } from 'antd';
import { listCourses } from '@/apis/course';
import { useApiQuery, useDebounce } from '@/hooks';
import type { Course } from '@/types';

const { Text } = Typography;

interface FreeCoursePickerProps {
    /** Số TC ô còn lại. */
    credits: number;
    semester: string;
    semesters: { value: string; label: string; disabled?: boolean }[];
    /** Lý do không chọn được môn này cho ô, hoặc null. */
    unavailable: (course: Course) => string | null;
    onPick: (course: Course, semester: string) => void;
}

/** Chọn môn cho ô tự chọn tự do: tìm theo mã hoặc tên trong toàn bộ bảng môn, kể cả ngoài chương trình. */
const FreeCoursePicker = ({ credits, semester, semesters, unavailable, onPick }: FreeCoursePickerProps) => {
    const [search, setSearch] = useState('');
    const [course, setCourse] = useState<Course | null>(null);
    const [term, setTerm] = useState(semester);
    const keyword = useDebounce(search.trim());
    const query = useApiQuery(['free-course-search', keyword], () => listCourses({ search: keyword, take: 30 }), { enabled: keyword.length >= 2 });
    const found = keyword.length >= 2 ? query.data?.items ?? [] : [];
    const label = (c: Course) => `${c.code} · ${c.name} · ${c.credits} TC`;

    return (
        <Space orientation="vertical" size={6} style={{ width: 280 }}>
            <Text strong>Tự chọn tự do · còn {credits} TC</Text>
            <Select<string>
                showSearch={{ filterOption: false, onSearch: setSearch }} style={{ width: '100%' }} placeholder="Tìm môn bất kỳ theo mã hoặc tên"
                aria-label="Môn cho ô tự chọn tự do" value={course?.code} popupMatchSelectWidth={340}
                loading={query.isFetching}
                notFoundContent={keyword.length < 2 ? 'Gõ ít nhất 2 ký tự' : query.isFetching ? 'Đang tìm…'
                    : query.isError ? 'Không tìm được, thử lại sau' : 'Không có môn phù hợp'}
                options={found.map(c => {
                    const reason = unavailable(c);
                    return { value: c.code, label: reason ? `${label(c)} (${reason})` : label(c), disabled: Boolean(reason) };
                })}
                onChange={code => setCourse(found.find(c => c.code === code) ?? null)}
            />
            <Space.Compact style={{ width: '100%' }}>
                <Select<string> style={{ flex: 1 }} value={term} options={semesters} onChange={setTerm} aria-label="Kỳ học môn này" />
                <Button type="primary" disabled={!course} onClick={() => course && onPick(course, term)}>Chọn</Button>
            </Space.Compact>
            {course && course.credits > credits && (
                <Text type="secondary" style={{ fontSize: 12 }}>Môn này nhiều hơn số TC còn lại; phần dư không tính vào khối khác.</Text>
            )}
        </Space>
    );
};

export default FreeCoursePicker;
