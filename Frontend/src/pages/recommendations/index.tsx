import { ApiError } from '@/utils/error';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, Badge, Button, Card, Drawer, Empty, Grid, Input, InputNumber, Modal, Popconfirm, Select, Space, Tabs, Tag, Typography } from 'antd';
import type { ReactNode } from 'react';
import {
    LuCalendarCheck, LuCalendarX, LuCircleAlert, LuCircleX, LuFlag, LuGauge, LuHeart, LuListOrdered, LuPanelRightClose,
    LuPanelRightOpen, LuPause, LuPencil, LuPin, LuPlay, LuSave, LuStar, LuSun, LuUndo2, LuUserCheck,
} from 'react-icons/lu';
import { Link } from 'react-router';
import { EmptyState, IOutLinedBtn, ISolidBtn, PageHeader, TablePageSkeleton } from '@/components';
import { getCurriculum, listCourseGroups, listCourseRelations, listCurriculumCourses } from '@/apis/curriculum';
import { bulkUpsertMyCourses } from '@/apis/student';
import { getPlannerSettings, savePlannerSettings, solvePlan } from '@/apis/planner';
import { getMyProfile, listMyCourses } from '@/apis/student';
import { useApiMutation, useApiQuery } from '@/hooks';
import { STUDENT_COURSE_STATUS, type PlanFix, type PlanResult, type PlanWarningItem, type SolvePlanPayload } from '@/types';
import { currentSemester, semesterLabel, toSemesterCode, parseSemester } from '@/utils/semester';
import ComparePanel, { type CompareItem } from './ComparePanel';
import { KpiStrip, ResultDetails, StatusBlock } from './PlanResultView';
import PriorityList from './PriorityList';
import SemesterBoard, { type BlockChoice, CurrentSemesterRow } from './SemesterBoard';
import { applyFix, buildPayload, EMPTY_SCENARIO, normalizeScenario, scenarioChanges, SOLVER_NAMES, type Scenario } from './scenario';
import {
    addPlan, baselineKey, loadBaseline, MAX_PLANS, planOf, recommendedSemester, teachingPlan, trimResult,
    type Baseline, type SavedPlan,
} from './whatIf';

const { Text } = Typography;

/**
 * Trang Gợi ý. Bố cục:
 * - Thanh lệnh dính trên cùng: Giải, Hoàn tác, trạng thái, bản đang xem, Lưu thành bản.
 * - Dải 3 số tóm tắt + ngăn kéo "Chi tiết kết quả" (mọi thứ chỉ để đọc).
 * - Bảng kỳ ở giữa; ngăn bên chỉ chứa đầu vào cho bộ giải và danh sách "Thay đổi chưa giải".
 * - Tab thứ hai gộp bản đã lưu và so sánh.
 * Mọi lựa chọn là kịch bản what-if; **chỉ bấm Giải mới gọi bộ giải**, kể cả lúc mở trang.
 * Trạng thái trang lưu trong tài khoản (`PUT /plans/settings`, kế hoạch và kịch bản theo ERD).
 */

type Plan = SavedPlan<Scenario>;
interface SavedSettings {
    scenario?: unknown;
    /** Kịch bản của lần giải gần nhất: để liệt kê "Thay đổi chưa giải". */
    solved?: unknown;
    /** Thay đổi chưa giải không nằm trong kịch bản (vd xác nhận đạt chuẩn tiếng Anh). */
    notes?: string[];
    view?: PlanResult | null;
    viewing?: string | null;
    /** Cài đặt cũ: chỉ có số chỗ đã sửa, không có chi tiết. */
    dirty?: number;
    plans?: Plan[];
    /** Cài đặt kiểu cũ: một mốc. */
    baseline?: Baseline<unknown> | null;
}

/** Các kỳ sau kỳ hiện tại (cả kỳ hè), đủ cho khoảng 5 năm. */
const upcomingSemesters = (from: string, count = 15): string[] => {
    const out: string[] = [];
    let { year, term } = parseSemester(from)!;
    for (let i = 0; i < count; i += 1) {
        term += 1;
        if (term > 3) { term = 1; year += 1; }
        out.push(toSemesterCode(year, term));
    }
    return out;
};

const newId = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
/** Lộ trình đang xem lưu kèm dữ liệu kiểm nhanh (course_facts) để mở lại trang vẫn chọn môn được. */
const viewOf = (r: PlanResult): PlanResult => ({ ...trimResult(r), course_facts: r.course_facts, credit_rules: r.credit_rules });

/** Biểu tượng cho từng loại chỗ sửa trong "Thay đổi chưa giải". */
const CHANGE_ICON: Record<keyof Scenario, ReactNode> = {
    maxCredits: <LuGauge />, targetCredits: <LuGauge />, solver: <LuPlay />, locked: <LuPin />, notOffered: <LuCalendarX />, offered: <LuCalendarCheck />, assumedFail: <LuCircleX />,
    freeChoices: <LuPencil />, summers: <LuSun />, skipped: <LuPause />, wanted: <LuHeart />, targets: <LuGauge />,
    results: <LuUserCheck />, graduateBy: <LuFlag />, priorities: <LuListOrdered />,
};

