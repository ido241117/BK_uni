import { useMemo } from 'react';
import { Tooltip, Typography } from 'antd';
import { LuCircleAlert } from 'react-icons/lu';
import { Link } from 'react-router';
import { COURSE_RELATION_TYPE_LABEL, type CourseRelationType } from '@/types';

const { Text } = Typography;

/** Cạnh: `course` cần `requires` (học `requires` trước). `outlineOnly`: chỉ đề cương ghi, chương trình không có. */
export interface ChainEdge {
    course: string;
    requires: string;
    type: CourseRelationType;
    outlineOnly?: boolean;
}

interface ChainGraphProps {
    /** Môn đang xem (mã viết hoa). */
    root: string;
    edges: ChainEdge[];
    names: Record<string, string>;
    /** Ghi chú cảnh báo theo mã (vd. đề cương ghi khác chương trình). */
    notes?: Record<string, string>;
}

/* Kích thước cố định để tính vị trí mà không phải đo DOM. */
const CARD_W = 220;
const CARD_H = 76;
const COL_GAP = 72;
const ROW_GAP = 16;
const MAX_DEPTH = 12;

const TYPE_ORDER: CourseRelationType[] = ['prerequisite', 'prior', 'corequisite', 'recommended'];

/**
 * Khoảng cách dài nhất từ `root` tới mỗi môn theo `next` (đường đi không lặp đỉnh, sâu tối đa MAX_DEPTH).
 * Dùng khoảng cách dài nhất để môn học sớm hơn luôn nằm cột xa hơn (LA1003 ở cột -3 khi xem LA1009).
 */
const longestFrom = (root: string, next: (code: string) => string[]) => {
    const dist = new Map<string, number>();
    const visit = (code: string, depth: number, path: Set<string>) => {
        if (depth >= MAX_DEPTH) return;
        for (const item of next(code)) {
            if (path.has(item) || (dist.get(item) ?? 0) >= depth + 1) continue;
            dist.set(item, depth + 1);
            path.add(item);
            visit(item, depth + 1, path);
            path.delete(item);
        }
    };
    visit(root, 0, new Set([root]));
    return dist;
};

interface Placed { code: string; layer: number; x: number; y: number }

/** Xếp cột: cột âm = học trước, 0 = môn đang xem, dương = môn được mở khóa; trong cột sắp theo vị trí láng giềng. */
const layout = (root: string, edges: ChainEdge[]) => {
    const requires = (code: string) => edges.filter(edge => edge.course === code).map(edge => edge.requires);
    const requiredBy = (code: string) => edges.filter(edge => edge.requires === code).map(edge => edge.course);

    const layer = new Map<string, number>([[root, 0]]);
    longestFrom(root, requires).forEach((distance, code) => layer.set(code, -distance));
    // Môn vừa phải học trước vừa được mở khóa (dữ liệu có vòng): giữ ở phía "học trước".
    longestFrom(root, requiredBy).forEach((distance, code) => { if (!layer.has(code)) layer.set(code, distance); });

    const layers = [...new Set(layer.values())].sort((a, b) => a - b);
    const columns = new Map<number, string[]>(layers.map(value => [value, []]));
    layer.forEach((value, code) => columns.get(value)!.push(code));

    // Thứ tự trong cột: đi từ cột gốc ra hai phía, mỗi môn theo trung bình thứ tự các láng giềng ở cột gần gốc hơn.
    const order = new Map<string, number>([[root, 0]]);
    const neighbours = (code: string) => [...requires(code), ...requiredBy(code)];
    const arrange = (value: number) => {
        const codes = columns.get(value)!;
        const score = (code: string) => {
            const known = neighbours(code).map(item => order.get(item)).filter((item): item is number => item !== undefined);
            return known.length ? known.reduce((sum, item) => sum + item, 0) / known.length : Number.MAX_SAFE_INTEGER;
        };
        codes.sort((a, b) => score(a) - score(b) || a.localeCompare(b));
        codes.forEach((code, index) => order.set(code, index));
    };
    layers.filter(value => value < 0).sort((a, b) => b - a).forEach(arrange);
    layers.filter(value => value > 0).sort((a, b) => a - b).forEach(arrange);

    const tallest = Math.max(...[...columns.values()].map(codes => codes.length));
    const height = tallest * CARD_H + (tallest - 1) * ROW_GAP;
    const placed = new Map<string, Placed>();
    layers.forEach((value, column) => {
        const codes = columns.get(value)!;
        const columnHeight = codes.length * CARD_H + (codes.length - 1) * ROW_GAP;
        codes.forEach((code, index) => placed.set(code, {
            code,
            layer: value,
            x: column * (CARD_W + COL_GAP),
            y: (height - columnHeight) / 2 + index * (CARD_H + ROW_GAP),
        }));
    });
    return {
        placed,
        width: layers.length * CARD_W + (layers.length - 1) * COL_GAP,
        height,
        before: [...layer.values()].filter(value => value < 0).length,
        after: [...layer.values()].filter(value => value > 0).length,
    };
};

/** Độ vồng lên của cạnh nhảy qua ≥ 2 cột (để không chui dưới card ở cột giữa). */
const liftOf = (from: Placed, to: Placed) => {
    const span = to.layer - from.layer;
    return span > 1 ? CARD_H / 2 + 14 * span : 0;
};

/**
 * Đường từ môn học trước (bên trái) sang môn cần nó. Cạnh kề cột: cong chữ S;
 * cạnh nhảy cột: vồng lên trên; cạnh ngược chiều (dữ liệu có vòng): vồng xuống dưới.
 */
