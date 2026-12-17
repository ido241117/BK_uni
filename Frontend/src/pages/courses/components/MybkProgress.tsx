import { useEffect, useRef, useState } from 'react';
import { Alert, Button, Card, Input, Modal, Select, Skeleton, Space, Table, Tag, type TableColumnsType } from 'antd';
import { LuChevronDown, LuDownload, LuMenu, LuSearch } from 'react-icons/lu';
import { useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router';
import { getCurriculum, listCourseGroups, listCurriculumCategories, listCurriculumCourses } from '@/apis/curriculum';
import { listCourses } from '@/apis/course';
import { bulkUpsertMyCourses, getMyProfile, importMybkExcel, listMyCourses, previewMybkExcel, type MybkExcelPreview } from '@/apis/student';
import { ISolidBtn } from '@/components';
import { useApiMutation, useApiQuery, useDebounce } from '@/hooks';
import { COURSE_GROUP_KIND, COURSE_GROUP_SCOPE, STUDENT_COURSE_STATUS, STUDENT_COURSE_STATUS_COLOR, STUDENT_COURSE_STATUS_LABEL, type CourseSummary, type StudentCourseStatus } from '@/types';
import { currentSemester, recommendedSemester } from '@/utils/semester';

const statusOptions = Object.entries(STUDENT_COURSE_STATUS_LABEL).map(([value, label]) => ({ value, label }));

export const MybkUploadButton = ({ focusOnMount }: { focusOnMount?: boolean }) => {
    const input = useRef<HTMLInputElement>(null);
    const queryClient = useQueryClient();
    const navigate = useNavigate();
    const [open, setOpen] = useState(false);
    const [imported, setImported] = useState(false);
    const [pending, setPending] = useState<{ file: File; preview: MybkExcelPreview } | null>(null);
    useEffect(() => {
        if (!focusOnMount) return;
        const button = document.getElementById('mybk-import');
        button?.focus({ preventScroll: true });
        button?.scrollIntoView({ block: 'center' });
    }, [focusOnMount]);

    const preview = useApiMutation<MybkExcelPreview, File>({
        mutationFn: previewMybkExcel,
        onSuccess: (data, file) => setPending({ file, preview: data }),
    });
    const upload = useApiMutation<{ written_courses: number; warnings: string[] }, NonNullable<typeof pending>>({
        mutationFn: ({ file, preview: data }) => importMybkExcel(file, data.curriculum_id),
        successMessage: 'Đã lưu kết quả học tập từ myBK.',
        onSuccess: async () => {
            await queryClient.invalidateQueries();
            setPending(null);
            setImported(true);
        },
    });

    const close = () => {
        if (upload.isPending || preview.isPending) return;
        setOpen(false);
        setPending(null);
        setImported(false);
    };

    return (
        <>
            <ISolidBtn id="mybk-import" className={focusOnMount ? 'mybk-import-next' : undefined}
                onClick={() => setOpen(true)}>Nhập Excel myBK</ISolidBtn>
            <input ref={input} type="file" accept=".xlsx" hidden onChange={event => {
                const file = event.target.files?.[0];
                event.target.value = '';
                if (file) {
                    setPending(null);
                    preview.mutate(file);
                }
            }} />
            <Modal
                open={open}
                title={imported ? 'Đã nhập kết quả học tập' : pending ? 'Xem trước kết quả myBK' : 'Nhập Excel myBK'}
                width={760}
                onCancel={close}
                footer={(
                    <Space wrap>
                        <Button onClick={close} disabled={preview.isPending || upload.isPending}>
                            {imported ? 'Xem bảng tiến độ' : 'Hủy'}
                        </Button>
                        {imported ? (
                            <ISolidBtn onClick={() => navigate('/recommendations')}>Xem gợi ý học phần</ISolidBtn>
                        ) : (
                            <ISolidBtn loading={preview.isPending || upload.isPending}
                                disabled={!!pending && !pending.preview.changes.length}
                                onClick={() => pending ? upload.mutate(pending) : input.current?.click()}>
                                {pending ? 'Xác nhận và lưu' : 'Chọn tệp Excel'}
                            </ISolidBtn>
                        )}
                    </Space>
                )}
            >
                {imported ? (
                    <Alert type="success" showIcon title="Tiến độ đã cập nhật"
                        description="Bạn có thể kiểm tra lại bảng tiến độ hoặc sang Gợi ý học phần để lên kế hoạch cho kỳ tiếp theo." />
                ) : !pending ? (
                    <div className="mybk-guide">
                        <figure>
                            <div className="mybk-example" aria-hidden="true">
                                <div className="mybk-sidebar">
                                    <strong><LuMenu /> Kết quả học tập <LuChevronDown /></strong>
                                    <span>Bảng điểm học kỳ</span>
                                    <b>Tiến độ học tập</b>
                                </div>
                                <b className="mybk-download"><LuDownload size={22} />Tải về</b>
                            </div>
                            <figcaption>
                                <strong>1. Tải tiến độ học tập</strong>
                                Trên <a href="https://mybk.hcmut.edu.vn/app/sinh-vien/ket-qua-hoc-tap/chuong-trinh-dao-tao"
                                    target="_blank" rel="noopener noreferrer">myBK ↗</a>, mở <b>Kết quả học tập → Tiến độ học tập</b> ở thanh bên,
                                rồi bấm <b>Tải về</b> ở góc trên bên phải.
                            </figcaption>
                        </figure>
                        <figure>
                            <div className="mybk-example" aria-hidden="true">
                                <div className="mybk-options">
                                    <strong>Tùy chọn tải về</strong>
                                    <span>Tất cả (bao gồm môn đạt &amp; không đạt) <LuChevronDown /></span>
                                    <b>Xác nhận</b>
                                </div>
                            </div>
                            <figcaption>
                                <strong>2. Xuất tệp Excel</strong>
                                Chọn <b>Tất cả (bao gồm môn đạt &amp; không đạt)</b>, rồi bấm <b>Xác nhận</b> để tải tệp <b>.xlsx</b>.
                            </figcaption>
                        </figure>
                        <div className="mybk-guide-import">
                            <strong>3. Nhập kết quả vào ứng dụng</strong>
                            Bấm <b>Chọn tệp Excel</b> bên dưới, chọn tệp vừa tải, kiểm tra bản xem trước rồi bấm <b>Xác nhận và lưu</b>.
                        </div>
                    </div>
                ) : (
                    <div className="stack">
                        {pending.preview.warnings.length > 0 && (
                            <Alert type="warning" title="Kiểm tra tệp và chương trình đào tạo"
                                description={<ul>{pending.preview.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>} />
                        )}
                        <div>
                            <Button size="small" onClick={() => input.current?.click()} disabled={upload.isPending}>
                                Chọn tệp khác
                            </Button>
                        </div>
                        <Table
                            size="small"
                            rowKey="code"
                            dataSource={pending.preview.changes}
                            locale={{ emptyText: 'Không có kết quả cần cập nhật.' }}
                            columns={[
                                { title: 'Mã môn', dataIndex: 'code' },
                                { title: 'Trạng thái hiện tại', dataIndex: 'previous_status', render: (value: StudentCourseStatus) => STUDENT_COURSE_STATUS_LABEL[value] },
                                { title: 'Kết quả nhập', dataIndex: 'status', render: (value: StudentCourseStatus) => STUDENT_COURSE_STATUS_LABEL[value] },
                                { title: 'Điểm', dataIndex: 'score' },
                            ]}
                        />
                    </div>
                )}
            </Modal>
        </>
    );
};

export const MybkProgressCard = () => {
    const queryClient = useQueryClient();
    const navigate = useNavigate();
    const profile = useApiQuery(['my-profile'], getMyProfile);
    const curriculumId = profile.data?.curriculum_id;
    const assignments = useApiQuery(['curriculum', curriculumId, 'courses'], () => listCurriculumCourses(curriculumId!), {
        enabled: !!curriculumId,
    });
    const blocks = useApiQuery(['curriculum', curriculumId, 'categories'], () => listCurriculumCategories(curriculumId!), {
        enabled: !!curriculumId,
    });
    const groups = useApiQuery(['curriculum-groups', curriculumId], () => listCourseGroups(curriculumId!), {
        enabled: !!curriculumId,
    });
    const curriculum = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId!), { enabled: !!curriculumId });
    const results = useApiQuery(['student-courses'], listMyCourses, { enabled: !!curriculumId });
    const [search, setSearch] = useState('');
    const [catalogSearch, setCatalogSearch] = useState('');
    const [addedCourses, setAddedCourses] = useState<CourseSummary[]>([]);
    const keyword = useDebounce(catalogSearch.trim(), 250);
    const catalog = useApiQuery(['courses', 'progress-search', keyword], () => listCourses({ search: keyword, take: 20 }), {
        enabled: keyword.length >= 2,
    });
    const [draft, setDraft] = useState<Record<string, StudentCourseStatus>>({});
    const [openGroups, setOpenGroups] = useState<Set<string>>(() => new Set());
    const save = useApiMutation<Awaited<ReturnType<typeof bulkUpsertMyCourses>>, boolean>({
        mutationFn: () =>
            bulkUpsertMyCourses(Object.entries(draft).map(([course_id, status]) => ({ course_id, status }))),
        successMessage: 'Đã lưu thay đổi tiến độ.',
        onSuccess: async (_result, continueToRecommendations) => {
            await queryClient.invalidateQueries();
            setDraft({});
            setAddedCourses([]);
            if (continueToRecommendations) navigate('/recommendations');
        },
    });
    if (!curriculumId) return null;
    if (assignments.isError || results.isError) return <Alert type="error" title="Không tải được tiến độ học tập." />;
    const loading = assignments.isLoading || results.isLoading || groups.isLoading || blocks.isLoading;
    const state = new Map(results.data?.map(item => [item.course_id, item]));
    const courses = new Map<string, CourseSummary>();
    const assigned = new Set(assignments.data?.map(row => row.course_id));
    const plan = new Map(assignments.data?.map(row => [row.course_id, row]));
    const elective = new Set((groups.data ?? [])
        .filter(group => !group.parent_group_id && group.pool_scope === COURSE_GROUP_SCOPE.LISTED && group.kind !== COURSE_GROUP_KIND.REQUIRED)
        .flatMap(group => group.members.map(member => member.course_id)));
    const progressOrder = (course: CourseSummary) => {
        if (/^PE\d/i.test(course.code)) return 5;
        if (state.get(course.id)?.status === STUDENT_COURSE_STATUS.COMPLETED) return 4;
        const assignment = plan.get(course.id);
        if (!assignment) return 3;
        if (!elective.has(course.id)) return 0;
        return assignment.recommended_year !== null && assignment.recommended_term !== null ? 1 : 2;
    };
    const compare = (a: CourseSummary, b: CourseSummary) => progressOrder(a) - progressOrder(b)
        || (plan.get(a.id)?.recommended_year ?? Number.MAX_SAFE_INTEGER) - (plan.get(b.id)?.recommended_year ?? Number.MAX_SAFE_INTEGER)
        || (plan.get(a.id)?.recommended_term ?? Number.MAX_SAFE_INTEGER) - (plan.get(b.id)?.recommended_term ?? Number.MAX_SAFE_INTEGER)
        || a.code.localeCompare(b.code);
    for (const row of assignments.data ?? []) courses.set(row.course_id, row.course);
    for (const row of results.data ?? []) courses.set(row.course_id, row.course);
    for (const course of addedCourses) courses.set(course.id, course);
    const available = keyword.length >= 2 ? (catalog.data?.items ?? []).filter(course => !courses.has(course.id)) : [];
    const term = search.trim().toLocaleLowerCase('vi');
    const matches = (course: CourseSummary) => (course.code + ' ' + course.name).toLocaleLowerCase('vi').includes(term);
    const statusOf = (course: CourseSummary) => draft[course.id] ?? state.get(course.id)?.status ?? STUDENT_COURSE_STATUS.NOT_STARTED;

    // Khối như tab "Môn & khối" của Pods: mỗi khối kiến thức một nhóm đóng/mở; một môn có thể nằm ở nhiều khối.
    const sections: { key: string; name: string; all: CourseSummary[] }[] = [];
    const inBlock = new Set<string>();
    for (const block of blocks.data ?? []) {
        const members = block.members.map(member => courses.get(member.course_id) ?? member.course);
        members.forEach(course => inBlock.add(course.id));
        if (members.length) sections.push({ key: block.id, name: block.name, all: members });
    }
    const unblocked = [...courses.values()].filter(course => !inBlock.has(course.id));
    const unblockedInPlan = unblocked.filter(course => assigned.has(course.id));
    const outside = unblocked.filter(course => !assigned.has(course.id));
    if (unblockedInPlan.length) sections.push({ key: '__no-block', name: 'Chưa xếp khối', all: unblockedInPlan });
    if (outside.length) sections.push({ key: '__outside', name: 'Ngoài chương trình đào tạo', all: outside });
    const visible = sections
        .map(section => ({ ...section, shown: section.all.filter(matches).sort(compare) }))
        .filter(section => section.shown.length > 0);

    const hasDraft = Object.keys(draft).length > 0;
    const fillTeachingPlan = () => {
        if (!curriculum.data) return;
        const semester = profile.data?.current_semester ?? currentSemester();
        const planned: Record<string, StudentCourseStatus> = {};
        for (const row of assignments.data ?? []) {
            if (row.recommended_year === null || row.recommended_term === null) continue;
            const recommended = recommendedSemester(curriculum.data.cohort, row.recommended_year, row.recommended_term);
            if (recommended <= semester) {
                planned[row.course_id] = recommended === semester
                    ? STUDENT_COURSE_STATUS.IN_PROGRESS : STUDENT_COURSE_STATUS.COMPLETED;
            }
        }
        setDraft(planned);
    };
    const toggleGroup = (key: string, open: boolean) => {
        if (term) return; // đang tìm thì khối tự mở, không ghi nhớ
        setOpenGroups(previous => {
            if (previous.has(key) === open) return previous;
            const next = new Set(previous);
            if (open) next.add(key); else next.delete(key);
            return next;
        });
    };

    const columns: TableColumnsType<CourseSummary> = [
        { key: 'code', width: 110, render: (_value, course) => (
            <Link className="course-code" to={'/courses/' + course.code}>{course.code}</Link>
        ) },
        { key: 'name', render: (_value, course) => (
            <Link className="course-name progress-course-title" to={'/courses/' + course.code} title={course.name}>{course.name}</Link>
        ) },
        { key: 'credits', width: 70, render: (_value, course) => <span className="course-state">{course.credits} TC</span> },
        { key: 'score', width: 86, render: (_value, course) => {
            const score = state.get(course.id)?.score;
            return score === null || score === undefined ? null : <span className="course-state">Điểm {score}</span>;
        } },
        { key: 'status', width: 172, render: (_value, course) => {
            const current = state.get(course.id)?.status ?? STUDENT_COURSE_STATUS.NOT_STARTED;
            return <Select<StudentCourseStatus>
                aria-label={'Trạng thái ' + course.code}
                value={draft[course.id] ?? current}
                disabled={save.isPending}
                style={{ width: '100%' }}
                options={statusOptions}
                labelRender={({ value, label }) => <Tag color={STUDENT_COURSE_STATUS_COLOR[value as StudentCourseStatus]}>{label}</Tag>}
                onChange={value => setDraft(previous => {
                    const next = { ...previous };
                    if (value === current) delete next[course.id];
                    else next[course.id] = value;
                    return next;
                })}
            />;
        } },
    ];

    return (
        <Card
            title={<>Môn học &amp; khối {!loading && <span className="heading-count">{sections.length} khối</span>}</>}
            extra={(
                <Space wrap>
                    {results.data?.length === 0 && (
                        <Button disabled={!curriculum.data || save.isPending} onClick={fillTeachingPlan}>Điền theo kế hoạch giảng dạy</Button>
                    )}
                    <Button disabled={!hasDraft || save.isPending} onClick={() => { setDraft({}); setAddedCourses([]); }}>Bỏ bản nháp</Button>
                    <Button disabled={!hasDraft || save.isPending} onClick={() => save.mutate(false)}>Lưu thay đổi</Button>
                    <ISolidBtn loading={save.isPending}
                        onClick={() => hasDraft ? save.mutate(true) : navigate('/recommendations')}>
                        {hasDraft ? 'Lưu và xem gợi ý học phần' : 'Xem gợi ý học phần'}
                    </ISolidBtn>
                </Space>
            )}
        >
            <p className="section-description">Chọn một khối để xem các môn bên trong; bấm tên môn để xem đề cương.</p>
            <div className="table-toolbar">
                <Input allowClear prefix={<LuSearch aria-hidden="true" />} value={search}
                    onChange={event => setSearch(event.target.value)} placeholder="Tìm môn theo mã hoặc tên..."
                    aria-label="Tìm môn trong các khối" className="table-toolbar-search" />
                <Select<string>
                    className="table-toolbar-search"
                    value={undefined}
                    aria-label="Thêm môn ngoài chương trình"
                    placeholder="Thêm môn ngoài chương trình..."
                    showSearch={{ filterOption: false, onSearch: setCatalogSearch }}
                    loading={catalog.isFetching}
                    options={available.map(course => ({ value: course.id, label: course.code + ' · ' + course.name }))}
                    onSelect={id => {
                        const course = available.find(item => item.id === id);
                        if (!course) return;
                        setAddedCourses(previous => [...previous, course]);
                        setDraft(previous => ({ ...previous, [id]: STUDENT_COURSE_STATUS.IN_PROGRESS }));
                        setCatalogSearch('');
                        setSearch('');
                        setOpenGroups(previous => new Set(previous).add('__outside'));
                    }}
                />
            </div>

            {loading ? <Skeleton active paragraph={{ rows: 6 }} /> : (
                <div className="course-groups">
                    {visible.map(section => {
                        const doneCredits = section.all
                            .filter(course => statusOf(course) === STUDENT_COURSE_STATUS.COMPLETED)
                            .reduce((sum, course) => sum + course.credits, 0);
                        const changed = section.all.filter(course => draft[course.id] !== undefined).length;
                        return (
                            <details key={section.key} className="course-group"
                                open={term ? true : openGroups.has(section.key)}
                                onToggle={event => toggleGroup(section.key, event.currentTarget.open)}>
                                <summary className="course-group-summary">
                                    <span className="group-title">{section.name}</span>
                                    {changed > 0 && <span className="group-draft">{changed} thay đổi</span>}
                                    <span className="group-summary-meta">
                                        Đạt {doneCredits} TC · {term ? `${section.shown.length}/` : ''}{section.all.length} môn
                                    </span>
                                    <span className="group-chevron" aria-hidden="true">⌄</span>
                                </summary>
                                <Table<CourseSummary>
                                    className="group-table"
                                    rowKey="id"
                                    showHeader={false}
                                    pagination={false}
                                    tableLayout="fixed"
                                    scroll={{ x: 600 }}
                                    dataSource={section.shown}
                                    rowClassName={course => (draft[course.id] !== undefined ? 'is-draft' : '')}
                                    columns={columns}
                                />
                            </details>
                        );
                    })}
                    {!visible.length && (
                        <p className="table-empty">{term ? 'Không có môn nào khớp. Thử thêm môn ngoài chương trình ở ô bên cạnh.' : 'Chương trình chưa có môn nào.'}</p>
                    )}
                </div>
            )}
            <p className="table-footnote">Một môn có thể xuất hiện trong nhiều khối của chương trình.</p>
        </Card>
    );
};
