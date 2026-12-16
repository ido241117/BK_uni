import { useMemo, useState } from 'react';
import { Alert, Button, Card, Checkbox, Col, Collapse, Empty, Row, Segmented, Select, Space, Switch, Tag, Tooltip, Typography } from 'antd';
import { LuExternalLink, LuInfo } from 'react-icons/lu';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { ISolidBtn, PageHeader, TablePageSkeleton } from '@/components';
import { getCurriculum, listAllCurricula, listCourseGroups, listCourseRelations, listCurriculumCourses } from '@/apis/curriculum';
import { getMyProfile, listMyCourses } from '@/apis/student';
import { useApiQuery } from '@/hooks';
import { COURSE_RELATION_TYPE_LABEL, type CourseRelationType } from '@/types';
import SkillTreeCanvas from './SkillTreeCanvas';
import {
    AUTO_MAX_CROSSINGS, autoRelationTypes, buildGraph, countCrossings, layoutTree, STATE_LABEL, TYPE_ORDER, withoutRedundant,
    type TreeState, type TreeStatus,
} from './skill-tree';

const { Text } = Typography;

/**
 * Trang Cây môn học: toàn bộ điều kiện môn của chương trình sinh viên chọn ở Hồ sơ, dạng cây kỹ năng.
 * Chỉ đọc API sẵn có (chương trình, môn, khối, quan hệ, trạng thái môn của tài khoản); không ghi gì.
 * Logic dựng và xếp ở `skill-tree.ts`; vẽ ở `SkillTreeCanvas.tsx`.
 */

const STATE_ORDER: TreeState[] = ['completed', 'in-progress', 'failed', 'available', 'locked'];

