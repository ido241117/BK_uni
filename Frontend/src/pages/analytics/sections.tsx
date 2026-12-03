import type { ReactNode } from 'react';
import { Alert, Card, Col, Progress, Row, Space, Table, Tag, Tooltip, Typography } from 'antd';
import { LuCircleAlert, LuCircleCheck, LuInfo } from 'react-icons/lu';
import { Link } from 'react-router';
import type { AnalyticsResult } from '@/types';
import { semesterLabel } from '@/utils/semester';
import { CategoryStackBar } from '@/pages/courses/components/charts';
import { COMPONENT_LABEL } from '@/pages/courses/components/outline/outline-labels';
import { fmt } from './analytics-utils';
import { GradeColumn, SpecializationBar, TypeProgressBar } from './charts';

/*
 * Các khối dùng chung của ba trang Phân tích. Quy ước: khối nào không có dữ liệu thì trả `null`
 * (không vẽ card trống).
 */

const { Text } = Typography;
type Data = { data: AnalyticsResult };

const HOUR_LABEL: Record<keyof AnalyticsResult['workload']['hours'], string> = {
    theory: 'Lý thuyết', lab: 'Thí nghiệm', other: 'Khác', self_study: 'Tự học',
};
const weightLabel = (key: string) => (COMPONENT_LABEL as Record<string, string>)[key] ?? key;
const iconStyle = { marginInlineEnd: 4, verticalAlign: -2 };

export const CourseLink = ({ code }: { code: string }) => <Link to={`/courses/${encodeURIComponent(code)}`}>{code}</Link>;

const CourseCell = ({ code, name }: { code: string; name: string }) => <span><CourseLink code={code} /> <Text>{name}</Text></span>;

export const StatTile = ({ label, value, unit, foot }: { label: string; value: ReactNode; unit?: string; foot?: ReactNode }) => (
    <Card size="small" style={{ height: '100%' }}>
        <Text type="secondary" style={{ fontSize: 13 }}>{label}</Text>
        <div style={{ fontSize: 30, fontWeight: 600, lineHeight: 1.25, marginTop: 4 }}>
            {value}
            {unit && <span style={{ fontSize: 15, fontWeight: 400, marginInlineStart: 4 }}><Text type="secondary">{unit}</Text></span>}
        </div>
        {foot && <div style={{ marginTop: 6, fontSize: 12 }}>{foot}</div>}
    </Card>
);

const StatusTag = ({ status }: { status: string }) => (status === 'failed'
    ? <Tag color="error" icon={<LuCircleAlert style={iconStyle} />}>Rớt</Tag>
    : <Tag>Chưa học</Tag>);

/* ------------------------------------ Ô số liệu ------------------------------------ */

export const CreditTile = ({ data }: Data) => {
    const { completed, required, completed_courses: count } = data.credits;
    const percent = required ? Math.min(100, Math.round((completed / required) * 100)) : null;
    return (
        <StatTile label="Tín chỉ tích lũy" value={completed} unit={required ? `/ ${required}` : undefined}
            foot={percent != null
                ? <Progress percent={percent} size="small" format={p => `${p}%`} aria-label="Tỷ lệ tín chỉ tích lũy" />
                : <Text type="secondary">{count} môn đã đạt</Text>} />
    );
};

/**
 * Môn đã đạt x/y theo chương trình, cùng cách tính với trang Môn học (`summarizeCurriculumProgress`):
 * y = môn của khối bắt buộc + số môn mỗi khối tự chọn yêu cầu; x = môn đã hoàn thành được tính vào khối
 * (môn dư của khối, môn ngoài chương trình không vừa khối tự do thì không tính).
 */
