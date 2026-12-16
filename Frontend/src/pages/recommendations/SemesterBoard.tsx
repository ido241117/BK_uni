import { type CSSProperties, type ReactNode, useState } from 'react';
import { Button, Checkbox, InputNumber, Modal, Popover, Segmented, Select, Space, Tag, Tooltip, Typography } from 'antd';
import { LuCalendarX, LuCircleAlert, LuCircleX, LuEllipsis, LuPin, LuPinOff, LuUndo2, LuX } from 'react-icons/lu';
import type { Course, CourseAtSemester, CourseSummary, PlanCourse, PlanResult, PlanWarningItem } from '@/types';
import FreeCoursePicker from './FreeCoursePicker';
import { isBlockSlot, moveHint } from './localHints';
import type { Scenario } from './scenario';

const { Text } = Typography;

/**
 * Bảng lộ trình (bố cục mới theo docs/wireframe-trang-goi-y.html): mỗi kỳ một hàng, môn là thẻ có viền (mã + tên).
 * Mọi thao tác chỉ sửa kịch bản; **bấm Giải mới gọi bộ giải** (W6, W10).
 * - Hàng đầu là kỳ hiện tại: các môn đang học, mỗi môn chọn Đậu / Rớt (30/11, thay thẻ ở ngăn bên).
 * - M6: chuyển môn bằng dropdown "Chuyển sang kỳ" khi bấm thẻ (30/11, thay kéo thả); kỳ không được bị khóa kèm lý do.
 * - Màu thẻ (viền + nền) theo trạng thái: chưa học · đang học · ghim · rớt; thẻ đang chọn thêm vòng sáng.
 * - M7, M8: bấm thẻ môn → ghim / bỏ ghim, "kỳ này không mở", giả định rớt, đổi môn cùng khối, chọn môn bất kỳ cho ô tự chọn tự do.
 * - M9: rê chuột vào thẻ xem TC, loại môn, ghim, đã chuyển, giả định rớt, không mở.
 * - M5: cài đặt từng kỳ (nghỉ / học hè, muốn … TC) gom vào menu "⋯"; kỳ tắt thu thành một dòng.
 * - M12: cảnh báo ngay trên hàng kỳ (nút "Kỳ này có mở").
 */

/** Lựa chọn trong ô khối: nhóm theo khối con (chuyên ngành) nếu có. */
export interface BlockChoice {
    group: string;
    options: { value: string; label: string; credits: number }[];
}

interface Props {
    result: PlanResult;
    semesters: string[];
    scenario: Scenario;
    onChange: (next: Scenario, message: string) => void;
    courseName: (code: string) => string;
    blockChoices: Map<string, BlockChoice[]>;
    passed: Set<string>;
    prerequisites: Map<string, string[]>;
    /** Cảnh báo có cấu trúc của bộ giải (`warning_items`); rỗng khi đang có sửa chưa giải. */
    warnings: PlanWarningItem[];
    onConfirm: (item: PlanWarningItem) => void;
    /** Kỳ hiện tại và các môn đang học ở kỳ đó (hàng đầu bảng). */
    current: string;
    inProgress: CourseSummary[];
    /** Mã môn ngoài chương trình (gắn nhãn "Ngoài CTĐT"). */
    outside: Set<string>;
    /** Môn đã chọn cho ô tự do ở lần giải ra bảng này; bỏ một môn thì ô nhận lại TC ngay. */
    solvedFree: CourseAtSemester[];
}

/** Trạng thái thẻ, ưu tiên màu: rớt > ghim > đang học > chưa học. */
export type CardStatus = 'todo' | 'doing' | 'pinned' | 'failed';
const TONE: Record<CardStatus, { border: string; background: string }> = {
    todo: { border: 'var(--border-strong)', background: 'var(--bg-surface)' },
    doing: { border: 'var(--status-doing-border)', background: 'var(--status-doing-bg)' },
    pinned: { border: 'var(--status-pinned-border)', background: 'var(--status-pinned-bg)' },
    failed: { border: 'var(--status-failed-border)', background: 'var(--status-failed-bg)' },
};
const cardStyle = (status: CardStatus, opts: { dashed?: boolean; selected?: boolean } = {}): CSSProperties => ({
    width: CARD_WIDTH, padding: '6px 8px', borderRadius: 'var(--radius-md)', cursor: 'pointer',
    border: `1px ${opts.dashed ? 'dashed' : 'solid'} ${TONE[status].border}`,
    background: TONE[status].background,
    boxShadow: opts.selected ? 'var(--focus-ring)' : undefined,
});