const SkillTreePage = () => {
    const navigate = useNavigate();
    const profileQuery = useApiQuery(['my-profile'], getMyProfile);
    const ownCurriculumId = profileQuery.data?.curriculum_id ?? undefined;
    // Xem chương trình khác chỉ để tham khảo (không đổi Hồ sơ); lưu trên URL để mở nhiều tab so sánh.
    const [params, setParams] = useSearchParams();
    const viewId = params.get('curriculum') ?? undefined;
    const curriculumId = viewId ?? ownCurriculumId;
    const isOwn = !viewId || viewId === ownCurriculumId;
    // Mặc định xếp theo bậc (chuỗi điều kiện); theo kỳ khuyến nghị chỉ khi chọn (?layout=semester), để kỳ gợi ý
    // của trang Gợi ý học phần nổi bật hơn. Link cũ ?layout=chain vẫn ra chuỗi.
    const pinSemester = params.get('layout') === 'semester';
    const setParam = (key: string, value: string | null) => setParams(prev => {
        const next = new URLSearchParams(prev);
        if (value === null) next.delete(key); else next.set(key, value);
        return next;
    }, { replace: true });
    const curriculaQuery = useApiQuery(['curricula', 'all'], () => listAllCurricula(), { staleTime: 10 * 60_000 });
    const enabled = { enabled: Boolean(curriculumId) };
    const curriculumQuery = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId!), enabled);
    const coursesQuery = useApiQuery(['curriculum', curriculumId, 'courses'], () => listCurriculumCourses(curriculumId!), enabled);
    const groupsQuery = useApiQuery(['curriculum-groups', curriculumId], () => listCourseGroups(curriculumId!), enabled);
    const relationsQuery = useApiQuery(['curriculum', curriculumId, 'relations'], () => listCourseRelations(curriculumId!), enabled);
    const statusesQuery = useApiQuery(['student-courses'], listMyCourses);

    /** Loại quan hệ người dùng tự tick, gắn với chương trình đang xem; đổi chương trình thì quay về tự chọn. */
    const [manual, setManual] = useState<{ curriculumId: string; types: CourseRelationType[] } | null>(null);
    const [hideRedundant, setHideRedundant] = useState(true);
    const [selected, setSelected] = useState<string | null>(null);

    const graph = useMemo(() => {
        if (!coursesQuery.data || !groupsQuery.data || !relationsQuery.data) return null;
        const statuses = new Map<string, TreeStatus>((statusesQuery.data ?? []).map(s => [s.course_id, s.status]));
        return buildGraph({ courses: coursesQuery.data, groups: groupsQuery.data, relations: relationsQuery.data, statuses });
    }, [coursesQuery.data, groupsQuery.data, relationsQuery.data, statusesQuery.data]);

    // Giữ điều kiện GDTC trong chi tiết môn, nhưng bỏ các mũi tên nội bộ GDTC khỏi sơ đồ.
    const diagramEdges = useMemo(() => (graph?.edges ?? []).filter(e =>
        !(e.from.toUpperCase().startsWith('PE') && e.to.toUpperCase().startsWith('PE')),
    ), [graph]);
    /** Tự chọn theo độ dày: nhiều loại nhất mà cây vẫn ≤ AUTO_MAX_CROSSINGS chỗ cắt (xem `autoRelationTypes`). */
    const auto = useMemo(() => (graph ? autoRelationTypes(graph.nodes, diagramEdges) : null), [graph, diagramEdges]);
    const isAuto = !manual || manual.curriculumId !== curriculumId;
    const types = useMemo(
        () => (isAuto ? auto?.types ?? [] : manual!.types),
        [isAuto, auto, manual],
    );

    const layout = useMemo(() => {
        if (!graph) return null;
        const shown = diagramEdges.filter(e => types.includes(e.type));
        return layoutTree(graph.nodes, hideRedundant ? withoutRedundant(shown) : shown, { pinSemester });
    }, [graph, diagramEdges, types, hideRedundant, pinSemester]);

    const header = (
        <PageHeader
            title="Cây môn học"
            subtitle={curriculumQuery.data
                ? `${curriculumQuery.data.source_code ?? curriculumQuery.data.code} · ${curriculumQuery.data.name}`
                : 'Toàn bộ điều kiện môn của chương trình đào tạo, xếp theo kỳ khuyến nghị.'}
        />
    );

    const picker = (
        <Space size={6} wrap>
            <Text type="secondary">Xem chương trình:</Text>
            <Select
                showSearch
                style={{ width: 360, maxWidth: '100%' }}
                placeholder="Chọn chương trình"
                loading={curriculaQuery.isLoading}
                value={curriculumId}
                optionFilterProp="label"
                onChange={(id: string) => { setParam('curriculum', id === ownCurriculumId ? null : id); setSelected(null); }}
                options={(curriculaQuery.data ?? []).map(c => ({
                    value: c.id,
                    label: `${c.source_code ?? c.code} · ${c.name}${c.id === ownCurriculumId ? ' (của bạn)' : ''}`,
                }))}
            />
        </Space>
    );

    if (profileQuery.isLoading) return <TablePageSkeleton rows={6} />;
    if (!curriculumId) {
        return (
            <section>
                {header}
                <Alert type="info" showIcon title="Chưa chọn chương trình đào tạo"
                    description="Chọn chương trình ở Hồ sơ để xem cây môn học, hoặc chọn một chương trình bên dưới để xem tham khảo."
                    action={<Link to="/profile"><ISolidBtn size="small">Chọn ở Hồ sơ</ISolidBtn></Link>} />
                <Card size="small" style={{ marginTop: 16 }}>{picker}</Card>
            </section>
        );
    }
    const failed = [curriculumQuery, coursesQuery, groupsQuery, relationsQuery].some(q => q.isError);
    if (failed) {
        return <section>{header}<Alert type="error" showIcon title="Không tải được chương trình" description="Vui lòng tải lại trang." /></section>;
    }
    if (!graph || !layout) return <section>{header}<TablePageSkeleton rows={6} /></section>;

    const node = selected ? graph.nodes.find(n => n.code === selected) : null;
    const requires = node ? graph.edges.filter(e => e.to === node.code) : [];
    const unlocks = node ? graph.edges.filter(e => e.from === node.code) : [];
    const [nameVi, ...nameEn] = node?.name.split(' / ') ?? [];
    const relationSections = [
        { label: 'Cần học trước', edges: requires, endpoint: 'from' },
        { label: 'Mở khóa', edges: unlocks, endpoint: 'to' },
    ] as const;
    const nameOf = new Map(graph.nodes.map(n => [n.code, n.name]));
    const counts = STATE_ORDER.map(s => [s, layout.nodes.filter(n => n.state === s).length] as const);
    const isolatedByBlock = [...layout.isolated.reduce((map, n) => map.set(n.block, [...(map.get(n.block) ?? []), n]), new Map<string, typeof layout.isolated>())]
        .sort((a, b) => (a[0] === 'Bắt buộc' ? -1 : b[0] === 'Bắt buộc' ? 1 : a[0].localeCompare(b[0])));

    return (
        <section>
            {header}
            <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
                {!isOwn && (
                    <Alert type="info" showIcon title="Đang xem chương trình khác chương trình trong Hồ sơ"
                        description="Chỉ để tham khảo, không đổi Hồ sơ. Trạng thái môn trên cây vẫn là của bạn (theo môn đã học)."
                        action={ownCurriculumId
                            ? <Button size="small" onClick={() => { setParam('curriculum', null); setSelected(null); }}>Về chương trình của bạn</Button>
                            : undefined} />
                )}
                <Card size="small">
                    <Space wrap size={[24, 8]} align="center" style={{ marginBottom: 12 }}>
                        {picker}
                        <Space size={6} wrap>
                            <Text type="secondary">Xếp theo:</Text>
                            <Segmented
                                size="small"
                                value={pinSemester ? 'semester' : 'chain'}
                                onChange={v => setParam('layout', v === 'semester' ? 'semester' : null)}
                                options={[
                                    { value: 'chain', label: 'Chuỗi điều kiện' },
                                    { value: 'semester', label: 'Kỳ khuyến nghị' },
                                ]}
                            />
                        </Space>
                    </Space>
                    <Space wrap size={[24, 8]} align="center">
                        <Space size={4} wrap>
                            <Text type="secondary">Quan hệ:</Text>
                            <Checkbox.Group
                                value={types}
                                onChange={v => { setManual({ curriculumId: curriculumId!, types: v as CourseRelationType[] }); setSelected(null); }}
                                options={TYPE_ORDER.map(t => ({
                                    value: t,
                                    label: (
                                        <span className="chain-legend-item">
                                            <svg width="22" height="10" aria-hidden><line x1="0" y1="5" x2="22" y2="5" className={`chain-edge is-${t}`} /></svg>
                                            {COURSE_RELATION_TYPE_LABEL[t]} ({diagramEdges.filter(e => e.type === t).length})
                                        </span>
                                    ),
                                }))}
                            />
                        </Space>
                        <Space size={6}>
                            <Switch size="small" checked={hideRedundant} onChange={setHideRedundant} />
                            <Tooltip title="Có chuỗi A → B → C thì ẩn cạnh tắt A → C (mọi loại quan hệ) để cây chỉ vẽ chuỗi. Bấm vào môn vẫn thấy đủ điều kiện.">
                                <Text>Ẩn cạnh thừa <LuInfo style={{ verticalAlign: -2 }} /></Text>
                            </Tooltip>
                        </Space>
                        <Space size={[6, 4]} wrap>
                            {counts.map(([s, n]) => <span key={s} className={`tree-legend is-${s}`}>{STATE_LABEL[s]} {n}</span>)}
                        </Space>
                    </Space>
                    {auto && (
                        <div style={{ marginTop: 8 }}>
                            {isAuto ? (
                                <Text type="secondary" style={{ fontSize: 12 }}>
                                    {auto.step === 0
                                        ? `Tự bật đủ các loại quan hệ: chương trình thưa (bật hết chỉ ${auto.crossings[0]} chỗ cắt).`
                                        : `Tự tắt ${TYPE_ORDER.filter(t => !auto.types.includes(t)).map(t => COURSE_RELATION_TYPE_LABEL[t].toLowerCase()).join(', ')} vì chương trình dày: bật hết sẽ có ${auto.crossings[0]} chỗ cắt (ngưỡng ${AUTO_MAX_CROSSINGS}). Tick thêm nếu cần.`}
                                </Text>
                            ) : (
                                <Space size={8} wrap>
                                    <Text type="secondary" style={{ fontSize: 12 }}>Bạn đang tự chọn loại quan hệ.</Text>
                                    <Button size="small" type="link" style={{ padding: 0 }} onClick={() => { setManual(null); setSelected(null); }}>
                                        Về tự chọn theo độ dày
                                    </Button>
                                </Space>
                            )}
                        </div>
                    )}
                    <div style={{ marginTop: 4 }}>
                        <Text type="secondary" style={{ fontSize: 12 }}>
                            {layout.nodes.length} môn có điều kiện · {layout.edges.length} quan hệ · {layout.bands.length} cụm · {countCrossings(layout)} chỗ cắt.
                            Bấm một môn để tô chuỗi phía trước và phía sau.{' '}
                            {pinSemester
                                ? 'Cột là kỳ khuyến nghị. Card viền đứt: chương trình không xếp kỳ cho môn này, cây đặt ngay sau môn điều kiện của nó (không có thì theo năm của cấp độ trong mã môn).'
                                : 'Cột là bậc trong chuỗi điều kiện, không phải học kỳ. Môn không cần môn nào trước được đặt sát ngay trước môn nó mở khóa.'}
                        </Text>
                    </div>
                </Card>

                <Row gutter={[16, 16]}>
                    <Col xs={24} xl={node ? 16 : 24} xxl={node ? 17 : 24}>
                        <Card size="small" styles={{ body: { padding: 12 } }}>
                            {layout.nodes.length
                                ? <SkillTreeCanvas layout={layout} selected={selected} onSelect={setSelected} />
                                : <Empty description="Không có quan hệ nào thuộc các loại đang chọn." />}
                        </Card>
                    </Col>
                    {node && (
                        <Col xs={24} xl={8} xxl={7}>
                            <Card size="small" title={node.code} className="tree-panel"
                                extra={
                                    <Button size="small" type="primary" icon={<LuExternalLink />}
                                        onClick={() => navigate(`/courses/${encodeURIComponent(node.code)}`)}>
                                        Chi tiết
                                    </Button>
                                }>
                                <div className="tree-panel-overview">
                                    <h3>{nameVi}</h3>
                                    {nameEn.length > 0 && <Text type="secondary">{nameEn.join(' / ')}</Text>}
                                    <div className="tree-panel-meta">
                                        <span className={`tree-legend is-${node.state}`}>{STATE_LABEL[node.state]}</span>
                                        <Tag>{node.credits} TC</Tag>
                                        <Tag>{node.semester ? `HK${node.semester}` : 'Không xếp kỳ'}</Tag>
                                        <Tag>{node.block}</Tag>
                                    </div>
                                    {node.missing.length > 0 && (
                                        <Alert type="warning" showIcon title={`Còn thiếu: ${node.missing.join(', ')}`} />
                                    )}
                                </div>
                                {relationSections.map(({ label, edges, endpoint }) => (
                                    <section key={endpoint} className="tree-panel-section">
                                        <h4>{label} <Text type="secondary">({edges.length})</Text></h4>
                                        {edges.length ? (
                                            <ul className="tree-panel-relations">
                                                {edges.map(edge => {
                                                    const code = edge[endpoint];
                                                    return (
                                                        <li key={`${code}:${edge.type}`}>
                                                            <div className="tree-panel-meta">
                                                                <Button type="link" size="small" onClick={() => setSelected(code)}>{code}</Button>
                                                                <Tag>{COURSE_RELATION_TYPE_LABEL[edge.type]}</Tag>
                                                            </div>
                                                            <span>{nameOf.get(code)}</span>
                                                        </li>
                                                    );
                                                })}
                                            </ul>
                                        ) : <Text type="secondary">Không có</Text>}
                                    </section>
                                ))}
                                {[...requires, ...unlocks].some(e => e.conflict) && (
                                    <div className="tree-panel-section">
                                        <Text type="secondary">Cây xếp quan hệ hai chiều theo kỳ khuyến nghị.</Text>
                                    </div>
                                )}
                            </Card>
                        </Col>
                    )}
                </Row>

                {layout.isolated.length > 0 && (
                    <Collapse
                        items={[{
                            key: 'isolated',
                            label: `Môn không có điều kiện với các quan hệ đang chọn (${layout.isolated.length})`,
                            children: (
                                <Space orientation="vertical" size={12} style={{ width: '100%' }}>
                                    {isolatedByBlock.map(([block, list]) => (
                                        <div key={block}>
                                            <Text strong>{block} ({list.length})</Text>
                                            <div className="tree-isolated">
                                                {list.sort((a, b) => (a.semester ?? 99) - (b.semester ?? 99) || a.code.localeCompare(b.code)).map(n => (
                                                    <Link key={n.code} to={`/courses/${encodeURIComponent(n.code)}`} className={`tree-chip is-${n.state}`} title={`${n.name} · ${STATE_LABEL[n.state]}`}>
                                                        {n.code}
                                                    </Link>
                                                ))}
                                            </div>
                                        </div>
                                    ))}
                                </Space>
                            ),
                        }]}
                    />
                )}
            </Space>
        </section>
    );
};

export default SkillTreePage;
