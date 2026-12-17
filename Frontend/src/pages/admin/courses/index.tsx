import OutlineImport from './OutlineImport';
import { useEffect, useState } from 'react';
import {
    Alert,
    Card,
    Checkbox,
    Form,
    Input,
    InputNumber,
    Modal,
    Popconfirm,
    Select,
    Space,
    Tag,
    Typography,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router';
import {
    LuEye,
    LuPencil,
    LuPlus,
    LuRefreshCw,
    LuSearch,
    LuTrash2,
} from 'react-icons/lu';
import {
    FormField,
    IconBtn,
    IOutLinedBtn,
    ISolidBtn,
    ITable,
    ITextBtn,
    PageHeader,
    TablePageSkeleton,
} from '@/components';
import {
    createCourse,
    deleteCourse,
    deleteOpenedSemester,
    getOpenedSemesters,
    getPlanningRule,
    listCourses,
    replaceOpenedSemesters,
    savePlanningRule,
    updateCourse,
} from '@/apis/course';
import { useApiMutation, useApiQuery, useDebounce, usePageLocation } from '@/hooks';
import { GRADUATION_KIND_LABEL, type Course, type CoursePayload, type GraduationKind } from '@/types';

const { Text } = Typography;

/** Số tín chỉ hợp lý cho một môn học; backend chỉ kiểm tra kiểu số nguyên. */
const CREDITS_MIN = 0;
const CREDITS_MAX = 30;

/** Mã học kỳ dạng YYK: 2 số cuối năm học + kỳ 1..3 (ví dụ 251, 252, 253). */
const SEMESTER_CODE_PATTERN = /^[1-9][0-9][123]$/;

/** Giá trị form: thông tin môn + học kỳ đã mở + quy tắc xếp lịch (hai phần sau lưu bằng API riêng). */
type CourseFormValues = CoursePayload & {
    opened_semesters: string[];
    graduation_kind: GraduationKind | null;
    summer_excluded: boolean;
};

const GRADUATION_KIND_OPTIONS = Object.entries(GRADUATION_KIND_LABEL).map(([value, label]) => ({ value, label }));

const sameCodes = (a: string[], b: string[]) => [...a].sort().join() === [...b].sort().join();

interface CourseFormModalProps {
    open: boolean;
    /** `null` = tạo mới, có giá trị = sửa. */
    course: Course | null;
    onClose: () => void;
}

/** Modal tạo/sửa môn học: mã, tên, số tín chỉ, mô tả và học kỳ đã mở. */
const CourseFormModal = ({ open, course, onClose }: CourseFormModalProps) => {
    const queryClient = useQueryClient();
    const [form] = Form.useForm<CourseFormValues>();
    const isEditing = course !== null;
    const courseId = course?.id ?? '';

    const semestersQuery = useApiQuery(
        ['course', courseId, 'opened-semesters'],
        () => getOpenedSemesters(courseId),
        { enabled: open && courseId !== '' },
    );
    const ruleQuery = useApiQuery(
        ['course', courseId, 'planning-rule'],
        () => getPlanningRule(courseId),
        { enabled: open && courseId !== '' },
    );
    const savedCodes = (semestersQuery.data ?? []).map(semester => semester.semester_code);
    const savedRule = ruleQuery.data ?? { graduation_kind: null, summer_excluded: false };
    const semestersReady = !isEditing || (semestersQuery.isSuccess && ruleQuery.isSuccess);

    // Học kỳ đã mở tải riêng: đổ vào form khi dữ liệu về, không ghi đè khi người dùng đã sửa.
    useEffect(() => {
        if (open && semestersQuery.data && !form.isFieldTouched('opened_semesters')) {
            form.setFieldValue('opened_semesters', semestersQuery.data.map(semester => semester.semester_code));
        }
    }, [form, open, semestersQuery.data]);

    useEffect(() => {
        if (open && ruleQuery.data && !form.isFieldsTouched(['graduation_kind', 'summer_excluded'])) {
            form.setFieldsValue({ graduation_kind: ruleQuery.data.graduation_kind, summer_excluded: ruleQuery.data.summer_excluded });
        }
    }, [form, open, ruleQuery.data]);

    const refreshList = () => {
        void queryClient.invalidateQueries({ queryKey: ['courses'] });
        onClose();
    };

    /** Lưu môn rồi thay danh sách học kỳ đã mở nếu có thay đổi. */
    const save = useApiMutation<Course, CourseFormValues>({
        mutationFn: async ({ opened_semesters: codes, graduation_kind, summer_excluded, ...payload }) => {
            const saved = course
                ? await updateCourse(course.id, { ...payload, ...(sameCodes(codes, savedCodes) ? {} : { semester_codes: codes }) })
                : await createCourse(payload);
            if (!course && codes.length) await replaceOpenedSemesters(saved.id, codes);
            const rule = { graduation_kind: graduation_kind ?? null, summer_excluded: !!summer_excluded };
            if (rule.graduation_kind !== savedRule.graduation_kind || rule.summer_excluded !== savedRule.summer_excluded) {
                await savePlanningRule(saved.id, rule);
            }
            return saved;
        },
        successMessage: isEditing ? 'Đã cập nhật môn học.' : 'Đã tạo môn học.',
        onSuccess: (saved) => {
            void queryClient.invalidateQueries({ queryKey: ['course', saved.id] });
            void queryClient.invalidateQueries({ queryKey: ['planning-rules'] });
            refreshList();
        },
        // Môn đã lưu nhưng học kỳ lỗi: vẫn tải lại để danh sách khớp dữ liệu thật.
        onError: () => void queryClient.invalidateQueries({ queryKey: ['courses'] }),
    });

    const saving = save.isPending;

    const handleFinish = (values: CourseFormValues) => {
        save.mutate({
            code: values.code.trim(),
            name: values.name.trim(),
            credits: values.credits,
            opened_semesters: [...new Set((values.opened_semesters ?? []).map(code => code.trim()))],
            graduation_kind: values.graduation_kind ?? null,
            summer_excluded: !!values.summer_excluded,
        });
    };

    return (
        <Modal
            open={open}
            title={isEditing ? `Sửa môn học ${course.code}` : 'Thêm môn học'}
            okText={isEditing ? 'Lưu thay đổi' : 'Tạo môn học'}
            cancelText="Huỷ"
            confirmLoading={saving}
            okButtonProps={{ disabled: !semestersReady }}
            maskClosable={!saving}
            onOk={() => form.submit()}
            onCancel={onClose}
            destroyOnHidden
        >
            <Form<CourseFormValues>
                key={course?.id ?? 'create'}
                form={form}
                layout="vertical"
                preserve={false}
                initialValues={course
                    ? {
                        code: course.code,
                        name: course.name,
                        credits: course.credits,
                        opened_semesters: [],
                    }
                    : { credits: 4, opened_semesters: [], graduation_kind: null, summer_excluded: false }}
                onFinish={handleFinish}
            >
                <FormField
                    name="code"
                    label="Mã môn học"
                    placeholder="CO2003"
                    hint="Mã môn tối đa 20 ký tự và không được trùng với môn đã có."
                    inputProps={{ maxLength: 20, disabled: saving }}
                    rules={[
                        { required: true, whitespace: true, message: 'Nhập mã môn học.' },
                        { max: 20, message: 'Mã môn học tối đa 20 ký tự.' },
                    ]}
                />

                <FormField
                    name="name"
                    label="Tên môn học"
                    placeholder="Cấu trúc dữ liệu và giải thuật"
                    inputProps={{ maxLength: 255, disabled: saving }}
                    rules={[
                        { required: true, whitespace: true, message: 'Nhập tên môn học.' },
                        { max: 255, message: 'Tên môn học tối đa 255 ký tự.' },
                    ]}
                />

                <Form.Item
                    name="credits"
                    label="Số tín chỉ"
                    rules={[{ required: true, message: 'Nhập số tín chỉ.' }]}
                >
                    <InputNumber
                        min={CREDITS_MIN}
                        max={CREDITS_MAX}
                        precision={0}
                        placeholder="4"
                        disabled={saving}
                        style={{ width: '100%' }}
                    />
                </Form.Item>


                <Form.Item
                    name="opened_semesters"
                    label="Học kỳ đã mở"
                    extra="Gõ mã học kỳ dạng YYK (ví dụ 251, 252, 253) rồi Enter; bấm × để bỏ. Lưu sẽ thay toàn bộ danh sách."
                    rules={[{
                        validator: (_rule, value: string[] | undefined) => {
                            const invalid = (value ?? []).filter(code => !SEMESTER_CODE_PATTERN.test(code.trim()));
                            return invalid.length
                                ? Promise.reject(new Error(`Mã học kỳ không hợp lệ: ${invalid.join(', ')}.`))
                                : Promise.resolve();
                        },
                    }]}
                >
                    <Select<string[]>
                        mode="tags"
                        open={false}
                        suffixIcon={null}
                        tokenSeparators={[',', ' ']}
                        placeholder={semestersReady ? 'Chưa mở học kỳ nào' : 'Đang tải học kỳ đã mở…'}
                        disabled={saving || !semestersReady}
                        loading={!semestersReady}
                        style={{ width: '100%' }}
                    />
                </Form.Item>

                <Form.Item
                    name="graduation_kind"
                    label="Loại học phần tốt nghiệp"
                    extra="Bắt buộc với môn thuộc khối Tốt nghiệp của CTĐT: quyết định mốc tín chỉ (QĐ 285) mà bộ giải và trang Phân tích dùng."
                >
                    <Select<GraduationKind | null>
                        allowClear
                        placeholder="Không phải học phần tốt nghiệp"
                        options={GRADUATION_KIND_OPTIONS}
                        disabled={saving || !semestersReady}
                        onClear={() => form.setFieldValue('graduation_kind', null)}
                    />
                </Form.Item>

                <Form.Item name="summer_excluded" valuePropName="checked">
                    <Checkbox disabled={saving || !semestersReady}>Không mở ở học kỳ hè (bộ giải không xếp môn vào kỳ hè)</Checkbox>
                </Form.Item>

                {ruleQuery.isError && (
                    <Alert
                        type="error"
                        showIcon
                        title="Không tải được quy tắc xếp lịch của môn"
                        description={ruleQuery.error.message}
                        action={<IOutLinedBtn onClick={() => void ruleQuery.refetch()}>Thử lại</IOutLinedBtn>}
                    />
                )}

                {semestersQuery.isError && (
                    <Alert
                        type="error"
                        showIcon
                        title="Không tải được học kỳ đã mở"
                        description={semestersQuery.error.message}
                        action={<IOutLinedBtn onClick={() => void semestersQuery.refetch()}>Thử lại</IOutLinedBtn>}
                    />
                )}
            </Form>
        </Modal>
    );
};

/** Học kỳ đã mở của một môn (mở rộng dòng): bấm × để bỏ riêng một học kỳ. */
const OpenedSemesterTags = ({ course }: { course: Course }) => {
    const queryClient = useQueryClient();
    const query = useApiQuery(['course', course.id, 'opened-semesters'], () => getOpenedSemesters(course.id));
    const remove = useApiMutation<unknown, string>({
        mutationFn: code => deleteOpenedSemester(course.id, code),
        successMessage: 'Đã bỏ học kỳ đã mở.',
        onSuccess: () => queryClient.invalidateQueries({ queryKey: ['course', course.id, 'opened-semesters'] }),
    });
    if (query.isLoading) return <Text type="secondary">Đang tải học kỳ đã mở…</Text>;
    if (query.isError) return <Alert type="error" showIcon title={query.error.message} />;
    const semesters = query.data ?? [];
    if (!semesters.length) return <Text type="secondary">Môn chưa mở học kỳ nào.</Text>;
    return (
        <Space size={[4, 4]} wrap>
            <Text type="secondary">Học kỳ đã mở:</Text>
            {semesters.map(({ semester_code: code }) => (
                <Popconfirm
                    key={code}
                    title={`Bỏ học kỳ ${code} khỏi môn ${course.code}?`}
                    okText="Bỏ"
                    cancelText="Huỷ"
                    okButtonProps={{ danger: true }}
                    onConfirm={() => remove.mutateAsync(code)}
                >
                    <Tag closable onClose={event => event.preventDefault()} style={{ cursor: 'pointer' }}
                        aria-label={`Bỏ học kỳ ${code}`}>
                        {code}
                    </Tag>
                </Popconfirm>
            ))}
        </Space>
    );
};

const AdminCoursesPage = () => {
    const queryClient = useQueryClient();
    const removeCourse = useApiMutation<unknown, Course>({
        mutationFn: course => deleteCourse(course.id),
        successMessage: 'Đã xoá môn học.',
        onSuccess: () => queryClient.invalidateQueries({ queryKey: ['courses'] }),
    });
    const { page, pageSize, filters } = usePageLocation<{ search?: string }>();

    const [search, setSearch] = useState(filters?.search ?? '');
    const debouncedSearch = useDebounce(search, 400);
    const keyword = debouncedSearch.trim();

    const [formOpen, setFormOpen] = useState(false);
    const [editingCourse, setEditingCourse] = useState<Course | null>(null);

    const coursesQuery = useApiQuery(
        ['courses', page, pageSize, keyword],
        () => listCourses({
            page,
            take: pageSize,
            search: keyword || undefined,
        }),
        { placeholderData: previous => previous },
    );

    const openCreateForm = () => {
        setEditingCourse(null);
        setFormOpen(true);
    };

    const openEditForm = (course: Course) => {
        setEditingCourse(course);
        setFormOpen(true);
    };

    if (coursesQuery.isLoading && !coursesQuery.data) {
        return <TablePageSkeleton />;
    }

    if (coursesQuery.isError && !coursesQuery.data) {
        return (
            <section>
                <PageHeader
                    title="Quản lý môn học"
                    subtitle="Thêm, sửa môn học và quản lý học kỳ đã mở."
                />
                <Alert
                    type="error"
                    showIcon
                    title="Không tải được danh sách môn học"
                    description={coursesQuery.error.message}
                    action={(
                        <IOutLinedBtn onClick={() => void coursesQuery.refetch()}>
                            Thử lại
                        </IOutLinedBtn>
                    )}
                />
            </section>
        );
    }

    const courses = coursesQuery.data?.items ?? [];
    const total = coursesQuery.data?.pagination.itemCount ?? 0;

    const columns: ColumnsType<Course> = [
        {
            title: 'Mã môn',
            dataIndex: 'code',
            width: 130,
            render: (code: string) => <Text strong>{code}</Text>,
        },
        {
            title: 'Tên môn học',
            dataIndex: 'name',
            render: (name: string) => name,
        },
        {
            title: 'Tín chỉ',
            dataIndex: 'credits',
            width: 100,
            align: 'center',
            sorter: (a, b) => a.credits - b.credits,
            render: (credits: number) => <Tag>{credits} TC</Tag>,
        },
        {
            title: 'Thao tác',
            key: 'actions',
            width: 170,
            align: 'right',
            render: (_value: unknown, record: Course) => (
                <Space size={2}>
                    <Link to={`/courses/${encodeURIComponent(record.code)}`}>
                        <IconBtn icon={<LuEye />} label={`Xem môn ${record.code}`} />
                    </Link>
                    <IconBtn
                        icon={<LuPencil />}
                        label={`Sửa môn ${record.code}`}
                        onClick={() => openEditForm(record)}
                    />
                    <Popconfirm
                        title={`Xoá môn ${record.code}?`}
                        description="Xoá môn khỏi danh mục cùng toàn bộ dữ liệu con (đề cương, học kỳ đã mở…). Không hoàn tác được."
                        okText="Xoá"
                        cancelText="Huỷ"
                        okButtonProps={{ danger: true }}
                        onConfirm={() => removeCourse.mutateAsync(record)}
                    >
                        <IconBtn
                            danger
                            icon={<LuTrash2 />}
                            label={`Xoá môn ${record.code}`}
                            loading={removeCourse.isPending && removeCourse.variables?.id === record.id}
                        />
                    </Popconfirm>
                </Space>
            ),
        },
    ];

    return (
        <section>
            <PageHeader
                title="Quản lý môn học"
                subtitle="Thêm, sửa môn học và quản lý danh sách học kỳ đã mở của từng môn."
                extra={(
                    <Space wrap>
                        <OutlineImport />
                        <ISolidBtn icon={<LuPlus />} onClick={openCreateForm}>
                            Thêm môn học
                        </ISolidBtn>
                    </Space>
                )}
            />

            <Card>
                <div
                    style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        gap: 12,
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        marginBottom: 16,
                    }}
                >
                    <Input
                        allowClear
                        size="large"
                        prefix={<LuSearch />}
                        placeholder="Tìm theo mã hoặc tên môn học"
                        aria-label="Tìm môn học theo mã hoặc tên"
                        value={search}
                        onChange={event => setSearch(event.target.value)}
                        style={{ maxWidth: 420 }}
                    />

                    <Space size={8}>
                        <Text type="secondary">{total} môn học</Text>
                        <ITextBtn
                            icon={<LuRefreshCw />}
                            loading={coursesQuery.isFetching}
                            onClick={() => void coursesQuery.refetch()}
                        >
                            Làm mới
                        </ITextBtn>
                    </Space>
                </div>

                <ITable<Course>
                    showIndex={false}
                    rowKey="id"
                    columns={columns}
                    dataSource={courses}
                    loading={coursesQuery.isFetching}
                    filters={{ search: keyword || undefined }}
                    pagination={{
                        total,
                        current: page,
                        pageSize,
                    }}
                    emptyText={keyword ? `Không có môn học nào khớp "${keyword}"` : 'Chưa có môn học nào'}
                    expandable={{ expandedRowRender: record => <OpenedSemesterTags course={record} /> }}
                />
            </Card>

            <CourseFormModal
                open={formOpen}
                course={editingCourse}
                onClose={() => setFormOpen(false)}
            />
        </section>
    );
};

export default AdminCoursesPage;