/**
 * Hàng kỳ hiện tại: môn đang học, chọn Đậu / Rớt (ghi vào `scenario.results`). Dùng cả khi chưa có lộ trình.
 */
export const CurrentSemesterRow = ({ current, inProgress, outside, scenario, onChange }: {
    current: string; inProgress: CourseSummary[]; outside: Set<string>; scenario: Scenario;
    onChange: (next: Scenario, message: string) => void;
}) => {
    const load = inProgress.reduce((sum, c) => sum + c.credits, 0);
    return (
        <div style={{ display: 'grid', gridTemplateColumns: '140px minmax(0, 1fr)', gap: 12, alignItems: 'start', padding: '12px 8px' }}>
            <div>
                <Space size={4} align="center">
                    <Text strong style={{ fontSize: 18, lineHeight: 1.2 }}>{current}</Text>
                    {isSummer(current) && <Tag color="orange" style={{ marginInlineEnd: 0 }}>Hè</Tag>}
                </Space>
                <div><Text type="secondary" style={{ fontSize: 12 }}>{load} TC · đang học</Text></div>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'stretch' }}>
                {inProgress.length === 0 && (
                    <Text type="secondary" style={{ fontSize: 12, alignSelf: 'center' }}>
                        Chưa có môn đang học (thêm ở Hiệu chỉnh, trang Môn học).
                    </Text>
                )}
                {inProgress.map(c => {
                    const result = scenario.results[c.code] ?? 'pass';
                    return (
                        <div key={c.code} style={{ ...cardStyle(result === 'fail' ? 'failed' : 'doing'), cursor: 'default',
                            display: 'flex', flexDirection: 'column', gap: 4 }}>
                            <Tooltip title={`${c.name} · ${c.credits} TC`} mouseEnterDelay={0.3}>
                                <div>
                                    <Text strong style={{ fontSize: 13 }}>{c.code}</Text>
                                    {outside.has(c.code) && <Tag style={{ marginInlineStart: 4, fontSize: 11 }}>Ngoài CTĐT</Tag>}
                                    <Text type="secondary" style={{ fontSize: 12, lineHeight: 1.3, display: '-webkit-box', WebkitLineClamp: 2,
                                        WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{c.name}</Text>
                                </div>
                            </Tooltip>
                            <Segmented size="small" block value={result}
                                options={[{ value: 'pass', label: 'Đậu' }, { value: 'fail', label: 'Rớt' }]}
                                aria-label={`Kết quả ${c.code}`}
                                onChange={value => onChange({ ...scenario, results: { ...scenario.results, [c.code]: value as 'pass' | 'fail' } },
                                    `${c.code}: ${value === 'pass' ? 'đậu' : 'rớt'}`)} />
                        </div>
                    );
                })}
            </div>
        </div>
    );
};

const isSummer = (code: string) => code.endsWith('3');
const at = (course_code: string, semester_code: string): CourseAtSemester => ({ course_code, semester_code });
const REASON_LABEL: Record<string, string> = {
    required: 'Bắt buộc', elective: 'Tự chọn', wanted: 'Bạn muốn học', retake: 'Học lại', free_elective: 'Ô tự chọn tự do',
};
const ERROR = 'var(--ant-color-error, #cf1322)';
const WARNING = 'var(--ant-color-warning-text, #ad6800)';
const CARD_WIDTH = 150;

