import type { CourseAtSemester, PlanFix, PlanSolver, SolvePlanPayload } from '@/types';
import { normalizePriorities, priorityPayload, DEFAULT_PRIORITIES, type PriorityItem } from './priorities';

export const SOLVER_NAMES: Record<PlanSolver, string> = {
    cpsat: 'CP-SAT',
    clingo: 'Clingo',
    greedy: 'Greedy',
};

/** Môn chọn cho ô tự chọn tự do; tên và TC để bảng hiện môn và trừ ô ngay, trước khi Giải. */
export interface FreeChoice extends CourseAtSemester {
    name?: string;
    credits?: number;
}

/**
 * Mọi lựa chọn what-if của sinh viên trên trang Gợi ý (giai đoạn 12, mục 12.2 của docs/02-ke-hoach.md).
 * Lưu vào tài khoản (`PUT /plans/settings`). Chỉ bấm Giải mới gửi cho bộ giải (W6, W10).
 */
export interface Scenario {
    solver?: PlanSolver;
    maxCredits?: number;
    targetCredits?: number;
    graduateBy?: string;
    /** E1, E6: đậu/rớt môn đang học. */
    results: Record<string, 'pass' | 'fail'>;
    /** E4: kỳ hè muốn học. */
    summers: string[];
    /** E2: ghim (chuyển môn sang kỳ khác cũng là ghim). */
    locked: CourseAtSemester[];
    /** E7: kỳ không mở môn. */
    notOffered: CourseAtSemester[];
    wanted: string[];
    /** E8: ưu tiên (3 mục hiện ra). */
    priorities: PriorityItem[];
    /** E5: kỳ chính nghỉ. */
    skipped: string[];
    /** E3: số TC muốn từng kỳ. */
    targets: Record<string, number>;
    /** E6, W1: giả định rớt môn trong lộ trình tương lai. */
    assumedFail: CourseAtSemester[];
    /** E7, W2: "kỳ này có mở" (gỡ cảnh báo lịch sử mở lớp). */
    offered: CourseAtSemester[];
    /** E10, T62: môn bất kỳ chọn cho ô tự chọn tự do. */
    freeChoices: FreeChoice[];
}

export const EMPTY_SCENARIO: Scenario = {
    solver: 'cpsat',
    results: {}, summers: [], locked: [], notOffered: [], wanted: [], priorities: DEFAULT_PRIORITIES,
    skipped: [], targets: {}, assumedFail: [], offered: [], freeChoices: [],
};

const list = <T>(v: unknown): T[] => (Array.isArray(v) ? v as T[] : []);

/** Cài đặt cũ (thiếu trường mới, còn "khóa kỳ", ưu tiên kiểu cũ): lấy mặc định, không làm hỏng trang. */
export const normalizeScenario = (raw: unknown): Scenario => {
    const s = (raw && typeof raw === 'object' ? raw : {}) as Partial<Scenario>;
    return {
        solver: s.solver === 'greedy' || s.solver === 'clingo' ? s.solver : 'cpsat',
        maxCredits: s.maxCredits, targetCredits: s.targetCredits,
        graduateBy: typeof s.graduateBy === 'string' ? s.graduateBy : undefined,
        results: s.results && typeof s.results === 'object' ? s.results : {},
        summers: list(s.summers), locked: list(s.locked), notOffered: list(s.notOffered), wanted: list(s.wanted),
        priorities: normalizePriorities(s.priorities),
        skipped: list(s.skipped),
        targets: s.targets && typeof s.targets === 'object' ? s.targets : {},
        assumedFail: list(s.assumedFail), offered: list(s.offered), freeChoices: list(s.freeChoices),
    };
};

const complete = (items: CourseAtSemester[]) => items.filter(i => i.course_code && i.semester_code);

export const buildPayload = (s: Scenario, previousPlan?: Record<string, string> | null): SolvePlanPayload => {
    const { order, disabled } = priorityPayload(s.priorities);
    return {
        solver: s.solver ?? 'cpsat',
        ...(s.maxCredits ? {max_credits: s.maxCredits} : {}),
        ...(s.graduateBy ? { graduate_by: s.graduateBy } : {}),
        in_progress_results: s.results,
        locked: complete(s.locked),
        not_offered: complete(s.notOffered),
        summer_opt_in: s.summers,
        skip_semesters: s.skipped,
        target_semester_credits: s.targetCredits,
        semester_targets: s.targets,
        assumed_fail: complete(s.assumedFail),
        offered: complete(s.offered),
        free_choices: complete(s.freeChoices).map(({ course_code, semester_code }) => ({ course_code, semester_code })),
        preferences: { wanted_courses: s.wanted, order, disabled },
        ...(previousPlan ? { previous_plan: previousPlan } : {}),
    };
};

