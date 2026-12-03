import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Button, Space, Tooltip } from 'antd';
import { LuCheck, LuCircleDot, LuLock, LuLockOpen, LuScan, LuTriangleAlert, LuX, LuZoomIn, LuZoomOut } from 'react-icons/lu';
import { COURSE_RELATION_TYPE_LABEL } from '@/types';
import {
    CARD_H, CARD_W, chainOf, COREQ_GAP, HEADER_H, STATE_LABEL, TYPE_ORDER, type PlacedNode, type TreeEdge, type TreeLayout, type TreeState,
} from './skill-tree';

/*
 * Vẽ cây môn học: card đặt tuyệt đối, SVG nối phía sau (cùng class `chain-edge` / `chain-arrow` với tab
 * Điều kiện môn nên màu từng loại quan hệ giống nhau). Bấm card để tô chuỗi trước/sau, bấm lại để bỏ.
 */

const STATE_ICON: Record<TreeState, ReactNode> = {
    completed: <LuCheck />,
    'in-progress': <LuCircleDot />,
    failed: <LuX />,
    available: <LuLockOpen />,
    locked: <LuLock />,
};

/** Cong chữ S từ (x0, y0) sang (x1, y1). */
const sCurve = (x0: number, y0: number, x1: number, y1: number) => {
    const bend = Math.max(24, (x1 - x0) / 2);
    return `C ${x0 + bend} ${y0}, ${x1 - bend} ${y1}, ${x1} ${y1}`;
};

/**
 * Đường nối: tiến (trái → phải) cong chữ S, cạnh dài đi qua các điểm ảo (đi ngang qua cột giữa, không cắt card);
 * cùng cột vòng bên phải; lùi (dữ liệu kỳ ngược) võng xuống dưới.
 */
const edgePath = (from: PlacedNode, to: PlacedNode, waypoints: TreeEdge['waypoints']) => {
    const sy = from.y + CARD_H / 2;
    const ty = to.y + CARD_H / 2;
    if (waypoints?.length && from.x < to.x) {
        let x = from.x + CARD_W;
        let y = sy;
        let d = `M ${x} ${y}`;
        for (const wp of waypoints) {
            d += ` ${sCurve(x, y, wp.x1, wp.y)} L ${wp.x2} ${wp.y}`;
            x = wp.x2;
            y = wp.y;
        }
        return `${d} ${sCurve(x, y, to.x, ty)}`;
    }
    if (from.x < to.x) {
        const sx = from.x + CARD_W;
        const tx = to.x;
        const bend = Math.max(28, (tx - sx) / 2);
        return `M ${sx} ${sy} C ${sx + bend} ${sy}, ${tx - bend} ${ty}, ${tx} ${ty}`;
    }
    if (from.x === to.x) {
        // Song hành kề nhau trong cột (layoutTree xếp sát, cách COREQ_GAP): đoạn thẳng dọc nối đáy card trên – đỉnh card dưới.
        const [upper, lower] = from.y < to.y ? [from, to] : [to, from];
        if (Math.abs(lower.y - (upper.y + CARD_H) - COREQ_GAP) < 1) {
            const cx = from.x + CARD_W / 2;
            return `M ${cx} ${upper.y + CARD_H} L ${cx} ${lower.y}`;
        }
        // Không kề nhau (nhóm ≥ 3 môn): vòng bên phải để không đè card ở giữa.
        const x = from.x + CARD_W;
        const out = 26;
        return `M ${x} ${sy} C ${x + out} ${sy}, ${x + out} ${ty}, ${x} ${ty}`;
    }
    const sx = from.x + CARD_W / 2;
    const tx = to.x + CARD_W / 2;
    const dip = Math.max(from.y, to.y) + CARD_H + 22;
    return `M ${sx} ${from.y + CARD_H} C ${sx} ${dip}, ${tx} ${dip}, ${tx} ${to.y + CARD_H}`;
};

interface Props {
    layout: TreeLayout;
    selected: string | null;
    onSelect: (code: string | null) => void;
}