export const CourseCountTile = ({ data }: Data) => {
    const plan = data.credits.course_plan;
    if (!plan?.total_courses) return <StatTile label="Môn đã đạt" value={data.credits.completed_courses} unit="môn" />;
    const percent = Math.min(100, Math.round((plan.completed_courses / plan.total_courses) * 100));
    return (
        <StatTile label="Môn đã đạt" value={plan.completed_courses} unit={`/ ${plan.total_courses} môn`}
            foot={(
                <Space orientation="vertical" size={2} style={{ width: '100%' }}>
                    <Progress percent={percent} size="small" format={p => `${p}%`} aria-label="Tỷ lệ môn đã đạt" />
                    <Tooltip title="Tính như trang Môn học: mỗi khối chỉ tính đủ mức yêu cầu; môn ngoài chương trình chỉ vào khối tự chọn tự do.">
                        <Text type="secondary">
                            {plan.required_courses} bắt buộc + {plan.elective_courses} tự chọn = {plan.planned_credits} TC
                            <LuInfo style={{ verticalAlign: -2, marginInlineStart: 4 }} />
                        </Text>
                    </Tooltip>
                </Space>
            )} />
    );
};

export const CurrentTermTile = ({ data }: Data) => {
    const h = data.workload.hours;
    const classHours = h.theory + h.lab + h.other;
    return (
        <StatTile label="Kỳ đang học" value={data.credits.in_progress} unit="TC"
            foot={<Text type="secondary">{data.credits.in_progress_courses} môn{classHours ? ` · ${classHours} tiết lên lớp` : ''}</Text>} />
    );
};

export const GpaTile = ({ data, scale }: Data & { scale: 4 | 10 }) => {
    const value = scale === 4 ? data.gpa.gpa_4 : data.gpa.gpa_10;
    const official = scale === 4 ? data.gpa.official?.gpa_4 : data.gpa.official?.gpa_10;
    return (
        <StatTile label={`GPA hệ ${scale}`} value={fmt(value)} unit={`/ ${scale}`}
            foot={official != null
                ? <Tooltip title="Web tính lại từ điểm từng môn đã lưu (môn rớt tính F như myBK); có thể lệch myBK chút ít do học lại, làm tròn.">
                    <Text type="secondary">myBK: {fmt(official)} <LuInfo style={{ verticalAlign: -2 }} /></Text>
                </Tooltip>
                : <Text type="secondary">Tính trên {data.gpa.graded_credits} TC có điểm</Text>} />
    );
};

/* ------------------------------------ Biểu đồ ------------------------------------ */

export const GradeSection = ({ data }: Data) => {
    if (!data.grades.some(g => g.courses > 0)) return null;
    return (
        <Card size="small" title="Phân bố điểm chữ" style={{ height: '100%' }}>
            <GradeColumn rows={data.grades} />
            {data.gpa.ungraded_courses > 0 && (
                <Text type="secondary" style={{ fontSize: 12 }}>
                    {data.gpa.ungraded_courses} môn đã học chưa có điểm, không tính vào GPA.
                </Text>
            )}
        </Card>
    );
};

export const TypeSection = ({ data }: Data) => {
    if (!data.by_type.length) return null;
    return (
        <Card size="small" title="Tín chỉ theo kiểu môn so với yêu cầu chương trình" style={{ height: '100%' }}>
            <TypeProgressBar rows={data.by_type} />
            <Tooltip title="Dựng trên đúng các khối của trang Môn học (tổng các thanh = tín chỉ tích lũy và tổng chương trình). Môn bắt buộc theo kiểu trong đề cương; mỗi khối tự chọn tính vào kiểu chiếm đa số trong khối; khối tự chọn tự do là thanh riêng; mỗi khối chỉ tính đủ mức yêu cầu.">
                <Text type="secondary" style={{ fontSize: 12 }}>
                    Yêu cầu theo kiểu môn do web suy ra từ chương trình <LuInfo style={{ verticalAlign: -2 }} />
                </Text>
            </Tooltip>
        </Card>
    );
};

