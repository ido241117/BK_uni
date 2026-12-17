import { useState } from 'react';
import { Alert, Input, Space, Table, Tag, Typography } from 'antd';
import { getOutlineDiscrepancies } from '@/apis/curriculum';
import { useApiQuery } from '@/hooks';
import { COURSE_RELATION_TYPE_LABEL, type CourseRelationType, type OutlineRelationDiff } from '@/types';
import type { CurriculumTabProps } from '../types';

const { Text } = Typography;
const SEMESTER_PATTERN = /^[1-9][0-9][123]$/;

const typeLabel = (type: string | null) => (type ? COURSE_RELATION_TYPE_LABEL[type as CourseRelationType] ?? type : '—');

const diffList = (items: OutlineRelationDiff[], show: (item: OutlineRelationDiff) => string) => (items.length
    ? <Space size={[4, 4]} wrap>{items.map(item => <Tag key={item.related_course_code}>{show(item)}</Tag>)}</Space>
    : <Text type="secondary">—</Text>);

/** Chỉ đọc: so điều kiện môn (tiên quyết/học trước/…) của CTĐT với đề cương áp dụng cho một học kỳ. */
const OutlineDiscrepanciesTab = ({ curriculumId }: CurriculumTabProps) => {
    const [semester, setSemester] = useState('');
    const valid = semester === '' || SEMESTER_PATTERN.test(semester);
    const query = useApiQuery(['outline-discrepancies', curriculumId, semester],
        () => getOutlineDiscrepancies(curriculumId, semester || undefined), { enabled: valid });
    const report = query.data;

    return (
        <div className="stack">
            <Space wrap>
                <Input.Search
                    allowClear
                    placeholder="Học kỳ, vd 252 (trống = kỳ hiện tại)"
                    aria-label="Học kỳ đối chiếu"
                    maxLength={3}
                    style={{ width: 300 }}
                    status={valid ? undefined : 'error'}
                    onSearch={value => setSemester(value.trim())}
                />
                {report && (
                    <Text type="secondary">
                        {`Học kỳ ${report.semester}: ${report.summary.courses} môn, ${report.summary.with_outline} môn có đề cương, `
                            + `${report.summary.matching} khớp, ${report.summary.different} lệch.`}
                    </Text>
                )}
            </Space>
            {!valid && <Alert type="error" showIcon title="Mã học kỳ gồm 3 chữ số, vd 251, 252, 253." />}
            {query.isError && <Alert type="error" showIcon title={query.error.message} />}
            <Table
                rowKey="course_code"
                size="small"
                loading={query.isFetching}
                dataSource={report?.items ?? []}
                pagination={{ pageSize: 20 }}
                locale={{ emptyText: report ? 'Điều kiện môn của CTĐT khớp với đề cương.' : 'Chưa có dữ liệu' }}
                columns={[
                    {
                        title: 'Môn',
                        width: 150,
                        render: (_v, row) => (
                            <Space orientation="vertical" size={0}>
                                <Text strong>{row.course_code}</Text>
                                <Text type="secondary">{'Đề cương ' + row.outline.version}</Text>
                            </Space>
                        ),
                    },
                    { title: 'Chỉ có trong đề cương', render: (_v, row) => diffList(row.only_in_outline, item => `${item.related_course_code} · ${typeLabel(item.outline_type)}`) },
                    { title: 'Chỉ có trong CTĐT', render: (_v, row) => diffList(row.only_in_curriculum, item => `${item.related_course_code} · ${typeLabel(item.curriculum_type)}`) },
                    {
                        title: 'Khác loại (đề cương → CTĐT)',
                        render: (_v, row) => diffList(row.type_mismatch,
                            item => `${item.related_course_code} · ${typeLabel(item.outline_type)} → ${typeLabel(item.curriculum_type)}`),
                    },
                ]}
            />
            <Text type="secondary">Sửa quan hệ ở tab Quan hệ môn nếu CTĐT cần theo đề cương.</Text>
        </div>
    );
};

export default OutlineDiscrepanciesTab;
