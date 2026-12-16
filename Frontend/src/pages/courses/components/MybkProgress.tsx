import { useEffect, useRef, useState } from 'react';
import { Alert, Button, Card, Input, Modal, Popover, Select, Space, Table, Tag } from 'antd';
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
                        <figure><div>Ảnh hướng dẫn 1</div><figcaption>Mở phần kết quả học tập trên myBK.</figcaption></figure>
                        <figure><div>Ảnh hướng dẫn 2</div><figcaption>Xuất kết quả dạng Excel (.xlsx), rồi chọn tệp vừa tải.</figcaption></figure>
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
    const state = new Map(results.data?.map(item => [item.course_id, item]));
    const courses = new Map<string, CourseSummary>();
    const blockNames = new Map<string, string[]>();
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
    for (const block of blocks.data ?? []) {
        for (const member of block.members) {
            blockNames.set(member.course_id, [...(blockNames.get(member.course_id) ?? []), block.name]);
        }
    }
    for (const row of assignments.data ?? []) courses.set(row.course_id, row.course);
    for (const row of results.data ?? []) courses.set(row.course_id, row.course);
    for (const course of addedCourses) courses.set(course.id, course);
    const available = keyword.length >= 2 ? (catalog.data?.items ?? []).filter(course => !courses.has(course.id)) : [];
    const term = search.trim().toLocaleLowerCase('vi');
    const data = [...courses.values()].filter(course => (course.code + ' ' + course.name).toLocaleLowerCase('vi').includes(term))
        .sort((a, b) => progressOrder(a) - progressOrder(b)
            || (plan.get(a.id)?.recommended_year ?? Number.MAX_SAFE_INTEGER) - (plan.get(b.id)?.recommended_year ?? Number.MAX_SAFE_INTEGER)
            || (plan.get(a.id)?.recommended_term ?? Number.MAX_SAFE_INTEGER) - (plan.get(b.id)?.recommended_term ?? Number.MAX_SAFE_INTEGER)
            || a.code.localeCompare(b.code));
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

    return (
        <Card title="Tiến độ học tập" extra={(
            <Space wrap>
                {results.data?.length === 0 && (
                    <Button disabled={!curriculum.data || save.isPending} onClick={fillTeachingPlan}>Điền theo kế hoạch giảng dạy</Button>
                )}
                <Button disabled={!Object.keys(draft).length || save.isPending} onClick={() => { setDraft({}); setAddedCourses([]); }}>Bỏ bản nháp</Button>
                <Button disabled={!hasDraft || save.isPending} onClick={() => save.mutate(false)}>Lưu thay đổi</Button>
                <ISolidBtn loading={save.isPending}
                    onClick={() => hasDraft ? save.mutate(true) : navigate('/recommendations')}>
                    {hasDraft ? 'Lưu và xem gợi ý học phần' : 'Xem gợi ý học phần'}
                </ISolidBtn>
            </Space>
        )}>
            <Space orientation="vertical" style={{ width: '100%' }}>
                <Input.Search value={search} onChange={event => setSearch(event.target.value)} placeholder="Tìm theo mã hoặc tên môn" />
                <Select<string>
                    value={undefined}
                    aria-label="Thêm môn ngoài chương trình"
                    placeholder="Tìm môn ngoài chương trình để khai tiến độ"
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
                    }}
                />
                <Table
                    rowKey="id"
                    dataSource={assignments.isLoading || results.isLoading || groups.isLoading ? [] : data}
                    loading={assignments.isLoading || results.isLoading || groups.isLoading}
                    tableLayout="fixed"
                    scroll={{ x: 680 }}
                    columns={[
                        { title: 'Môn học', width: '38%', render: (_value, course) => {
                            const title = `${course.code} · ${course.name}`;
                            return <Link className="progress-course-title" to={'/courses/' + course.code} title={title}>{title}</Link>;
                        } },
                        { title: 'Khối kiến thức', render: (_value, course) => {
                            const names = blockNames.get(course.id) ?? [];
                            if (!names.length) return assigned.has(course.id) ? '—' : 'Ngoài CTĐT';
                            return (
                                <div className="progress-course-blocks">
                                    <span title={names[0]}>{names[0]}</span>
                                    {names.length > 1 && (
                                        <Popover trigger="click" title="Khối kiến thức"
                                            content={<ul className="progress-course-block-list">{names.map((name, index) => <li key={index}>{name}</li>)}</ul>}>
                                            <Button size="small" aria-label={`Xem tất cả ${names.length} khối kiến thức của ${course.code}`}>
                                                +{names.length - 1}
                                            </Button>
                                        </Popover>
                                    )}
                                </div>
                            );
                        } },
                        { title: 'Tín chỉ', width: 78, dataIndex: 'credits' },
                        { title: 'Điểm', width: 72, render: (_value, course) => state.get(course.id)?.score ?? '—' },
                        { title: 'Trạng thái', width: 178, render: (_value, course) => {
                            const current = state.get(course.id)?.status ?? STUDENT_COURSE_STATUS.NOT_STARTED;
                            return <Select<StudentCourseStatus>
                                aria-label={'Trạng thái ' + course.code}
                                value={draft[course.id] ?? current}
                                disabled={save.isPending}
                                style={{ minWidth: 145 }}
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
                    ]}
                />
            </Space>
        </Card>
    );
};