export const SpecializationSection = ({ data }: Data) => {
    const { items, required } = data.specialization;
    if (!items.length) return null;
    const target = items.find(s => s.is_target);
    const leader = [...items].sort((a, b) => b.completed + b.in_progress - a.completed - a.in_progress)[0];
    const groupName = items.find(s => s.group_name)?.group_name;
    return (
        <Card size="small" title={`Chuyên ngành (${items.length})${groupName ? ` · ${groupName}` : ''}`}>
            <Space orientation="vertical" size={8} style={{ width: '100%' }}>
                <Space wrap size={[8, 4]}>
                    {required && <Tag color="processing">Ngành bắt buộc chọn chuyên ngành</Tag>}
                    {target
                        ? <Text>Mục tiêu của bạn: <Text strong>{target.name}</Text> · {target.completed + target.in_progress}
                            {target.required_credits ? `/${target.required_credits}` : ''} TC (tính cả môn đang học)</Text>
                        : <Text type="secondary">Chưa chọn chuyên ngành mục tiêu. <Link to="/profile">Chọn ở Hồ sơ</Link></Text>}
                </Space>
                {leader && !leader.is_target && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        Bạn đã học nhiều môn của <Text strong>{leader.name}</Text> nhất ({leader.taken.join(', ')}).
                    </Text>
                )}
                <SpecializationBar rows={items} />
            </Space>
        </Card>
    );
};

/**
 * Ngành có chuyên ngành nhưng chưa học môn nào của khối (thường năm 1–2): một dòng thay cho biểu đồ toàn thanh xám.
 * Chỉ dùng trong hai trang không chuyên ngành; tự ẩn khi ngành không chia chuyên ngành.
 */
export const SpecializationHint = ({ data }: Data) => {
    const { items, required } = data.specialization;
    if (!items.length) return null;
    const target = items.find(s => s.is_target);
    const groupName = items.find(s => s.group_name)?.group_name;
    return (
        <Alert
            type="info"
            showIcon
            title={`Ngành có ${items.length} chuyên ngành${required ? ' (bắt buộc chọn)' : ''}; bạn chưa học môn nào của khối chuyên ngành`}
            description={(
                <span>
                    {groupName ? `Khối ${groupName}. ` : ''}
                    {target ? <>Mục tiêu hiện tại: <Text strong>{target.name}</Text>. </> : 'Chưa chọn chuyên ngành mục tiêu. '}
                    Biểu đồ tiến độ chuyên ngành sẽ hiện khi bạn học môn đầu tiên của khối.{' '}
                    <Link to="/curriculum">Xem các chuyên ngành</Link>
                </span>
            )}
        />
    );
};

/* ------------------------------------ Mốc tốt nghiệp ------------------------------------ */

export const ThresholdSection = ({ data }: Data) => {
    if (!data.graduation_thresholds.length) return null;
    const earned = data.credits.completed;
    return (
        <Card size="small" title="Mốc tín chỉ để đăng ký học phần tốt nghiệp (QĐ 285)">
            <Row gutter={[24, 16]}>
                {data.graduation_thresholds.map(t => (
                    <Col xs={24} md={8} key={t.kind}>
                        <Space orientation="vertical" size={4} style={{ width: '100%' }}>
                            <Space wrap>
                                <Text strong>{t.label}</Text>
                                {t.met
                                    ? <Tag color="success" icon={<LuCircleCheck style={iconStyle} />}>Đã đủ</Tag>
                                    : <Tag>Còn thiếu {t.missing_credits} TC</Tag>}
                            </Space>
                            <Progress percent={Math.min(100, Math.round((earned / t.needed_credits) * 100))}
                                size="small" aria-label={`${t.label}: ${earned}/${t.needed_credits} TC`} />
                            <Text type="secondary" style={{ fontSize: 12 }}>
                                Cần {Math.round(t.ratio * 100)}% chương trình = {t.needed_credits} TC · {t.course_codes.join(', ')}
                            </Text>
                        </Space>
                    </Col>
                ))}
            </Row>
        </Card>
    );
};

