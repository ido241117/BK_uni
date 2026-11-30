import { useMemo, useState, type ReactNode } from 'react';
import {
    Alert, Card, Descriptions, Empty, Segmented, Select, Space, Spin, Table, Tabs, Tag, Tooltip, Typography,
    type TableColumnsType, type TabsProps,
} from 'antd';
import { getCourseOutline } from '@/apis/outline';
import { useApiQuery } from '@/hooks';
import {
    COURSE_RELATION_TYPE_LABEL,
    type CourseOutlineByCode,
    type CourseOutlineDetail,
    type CourseRelationType,
    type OutlineComponents,
    type OutlineContent,
    type OutlineExam,
    type OutlineOutcome,
} from '@/types';
import { currentSemester } from '@/utils/semester';
import { CategoryStackBar, DonutChart } from '../charts';
import { ChainGraph, type ChainEdge } from './ChainGraph';
import {
    COMPONENT_LABEL,
    COMPONENT_ORDER,
    FRAMEWORK_LABEL,
    KNOWLEDGE_BLOCK_LABEL,
    pickRichText,
    pickText,
    type OutlineLang,
} from './outline-labels';
import { OutlineText } from './OutlineText';
import { RichText } from './RichText';
import { stripLeadingBullet } from './outline-blocks';

const { Text, Title } = Typography;

/** Điều kiện của môn này theo chương trình đào tạo của sinh viên (để đặt cạnh điều kiện trong đề cương). */
export interface CurriculumRelationView {
    related_course_code: string;
    type: CourseRelationType;
}

/** Mọi quan hệ môn của chương trình (mã viết hoa): `course` cần `requires`. Dùng để vẽ chuỗi nhiều bậc. */
export interface RelationGraph {
    edges: { course: string; requires: string; type: CourseRelationType }[];
    /** Mã môn → tên, để ghi cạnh mã trong cây. */
    names: Record<string, string>;
}

interface CourseOutlineSectionProps {
    data: CourseOutlineByCode;
    /** `undefined`: không xét chương trình (không phải sinh viên hoặc chưa chọn chương trình). */
    curriculumRelations?: CurriculumRelationView[];
    /** Đồ thị quan hệ của cả chương trình; `undefined` thì tab Điều kiện môn chỉ hiện một bậc theo đề cương. */
    relationGraph?: RelationGraph;
    curriculumCode?: string;
    /** Nội dung tab "Học kỳ đã mở" (lấy từ dữ liệu mở lớp của hệ thống); bỏ trống thì không có tab. */
    openedSemesters?: ReactNode;
    /** Tab thêm vào đầu dãy tab (ví dụ "Các môn thể chất" ở PE1003/PE1005). */
    extraTabs?: NonNullable<TabsProps['items']>;
}


const TextBlock = ({ title, text }: { title: string; text: string | null }) => (text ? (
    <div className="outline-block">
        <Title level={5} className="outline-block-title">{title}</Title>
        <OutlineText text={text} />
    </div>
) : null);

const componentRows = (components: OutlineComponents) => COMPONENT_ORDER
    .filter(key => (components[key] ?? 0) > 0)
    .map(key => ({ key, label: COMPONENT_LABEL[key], value: components[key]! }));

const examText = (exam: OutlineExam | null, lang: OutlineLang) => {
    if (!exam) return null;
    const format = pickText(exam.format?.name, lang) ?? exam.format?.code;
    return [format, exam.duration_minutes ? `${exam.duration_minutes} phút` : null].filter(Boolean).join(' · ') || null;
};

/* ------------------------------------ Tab: khối lượng & đánh giá ------------------------------------ */