const same = (a: CourseAtSemester, code?: string, sem?: string) =>
    a.course_code === code && (sem === undefined || a.semester_code === sem);

/** M11: áp dụng một cách gỡ bộ giải đề xuất. */
export const applyFix = (s: Scenario, fix: PlanFix): Scenario => {
    switch (fix.kind) {
        case 'unpin': return { ...s, locked: s.locked.filter(l => !same(l, fix.course, fix.semester)) };
        case 'unskip': return { ...s, skipped: s.skipped.filter(x => x !== fix.semester) };
        case 'remove_not_offered': return { ...s, notOffered: s.notOffered.filter(n => !same(n, fix.course, fix.semester)) };
        case 'remove_target': {
            const targets = { ...s.targets };
            delete targets[fix.semester ?? ''];
            return { ...s, targets };
        }
        case 'remove_assumed_fail': return { ...s, assumedFail: s.assumedFail.filter(a => a.course_code !== fix.course) };
        case 'assume_pass': return fix.course ? { ...s, results: { ...s.results, [fix.course]: 'pass' } } : s;
        case 'enable_summer': return fix.semester && !s.summers.includes(fix.semester)
            ? { ...s, summers: [...s.summers, fix.semester] } : s;
        case 'remove_max_credits': return { ...s, maxCredits: undefined };
        case 'remove_graduate_by': return { ...s, graduateBy: undefined };
        default: return s;
    }
};

/** Mô tả giả định của một kịch bản, để so hai bản (M16). */
export const describeScenario = (s: Scenario, label: (id: string) => string): [string, string][] => {
    const pairs = (items: CourseAtSemester[]) => items.map(i => `${i.course_code} (${i.semester_code})`).join(', ') || 'không';
    return [
        ['Bộ giải', SOLVER_NAMES[s.solver ?? 'cpsat']],
        ['Trần tín chỉ', String(s.maxCredits ?? 'Theo CTĐT')],
        ['Mục tiêu kỳ chính', String(s.targetCredits ?? 'Tự động')],
        ['Học hè', s.summers.join(', ') || 'không'],
        ['Nghỉ kỳ', s.skipped.join(', ') || 'không'],
        ['Số TC muốn', Object.entries(s.targets).map(([k, v]) => `${k}: ${v}`).join(', ') || 'không'],
        ['Ghim', pairs(s.locked)],
        ['Môn đang học', Object.entries(s.results).map(([k, v]) => `${k} ${v === 'pass' ? 'đậu' : 'rớt'}`).join(', ') || 'không có'],
        ['Giả định rớt', pairs(s.assumedFail)],
        ['Không mở', pairs(s.notOffered)],
        ['Báo có mở', pairs(s.offered)],
        ['Ô tự chọn tự do', pairs(s.freeChoices)],
        ['Ưu tiên', s.priorities.filter(p => p.on).map(p => label(p.id)).join(' > ') || 'không'],
        ['Học xong trước', s.graduateBy ?? 'không'],
    ];
};

/** Một chỗ sửa so với kịch bản của lần giải gần nhất; `revert` bỏ riêng chỗ đó (khối "Thay đổi chưa giải"). */
export interface ScenarioChange {
    key: string;
    /** Loại chỗ sửa (tên trường của kịch bản), để giao diện chọn biểu tượng. */
    kind: keyof Scenario;
    label: string;
    revert: (s: Scenario) => Scenario;
}

type PairField = 'locked' | 'notOffered' | 'offered' | 'assumedFail' | 'freeChoices';
type ListField = 'summers' | 'skipped' | 'wanted';
const pairKey = (i: CourseAtSemester) => `${i.course_code}@${i.semester_code}`;

const PAIR_LABEL: Record<PairField, [(i: CourseAtSemester) => string, (i: CourseAtSemester) => string]> = {
    locked: [i => `Ghim ${i.course_code} vào ${i.semester_code}`, i => `Bỏ ghim ${i.course_code} (${i.semester_code})`],
    notOffered: [i => `${i.course_code} không mở ở ${i.semester_code}`, i => `${i.course_code} mở lại ở ${i.semester_code}`],
    offered: [i => `${i.course_code} có mở ở ${i.semester_code}`, i => `Bỏ báo ${i.course_code} có mở ở ${i.semester_code}`],
    assumedFail: [i => `Giả định rớt ${i.course_code} ở ${i.semester_code}`, i => `Bỏ giả định rớt ${i.course_code}`],
    freeChoices: [i => `Chọn ${i.course_code} cho ô tự do (${i.semester_code})`, i => `Bỏ ${i.course_code} khỏi ô tự do`],
};
const LIST_LABEL: Record<ListField, [(v: string) => string, (v: string) => string]> = {
    summers: [v => `Học hè ${v}`, v => `Không học hè ${v}`],
    skipped: [v => `Nghỉ ${v}`, v => `Không nghỉ ${v}`],
    wanted: [v => `Muốn học ${v}`, v => `Bỏ muốn học ${v}`],
};