/* ------------------------------------ Kỳ đang học ------------------------------------ */

export const WorkloadSection = ({ data }: Data) => {
    const { courses, hours } = data.workload;
    if (!courses.length) return null;
    const hourRows = (Object.keys(HOUR_LABEL) as (keyof typeof HOUR_LABEL)[])
        .map(key => ({ key, label: HOUR_LABEL[key], value: hours[key] }))
        .filter(row => row.value > 0);
    return (
        <Card size="small" title={`Kỳ đang học · ${semesterLabel(data.current_semester)}`}>
            <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
                {hourRows.length > 0 && <CategoryStackBar rows={hourRows} unit="tiết" title="Số tiết cả kỳ" />}
                <Table
                    size="small"
                    rowKey="code"
                    pagination={false}
                    scroll={{ x: 760 }}
                    dataSource={courses}
                    columns={[
                        { title: 'Môn', key: 'course', render: (_, c) => <CourseCell code={c.code} name={c.name} /> },
                        { title: 'TC', dataIndex: 'credits', width: 50, align: 'right' },
                        { title: 'Kiểu', dataIndex: 'course_type', width: 120, render: v => v ?? '—' },
                        {
                            title: 'Tiết LT / TN / tự học', key: 'hours', width: 150,
                            render: (_, c) => (c.hours ? `${c.hours.theory} / ${c.hours.lab} / ${c.hours.self_study}` : '—'),
                        },
                        {
                            title: 'Cách tính điểm', key: 'weights',
                            render: (_, c) => (c.weights
                                ? <Space size={[4, 4]} wrap>
                                    {Object.entries(c.weights).sort((a, b) => b[1] - a[1])
                                        .map(([k, v]) => <Tag key={k} style={{ marginInlineEnd: 0 }}>{weightLabel(k)} {v}%</Tag>)}
                                </Space>
                                : '—'),
                        },
                        {
                            title: 'Thi cuối kỳ', key: 'exam', width: 170,
                            render: (_, c) => (c.final_exam?.format
                                ? `${c.final_exam.format}${c.final_exam.minutes ? ` · ${c.final_exam.minutes} phút` : ''}`
                                : '—'),
                        },
                    ]}
                />
            </Space>
        </Card>
    );
};

/* ------------------------------------ Cần chú ý ------------------------------------ */

const BacklogCard = ({ data }: Data) => (
    <Card size="small" title={`Môn còn nợ so với kế hoạch giảng dạy (${data.backlog.length})`} style={{ height: '100%' }}>
        <Text type="secondary" style={{ fontSize: 12, display: 'block', marginBottom: 8 }}>
            Kỳ khuyến nghị của khoa đã qua mà chưa đạt và không đang học.
        </Text>
        <Table
            size="small"
            rowKey="code"
            pagination={data.backlog.length > 8 ? { pageSize: 8, size: 'small' } : false}
            dataSource={data.backlog}
            columns={[
                { title: 'Môn', key: 'course', render: (_, c) => <CourseCell code={c.code} name={c.name} /> },
                { title: 'TC', dataIndex: 'credits', width: 50, align: 'right' },
                { title: 'Kỳ khuyến nghị', dataIndex: 'semester', width: 120, render: (s: string) => `HK ${s}` },
                { title: 'Trạng thái', dataIndex: 'status', width: 110, render: (s: string) => <StatusTag status={s} /> },
            ]}
        />
    </Card>
);

/**
 * Môn còn nợ so với kế hoạch: chỉ vẽ khi có.
 * Không có môn nào (và đã chọn chương trình) thì một dòng báo tốt thay vì card trống.
 */
export const AttentionSection = ({ data }: Data) => {
    if (!data.backlog.length) {
        return data.curriculum
            ? <Alert type="success" showIcon title="Không có môn trễ kế hoạch giảng dạy." />
            : null;
    }
    return <BacklogCard data={data} />;
};