const WorkloadTab = ({ content, lang }: { content: OutlineContent; lang: OutlineLang }) => {
    const weights = componentRows(content.assessment.weights);
    const hours = componentRows(content.hours.breakdown);
    const credits = componentRows(content.credit_breakdown);
    const exams = [
        { key: 'midterm', label: 'Kiểm tra giữa kỳ', text: examText(content.assessment.midterm, lang) },
        { key: 'final', label: 'Thi cuối kỳ', text: examText(content.assessment.final_exam, lang) },
        { key: 'other', label: 'Hình thức khác', text: examText(content.assessment.other, lang) },
    ].filter(item => item.text);

    return (
        <div className="analysis-grid">
            <Card size="small" title="Cách tính điểm">
                {weights.length ? <DonutChart rows={weights} centerCaption="tổng điểm" /> : <Text type="secondary">Đề cương không ghi tỷ lệ đánh giá.</Text>}
                {exams.length > 0 && (
                    <Descriptions column={1} size="small" style={{ marginTop: 16 }}>
                        {exams.map(item => <Descriptions.Item key={item.key} label={item.label}>{item.text}</Descriptions.Item>)}
                    </Descriptions>
                )}
            </Card>
            <Card size="small" title="Khối lượng học tập">
                <Space wrap size={[16, 8]} style={{ marginBottom: 12 }}>
                    {content.hours.total_periods && <Text>Tổng <Text strong>{content.hours.total_periods}</Text> tiết</Text>}
                    {content.hours.total_study_hours && <Text>≈ <Text strong>{content.hours.total_study_hours}</Text> giờ học tập</Text>}
                    {content.credits_ects && <Text type="secondary">{content.credits_ects} ECTS</Text>}
                </Space>
                {hours.length > 0 && <CategoryStackBar rows={hours} unit="tiết" title="Số tiết" />}
                {credits.length > 0 && (
                    <div style={{ marginTop: 12 }}>
                        <Text type="secondary" style={{ fontSize: 12 }}>Phân bổ tín chỉ: </Text>
                        <Space wrap size={[4, 4]}>
                            {credits.map(row => <Tag key={row.key}>{row.label} {row.value} TC</Tag>)}
                        </Space>
                    </div>
                )}
                {content.teaching_methods.length > 0 && (
                    <div style={{ marginTop: 12 }}>
                        <Text type="secondary" style={{ fontSize: 12 }}>Phương pháp giảng dạy: </Text>
                        <Space wrap size={[4, 4]}>
                            {content.teaching_methods.map(method => <Tag key={method.code ?? pickText(method.name, lang)}>{pickText(method.name, lang)}</Tag>)}
                        </Space>
                    </div>
                )}
            </Card>
        </div>
    );
};

/* ------------------------------------ Tab: nội dung từng buổi ------------------------------------ */

const SessionsTab = ({ content, lang }: { content: OutlineContent; lang: OutlineLang }) => {
    const outcomes = useMemo(() => new Map(content.learning_outcomes.map(item => [item.key, item])), [content]);
    const activities = useMemo(() => new Map(content.assessment_activities.map(item => [item.code, item])), [content]);
    if (!content.sessions.length) return <Empty description="Đề cương không có nội dung chi tiết." />;

    return (
        <div className="outline-sessions">
            {content.sessions.map(session => {
                const outcomeKeys = [...new Set(session.items.map(item => item.outcome_key).filter((key): key is string => Boolean(key)))];
                const activityCodes = [...new Set(session.items.flatMap(item => item.assessment_codes))];
                const studentWork = [...new Set(session.items.map(item => pickText(item.student_activity, lang)).filter(Boolean))];
                return (
                    <div key={`${session.order}-${session.label}`} className="outline-session">
                        <div className="outline-session-label"><Tag color="blue">{session.label ? `Buổi ${session.label}` : `#${session.order}`}</Tag></div>
                        <div className="outline-session-body">
                            <OutlineText text={pickRichText(session.content, lang) ?? '—'} firstLineTitle />
                            {studentWork.length > 0 && (
                                <div className="outline-session-meta">
                                    <Text type="secondary">Sinh viên: </Text>{studentWork.join(' · ')}
                                </div>
                            )}
                            {(outcomeKeys.length > 0 || activityCodes.length > 0) && (
                                <Space wrap size={[4, 4]} style={{ marginTop: 6 }}>
                                    {outcomeKeys.map(key => (
                                        <Tooltip key={key} title={pickText(outcomes.get(key)?.name, lang)}>
                                            <Tag color="geekblue">{outcomes.get(key)?.code ?? key}</Tag>
                                        </Tooltip>
                                    ))}
                                    {activityCodes.map(code => (
                                        <Tooltip key={code} title={pickText(activities.get(code)?.name, lang)}>
                                            <Tag color="gold">{code}</Tag>
                                        </Tooltip>
                                    ))}
                                </Space>
                            )}
                        </div>
                    </div>
                );
            })}
            <Text type="secondary" style={{ fontSize: 12 }}>Thẻ xanh: chuẩn đầu ra đạt được trong buổi · thẻ vàng: hoạt động đánh giá. Rê chuột để xem nội dung.</Text>
        </div>
    );
};