const edgePath = (from: Placed, to: Placed) => {
    const sy = from.y + CARD_H / 2;
    const ty = to.y + CARD_H / 2;
    if (from.x < to.x) {
        const sx = from.x + CARD_W;
        const tx = to.x;
        const lift = liftOf(from, to);
        if (lift) {
            const top = Math.min(sy, ty) - lift;
            return { d: `M ${sx} ${sy} C ${sx + 40} ${top}, ${tx - 40} ${top}, ${tx} ${ty}`, back: false };
        }
        const bend = Math.max(32, (tx - sx) / 2);
        return { d: `M ${sx} ${sy} C ${sx + bend} ${sy}, ${tx - bend} ${ty}, ${tx} ${ty}`, back: false };
    }
    const sx = from.x + CARD_W / 2;
    const tx = to.x + CARD_W / 2;
    const dip = Math.max(from.y, to.y) + CARD_H + 36;
    return { d: `M ${sx} ${from.y + CARD_H} C ${sx} ${dip}, ${tx} ${dip}, ${tx} ${to.y + CARD_H}`, back: true };
};

/**
 * Sơ đồ chuỗi điều kiện (30/11, người duyệt): card nối nhau theo chiều trái → phải.
 * Không dùng thư viện đồ thị (đã gỡ @xyflow 28/11): đồ thị một chương trình chỉ vài chục cạnh, tự xếp cột là đủ.
 */
export const ChainGraph = ({ root, edges, names, notes = {} }: ChainGraphProps) => {
    const { placed: base, width, height, before, after } = useMemo(() => layout(root, edges), [root, edges]);
    const shown = edges.filter(edge => base.has(edge.course) && base.has(edge.requires));
    // Chừa khoảng trên cho cạnh vồng lên: dời mọi card xuống `topPad`.
    const maxLift = Math.max(0, ...shown.map(edge => liftOf(base.get(edge.requires)!, base.get(edge.course)!)));
    const topPad = maxLift ? maxLift - CARD_H / 2 + 12 : 0;
    const placed = new Map([...base].map(([code, node]) => [code, { ...node, y: node.y + topPad }]));
    const paths = shown.map(edge => ({ edge, ...edgePath(placed.get(edge.requires)!, placed.get(edge.course)!) }));
    const hasBack = paths.some(path => path.back);
    const svgHeight = topPad + height + (hasBack ? CARD_H / 2 + 48 : 0);
    const types = TYPE_ORDER.filter(type => shown.some(edge => edge.type === type));

    return (
        <div className="stack" style={{ gap: 8 }}>
            <div className="chain-legend">
                <Text type="secondary">{`${before} môn học trước · ${after} môn được mở khóa`}</Text>
                {types.map(type => (
                    <span key={type} className="chain-legend-item">
                        <svg width="28" height="10" aria-hidden><line x1="0" y1="5" x2="28" y2="5" className={`chain-edge is-${type}`} /></svg>
                        {COURSE_RELATION_TYPE_LABEL[type]}
                    </span>
                ))}
                {shown.some(edge => edge.outlineOnly) && (
                    <span className="chain-legend-item"><span className="chain-legend-dash" />Chỉ có trong đề cương</span>
                )}
            </div>

            <div className="chain-scroll">
                <div className="chain-canvas" style={{ width, height: svgHeight }}>
                    <svg className="chain-svg" width={width} height={svgHeight} aria-hidden>
                        <defs>
                            {TYPE_ORDER.map(type => (
                                <marker key={type} id={`chain-arrow-${type}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                                    <path d="M 0 0 L 10 5 L 0 10 z" className={`chain-arrow is-${type}`} />
                                </marker>
                            ))}
                        </defs>
                        {paths.map(({ edge, d }) => (
                            <path
                                key={`${edge.requires}>${edge.course}`}
                                d={d}
                                className={`chain-edge is-${edge.type}${edge.outlineOnly ? ' is-outline-only' : ''}`}
                                markerEnd={`url(#chain-arrow-${edge.type})`}
                            >
                                <title>{`${edge.requires} → ${edge.course}: ${COURSE_RELATION_TYPE_LABEL[edge.type]}`}</title>
                            </path>
                        ))}
                    </svg>

                    {[...placed.values()].map(node => {
                        const isRoot = node.code === root;
                        const outlineOnly = !isRoot && shown.every(edge => edge.requires !== node.code || edge.outlineOnly)
                            && shown.some(edge => edge.requires === node.code);
                        return (
                            <div
                                key={node.code}
                                className={`chain-card${isRoot ? ' is-root' : ''}${outlineOnly ? ' is-outline-only' : ''}`}
                                style={{ left: node.x, top: node.y, width: CARD_W, height: CARD_H }}
                            >
                                <div className="chain-card-head">
                                    {isRoot
                                        ? <Text strong>{node.code}</Text>
                                        : <Link to={`/courses/${encodeURIComponent(node.code)}`}><Text strong>{node.code}</Text></Link>}
                                    {isRoot && <span className="chain-card-badge">Đang xem</span>}
                                    {notes[node.code] && (
                                        <Tooltip title={notes[node.code]}>
                                            <LuCircleAlert className="chain-card-warn" aria-label={notes[node.code]} />
                                        </Tooltip>
                                    )}
                                </div>
                                <div className="chain-card-name" title={names[node.code]}>{names[node.code] ?? ''}</div>
                            </div>
                        );
                    })}
                </div>
            </div>
            {hasBack && (
                <Text type="secondary" style={{ fontSize: 12 }}>
                    Đường cong phía dưới: hai môn cần nhau (dữ liệu chương trình có vòng), nên không xếp được trước–sau.
                </Text>
            )}
        </div>
    );
};

export default ChainGraph;