const SemesterBoard = ({
    result, semesters, scenario, onChange, courseName, blockChoices, passed, prerequisites, warnings, onConfirm, current, inProgress, outside, solvedFree,
}: Props) => {
    const [selected, setSelected] = useState<string | null>(null);

    // Vị trí theo kết quả giải, rồi áp các chỗ sinh viên vừa ghim mà chưa giải (bảng hiện ngay vị trí mới).
    const cards = new Map<string, { course: PlanCourse; semester: string; moved: boolean }>();
    const failedCards: { course: PlanCourse; semester: string }[] = [];
    for (const s of result.semesters) {
        for (const c of s.courses) {
            if (c.assumed_fail) failedCards.push({ course: c, semester: s.semester_code });
            else cards.set(c.reason === 'free_elective' ? `${c.code}@${s.semester_code}` : c.code, { course: c, semester: s.semester_code, moved: false });
        }
    }
    // Ô tự chọn tự do: môn vừa chọn hiện thành thẻ, môn vừa bỏ mất thẻ, ô = TC cần trừ các môn đang chọn (chưa cần Giải).
    const freeSlots = () => [...cards.entries()].filter(([, c]) => c.course.reason === 'free_elective');
    const sumCredits = (list: [string, { course: PlanCourse }][]) => list.reduce((n, [, c]) => n + c.course.credits, 0);
    const chosenCards = (codes: CourseAtSemester[]) => codes.map(f => [f.course_code, cards.get(f.course_code)] as const)
        .filter((e): e is [string, { course: PlanCourse; semester: string; moved: boolean }] =>
            Boolean(e[1]) && !isBlockSlot(e[1]!.course) && e[1]!.course.reason !== 'required');
    const freeBlock = freeSlots()[0]?.[1].course.block ?? chosenCards(solvedFree)[0]?.[1].course.block ?? null;
    // Kết quả cũ không có `free_credits`: coi như các môn đã chọn vừa khít ô.
    const freeNeed = result.free_credits ?? sumCredits(freeSlots()) + sumCredits(chosenCards(solvedFree));
    let freedAt: string | null = null;
    for (const [code, card] of chosenCards(solvedFree)) {
        if (scenario.freeChoices.some(f => f.course_code === code)) continue;
        cards.delete(code);
        freedAt = card.semester;
    }
    for (const f of scenario.freeChoices) {
        const placed = cards.get(f.course_code);
        if (f.credits == null || (placed && !isBlockSlot(placed.course))) continue;
        if (placed) cards.set(`${f.course_code}@slot`, placed); // bộ giải đang tạm xếp môn này cho khối khác
        cards.set(f.course_code, { semester: f.semester_code, moved: true, course: {
            code: f.course_code, name: f.name, credits: f.credits, reason: 'elective', locked: true, slot: false, block: freeBlock,
        } });
    }
    // Ô thường chỉ có một; nếu bộ giải phải chia ra nhiều kỳ thì trừ lần lượt, phần tăng thêm vào ô đầu.
    let freeChange = Math.max(0, freeNeed - sumCredits(chosenCards(scenario.freeChoices))) - sumCredits(freeSlots());
    for (const [key, card] of freeSlots()) {
        const left = Math.max(0, card.course.credits + freeChange);
        freeChange += card.course.credits - left;
        if (left > 0) cards.set(key, { ...card, course: { ...card.course, credits: left } });
        else cards.delete(key);
    }
    if (freeChange > 0 && freedAt) {
        cards.set('free-slot', { semester: freedAt, moved: false, course: {
            code: 'FREE', credits: freeChange, reason: 'free_elective', locked: false, slot: true, block: freeBlock,
        } });
    }
    for (const l of scenario.locked) {
        const card = cards.get(l.course_code);
        if (card && card.semester !== l.semester_code) cards.set(l.course_code, { ...card, semester: l.semester_code, moved: true });
    }

    const placement = new Map([...cards.values()].filter(c => c.course.reason !== 'free_elective').map(c => [c.course.code, c.semester]));
    const credits = new Map([...cards.values()].map(c => [c.course.code, c.course.credits]));
    const hintCtx = {
        placement, credits, facts: result.course_facts ?? {}, skipped: scenario.skipped, summers: scenario.summers,
        notOffered: scenario.notOffered, offered: scenario.offered, assumedFail: scenario.assumedFail, targets: scenario.targets,
        limits: result.credit_rules ?? { main_max: 25, summer_max: 12 },
    };

    const firstActive = semesters.find(code => (isSummer(code) ? scenario.summers.includes(code) : !scenario.skipped.includes(code)));
    const pinnedAt = new Map(scenario.locked.map(l => [l.course_code, l.semester_code]));

    const set = (patch: Partial<Scenario>, message: string) => onChange({ ...scenario, ...patch }, message);
    const pin = (code: string, semester: string, message: string) => set({
        locked: [...scenario.locked.filter(l => l.course_code !== code), at(code, semester)],
        assumedFail: scenario.assumedFail.map(a => (a.course_code === code ? at(code, semester) : a)),
    }, message);
    const unpin = (code: string) => set({ locked: scenario.locked.filter(l => l.course_code !== code) }, `Bỏ ghim ${code}`);
    const markNotOffered = (code: string, semester: string) => Modal.confirm({
        title: `${code} không mở ở kỳ ${semester}?`,
        content: 'Lần Giải sau, bộ giải sẽ xếp môn này sang kỳ khác.',
        okText: 'Đúng vậy', cancelText: 'Hủy',
        onOk: () => {
            set({
                locked: scenario.locked.filter(l => !(l.course_code === code && l.semester_code === semester)),
                notOffered: [...scenario.notOffered.filter(n => !(n.course_code === code && n.semester_code === semester)), at(code, semester)],
            }, `${code} không mở ở ${semester}`);
            setSelected(null);
        },
    });
    const toggleFail = (code: string, semester: string) => {
        const on = scenario.assumedFail.some(a => a.course_code === code);
        set({
            assumedFail: on ? scenario.assumedFail.filter(a => a.course_code !== code) : [...scenario.assumedFail, at(code, semester)],
            locked: on ? scenario.locked : scenario.locked.filter(l => !(l.course_code === code && l.semester_code === semester)),
        }, on ? `Bỏ giả định rớt ${code}` : `Giả định rớt ${code} ở ${semester}`);
    };
    const swap = (from: string, to: string, semester: string) => set({
        locked: [...scenario.locked.filter(l => l.course_code !== from && l.course_code !== to), at(to, semester)],
        wanted: scenario.wanted.filter(w => w !== from),
    }, `Đổi ${from} → ${to} ở ${semester}`);
    const addFree = ({ code, name, credits: tc }: Course, semester: string) => {
        set({
            freeChoices: [...scenario.freeChoices.filter(f => f.course_code !== code), { ...at(code, semester), name, credits: tc }],
            locked: scenario.locked.filter(l => l.course_code !== code),
        }, `Chọn ${code} cho ô tự chọn tự do ở ${semester}`);
        setSelected(null);
    };
    /** Môn không thể lấp ô tự do: đã đạt, đã có trên bảng (bắt buộc hoặc bạn đã chọn), không có tín chỉ. */
    const freeUnavailable = (c: Course) => {
        const card = cards.get(c.code);
        if (passed.has(c.code)) return 'đã đạt';
        if (card && !isBlockSlot(card.course)) return 'đã có trong lộ trình';
        return c.credits > 0 ? null : '0 TC';
    };
    const freeTerms = semesters.map(s => {
        const off = isSummer(s) ? !scenario.summers.includes(s) : scenario.skipped.includes(s);
        return { value: s, label: `${s}${isSummer(s) ? ' (hè)' : ''}${off ? (isSummer(s) ? ' · chưa bật hè' : ' · đang nghỉ') : ''}`, disabled: off };
    });
    const removeFree = (code: string) => set({
        freeChoices: scenario.freeChoices.filter(f => f.course_code !== code),
        locked: scenario.locked.filter(l => l.course_code !== code),
    }, `Bỏ ${code} khỏi ô tự chọn tự do`);
    const setTarget = (code: string, v: number | null) => {
        const targets = { ...scenario.targets };
        if (v == null) delete targets[code]; else targets[code] = v;
        set({ targets }, v == null ? `Bỏ số TC muốn ở ${code}` : `Muốn ${v} TC ở ${code}`);
    };
    /** `on`: kỳ hè thì học hè; kỳ chính thì nghỉ. */
    const toggleOff = (code: string, on: boolean) => (isSummer(code)
        ? set({ summers: on ? [...scenario.summers, code] : scenario.summers.filter(s => s !== code) },
            on ? `Học hè ${code}` : `Không học hè ${code}`)
        : set({ skipped: on ? [...scenario.skipped, code] : scenario.skipped.filter(s => s !== code) },
            on ? `Nghỉ ${code}` : `Không nghỉ ${code}`));

    const warningsOf = (course: string | undefined, semester: string) => warnings
        .filter(w => w.semester === semester && (course ? w.course === course : !w.course));
    const missingPrereqs = (code: string, semester: string) => (prerequisites.get(code) ?? [])
        .filter(p => !passed.has(p) && !((placement.get(p) ?? '999') < semester));

    /** M6: các kỳ trong dropdown "Chuyển sang kỳ"; kỳ vi phạm luật chắc chắn bị khóa kèm lý do (tính tại trang, không gọi bộ giải). */
    const moveOptions = (code: string, from: string) => semesters.filter(s => s !== from).map(s => {
        const hint = moveHint(code, s, hintCtx);
        const label = `${s}${isSummer(s) ? ' (hè)' : ''}`;
        if ('block' in hint) return { value: s, label: `${label} · ${hint.block}`, disabled: true };
        if ('ok' in hint && hint.soft) return { value: s, label: `${label} · ${hint.soft}` };
        return { value: s, label };
    });

    /** M9: rê chuột xem chi tiết. */
    const details = (c: PlanCourse, semester: string, moved: boolean, failed?: boolean) => {
        const free = c.reason === 'free_elective';
        // Ô khối (24/11, người duyệt): môn tự chọn sinh viên chưa chọn chỉ hiện tên khối, không hiện môn bộ giải tạm xếp.
        if (isBlockSlot(c)) {
            return <div style={{ maxWidth: 260 }}><div>{c.block}</div><div>{c.credits} TC · chưa chọn môn; bấm để chọn môn trong khối</div></div>;
        }
        const lines = [
            free ? 'Ô tự chọn tự do: bấm để chọn môn bất kỳ' : courseName(c.code),
            `${c.credits} TC · ${REASON_LABEL[c.reason] ?? c.reason}${c.block && !free ? ` (${c.block})` : ''}`,
        ];
        if (pinnedAt.get(c.code) === semester) lines.push('Đã ghim vào kỳ này');
        if (moved) lines.push('Đã chuyển, chưa giải');
        if (failed) lines.push('Lần học này giả định rớt, học lại ở kỳ sau');
        else if (scenario.assumedFail.some(a => a.course_code === c.code && a.semester_code === semester)) lines.push('Giả định rớt kỳ này (chưa giải)');
        if (scenario.notOffered.some(n => n.course_code === c.code && n.semester_code === semester)) lines.push('Bạn báo kỳ này không mở');
        if (scenario.freeChoices.some(f => f.course_code === c.code)) lines.push('Bạn chọn cho ô tự chọn tự do');
        if (passed.has(c.code)) lines.push('Học cải thiện');
        for (const w of warningsOf(c.code, semester)) lines.push(`Lưu ý: ${w.message}`);
        if (!free && !failed) lines.push('Bấm để chuyển kỳ hoặc chỉnh');
        return <div style={{ maxWidth: 260 }}>{lines.map(l => <div key={l}>{l}</div>)}</div>;
    };

    /** Bảng thao tác khi bấm một môn (M6, M7, M8). */
    const actions = (c: PlanCourse, semester: string) => {
        const free = c.reason === 'free_elective';
        const pinned = pinnedAt.get(c.code) === semester;
        const failedHere = scenario.assumedFail.some(a => a.course_code === c.code && a.semester_code === semester);
        const chosenFree = scenario.freeChoices.some(f => f.course_code === c.code);
        const choices = c.block && !free ? blockChoices.get(c.block) : undefined;
        const options = choices?.map(g => ({
            label: g.group,
            options: g.options.filter(o => isBlockSlot(c) || o.value !== c.code).map(o => {
                const missing = missingPrereqs(o.value, semester);
                return { value: o.value, label: missing.length ? `${o.label} (cần ${missing.join(', ')} trước)` : o.label, disabled: missing.length > 0 };
            }),
        }));
        if (free) {
            return (
                <FreeCoursePicker credits={c.credits} semester={semester} semesters={freeTerms}
                    unavailable={freeUnavailable} onPick={addFree} />
            );
        }
        if (isBlockSlot(c)) {
            return (
                <Space orientation="vertical" size={6} style={{ width: 260 }}>
                    <Text strong>{c.block} · {c.credits} TC</Text>
                    <Select<string>
                        size="small" showSearch style={{ width: '100%' }} placeholder="Chọn môn trong khối"
                        value={undefined} optionFilterProp="label" options={options}
                        onChange={code => { swap(c.code, code, semester); setSelected(null); }}
                    />
                </Space>
            );
        }
        const prereqs = prerequisites.get(c.code) ?? [];
        const missing = new Set(missingPrereqs(c.code, semester));
        return (
            <Space orientation="vertical" size={4} style={{ width: 260 }}>
                <Text strong>{c.code} · {courseName(c.code)}</Text>
                <Text type="secondary" style={{ fontSize: 12 }}>{c.credits} TC · {REASON_LABEL[c.reason] ?? c.reason}</Text>
                <Select<string>
                    size="small" style={{ width: '100%' }} placeholder="Chuyển sang kỳ…" value={undefined}
                    options={moveOptions(c.code, semester)} aria-label={`Chuyển ${c.code} sang kỳ`}
                    popupMatchSelectWidth={false}
                    onChange={to => { pin(c.code, to, `Chuyển ${c.code} vào ${to}`); setSelected(null); }}
                />
                <Button size="small" type="text" block style={{ textAlign: 'left' }} icon={pinned ? <LuPinOff /> : <LuPin />}
                    onClick={() => { if (pinned) unpin(c.code); else pin(c.code, semester, `Ghim ${c.code} vào ${semester}`); setSelected(null); }}>
                    {pinned ? 'Bỏ ghim' : `Ghim vào kỳ ${semester}`}
                </Button>
                {!c.slot && (
                    <Button size="small" type="text" block style={{ textAlign: 'left' }} icon={<LuCircleX />}
                        onClick={() => { toggleFail(c.code, semester); setSelected(null); }}>
                        {failedHere ? 'Bỏ giả định rớt' : 'Giả định rớt kỳ này'}
                    </Button>
                )}
                <Button size="small" type="text" block style={{ textAlign: 'left' }} icon={<LuCalendarX />}
                    onClick={() => markNotOffered(c.code, semester)}>
                    Kỳ {semester} không mở môn này
                </Button>
                {chosenFree && (
                    <Button size="small" type="text" block style={{ textAlign: 'left' }} icon={<LuX />}
                        onClick={() => { removeFree(c.code); setSelected(null); }}>
                        Bỏ môn này khỏi ô tự do
                    </Button>
                )}
                {options && options.some(g => g.options.length) && (
                    <Select<string>
                        size="small" showSearch style={{ width: '100%' }}
                        placeholder={c.slot ? 'Chọn môn trong khối' : 'Đổi môn khác cùng khối'}
                        value={undefined} optionFilterProp="label" options={options}
                        onChange={code => { swap(c.code, code, semester); setSelected(null); }}
                    />
                )}
                {prereqs.length > 0 && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        Tiên quyết: {prereqs.map((p, i) => (
                            <span key={p} style={{ color: missing.has(p) ? ERROR : undefined }}>
                                {i ? ', ' : ''}{p} {missing.has(p) ? '✕' : '✓'}
                            </span>
                        ))}
                    </Text>
                )}
            </Space>
        );
    };

    /** Thẻ môn: mã (đậm) + tên; viền + nền theo trạng thái. Bấm để chuyển kỳ / chỉnh, rê chuột xem chi tiết. */
    const courseCard = (key: string, c: PlanCourse, semester: string, moved: boolean) => {
        const free = c.reason === 'free_elective';
        const slot = isBlockSlot(c);
        const isSelected = selected === key;
        const failedNow = scenario.assumedFail.some(a => a.course_code === c.code && a.semester_code === semester);
        const pinnedHere = pinnedAt.get(c.code) === semester;
        const warn = warningsOf(c.code, semester).length > 0;
        const status: CardStatus = failedNow ? 'failed' : pinnedHere ? 'pinned' : 'todo';
        const body = (
            <div onClick={() => setSelected(isSelected ? null : key)}
                style={cardStyle(status, { dashed: free || slot, selected: isSelected })}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                    <Text strong style={{ fontSize: 13 }}>
                        {free ? 'Tự chọn tự do' : slot ? 'Tự chọn' : c.code}
                    </Text>
                    <span style={{ flex: 1 }} />
                    {warn && <LuCircleAlert size={12} color={WARNING} aria-label="Có lưu ý" />}
                    {moved && <span style={{ color: 'var(--brand)', fontSize: 16, lineHeight: 1 }} title="Đã chuyển, chưa giải">●</span>}
                    {pinnedHere && <LuPin size={11} color="var(--status-pinned-border)" />}
                    {failedNow && <LuCircleX size={11} color="var(--status-failed-border)" />}
                </div>
                <Text type="secondary" style={{ fontSize: 12, lineHeight: 1.3, display: '-webkit-box', WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                    {free ? `Còn ${c.credits} TC · chọn môn bất kỳ` : slot ? `${c.block} · ${c.credits} TC` : courseName(c.code)}
                </Text>
            </div>
        );
        // Cây phần tử giữ nguyên khi chọn / bỏ chọn (không đổi Tooltip ↔ Popover) để thẻ không bị dựng lại.
        // Popover gắn ngay cạnh thẻ thay vì cuối <body>, nên lúc mở không kéo trang lên đầu.
        return (
            <Popover
                key={key} open={isSelected} trigger="click" placement="bottomLeft" destroyOnHidden
                getPopupContainer={trigger => trigger.parentElement ?? document.body}
                content={isSelected ? actions(c, semester) : null}
                onOpenChange={v => { if (!v) setSelected(s => (s === key ? null : s)); }}
            >
                <Tooltip title={isSelected ? null : details(c, semester, moved)} mouseEnterDelay={0.3}>{body}</Tooltip>
            </Popover>
        );
    };

    const failedCard = (c: PlanCourse, semester: string) => (
        <Tooltip key={`fail-${c.code}`} title={details(c, semester, false, true)}>
            <div style={{ ...cardStyle('failed'), cursor: 'default' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                    <Text delete strong style={{ fontSize: 13 }}>{c.code}</Text>
                    <span style={{ flex: 1 }} />
                    <Button size="small" type="text" icon={<LuUndo2 />} aria-label={`Bỏ giả định rớt ${c.code}`}
                        style={{ height: 18, width: 18, minWidth: 18 }} onClick={() => toggleFail(c.code, semester)} />
                </div>
                <Text style={{ fontSize: 12, color: 'var(--status-failed-border)' }}>Rớt (giả định)</Text>
            </div>
        </Tooltip>
    );

    const warningLine = (w: PlanWarningItem): ReactNode => (
        <div key={w.text} style={{ fontSize: 12, color: WARNING, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span>⚠ {w.course ? `${w.course}: ` : ''}{w.message}{w.rule ? ` (${w.rule})` : ''}</span>
            {w.confirm && (
                <Button size="small" onClick={() => onConfirm(w)}>{w.confirm === 'offered' ? 'Kỳ này có mở' : 'Mình đạt rồi'}</Button>
            )}
        </div>
    );

    /** Menu "⋯" của một kỳ: nghỉ / học hè và số TC muốn. */
    const semesterMenu = (code: string, off: boolean, target: number | undefined) => (
        <Popover
            trigger="click" placement="bottomLeft"
            content={(
                <Space orientation="vertical" size={10} style={{ width: 200 }}>
                    <Checkbox checked={isSummer(code) ? !off : off} onChange={e => toggleOff(code, e.target.checked)}>
                        {isSummer(code) ? 'Học hè kỳ này' : 'Nghỉ kỳ này'}
                    </Checkbox>
                    <Space size={6}>
                        <Text>Muốn</Text>
                        <InputNumber size="small" min={1} max={30} placeholder="—" style={{ width: 64 }} value={target ?? null}
                            aria-label={`Số TC muốn ở ${code}`} onChange={v => setTarget(code, v == null ? null : Number(v))} />
                        <Text>TC</Text>
                    </Space>
                    <Text type="secondary" style={{ fontSize: 12 }}>Để trống = để bộ giải tự chọn.</Text>
                </Space>
            )}
        >
            <Button size="small" type="text" icon={<LuEllipsis />} aria-label={`Cài đặt kỳ ${code}`} />
        </Popover>
    );

    return (
        <div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', fontSize: 12, marginBottom: 4 }}>
                <Text type="secondary" style={{ fontSize: 12 }}>Bấm thẻ để chuyển kỳ, ghim, đổi môn, giả định rớt.</Text>
                {([['todo', 'Chưa học'], ['doing', 'Đang học'], ['pinned', 'Ghim'], ['failed', 'Rớt']] as const).map(([s, label]) => (
                    <Space key={s} size={4}>
                        <span style={{ display: 'inline-block', width: 12, height: 12, borderRadius: 3,
                            border: `1px solid ${TONE[s].border}`, background: TONE[s].background }} />
                        <Text type="secondary" style={{ fontSize: 12 }}>{label}</Text>
                    </Space>
                ))}
                <Text type="secondary" style={{ fontSize: 12 }}>
                    <span style={{ color: 'var(--brand)' }}>●</span> đã chuyển, chưa giải · <LuCircleAlert size={11} color={WARNING} /> có lưu ý
                </Text>
            </div>
            <CurrentSemesterRow current={current} inProgress={inProgress} outside={outside} scenario={scenario} onChange={onChange} />
            {semesters.map(code => {
                const summer = isSummer(code);
                const off = summer ? !scenario.summers.includes(code) : scenario.skipped.includes(code);
                const list = [...cards.entries()].filter(([, c]) => c.semester === code);
                const failedHere = failedCards.filter(f => f.semester === code);
                const load = list.reduce((sum, [, c]) => sum + c.course.credits, 0) + failedHere.reduce((sum, f) => sum + f.course.credits, 0);
                const target = scenario.targets[code];
                const blocked = scenario.notOffered.filter(n => n.semester_code === code);
                // Cảnh báo của kỳ, và cảnh báo môn cần sinh viên bấm xác nhận (vd "Kỳ này có mở"), hiện ngay trên hàng.
                const notes = [...warningsOf(undefined, code), ...warnings.filter(w => w.semester === code && w.course && w.confirm)];
                const rowStyle = {
                    display: 'grid', gridTemplateColumns: '140px minmax(0, 1fr)', gap: 12, alignItems: 'start',
                    borderTop: '1px solid var(--border-soft)',
                } as const;

                if (off && list.length === 0 && failedHere.length === 0) {
                    // M5: kỳ tắt thu thành một dòng.
                    return (
                        <div key={code} style={{ ...rowStyle, padding: '6px 8px', alignItems: 'center' }}>
                            <Text type="secondary">{code}{summer ? ' · hè' : ''}</Text>
                            <Space size={8} wrap>
                                <Text type="secondary" style={{ fontSize: 12 }}>{summer ? 'Không học hè' : 'Đang nghỉ kỳ này'}</Text>
                                <Button size="small" onClick={() => toggleOff(code, summer)}>{summer ? '+ Học hè kỳ này' : 'Bật lại'}</Button>
                            </Space>
                        </div>
                    );
                }
                return (
                    <div key={code} style={{ ...rowStyle, padding: '12px 8px' }}>
                        <div>
                            <Space size={4} align="center">
                                <Text strong style={{ fontSize: 18, lineHeight: 1.2 }}>{code}</Text>
                                {summer && <Tag color="orange" style={{ marginInlineEnd: 0 }}>Hè</Tag>}
                                {semesterMenu(code, off, target)}
                            </Space>
                            <div>
                                <Text type="secondary" style={{ fontSize: 12 }}>
                                    {load}{target != null ? ` / muốn ${target}` : ''} TC
                                    {code === firstActive ? ' · kỳ tới' : ''}
                                    {off ? (summer ? ' · chưa bật hè' : ' · đang nghỉ') : ''}
                                </Text>
                            </div>
                        </div>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'stretch' }}>
                            {(notes.length > 0 || blocked.length > 0) && (
                                <div style={{ flexBasis: '100%', display: 'flex', flexDirection: 'column', gap: 4 }}>
                                    {notes.map(warningLine)}
                                    {blocked.length > 0 && (
                                        <Space size={4} wrap>
                                            {blocked.map(n => (
                                                <Tag key={n.course_code} closable icon={<LuCalendarX />}
                                                    onClose={() => set({ notOffered: scenario.notOffered.filter(x => x !== n) }, `${n.course_code} mở lại ở ${code}`)}>
                                                    {n.course_code} không mở
                                                </Tag>
                                            ))}
                                        </Space>
                                    )}
                                </div>
                            )}
                            {failedHere.map(f => failedCard(f.course, code))}
                            {list.map(([key, c]) => courseCard(key, c.course, code, c.moved))}
                            {list.length === 0 && failedHere.length === 0 && (
                                <Text type="secondary" style={{ fontSize: 12, alignSelf: 'center' }}>Chưa có môn</Text>
                            )}
                        </div>
                    </div>
                );
            })}
        </div>
    );
};

export default SemesterBoard;