const STATUS_TAG: Record<string, { color: string; label: string }> = {
    OPTIMAL: { color: 'success', label: 'Đã giải · tốt nhất' },
    FEASIBLE: { color: 'processing', label: 'Đã giải · lộ trình hợp lệ' },
    SAT_NOT_PROVEN_OPTIMAL: { color: 'processing', label: 'Đã giải · có thể còn tốt hơn' },
    UNSAT: { color: 'error', label: 'Không giải được' },
    TIMEOUT: { color: 'warning', label: 'Hết thời gian' },
    INPUT_ERROR: { color: 'error', label: 'Dữ liệu chưa hợp lệ' },
};

const RecommendationsPage = () => {
    const screens = Grid.useBreakpoint();
    const wide = screens.lg ?? true;
    const profileQuery = useApiQuery(['my-profile'], getMyProfile);
    const curriculumId = profileQuery.data?.curriculum_id ?? undefined;
    const enabled = { enabled: Boolean(curriculumId) };
    const curriculumQuery = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId!), enabled);
    const coursesQuery = useApiQuery(['curriculum', curriculumId, 'courses'], () => listCurriculumCourses(curriculumId!), enabled);
    const groupsQuery = useApiQuery(['curriculum-groups', curriculumId], () => listCourseGroups(curriculumId!), enabled);
    const relationsQuery = useApiQuery(['curriculum-relations', curriculumId], () => listCourseRelations(curriculumId!), enabled);
    const myCoursesQuery = useApiQuery(['my-courses'], listMyCourses);
    const userId = profileQuery.data?.user_id;
    const cache = useQueryClient();
    const settingsQuery = useApiQuery(['planner-settings', userId], getPlannerSettings,
        { enabled: Boolean(userId && curriculumId), refetchOnWindowFocus: false });
    const saveQueue = useRef(Promise.resolve());
    const revision = useRef<string | undefined>(undefined);
    const previousState = useRef<string | undefined>(undefined);
    const [retry, setRetry] = useState(0);
    const lastRetry = useRef(0);

    const [scenario, setScenario] = useState<Scenario>(EMPTY_SCENARIO);
    /** Kịch bản lúc giải ra lộ trình đang xem; "Thay đổi chưa giải" = khác biệt giữa `scenario` và nó. */
    const [solved, setSolved] = useState<Scenario>(EMPTY_SCENARIO);
    /** Thay đổi chưa giải nằm ngoài kịch bản, hiện cùng danh sách (không hoàn tác ở đây được). */
    const [notes, setNotes] = useState<string[]>([]);
    const [result, setResult] = useState<PlanResult | null>(null);
    const [previousResult, setPreviousResult] = useState<PlanResult | null>(null);
    const [plans, setPlans] = useState<Plan[]>([]);
    const [viewingId, setViewingId] = useState<string | null>(null);
    const [undoStack, setUndoStack] = useState<{ scenario: Scenario; notes: string[] }[]>([]);
    const [loaded, setLoaded] = useState(false);
    const [saveError, setSaveError] = useState<string | null>(null);
    const [lastChange, setLastChange] = useState<string | null>(null);
    const [planName, setPlanName] = useState('');
    const [saveOpen, setSaveOpen] = useState(false);
    const [detailsOpen, setDetailsOpen] = useState(false);
    const [tab, setTab] = useState<'plan' | 'compare'>('plan');
    const [compare, setCompare] = useState<{ left: string; right: string }>({ left: 'current', right: 'teaching' });
    const [panelOpen, setPanelOpen] = useState(true);

    /** Mọi chỉnh sửa kịch bản: nhớ để Hoàn tác, đếm "đã sửa N chỗ, chưa kiểm". Không gọi bộ giải. */
    const change = (next: Scenario, message: string) => {
        setUndoStack(stack => [...stack.slice(-29), { scenario, notes }]);
        setScenario(next);
        setLastChange(message);
    };
    const update = (patch: Partial<Scenario>, message: string) => change({ ...scenario, ...patch }, message);
    const undo = () => {
        const last = undoStack[undoStack.length - 1];
        if (!last) return;
        setUndoStack(stack => stack.slice(0, -1));
        setScenario(last.scenario);
        setNotes(last.notes);
        setLastChange('Hoàn tác');
    };

    // Mở trang: đọc trạng thái đã lưu; KHÔNG giải. Cài đặt cũ có "mốc" thì chuyển thành một bản gắn sao.
    if (!loaded && settingsQuery.isSuccess && !settingsQuery.isPlaceholderData && profileQuery.data?.user_id && curriculumId) {
        setLoaded(true);
        const saved = (settingsQuery.data?.settings ?? null) as SavedSettings | null;
        const legacy = saved ? saved.baseline ?? null : loadBaseline<unknown>(baselineKey(profileQuery.data.user_id, curriculumId));
        const startScenario = normalizeScenario(saved?.scenario ?? legacy?.scenario);
        setScenario(startScenario);
        setSolved(saved?.solved ? normalizeScenario(saved.solved) : startScenario);
        setNotes(Array.isArray(saved?.notes) ? saved!.notes!
            : !saved?.solved && (saved?.dirty ?? 0) > 0 ? ['Có sửa từ phiên trước, chưa giải (không rõ chi tiết)'] : []);
        setResult(saved?.view ?? legacy?.result ?? null);
        setViewingId(saved?.viewing ?? null);
        const savedPlans = Array.isArray(saved?.plans) ? saved!.plans! : [];
        setPlans(savedPlans.length || !legacy ? savedPlans.map(p => ({ ...p, scenario: normalizeScenario(p.scenario) }))
            : [{ id: newId(), name: 'Mốc cũ', savedAt: legacy.savedAt, starred: true, checked: true,
                scenario: normalizeScenario(legacy.scenario), result: trimResult(legacy.result) }]);
    }

    // Tự lưu trạng thái trang vào tài khoản (không giải).
    const stateJson = JSON.stringify({ scenario, solved, view: result ? viewOf(result) : null, viewing: viewingId, notes, plans });
    useEffect(() => {
        if (!loaded || !userId) return;
        if (previousState.current === undefined) {
            // Reading a legacy draft must not migrate or overwrite it.
            revision.current = settingsQuery.data?.revision;
            previousState.current = stateJson;
            return;
        }
        if (stateJson === previousState.current && lastRetry.current === retry) return;
        const timer = setTimeout(() => {
            previousState.current = stateJson;
            lastRetry.current = retry;
            saveQueue.current = saveQueue.current.then(async () => {
                try {
                    const saved = await savePlannerSettings(JSON.parse(stateJson), revision.current);
                    revision.current = saved.revision;
                    cache.setQueryData(['planner-settings', userId], saved);
                    setSaveError(null);
                } catch (e) {
                    setSaveError(e instanceof Error ? e.message : 'Không lưu được trạng thái trang vào tài khoản.');
                }
            });
        }, 600);
        return () => clearTimeout(timer);
    }, [loaded, stateJson, userId, cache, retry, settingsQuery.data?.revision]);

    const current = currentSemester();
    const allSemesters = useMemo(() => upcomingSemesters(current), [current]);
    const mainSemesterOptions = allSemesters.filter(code => !code.endsWith('3')).map(code => ({ value: code, label: semesterLabel(code) }));

    const outsideCurriculum = useMemo(() => {
        const inCurriculum = new Set((coursesQuery.data ?? []).map(i => i.course.code));
        return new Set((myCoursesQuery.data ?? []).map(i => i.course.code).filter(code => !inCurriculum.has(code)));
    }, [coursesQuery.data, myCoursesQuery.data]);
    // Tên môn: ưu tiên chương trình và môn của sinh viên; thiếu thì lấy tên backend gắn vào kết quả,
    // để bản lưu thuộc chương trình khác vẫn hiện tên.
    const nameByCode = useMemo(() => new Map([
        ...scenario.freeChoices.filter(f => f.name).map(f => [f.course_code, f.name as string] as const),
        ...[result, ...plans.map(p => p.result)].flatMap(r => (r?.semesters ?? []).flatMap(s => s.courses))
            .filter(c => c.name).map(c => [c.code, c.name as string] as const),
        ...(myCoursesQuery.data ?? []).map(i => [i.course.code, i.course.name] as const),
        ...(coursesQuery.data ?? []).map(i => [i.course.code, i.course.name] as const),
    ]), [coursesQuery.data, myCoursesQuery.data, result, plans, scenario.freeChoices]);
    const courseName = (code: string) => nameByCode.get(code) ?? code;

    // Lộ trình đang xem được giải theo chương trình khác chương trình trong Hồ sơ (vd đổi Hồ sơ sau khi lưu bản).
    // Kết quả mới có `curriculum_code`; kết quả cũ thì đoán: có môn (không phải ô tự do) nằm ngoài chương trình lẫn môn của sinh viên.
    // Trả về mã chương trình cũ, '' nếu không biết mã, null nếu khớp.
    const curriculumCode = curriculumQuery.data?.code;
    const staleCurriculum = useMemo(() => {
        if (!result || !curriculumCode || !coursesQuery.data || !myCoursesQuery.data) return null;
        if (result.curriculum_code) return result.curriculum_code !== curriculumCode ? result.curriculum_code : null;
        const known = new Set([
            ...coursesQuery.data.map(i => i.course.code), ...myCoursesQuery.data.map(i => i.course.code),
            ...scenario.freeChoices.map(f => f.course_code),
        ]);
        return result.semesters.some(s => s.courses.some(c => c.reason !== 'free_elective' && !known.has(c.code))) ? '' : null;
    }, [result, curriculumCode, coursesQuery.data, myCoursesQuery.data, scenario.freeChoices]);
    const statusByCode = useMemo(() => new Map((myCoursesQuery.data ?? []).map(i => [i.course.code, i.status])), [myCoursesQuery.data]);
    const passed = useMemo(() => new Set((myCoursesQuery.data ?? [])
        .filter(i => i.status === STUDENT_COURSE_STATUS.COMPLETED || (i.status === STUDENT_COURSE_STATUS.IN_PROGRESS
            && scenario.results[i.course.code] !== 'fail'))
        .map(i => i.course.code)), [myCoursesQuery.data, scenario.results]);
    const inProgress = (myCoursesQuery.data ?? []).filter(item => item.status === STUDENT_COURSE_STATUS.IN_PROGRESS).map(item => item.course);
    const openCourseOptions = (coursesQuery.data ?? [])
        .filter(item => statusByCode.get(item.course.code) !== STUDENT_COURSE_STATUS.COMPLETED)
        .map(item => ({ value: item.course.code, label: `${item.course.code} · ${item.course.name}` }));

    // Ô khối: khối gốc → các khối con (chuyên ngành) → môn; môn đã đạt không hiện.
    const blockChoices = useMemo(() => {
        const out = new Map<string, BlockChoice[]>();
        const groups = groupsQuery.data ?? [];
        const opt = (g: (typeof groups)[number]) => g.members.filter(m => !passed.has(m.course.code))
            .map(m => ({ value: m.course.code, label: `${m.course.code} · ${m.course.name}`, credits: m.course.credits }));
        for (const root of groups.filter(g => g.kind === 'elective' && g.pool_scope === 'listed' && !g.parent_group_id)) {
            const children = groups.filter(g => g.parent_group_id === root.id);
            const inChild = new Set(children.flatMap(c => c.members.map(m => m.course.code)));
            const list: BlockChoice[] = children.map(c => ({ group: c.name.replace(`${root.name} - `, ''), options: opt(c) }));
            const rest = opt(root).filter(o => !inChild.has(o.value));
            if (rest.length) list.push({ group: children.length ? 'Môn khác của khối' : root.name, options: rest });
            out.set(root.name, list.filter(g => g.options.length));
        }
        return out;
    }, [groupsQuery.data, passed]);
    const prerequisites = useMemo(() => {
        const m = new Map<string, string[]>();
        for (const r of relationsQuery.data ?? []) {
            if (r.type !== 'prerequisite' && r.type !== 'corequisite') continue;
            m.set(r.course_code, [...(m.get(r.course_code) ?? []), r.related_course_code]);
        }
        return m;
    }, [relationsQuery.data]);

    const starred = plans.find(p => p.starred) ?? null;
    const solve = useApiMutation({
        mutationFn: ({ payload }: { payload: SolvePlanPayload; scenario: Scenario }) => solvePlan(payload),
        onSuccess: (data, vars) => {
            if (result && result.semesters.length) setPreviousResult(result);
            setResult(data);
            setSolved(vars.scenario);
            setNotes([]);
            setViewingId(null);
        },
    });
    const runSolve = (s: Scenario = scenario) => {
        setLastChange(null);
        solve.mutate({ payload: buildPayload(s, starred ? planOf(starred.result) : null), scenario: s });
    };
    const onApplyFix = (fix: PlanFix) => {
        const next = applyFix(scenario, fix);
        change(next, fix.label);
        runSolve(next);
    };

    // Kế hoạch giảng dạy và dữ liệu cho chỉ số so sánh.
    const cohort = curriculumQuery.data?.cohort ?? 0;
    const recommended = useMemo(() => new Map((coursesQuery.data ?? [])
        .map(i => [i.course.code, recommendedSemester(cohort, i.recommended_year, i.recommended_term)] as const)
        .filter((e): e is readonly [string, string] => !!e[1])), [coursesQuery.data, cohort]);
    const required = useMemo(() => new Set((result?.semesters ?? []).flatMap(s => s.courses)
        .filter(c => c.reason === 'required').map(c => c.code)), [result]);
    const remaining = useMemo(() => {
        const facts = result?.course_facts;
        return (coursesQuery.data ?? []).filter(i => (facts ? i.course.code in facts : !passed.has(i.course.code)))
            .map(i => ({ code: i.course.code, credits: i.course.credits, semester: recommended.get(i.course.code) ?? null }));
    }, [coursesQuery.data, result, passed, recommended]);

    if (profileQuery.isLoading && !profileQuery.data) return <TablePageSkeleton />;
    if (curriculumId && !loaded) return settingsQuery.isError
        ? <Alert type="error" title="Không tải được kế hoạch đã lưu" action={<Button onClick={() => void settingsQuery.refetch()}>Thử lại</Button>} />
        : <TablePageSkeleton />;

    if (!curriculumId) {
        return (
            <section>
                <PageHeader title="Gợi ý học phần" subtitle="Bộ giải xếp các môn còn lại vào từng kỳ theo quy định và lựa chọn của bạn." />
                <Card>
                    <EmptyState title="Chưa chọn chương trình đào tạo"
                        description="Nhập tiến độ từ myBK ở trang Môn học để web nhận chương trình của bạn."
                        action={<Link to="/courses"><ISolidBtn>Tới trang Môn học</ISolidBtn></Link>} />
                </Card>
            </section>
        );
    }

    // Cảnh báo gắn được vào môn / kỳ thì hiện trên bảng; "Chi tiết kết quả" chỉ còn phần chung.
    const changes = scenarioChanges(solved, scenario);
    const pendingCount = changes.length + notes.length;
    const warningItems = pendingCount ? [] : result?.warning_items ?? [];
    const onBoard = new Set((result?.warning_items ?? []).map(w => w.text));
    const shownResult = result && { ...result, warnings: (result.warnings ?? []).filter(w => !onBoard.has(w)) };
    const confirmCondition = (item: PlanWarningItem) => {
        if (item.confirm === 'offered' && item.course && item.semester) {
            update({ offered: [...scenario.offered.filter(o => !(o.course_code === item.course && o.semester_code === item.semester)),
                { course_code: item.course, semester_code: item.semester }] }, `${item.course} có mở ở ${item.semester}`);
            return;
        }
        const condition = (myCoursesQuery.data ?? []).find(i => (item.confirm === 'english' ? i.course.code.startsWith('ENG_GC') : false));
        if (!condition) {
            Modal.info({ title: 'Bạn xác nhận ở trang Môn học → Hiệu chỉnh nhé', okText: 'OK' });
            return;
        }
        Modal.confirm({
            title: 'Bạn đã đạt chuẩn tiếng Anh tốt nghiệp?',
            content: 'Web ghi vào tài khoản của bạn. Sửa lại được ở trang Môn học → Hiệu chỉnh. Bấm Giải để cập nhật lộ trình.',
            okText: 'Đúng, mình đạt rồi', cancelText: 'Hủy',
            onOk: async () => {
                await bulkUpsertMyCourses([{ course_id: condition.course_id, status: STUDENT_COURSE_STATUS.COMPLETED }]);
                await myCoursesQuery.refetch();
                setNotes(list => [...list, 'Bạn xác nhận đạt chuẩn tiếng Anh']);
                setLastChange('Bạn xác nhận đạt chuẩn tiếng Anh');
            },
        });
    };
    // Bảng hiện tới kỳ tốt nghiệp + 3 kỳ (ít nhất 6), đủ chỗ chuyển môn ra sau.
    const lastIndex = Math.max(
        allSemesters.indexOf(result?.graduation_semester ?? ''),
        ...scenario.locked.map(l => allSemesters.indexOf(l.semester_code)),
        ...Object.keys(scenario.targets).map(code => allSemesters.indexOf(code)),
    );
    const shown = allSemesters.slice(0, Math.max(6, lastIndex + 4));


    let suffix = plans.length + 1;
    while (plans.some(p => p.name === `Bản ${suffix}`)) suffix++;
    const defaultName = `Bản ${suffix}`;
    const duplicate = plans.some(p => p.name === planName.trim());
    const savePlan = () => {
        if (!result || duplicate) return;
        const name = planName.trim() || defaultName;
        const id = newId();
        setPlans(list => addPlan(list, {
            id, name, savedAt: new Date().toISOString(), starred: false, checked: pendingCount === 0, scenario, result: trimResult(result),
        }));
        setViewingId(id);
        setPlanName('');
        setSaveOpen(false);
        setLastChange(`Đã thêm "${name}" vào danh sách`);
    };
    const openPlan = (p: Plan) => {
        setUndoStack(stack => [...stack.slice(-29), { scenario, notes }]);
        setScenario(p.scenario);
        setSolved(p.scenario);
        setNotes(p.checked ? [] : ['Bản này lưu lúc có sửa chưa giải']);
        setResult(p.result);
        setPreviousResult(null);
        setViewingId(p.id);
        setTab('plan');
        setLastChange(`Mở "${p.name}"`);
    };

    /* ------------------------------ Thanh lệnh ------------------------------ */
    const statusTag = solve.isPending
        ? <Tag color="processing">Đang giải…</Tag>
        : !result
            ? <Tag>Chưa giải</Tag>
            : pendingCount > 0
                ? (
                    <Tag color="warning" style={{ cursor: 'pointer' }} title="Xem danh sách Thay đổi chưa giải"
                        onClick={() => setPanelOpen(true)}>
                        Đã sửa {pendingCount} chỗ, chưa kiểm
                    </Tag>
                )
                : <Tag color={STATUS_TAG[result.status]?.color}>{STATUS_TAG[result.status]?.label ?? result.status}</Tag>;

    const commandBar = (
        <Card size="small" style={{ position: 'sticky', top: 'var(--topbar-height)', zIndex: 10, boxShadow: 'var(--shadow-soft)' }}>
            <Space wrap style={{ width: '100%', justifyContent: 'space-between' }}>
                <Space wrap>
                    <Select aria-label="Bộ giải" value={scenario.solver ?? 'cpsat'} style={{width:128}}
                        options={Object.entries(SOLVER_NAMES).map(([value, label]) => ({ value, label }))}
                        onChange={solver => update({solver}, 'Đổi bộ giải')} />
                    <ISolidBtn icon={<LuPlay />} loading={solve.isPending} onClick={() => runSolve()}>Giải</ISolidBtn>
                    <IOutLinedBtn icon={<LuUndo2 />} disabled={!undoStack.length} onClick={undo}>Hoàn tác</IOutLinedBtn>
                    {statusTag}
                    {pendingCount > 0 && lastChange && <Text type="secondary" style={{ fontSize: 12 }}>Gần nhất: {lastChange}</Text>}
                </Space>
                <Space wrap>
                    <Text type="secondary">Đang xem</Text>
                    <Select
                        style={{ minWidth: 200 }} placeholder="Lộ trình chưa lưu" value={viewingId ?? undefined}
                        disabled={plans.length === 0} aria-label="Bản đang xem"
                        options={[...plans].reverse().map(p => ({
                            value: p.id,
                            label: `${p.starred ? '★ ' : ''}${p.name}${p.id === viewingId && pendingCount > 0 ? ' · đã sửa' : ''}`,
                        }))}
                        onChange={id => { const p = plans.find(x => x.id === id); if (p) openPlan(p); }}
                    />
                    <Button icon={<LuSave />} disabled={!result} onClick={() => setSaveOpen(true)}>Lưu thành bản…</Button>
                </Space>
            </Space>
        </Card>
    );

    /* ------------------------------ Ngăn bên ------------------------------ */
    const changeRow = (key: string, icon: ReactNode, label: string, action?: ReactNode) => (
        <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '4px 0', borderBottom: '1px dashed var(--border-soft)' }}>
            <span style={{ display: 'inline-flex', color: 'var(--text-muted)', flex: 'none' }}>{icon}</span>
            <Text style={{ fontSize: 13, flex: 1 }}>{label}</Text>
            {action}
        </div>
    );
    const changesCard = (
        <Card
            size="small"
            title={`Thay đổi chưa giải (${pendingCount})`}
            extra={changes.length > 1 && (
                <Button size="small" type="link" onClick={() => change(solved, 'Bỏ mọi thay đổi chưa giải')}>Bỏ hết</Button>
            )}
            style={pendingCount ? { borderColor: 'var(--ant-color-warning-border, #ffd591)' } : undefined}
        >
            {pendingCount === 0
                ? <Text type="secondary" style={{ fontSize: 13 }}>Chưa sửa gì sau lần giải gần nhất. Mọi chỉnh sửa trên bảng và ở đây sẽ liệt kê tại đây.</Text>
                : (
                    <div>
                        {changes.map(c => changeRow(c.key, CHANGE_ICON[c.kind], c.label, (
                            <Button size="small" type="text" icon={<LuUndo2 />} aria-label={`Bỏ: ${c.label}`}
                                onClick={() => change(c.revert(scenario), `Bỏ: ${c.label}`)} />
                        )))}
                        {notes.map(n => changeRow(n, <LuCircleAlert />, n))}
                        <Text type="secondary" style={{ display: 'block', fontSize: 12, marginTop: 6 }}>
                            ↶ bỏ riêng từng chỗ. Bấm Giải để bộ giải kiểm và xếp lại phần còn lại.
                        </Text>
                    </div>
                )}
        </Card>
    );

    const scenarioPanel = (
        <div className="stack">
            <Space style={{ justifyContent: 'space-between', width: '100%' }}>
                <Text strong style={{ fontSize: 16 }}>Đầu vào cho bộ giải</Text>
                {wide && <Button size="small" type="text" icon={<LuPanelRightClose />} aria-label="Thu gọn" onClick={() => setPanelOpen(false)} />}
            </Space>
            {changesCard}
            <Card size="small" title="Mục tiêu">
                <Space orientation="vertical" size={12} style={{ width: '100%' }}>
                    <Space wrap>
                        <Text>Trần tín chỉ mỗi kỳ</Text>
                        <InputNumber aria-label="Trần tín chỉ mỗi kỳ" min={1} max={25} precision={0}
                            placeholder="Theo CTĐT" style={{ width: 128 }} value={scenario.maxCredits ?? null}
                            onChange={v => update({maxCredits: v ?? undefined}, 'Đổi trần tín chỉ')} />
                    </Space>
                    <Space wrap>
                        <Text>Mục tiêu kỳ chính</Text>
                        <InputNumber aria-label="Mục tiêu kỳ chính" min={1} max={25} precision={0}
                            placeholder="Tự động" style={{ width: 128 }} value={scenario.targetCredits ?? null}
                            onChange={v => update({targetCredits: v ?? undefined}, 'Đổi mục tiêu tín chỉ')} />
                    </Space>
                    <Text type="secondary">Mục tiêu riêng từng kỳ được ưu tiên. CP-SAT có thể nới trần khi đặt mục tiêu hoặc ghim môn. Clingo dùng quy định riêng.</Text>
                    <Space wrap>
                        <Text>Học xong trước</Text>
                        <Select allowClear style={{ width: 180 }} placeholder="Không giới hạn" value={scenario.graduateBy}
                            options={mainSemesterOptions} onChange={v => update({ graduateBy: v }, 'Đổi hạn tốt nghiệp')} />
                    </Space>
                    <div>
                        <Text strong style={{ fontSize: 13 }}>Ưu tiên</Text>
                        <PriorityList items={scenario.priorities} onChange={(priorities, m) => update({ priorities }, m)} />
                    </div>
                </Space>
            </Card>
            <Card size="small" title="Môn muốn học">
                <Select mode="multiple" style={{ width: '100%' }} placeholder="Tìm môn, bộ giải cố gắng xếp vào"
                    value={scenario.wanted} options={openCourseOptions} optionFilterProp="label"
                    onChange={wanted => update({ wanted }, 'Đổi môn muốn học')} />
            </Card>
        </div>
    );

    /* ------------------------------ Tab Lộ trình ------------------------------ */
    // Số mục cần để ý trong "Chi tiết kết quả": cảnh báo chung + yêu cầu chưa đáp ứng trọn.
    const count = shownResult ? (shownResult.warnings?.length ?? 0) + (shownResult.requests ?? []).filter(r => r.status !== 'met').length : 0;
    const kpiRow = result && result.semesters.length > 0 && (
        <Card size="small">
            <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
                <div style={{ flex: '1 1 480px' }}>
                    <KpiStrip result={result} previous={previousResult} stale={pendingCount > 0} />
                </div>
                <Badge count={count} size="small">
                    <Button onClick={() => setDetailsOpen(true)}>Chi tiết kết quả</Button>
                </Badge>
            </div>
        </Card>
    );

    const usable = result && result.status !== 'UNSAT' && result.status !== 'INPUT_ERROR';
    // Chưa có bảng (chưa giải, hoặc giải không ra): vẫn hiện hàng kỳ hiện tại để chọn môn đang học đậu / rớt.
    const currentRowCard = (
        <Card size="small" title="Kỳ hiện tại">
            <CurrentSemesterRow current={current} inProgress={inProgress} outside={outsideCurriculum} scenario={scenario} onChange={change} />
        </Card>
    );
    const boardArea = !result
        ? (
            <div className="stack">
                {currentRowCard}
                <Card>
                    <EmptyState title="Chưa có lộ trình"
                        description="Chỉnh đầu vào ở ngăn bên nếu muốn, rồi bấm Giải để bộ giải xếp các môn còn lại vào từng kỳ."
                        action={<ISolidBtn icon={<LuPlay />} loading={solve.isPending} onClick={() => runSolve()}>Giải</ISolidBtn>} />
                </Card>
            </div>
        )
        : (
            <div className="stack">
                {staleCurriculum !== null && (
                    <Alert type="warning" showIcon
                        message={`Lộ trình này được giải theo ${staleCurriculum ? `chương trình ${staleCurriculum}` : 'một chương trình khác'}, `
                            + `Hồ sơ của bạn đang chọn ${curriculumCode}.`}
                        description="Có thể bạn đã đổi chương trình sau khi giải hoặc lưu bản này. Bấm Giải lại để xếp theo chương trình hiện tại."
                        action={<Button size="small" type="primary" loading={solve.isPending} onClick={() => runSolve()}>Giải lại</Button>} />
                )}
                <StatusBlock result={result} onApplyFix={onApplyFix} />
                {usable && result.semesters.length > 0 && (
                    <Card size="small" title="Bảng học kỳ">
                        <SemesterBoard
                            result={result}
                            semesters={shown}
                            scenario={scenario}
                            onChange={change}
                            courseName={courseName}
                            blockChoices={blockChoices}
                            passed={passed}
                            prerequisites={prerequisites}
                            warnings={warningItems}
                            onConfirm={confirmCondition}
                            current={current}
                            inProgress={inProgress} outside={outsideCurriculum} solvedFree={solved.freeChoices}
                        />
                    </Card>
                )}
                {!(usable && result.semesters.length > 0) && currentRowCard}
                {(result.status === 'OPTIMAL' || result.status === 'FEASIBLE') && result.semesters.length === 0 && (
                    <Card><Empty description="Bạn không còn môn nào phải học trong chương trình." /></Card>
                )}
            </div>
        );

    const sideTop = 'calc(var(--topbar-height) + 76px)';
    const planTab = (
        <div className="stack">
            {commandBar}
            {solve.error instanceof ApiError && solve.error.status === 503 && (
                <Alert type="warning" showIcon title="Bộ giải đang bận hoặc chưa phản hồi. Vui lòng thử lại sau."
                    action={<Button onClick={() => runSolve()} loading={solve.isPending}>Thử lại</Button>} />
            )}
            {saveError && <Alert type="warning" showIcon action={<Button onClick={() => setRetry(n => n+1)}>Thử lưu lại</Button>} title={`Chưa lưu được trạng thái trang: ${saveError}`} />}
            {kpiRow}
            <div style={{ display: 'grid', gap: 16, alignItems: 'start',
                gridTemplateColumns: !wide ? 'minmax(0, 1fr)' : panelOpen ? 'minmax(0, 1fr) 320px' : 'minmax(0, 1fr) 44px' }}>
                <div>{boardArea}</div>
                {!wide || panelOpen
                    ? (
                        <div style={wide ? { position: 'sticky', top: sideTop, maxHeight: `calc(100vh - ${sideTop} - 16px)`, overflowY: 'auto' } : undefined}>
                            {scenarioPanel}
                        </div>
                    )
                    : (
                        <Button style={{ height: 'auto', padding: '12px 0', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8,
                            position: 'sticky', top: sideTop }}
                        aria-label="Mở Đầu vào cho bộ giải" onClick={() => setPanelOpen(true)}>
                            <LuPanelRightOpen />
                            <Badge count={pendingCount} size="small" />
                            <span style={{ writingMode: 'vertical-rl' }}>Đầu vào</span>
                        </Button>
                    )}
            </div>
        </div>
    );

    /* ------------------------------ Tab Bản đã lưu & So sánh ------------------------------ */
    const compareItems: CompareItem[] = [
        ...(result ? [{ key: 'current', name: 'Đang xem', result, scenario }] : []),
        { key: 'teaching', name: 'Kế hoạch giảng dạy', result: teachingPlan(remaining, current), scenario: null, teaching: true },
        ...plans.map(p => ({ key: p.id, name: p.name, result: p.result, scenario: p.scenario })),
    ];

    const savedList = (
        <Card size="small" title={`Bản đã lưu (${plans.length}/${MAX_PLANS})`}>
            {plans.length === 0
                ? <Text type="secondary">Chưa có bản nào. Giải xong rồi bấm "Lưu thành bản…" ở tab Lộ trình.</Text>
                : (
                    <Space orientation="vertical" style={{ width: '100%' }} size={8}>
                        {[...plans].reverse().map(p => (
                            <div key={p.id} style={{ border: '1px solid var(--border-soft)', borderRadius: 'var(--radius-md)', padding: '6px 8px',
                                background: p.id === viewingId ? 'var(--brand-soft)' : undefined }}>
                                <Space size={4} wrap>
                                    <Button size="small" type="text" aria-label={p.starred ? 'Bỏ mốc' : 'Đặt làm mốc'}
                                        icon={<LuStar fill={p.starred ? 'currentColor' : 'none'} />}
                                        onClick={() => setPlans(list => list.map(x => ({ ...x, starred: x.id === p.id ? !x.starred : false })))} />
                                    <Text strong editable={{ maxLength: 120, onChange: raw => {
                                        const name = raw.trim();
                                        if (!name || plans.some(x => x.id !== p.id && x.name === name)) {
                                            Modal.warning({ title: 'Tên kế hoạch trống hoặc đã tồn tại.' });
                                            return;
                                        }
                                        setPlans(list => list.map(x => x.id === p.id ? { ...x, name } : x));
                                    } }}>{p.name}</Text>
                                    {p.starred && <Tag color="magenta">Mốc</Tag>}
                                    {p.id === viewingId && <Tag color="blue">Đang xem</Tag>}
                                    {!p.checked && <Tag>chưa kiểm</Tag>}
                                </Space>
                                <div>
                                    <Text type="secondary" style={{ fontSize: 12 }}>
                                        {new Date(p.savedAt).toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' })} ·{' '}
                                        {p.result.status === 'UNSAT' ? 'không giải được'
                                            : p.result.graduation_semester ? `ra trường ${semesterLabel(p.result.graduation_semester)}` : ''}
                                    </Text>
                                </div>
                                <Space size={4} wrap>
                                    <Button size="small" type="link" style={{ paddingInline: 0 }} onClick={() => openPlan(p)}>Mở</Button>
                                    <Button size="small" type="link" onClick={() => setCompare({ left: p.id, right: result ? 'current' : 'teaching' })}>
                                        So sánh
                                    </Button>
                                    <Popconfirm title={`Xóa "${p.name}"?`} okText="Xóa" cancelText="Hủy" okButtonProps={{ danger: true }}
                                        onConfirm={() => {
                                            setPlans(list => list.filter(x => x.id !== p.id));
                                            if (viewingId === p.id) setViewingId(null);
                                        }}>
                                        <Button size="small" type="link" danger>Xóa</Button>
                                    </Popconfirm>
                                </Space>
                            </div>
                        ))}
                    </Space>
                )}
            <Text type="secondary" style={{ display: 'block', fontSize: 12, marginTop: 8 }}>
                ★ Mốc: mỗi lần Giải, bộ giải cố giữ gần bản này.
            </Text>
        </Card>
    );

    const compareTab = (
        <div style={{ display: 'grid', gap: 16, alignItems: 'start', gridTemplateColumns: wide ? '320px minmax(0, 1fr)' : 'minmax(0, 1fr)' }}>
            {savedList}
            <ComparePanel
                items={compareItems}
                left={compare.left}
                right={compare.right}
                onPick={(side, key) => setCompare(c => ({ ...c, [side]: key }))}
                courseName={courseName}
                recommended={recommended}
                required={required}
                coverage={{ withSemester: remaining.filter(r => r.semester).length, total: remaining.length }}
            />
        </div>
    );

    return (
        <section>
            <PageHeader
                title="Gợi ý học phần"
                subtitle={curriculumQuery.data
                    ? `Chương trình ${curriculumQuery.data.code} · ${curriculumQuery.data.name} · đang ở ${semesterLabel(current)}`
                    : 'Bộ giải xếp các môn còn lại vào từng kỳ theo quy định và lựa chọn của bạn.'}
            />
            <Tabs
                activeKey={tab}
                onChange={k => setTab(k as 'plan' | 'compare')}
                items={[
                    { key: 'plan', label: 'Lộ trình' },
                    { key: 'compare', label: `Bản đã lưu & So sánh (${plans.length})` },
                ]}
            />
            {tab === 'plan' ? planTab : compareTab}

            <Modal
                title="Lưu thành bản"
                open={saveOpen}
                okText="Lưu"
                cancelText="Hủy"
                onOk={savePlan} okButtonProps={{ disabled: duplicate }}
                onCancel={() => setSaveOpen(false)}
                destroyOnHidden
            >
                <Space orientation="vertical" style={{ width: '100%' }}>
                    {duplicate && <Text type="danger">Tên bản đã tồn tại.</Text>}
                    <Input autoFocus placeholder={`Tên bản, vd Không học hè (mặc định "${defaultName}")`} value={planName}
                        maxLength={60} onChange={e => setPlanName(e.target.value)} onPressEnter={savePlan} aria-label="Tên bản lộ trình" />
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        Lưu cả lộ trình và mọi giả định what-if. Giữ tối đa {MAX_PLANS} bản; quá thì bỏ bản cũ nhất chưa gắn sao.
                        {pendingCount > 0 ? ' Lộ trình đang có sửa chưa giải: bản sẽ ghi "chưa kiểm".' : ''}
                    </Text>
                </Space>
            </Modal>

            <Drawer title="Chi tiết kết quả" open={detailsOpen} onClose={() => setDetailsOpen(false)} size={480}>
                {shownResult && <ResultDetails result={shownResult} />}
            </Drawer>
        </section>
    );
};

export default RecommendationsPage;