/* Phóng to / thu nhỏ (03/12): 40%–160%, mỗi nấc 10%. */
const ZOOM_MIN = 0.4;
const ZOOM_MAX = 1.6;
const ZOOM_STEP = 0.1;
const clampZoom = (z: number) => Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.round(z * 100) / 100));

/**
 * Mức phóng và các thao tác: nút +/−, bấm % để về 100%, "vừa khung" theo bề ngang khung cuộn,
 * Ctrl/⌘ + lăn chuột phóng quanh con trỏ (giữ điểm dưới con trỏ đứng yên).
 */
const useZoom = (contentWidth: number) => {
    const scrollRef = useRef<HTMLDivElement>(null);
    const [zoom, setZoom] = useState(1);
    /** Điểm neo khi phóng bằng lăn chuột: toạ độ nội dung (chưa phóng) và vị trí con trỏ trong khung. */
    const anchor = useRef<{ x: number; y: number; px: number; py: number } | null>(null);

    useLayoutEffect(() => {
        const el = scrollRef.current;
        const a = anchor.current;
        if (!el || !a) return;
        el.scrollLeft = a.x * zoom - a.px;
        el.scrollTop = a.y * zoom - a.py;
        anchor.current = null;
    }, [zoom]);

    useEffect(() => {
        const el = scrollRef.current;
        if (!el) return;
        // Listener gắn tay (passive: false) mới chặn được trình duyệt tự phóng cả trang khi nhấn Ctrl.
        const onWheel = (event: WheelEvent) => {
            if (!event.ctrlKey && !event.metaKey) return;
            event.preventDefault();
            const rect = el.getBoundingClientRect();
            const px = event.clientX - rect.left;
            const py = event.clientY - rect.top;
            setZoom(current => {
                const next = clampZoom(current + (event.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP));
                if (next !== current) {
                    anchor.current = { x: (el.scrollLeft + px) / current, y: (el.scrollTop + py) / current, px, py };
                }
                return next;
            });
        };
        el.addEventListener('wheel', onWheel, { passive: false });
        return () => el.removeEventListener('wheel', onWheel);
    }, []);

    const fit = () => {
        const el = scrollRef.current;
        if (el && contentWidth > 0) setZoom(clampZoom(Math.min(1, (el.clientWidth - 8) / contentWidth)));
    };
    return { scrollRef, zoom, setZoom, fit };
};

