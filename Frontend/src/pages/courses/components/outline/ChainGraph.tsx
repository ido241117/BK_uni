import { useId } from 'react';
import { Link } from 'react-router';
import { COURSE_RELATION_TYPE_LABEL, type CourseRelationType } from '@/types';

interface ChainEdge {
    course: string;
    requires: string;
    type: CourseRelationType;
}

interface ChainGraphProps {
    root: string;
    edges: ChainEdge[];
    names: Record<string, string>;
    studiedCodes?: ReadonlySet<string>;
}

const GROUP_LABELS = {
    before: 'Điều kiện trước',
    after: 'Môn học sau',
    corequisite: 'Môn song hành',
};

const CARD_WIDTH = 182;
const CARD_HEIGHT = 78;
const ROW_STEP = CARD_HEIGHT + 10;
const COLUMN_STEP = CARD_WIDTH + 70;
const HEADING_HEIGHT = 28;
const RELATION_TYPES = ['prerequisite', 'prior', 'corequisite', 'recommended'] as const;

export const ChainGraph = ({ root, edges, names, studiedCodes }: ChainGraphProps) => {
    const markerId = useId();
    const groups = {
        before: new Map<string, Set<CourseRelationType>>(),
        after: new Map<string, Set<CourseRelationType>>(),
        corequisite: new Map<string, Set<CourseRelationType>>(),
    };
    for (const edge of edges) {
        const isBefore = edge.course === root;
        const code = isBefore ? edge.requires : edge.course;
        const group = edge.type === 'corequisite' ? groups.corequisite : isBefore ? groups.before : groups.after;
        if (!group.has(code)) group.set(code, new Set());
        group.get(code)!.add(edge.type);
    }

    const stackHeight = (size: number) => size ? ROW_STEP * size - 10 : 0;
    const mainHeight = Math.max(CARD_HEIGHT, stackHeight(groups.before.size), stackHeight(groups.after.size));
    const rootX = groups.before.size ? COLUMN_STEP : 0;
    const rootY = HEADING_HEIGHT + (mainHeight - CARD_HEIGHT) / 2;
    const rootCenter = rootY + CARD_HEIGHT / 2;
    const corequisiteY = HEADING_HEIGHT + mainHeight + 42;
    const width = rootX + CARD_WIDTH + (groups.after.size ? COLUMN_STEP : groups.corequisite.size ? 26 : 0);
    const height = groups.corequisite.size ? corequisiteY + stackHeight(groups.corequisite.size) : HEADING_HEIGHT + mainHeight;
    const columns = [
        { group: 'before', x: 0, y: HEADING_HEIGHT + (mainHeight - stackHeight(groups.before.size)) / 2 },
        { group: 'after', x: rootX + COLUMN_STEP, y: HEADING_HEIGHT + (mainHeight - stackHeight(groups.after.size)) / 2 },
        { group: 'corequisite', x: rootX, y: corequisiteY },
    ] as const;
    const nodes = columns.flatMap(({ group, x, y }) =>
        [...groups[group]].sort(([a], [b]) => a.localeCompare(b)).map(([code, types], index) => ({
            code, group, types: [...types], x, y: y + index * ROW_STEP,
        })),
    );

    return (
        <div className="chain-scroll">
            <div className="chain-canvas" style={{ width, height }}>
                <svg className="chain-svg" width={width} height={height} aria-hidden>
                    <defs>
                        {RELATION_TYPES.map(type => (
                            <marker key={type} id={`${markerId}-${type}`} viewBox="0 0 10 10"
                                refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
                                <path d="M 0 0 L 10 5 L 0 10 z" className={`chain-arrow is-${type}`} />
                            </marker>
                        ))}
                    </defs>
                    {nodes.flatMap(({ code, group, types, x, y }) => types.map((type, index) => {
                        const offset = (index - (types.length - 1) / 2) * 6;
                        const center = y + CARD_HEIGHT / 2 + offset;
                        const before = group === 'before';
                        const isCorequisite = group === 'corequisite';
                        const startX = before ? x + CARD_WIDTH : rootX + CARD_WIDTH;
                        const endX = before ? rootX : x;
                        const startY = before ? center : rootCenter + offset;
                        const endY = before ? rootCenter + offset : center;
                        const middle = (startX + endX) / 2;
                        const rail = startX + 18;
                        const path = isCorequisite
                            ? `M ${startX} ${startY + 20} H ${rail} V ${center} H ${startX}`
                            : `M ${startX} ${startY} C ${middle} ${startY}, ${middle} ${endY}, ${endX} ${endY}`;
                        return <path key={`${group}:${code}:${type}`} d={path} className={`chain-edge is-${type}`}
                            markerEnd={isCorequisite ? undefined : `url(#${markerId}-${type})`} />;
                    }))}
                </svg>
                {columns.map(({ group, x, y }) => groups[group].size > 0 && (
                    <div key={group} className="direct-course-heading" style={{
                        left: x, top: group === 'corequisite' ? y - HEADING_HEIGHT : 0, width: CARD_WIDTH,
                    }}>{GROUP_LABELS[group]}</div>
                ))}
                <div className={`direct-course-card is-root${studiedCodes?.has(root) ? ' is-studied' : ''}`}
                    style={{ left: rootX, top: rootY, width: CARD_WIDTH, height: CARD_HEIGHT }}>
                    <strong>{root}</strong>
                    <span title={names[root]}>{names[root]}</span>
                    <small>Đang xem{studiedCodes?.has(root) && ' · Đã học'}</small>
                </div>
                {nodes.map(({ code, group, types, x, y }) => {
                    const studied = studiedCodes?.has(code);
                    const summary = [...types.map(type => COURSE_RELATION_TYPE_LABEL[type]), ...(studied ? ['Đã học'] : [])].join(' · ');
                    return (
                        <div key={`${group}:${code}`} className={`direct-course-card ${studied ? 'is-studied' : 'is-curriculum'}`}
                            style={{ left: x, top: y, width: CARD_WIDTH, height: CARD_HEIGHT }}>
                            <Link to={`/courses/${encodeURIComponent(code)}`}><strong>{code}</strong></Link>
                            <span title={names[code]}>{names[code]}</span>
                            <small title={summary}>{summary}</small>
                        </div>
                    );
                })}
            </div>
        </div>
    );
};

export default ChainGraph;