/* ------------------------------------ Tab: chuẩn đầu ra ------------------------------------ */

const OutcomesTab = ({ content, lang }: { content: OutlineContent; lang: OutlineLang }) => {
    const frameworks = [...new Set(content.learning_outcomes.map(item => item.framework))];
    const [framework, setFramework] = useState(frameworks.includes('LO') ? 'LO' : frameworks[0]);
    const activities = useMemo(() => new Map(content.assessment_activities.map(item => [item.code, item])), [content]);
    const assessedBy = useMemo(
        () => new Map(content.outcome_assessments.map(item => [item.outcome_key, item.activity_codes])),
        [content],
    );
    if (!content.learning_outcomes.length) return <Empty description="Đề cương không có chuẩn đầu ra." />;
    const active = frameworks.includes(framework) ? framework : frameworks[0];
    const rows = content.learning_outcomes.filter(item => item.framework === active);
    // Cấp cao nhất trong khung đang xem (L.O.1) in đậm; mục con (L.O.1.1...) thụt mã theo cấp.
    const top = Math.min(...rows.map(item => item.level));
    const columns: TableColumnsType<OutlineOutcome> = [
        {
            title: 'Mã',
            dataIndex: 'code',
            width: 110,
            render: (code: string, outcome) => (
                <span className="outline-outcome-code" style={{ paddingLeft: (outcome.level - top) * 14 }}>{code}</span>
            ),
        },
        {
            title: 'Chuẩn đầu ra',
            key: 'name',
            render: (_, outcome) => (
                <>
                    <RichText text={stripLeadingBullet(pickRichText(outcome.name, lang) ?? '')} />
                    {outcome.note && <div className="hint">{outcome.note}</div>}
                </>
            ),
        },
        {
            title: 'Đánh giá bằng',
            key: 'activities',
            width: 180,
            render: (_, outcome) => (
                <Space wrap size={[4, 4]}>
                    {(assessedBy.get(outcome.key) ?? []).map(code => (
                        <Tooltip key={code} title={pickText(activities.get(code)?.name, lang)}>
                            <Tag color="gold">{code}</Tag>
                        </Tooltip>
                    ))}
                </Space>
            ),
        },
    ];

    return (
        <div className="stack">
            {frameworks.length > 1 && (
                <Segmented
                    value={active}
                    onChange={value => setFramework(String(value))}
                    options={frameworks.map(item => ({ value: item, label: FRAMEWORK_LABEL[item] ?? item }))}
                />
            )}
            <Table<OutlineOutcome>
                className="outline-outcome-table"
                size="small"
                bordered
                pagination={false}
                rowKey="key"
                dataSource={rows}
                columns={columns}
                rowClassName={outcome => (outcome.level <= top ? 'is-head' : 'is-child')}
                scroll={{ x: 560 }}
            />
            {content.assessment_activities.length > 0 && (
                <Card size="small" title="Hoạt động đánh giá">
                    <div className="outline-outcomes">
                        {content.assessment_activities.map(activity => (
                            <div key={activity.code} className={`outline-outcome level-${Math.min(activity.level, 3)}`}>
                                <Text strong className="outline-outcome-code">{activity.code}</Text>
                                <div>
                                    <div>
                                        <RichText text={pickRichText(activity.name, lang) ?? ''} />
                                        {activity.category && <Tag style={{ marginLeft: 8 }}>{pickText(activity.category.name, lang)}</Tag>}
                                    </div>
                                    {pickText(activity.description, lang) && pickText(activity.description, lang) !== pickText(activity.name, lang) && (
                                        <div className="hint"><RichText text={pickRichText(activity.description, lang) ?? ''} /></div>
                                    )}
                                </div>
                            </div>
                        ))}
                    </div>
                </Card>
            )}
        </div>
    );
};