export const SkillTreeCanvas = ({ layout, selected, onSelect }: Props) => {
    const contentWidth = layout.width + 32;
    const { scrollRef, zoom, setZoom, fit } = useZoom(contentWidth);
    const byCode = useMemo(() => new Map(layout.nodes.map(n => [n.code, n])), [layout]);
    const chain = useMemo(() => (selected && byCode.has(selected) ? chainOf(selected, layout.edges) : null), [selected, layout, byCode]);
    const inChain = (code: string) => !chain || code === selected || chain.before.has(code) || chain.after.has(code);
    /** Cạnh sáng khi nằm trọn phía trước (cả hai đầu ∈ trước ∪ môn chọn) hoặc trọn phía sau. */
    const edgeInChain = (e: TreeEdge) => {
        if (!chain) return true;
        const side = (set: Set<string>) => (c: string) => c === selected || set.has(c);
        const before = side(chain.before);
        const after = side(chain.after);
        return (before(e.from) && before(e.to)) || (after(e.from) && after(e.to));
    };
    const bottom = layout.height + CARD_H / 2 + 24; // chừa chỗ cho cạnh võng xuống ở dải cuối

    return (
        <div className="tree-viewport">
            <Space className="tree-zoom" size={4}>
                <Tooltip title="Thu nhỏ (Ctrl + lăn chuột)">
                    <Button size="small" icon={<LuZoomOut />} aria-label="Thu nhỏ" disabled={zoom <= ZOOM_MIN}
                        onClick={() => setZoom(z => clampZoom(z - ZOOM_STEP))} />
                </Tooltip>
                <Tooltip title="Về 100%">
                    <Button size="small" className="tree-zoom-level" aria-label={`Mức phóng ${Math.round(zoom * 100)}%, bấm để về 100%`}
                        onClick={() => setZoom(1)}>
                        {Math.round(zoom * 100)}%
                    </Button>
                </Tooltip>
                <Tooltip title="Phóng to (Ctrl + lăn chuột)">
                    <Button size="small" icon={<LuZoomIn />} aria-label="Phóng to" disabled={zoom >= ZOOM_MAX}
                        onClick={() => setZoom(z => clampZoom(z + ZOOM_STEP))} />
                </Tooltip>
                <Tooltip title="Vừa bề ngang khung">
                    <Button size="small" icon={<LuScan />} aria-label="Vừa khung" onClick={fit} />
                </Tooltip>
            </Space>
            <div ref={scrollRef} className="chain-scroll tree-scroll" onClick={() => onSelect(null)}>
                {/* Khối ngoài có kích thước sau phóng để thanh cuộn đúng; khối trong giữ toạ độ gốc rồi scale. */}
                <div className="tree-zoom-box" style={{ width: contentWidth * zoom, height: bottom * zoom }}>
                    <div className="chain-canvas tree-canvas" style={{ width: contentWidth, height: bottom, transform: `scale(${zoom})` }}>
                        {layout.columns.map(col => (
                            <div key={col.index} className="tree-col-head" style={{ left: col.x, width: CARD_W, height: HEADER_H - 8 }}>
                                {col.label}
                            </div>
                        ))}
                        {layout.bands.map(b => (
                            <div key={b.index} className="tree-band" style={{ top: b.y - 10, height: b.height + 20, width: layout.width + 32 }} />
                        ))}
                        <svg className="chain-svg" width={layout.width + 32} height={bottom} aria-hidden>
                            <defs>
                                {TYPE_ORDER.map(type => (
                                    <marker key={type} id={`tree-arrow-${type}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                                        <path d="M 0 0 L 10 5 L 0 10 z" className={`chain-arrow is-${type}`} />
                                    </marker>
                                ))}
                            </defs>
                            {layout.edges.map(e => {
                                const from = byCode.get(e.from);
                                const to = byCode.get(e.to);
                                if (!from || !to) return null;
                                return (
                                    <path
                                        key={`${e.from}>${e.to}>${e.type}`}
                                        d={edgePath(from, to, e.waypoints)}
                                        className={`chain-edge is-${e.type}${edgeInChain(e) ? '' : ' tree-dim'}`}
                                        markerEnd={e.type === 'corequisite' ? undefined : `url(#tree-arrow-${e.type})`}
                                    >
                                        <title>{`${e.from} → ${e.to}: ${COURSE_RELATION_TYPE_LABEL[e.type]}${e.conflict ? ' (dữ liệu có cả chiều ngược lại)' : ''}`}</title>
                                    </path>
                                );
                            })}
                        </svg>
                        {layout.nodes.map(n => {
                            const conflict = layout.edges.some(e => e.conflict && (e.from === n.code || e.to === n.code));
                            return (
                                <button
                                    type="button"
                                    key={n.code}
                                    className={`tree-card is-${n.state}${n.code === selected ? ' is-selected' : ''}${inChain(n.code) ? '' : ' tree-dim'}${n.inferred ? ' is-inferred' : ''}`}
                                    style={{ left: n.x, top: n.y, width: CARD_W, height: CARD_H }}
                                    onClick={(event) => { event.stopPropagation(); onSelect(n.code === selected ? null : n.code); }}
                                    aria-pressed={n.code === selected}
                                    aria-label={`${n.code} ${n.name}: ${STATE_LABEL[n.state]}`}
                                >
                                    <span className="tree-card-head">
                                        <strong>{n.code}</strong>
                                        <span className="tree-card-credits">{n.credits} TC</span>
                                        {conflict && <LuTriangleAlert className="tree-card-warn" aria-label="Dữ liệu quan hệ hai chiều" />}
                                    </span>
                                    <span className="tree-card-name" title={n.name}>{n.name}</span>
                                    <span className="tree-card-state">{STATE_ICON[n.state]} {STATE_LABEL[n.state]}</span>
                                </button>
                            );
                        })}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default SkillTreeCanvas;