/** Liệt kê từng chỗ khác giữa `base` (kịch bản đã giải) và `cur`, mỗi chỗ hoàn tác riêng được. */
export const scenarioChanges = (base: Scenario, cur: Scenario): ScenarioChange[] => {
    const out: ScenarioChange[] = [];
    if ((base.solver ?? 'cpsat') !== (cur.solver ?? 'cpsat')) {
        out.push({key:'solver',kind:'solver',label:'Đổi bộ giải',revert:s=>({...s,solver:base.solver})});
    }
    for (const field of Object.keys(PAIR_LABEL) as PairField[]) {
        const before = new Set(base[field].map(pairKey));
        const after = new Set(cur[field].map(pairKey));
        const [addLabel, removeLabel] = PAIR_LABEL[field];
        for (const item of cur[field].filter(i => !before.has(pairKey(i)))) {
            out.push({ key: `${field}+${pairKey(item)}`, kind: field, label: addLabel(item),
                revert: s => ({ ...s, [field]: s[field].filter(i => pairKey(i) !== pairKey(item)) }) });
        }
        for (const item of base[field].filter(i => !after.has(pairKey(i)))) {
            out.push({ key: `${field}-${pairKey(item)}`, kind: field, label: removeLabel(item),
                revert: s => ({ ...s, [field]: [...s[field].filter(i => !(field === 'locked' && i.course_code === item.course_code)), item] }) });
        }
    }
    for (const field of Object.keys(LIST_LABEL) as ListField[]) {
        const [addLabel, removeLabel] = LIST_LABEL[field];
        for (const v of cur[field].filter(x => !base[field].includes(x))) {
            out.push({ key: `${field}+${v}`, kind: field, label: addLabel(v), revert: s => ({ ...s, [field]: s[field].filter(x => x !== v) }) });
        }
        for (const v of base[field].filter(x => !cur[field].includes(x))) {
            out.push({ key: `${field}-${v}`, kind: field, label: removeLabel(v), revert: s => ({ ...s, [field]: [...s[field], v] }) });
        }
    }
    for (const sem of new Set([...Object.keys(base.targets), ...Object.keys(cur.targets)])) {
        const was = base.targets[sem];
        const now = cur.targets[sem];
        if (was === now) continue;
        out.push({
            key: `targets:${sem}`,
            kind: 'targets',
            label: now == null ? `Bỏ số TC muốn ở ${sem}` : `Muốn ${now} TC ở ${sem}`,
            revert: s => {
                const targets = { ...s.targets };
                if (was == null) delete targets[sem]; else targets[sem] = was;
                return { ...s, targets };
            },
        });
    }
    for (const code of new Set([...Object.keys(base.results), ...Object.keys(cur.results)])) {
        const was = base.results[code] ?? 'pass';
        const now = cur.results[code] ?? 'pass';
        if (was === now) continue;
        out.push({ key: `results:${code}`, kind: 'results', label: `${code}: ${now === 'pass' ? 'đậu' : 'rớt'}`,
            revert: s => ({ ...s, results: { ...s.results, [code]: was } }) });
    }
    for (const kind of ['maxCredits','targetCredits'] as const) {
        if (base[kind] !== cur[kind]) out.push({key: kind, kind,
            label: kind === 'maxCredits' ? 'Đổi trần tín chỉ' : 'Đổi mục tiêu kỳ chính',
            revert: s => ({ ...s, [kind]: base[kind] })});
    }
    if (base.graduateBy !== cur.graduateBy) {
        out.push({ key: 'graduateBy', kind: 'graduateBy', label: cur.graduateBy ? `Học xong trước ${cur.graduateBy}` : 'Bỏ hạn tốt nghiệp',
            revert: s => ({ ...s, graduateBy: base.graduateBy }) });
    }
    if (JSON.stringify(base.priorities) !== JSON.stringify(cur.priorities)) {
        out.push({ key: 'priorities', kind: 'priorities', label: 'Đổi thứ tự / bật tắt ưu tiên', revert: s => ({ ...s, priorities: base.priorities }) });
    }
    return out;
};