/* ------------------------------------ Tab: điều kiện môn ------------------------------------ */

/**
 * Tab Điều kiện môn (30/11, người duyệt): sơ đồ card nối trái → phải, cả chuỗi nhiều bậc.
 * - Có chương trình (sinh viên): đồ thị `course_relations` của cả chương trình. Điều kiện bậc kề khác đề cương
 *   có dấu cảnh báo; điều kiện chỉ có trong đề cương vẫn vẽ (đường đứt).
 * - Không có chương trình: chỉ đề cương của chính môn này → một bậc.
 */
const PrerequisitesTab = ({ outline, curriculumRelations, relationGraph, curriculumCode }: {
    outline: CourseOutlineDetail;
    curriculumRelations?: CurriculumRelationView[];
    relationGraph?: RelationGraph;
    curriculumCode?: string;
}) => {
    const root = outline.course_code.toUpperCase();

    const { edges, notes, different } = useMemo(() => {
        const fromOutline = new Map(outline.prerequisites.map(item => [item.related_course_code.toUpperCase(), item]));
        const outlineLabel = (item: { type: CourseRelationType | null; type_raw?: string | null }) => (
            item.type ? COURSE_RELATION_TYPE_LABEL[item.type] : item.type_raw ?? '?');

        if (!relationGraph) {
            const edges: ChainEdge[] = [...fromOutline.entries()]
                .filter(([, item]) => item.type)
                .map(([code, item]) => ({ course: root, requires: code, type: item.type! }));
            return { edges, notes: {} as Record<string, string>, different: 0 };
        }

        const edges: ChainEdge[] = [...relationGraph.edges];
        const notes: Record<string, string> = {};
        let different = 0;
        const direct = new Map((curriculumRelations ?? []).map(item => [item.related_course_code, item.type]));
        // Bậc kề theo chương trình mà đề cương ghi khác / không ghi.
        direct.forEach((type, code) => {
            const item = fromOutline.get(code);
            if ((item?.type ?? null) === type) return;
            different += 1;
            notes[code] = item ? `Đề cương ghi: ${outlineLabel(item)}` : 'Đề cương không ghi điều kiện này';
        });
        // Điều kiện chỉ có trong đề cương: vẫn vẽ, đường đứt.
        fromOutline.forEach((item, code) => {
            if (direct.has(code)) return;
            different += 1;
            notes[code] = `Chỉ có trong đề cương (${outlineLabel(item)}), chương trình ${curriculumCode ?? ''} không ghi`;
            if (item.type) edges.push({ course: root, requires: code, type: item.type, outlineOnly: true });
        });
        return { edges, notes, different };
    }, [outline, relationGraph, curriculumRelations, curriculumCode, root]);

    const touchesRoot = edges.some(edge => edge.course === root || edge.requires === root);
    if (!touchesRoot) {
        return <Empty description="Đề cương và chương trình đều không ghi điều kiện cho môn này." />;
    }

    return (
        <div className="stack">
            {relationGraph
                ? (different > 0
                    ? <Alert type="warning" showIcon title={`${different} điều kiện bậc kề khác nhau giữa đề cương và chương trình ${curriculumCode ?? ''}`} description="Sơ đồ vẽ theo chương trình đào tạo; card có dấu cảnh báo cho biết đề cương ghi khác (rê chuột để xem)." />
                    : <Alert type="success" showIcon title="Điều kiện trong đề cương khớp với chương trình đào tạo của bạn." />)
                : <Alert type="info" showIcon title="Chỉ hiện một bậc theo đề cương" description="Chọn chương trình đào tạo ở Hồ sơ để xem cả chuỗi điều kiện và các môn mà môn này mở khóa." />}
            <ChainGraph root={root} edges={edges} names={relationGraph?.names ?? {}} notes={notes} />
        </div>
    );
};


/* ------------------------------------ Khung chính ------------------------------------ */

const sortVersions = (data: CourseOutlineByCode) => [...data.versions].sort((a, b) => (
    (b.applies_from ?? '').localeCompare(a.applies_from ?? '')
    || b.version.localeCompare(a.version, 'en', { numeric: true })
));

export const CourseOutlineSection = ({
    data, curriculumRelations, relationGraph, curriculumCode, openedSemesters, extraTabs = [],
}: CourseOutlineSectionProps) => {
    const versions = useMemo(() => sortVersions(data), [data]);
    const defaultId = data.selected?.id ?? versions[0]?.id;
    const [versionId, setVersionId] = useState(defaultId);
    const [lang, setLang] = useState<OutlineLang>('vi');
    const current = currentSemester();

    const otherQuery = useApiQuery(
        ['course-outline', versionId],
        () => getCourseOutline(versionId!),
        { enabled: Boolean(versionId) && versionId !== data.selected?.id },
    );
    const outline = versionId === data.selected?.id ? data.selected : otherQuery.data ?? null;
    // Bản có định dạng nếu có; database chưa có cột / đề cương không định dạng thì dùng chữ thuần.
    const content = outline?.content_rich ?? outline?.content;

    const versionLabel = (version: typeof versions[number]): ReactNode => (
        <span>
            v{version.version} · {version.applies_from ? `áp dụng từ HK ${version.applies_from}` : 'không rõ học kỳ'}
            {version.id === data.selected?.id && <Tag color="green" style={{ marginLeft: 6 }}>Đang áp dụng</Tag>}
            {version.applies_from && version.applies_from > current && <Tag color="purple" style={{ marginLeft: 6 }}>Sắp áp dụng</Tag>}
        </span>
    );

    return (
        <Card
            title="Đề cương môn học"
            extra={(
                <Space wrap>
                    <Segmented<OutlineLang> size="small" value={lang} onChange={setLang} options={[{ value: 'vi', label: 'Tiếng Việt' }, { value: 'en', label: 'English' }]} />
                    <Select
                        size="small"
                        style={{ minWidth: 260 }}
                        value={versionId}
                        onChange={setVersionId}
                        options={versions.map(version => ({ value: version.id, label: versionLabel(version) }))}
                        aria-label="Phiên bản đề cương"
                    />
                </Space>
            )}
        >
            {!data.selected && (
                <Alert style={{ marginBottom: 16 }} type="info" showIcon title={`Chưa có đề cương áp dụng cho HK ${data.semester}; đang hiển thị bản mới nhất.`} />
            )}
            {!content ? (
                otherQuery.isError ? <Alert type="error" showIcon title="Không tải được phiên bản đề cương này." /> : <Spin />
            ) : (
                <>
                    <div className="outline-facts">
                        {content.name?.en && <div className="outline-facts-en">{content.name.en}</div>}
                        <div className="outline-facts-tags">
                            {[
                                { label: 'Bậc', value: pickText(content.level?.name, lang), color: 'blue' },
                                { label: 'Loại môn', value: pickText(content.course_type?.name, lang) ?? content.course_type?.code ?? null, color: 'geekblue' },
                                ...content.knowledge_blocks.map(block => ({ label: 'Khối', value: KNOWLEDGE_BLOCK_LABEL[block] ?? block, color: 'purple' })),
                            ].filter(item => item.value).map(item => (
                                <Tag key={`${item.label}-${item.value}`} color={item.color} className="outline-facts-tag">
                                    <span className="outline-facts-tag-label">{item.label}</span>{item.value}
                                </Tag>
                            ))}
                        </div>
                        <dl className="outline-facts-grid">
                            <div>
                                <dt>Khoa</dt>
                                <dd>{pickText(content.faculty?.name, lang) ?? '—'}</dd>
                            </div>
                            <div>
                                <dt>Bộ môn</dt>
                                <dd>{pickText(content.department?.name, lang) ?? '—'}</dd>
                            </div>
                            {content.programs.length > 0 && (
                                <div className="is-wide">
                                    <dt>Ngành áp dụng</dt>
                                    <dd>
                                        <Space wrap size={[4, 4]}>
                                            {content.programs.slice(0, 8).map(program => (
                                                <Tag key={program.code ?? pickText(program.name, lang)}>{pickText(program.name, lang)}</Tag>
                                            ))}
                                            {content.programs.length > 8 && <Text type="secondary">+{content.programs.length - 8} ngành</Text>}
                                        </Space>
                                    </dd>
                                </div>
                            )}
                        </dl>
                        <div className="outline-facts-source">
                            Nguồn: Đề cương môn học myBK{outline?.source_code ? ` (${outline.source_code})` : ''}
                            {outline?.source_updated_at ? ` · cập nhật ${new Date(outline.source_updated_at).toLocaleDateString('vi-VN')}` : ''}
                        </div>
                    </div>

                    <Tabs
                        style={{ marginTop: 12 }}
                        items={[
                            ...extraTabs,
                            {
                                key: 'intro',
                                label: 'Giới thiệu',
                                children: (
                                    <div className="stack">
                                        <TextBlock title="Mục tiêu môn học" text={pickRichText(content.objectives, lang)} />
                                        <TextBlock title="Nội dung tóm tắt" text={pickRichText(content.summary, lang)} />
                                        <TextBlock title="Hướng dẫn cách học" text={pickRichText(content.study_guide, lang)} />
                                        <TextBlock title="Tài liệu học tập" text={pickRichText(content.references, lang)} />
                                        <TextBlock title="Ghi chú" text={pickRichText(content.notes, lang)} />
                                    </div>
                                ),
                            },
                            { key: 'workload', label: 'Khối lượng & đánh giá', children: <WorkloadTab content={content} lang={lang} /> },
                            { key: 'sessions', label: `Nội dung (${content.sessions.length})`, children: <SessionsTab content={content} lang={lang} /> },
                            {
                                key: 'outcomes',
                                label: 'Chuẩn đầu ra',
                                // key theo phiên bản để Segmented hệ chuẩn đầu ra về mặc định khi đổi bản.
                                children: <OutcomesTab key={outline!.id} content={content} lang={lang} />,
                            },
                            {
                                key: 'prerequisites',
                                // Số điều kiện bậc kề (gộp đề cương + chương trình), không tính cả chuỗi.
                                label: `Điều kiện môn (${new Set([
                                    ...outline!.prerequisites.map(item => item.related_course_code.toUpperCase()),
                                    ...(curriculumRelations ?? []).map(item => item.related_course_code),
                                ]).size})`,
                                children: (
                                    <PrerequisitesTab
                                        outline={outline!}
                                        curriculumRelations={curriculumRelations}
                                        relationGraph={relationGraph}
                                        curriculumCode={curriculumCode}
                                    />
                                ),
                            },
                            ...(openedSemesters ? [{ key: 'opened', label: 'Học kỳ đã mở', children: openedSemesters }] : []),
                        ]}
                    />
                </>
            )}
        </Card>
    );
};

export default CourseOutlineSection;
