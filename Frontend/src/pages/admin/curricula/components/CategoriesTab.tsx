import { useMemo, useState } from 'react';
import { Alert, Form, Modal, Popconfirm, Select, Space, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQueryClient } from '@tanstack/react-query';
import { LuPencil, LuPlus, LuTrash2 } from 'react-icons/lu';
import { EmptyState, FormField, ISolidBtn, ITable, ITextBtn } from '@/components';
import {
    createCurriculumCategory,
    listCurriculumCategories,
    listCurriculumCourses,
    removeCurriculumCategory,
    updateCurriculumCategory,
} from '@/apis/curriculum';
import { listPlanningRules, savePlanningRule } from '@/apis/course';
import { useApiMutation, useApiQuery } from '@/hooks';
import {
    GRADUATION_KIND_LABEL,
    type CurriculumCategory,
    type CurriculumCategoryMember,
    type CurriculumCategoryPayload,
    type GraduationKind,
} from '@/types';
import type { CurriculumTabProps } from '../types';

const { Text } = Typography;

const GRADUATION_KIND_OPTIONS = Object.entries(GRADUATION_KIND_LABEL).map(([value, label]) => ({ value, label }));

const KIND_LABEL: Record<CurriculumCategory['kind'], string> = {
    normal: 'Khối thường',
    graduation: 'Tốt nghiệp',
    graduation_condition: 'Điều kiện tốt nghiệp',
    specialization: 'Chuyên ngành',
};
const KIND_COLOR: Record<CurriculumCategory['kind'], string> = {
    normal: 'default',
    graduation: 'gold',
    graduation_condition: 'purple',
    specialization: 'blue',
};

/**
 * Tab nhóm học phần **mô tả**: admin tự đặt tên nhóm theo từng chương trình
 * (ví dụ "Kinh tế - Chính trị - Xã hội - Luật") rồi gán các môn của chương trình vào.
 * Nhóm không ràng buộc số môn/tín chỉ như tab "Nhóm môn".
 */
const CategoriesTab = ({ curriculumId }: CurriculumTabProps) => {
    const queryClient = useQueryClient();
    const [form] = Form.useForm<CurriculumCategoryPayload>();
    const [open, setOpen] = useState(false);
    const [editingCategory, setEditingCategory] = useState<CurriculumCategory | null>(null);

    const categoriesQuery = useApiQuery(
        ['curriculum-categories', curriculumId],
        () => listCurriculumCategories(curriculumId),
    );
    const categories = useMemo(() => categoriesQuery.data ?? [], [categoriesQuery.data]);

    // Nhóm chỉ chứa được môn đã có trong chương trình (giống nhóm môn).
    const coursesQuery = useApiQuery(
        ['curriculum-courses', curriculumId],
        () => listCurriculumCourses(curriculumId),
    );

    const courseOptions = useMemo(
        () => (coursesQuery.data ?? []).map(item => ({
            value: item.course_id,
            label: `${item.course.code} · ${item.course.name} (${item.course.credits} TC)`,
        })),
        [coursesQuery.data],
    );

    const refresh = () => {
        void queryClient.invalidateQueries({ queryKey: ['curriculum-categories', curriculumId] });
    };

    // Môn của khối Tốt nghiệp phải có loại học phần tốt nghiệp, nếu không trang Phân tích và bộ giải của sinh viên báo lỗi.
    const graduationMembers = useMemo(() => categories
        .filter(category => category.kind === 'graduation')
        .flatMap(category => category.members), [categories]);
    const graduationCodes = useMemo(
        () => [...new Set(graduationMembers.map(member => member.course.code))].sort(),
        [graduationMembers],
    );
    const rulesQuery = useApiQuery(
        ['planning-rules', graduationCodes.join(',')],
        () => listPlanningRules(graduationCodes),
        { enabled: graduationCodes.length > 0 },
    );
    const ruleByCode = useMemo(
        () => new Map((rulesQuery.data ?? []).map(rule => [rule.course_code, rule])),
        [rulesQuery.data],
    );
    const missingKind = rulesQuery.isSuccess
        ? graduationCodes.filter(code => !ruleByCode.get(code)?.graduation_kind)
        : [];

    const saveKind = useApiMutation<unknown, { member: CurriculumCategoryMember; kind: GraduationKind | null }>({
        mutationFn: ({ member, kind }) => savePlanningRule(member.course_id, {
            graduation_kind: kind,
            summer_excluded: ruleByCode.get(member.course.code)?.summer_excluded ?? false,
        }),
        successMessage: 'Đã lưu loại học phần tốt nghiệp.',
        onSuccess: () => queryClient.invalidateQueries({ queryKey: ['planning-rules'] }),
    });

    const createCategory = useApiMutation({
        mutationFn: (payload: CurriculumCategoryPayload) => createCurriculumCategory(curriculumId, payload),
        successMessage: 'Đã tạo nhóm học phần.',
        onSuccess: () => {
            setOpen(false);
            form.resetFields();
            refresh();
        },
    });

    const updateCategory = useApiMutation({
        mutationFn: (input: { categoryId: string; payload: Partial<CurriculumCategoryPayload> }) =>
            updateCurriculumCategory(curriculumId, input.categoryId, input.payload),
        successMessage: 'Đã cập nhật nhóm học phần.',
        onSuccess: () => {
            setOpen(false);
            form.resetFields();
            refresh();
        },
    });

    const removeCategory = useApiMutation({
        mutationFn: (categoryId: string) => removeCurriculumCategory(curriculumId, categoryId),
        successMessage: 'Đã xoá nhóm học phần.',
        onSuccess: refresh,
    });

    const openCreate = () => {
        setEditingCategory(null);
        form.resetFields();
        setOpen(true);
    };

    const openEdit = (category: CurriculumCategory) => {
        setEditingCategory(category);
        form.resetFields();
        form.setFieldsValue({
            name: category.name,
            code: category.code,
            course_ids: category.members.map(member => member.course_id),
        });
        setOpen(true);
    };

    const submit = (values: CurriculumCategoryPayload) => {
        const payload: CurriculumCategoryPayload = {
            name: values.name.trim(),
            code: values.code?.trim().toUpperCase() || null,
            course_ids: values.course_ids ?? [],
        };

        if (editingCategory) {
            updateCategory.mutate({ categoryId: editingCategory.id, payload });
            return;
        }

        createCategory.mutate(payload);
    };

    const columns: ColumnsType<CurriculumCategory> = [
        {
            title: 'Tên nhóm',
            dataIndex: 'name',
            render: (name: string) => <Text strong>{name}</Text>,
        },
        {
            title: 'Loại / mã',
            key: 'kind',
            width: 230,
            render: (_value, category) => (
                <Space size={4} wrap>
                    <Tag color={KIND_COLOR[category.kind]}>{KIND_LABEL[category.kind]}</Tag>
                    {category.code && <Text type="secondary">{category.code}</Text>}
                </Space>
            ),
        },
        {
            title: 'Số môn',
            key: 'members',
            width: 110,
            align: 'center',
            render: (_value, category) => `${category.members.length} môn`,
        },
        {
            title: 'Hành động',
            key: 'actions',
            width: 190,
            render: (_value, category) => (
                <Space size={8}>
                    <ITextBtn size="small" icon={<LuPencil />} onClick={() => openEdit(category)}>
                        Sửa
                    </ITextBtn>

                    <Popconfirm
                        title="Xoá nhóm học phần?"
                        description="Chỉ xoá nhóm và các liên kết môn trong nhóm; môn của chương trình vẫn được giữ."
                        okText="Xoá"
                        cancelText="Huỷ"
                        okButtonProps={{ color: 'danger', variant: 'solid' }}
                        onConfirm={() => removeCategory.mutate(category.id)}
                    >
                        <ITextBtn
                            size="small"
                            color="danger"
                            icon={<LuTrash2 />}
                            loading={removeCategory.isPending && removeCategory.variables === category.id}
                        >
                            Xoá
                        </ITextBtn>
                    </Popconfirm>
                </Space>
            ),
        },
    ];

    const isEmpty = categories.length === 0 && !categoriesQuery.isLoading && !categoriesQuery.isError;

    return (
        <div className="stack">
            <div
                style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    gap: 12,
                    alignItems: 'center',
                    justifyContent: 'space-between',
                }}
            >
                <Text type="secondary">
                    Nhóm học phần chỉ mang tính mô tả: tên nhóm do bạn tự đặt theo từng chương trình,
                    không ràng buộc số môn hay số tín chỉ. Một môn có thể thuộc nhiều nhóm trong cùng
                    chương trình, và cùng một môn có thể mang tên nhóm khác nhau ở các chương trình khác nhau.
                </Text>

                <ISolidBtn icon={<LuPlus />} onClick={openCreate}>Tạo nhóm học phần</ISolidBtn>
            </div>

            {categoriesQuery.isError && (
                <Alert
                    type="error"
                    showIcon
                    title="Không tải được danh sách nhóm học phần"
                    description={categoriesQuery.error?.message ?? 'Vui lòng tải lại trang để thử lại.'}
                />
            )}

            {missingKind.length > 0 && (
                <Alert
                    type="warning"
                    showIcon
                    title={`${missingKind.length} môn trong khối Tốt nghiệp chưa có loại học phần tốt nghiệp: ${missingKind.join(', ')}`}
                    description="Trang Phân tích học tập và Gợi ý học phần của sinh viên theo CTĐT này sẽ báo lỗi cho tới khi khai báo. Mở rộng khối Tốt nghiệp để chọn loại cho từng môn."
                />
            )}

            {isEmpty && (
                <EmptyState
                    title="Chương trình chưa có nhóm học phần"
                    description="Tạo nhóm như “Kinh tế - Chính trị - Xã hội - Luật” rồi gán các môn của chương trình vào nhóm. Một môn có thể nằm trong nhiều nhóm."
                    action={<ISolidBtn icon={<LuPlus />} onClick={openCreate}>Tạo nhóm học phần</ISolidBtn>}
                />
            )}

            {!isEmpty && !categoriesQuery.isError && (
                <ITable<CurriculumCategory>
                    syncLocation={false}
                    showIndex={false}
                    columns={columns}
                    dataSource={categories}
                    rowKey="id"
                    pagination={false}
                    loading={categoriesQuery.isLoading}
                    emptyText="Chương trình chưa có nhóm học phần"
                    expandable={{
                        expandedRowRender: category => (category.members.length === 0
                            ? <Text type="secondary">Nhóm chưa có môn nào.</Text>
                            : (
                                <ol style={{ margin: 0, paddingLeft: 24 }}>
                                    {[...category.members]
                                        .sort((a, b) => a.course.code.localeCompare(b.course.code))
                                        .map(member => (
                                            <li key={member.course_id} style={{ padding: '2px 0' }}>
                                                <Text strong>{member.course.code}</Text>
                                                {` · ${member.course.name} `}
                                                <Text type="secondary">({member.course.credits} TC)</Text>
                                                {category.kind === 'graduation' && (
                                                    <Select<GraduationKind>
                                                        size="small"
                                                        allowClear
                                                        aria-label={`Loại học phần tốt nghiệp của ${member.course.code}`}
                                                        placeholder="Chọn loại học phần tốt nghiệp"
                                                        status={rulesQuery.isSuccess && !ruleByCode.get(member.course.code)?.graduation_kind ? 'warning' : undefined}
                                                        loading={rulesQuery.isFetching}
                                                        disabled={saveKind.isPending}
                                                        value={ruleByCode.get(member.course.code)?.graduation_kind ?? undefined}
                                                        options={GRADUATION_KIND_OPTIONS}
                                                        onChange={kind => saveKind.mutate({ member, kind: kind ?? null })}
                                                        style={{ minWidth: 240, marginLeft: 12 }}
                                                    />
                                                )}
                                            </li>
                                        ))}
                                </ol>
                            )),
                    }}
                />
            )}

            <Modal
                open={open}
                title={editingCategory ? 'Sửa nhóm học phần' : 'Tạo nhóm học phần'}
                okText={editingCategory ? 'Lưu' : 'Tạo nhóm'}
                cancelText="Huỷ"
                confirmLoading={createCategory.isPending || updateCategory.isPending}
                forceRender
                onCancel={() => setOpen(false)}
                onOk={() => form.submit()}
            >
                {courseOptions.length === 0 && coursesQuery.isSuccess && (
                    <Alert
                        type="info"
                        showIcon
                        title="Chương trình chưa có môn học"
                        description="Thêm môn ở tab “Môn trong CTĐT” trước khi gán môn cho nhóm."
                        style={{ marginBottom: 16 }}
                    />
                )}

                <Form<CurriculumCategoryPayload>
                    form={form}
                    layout="vertical"
                    initialValues={{ course_ids: [] }}
                    onFinish={submit}
                >
                    <FormField
                        name="name"
                        label="Tên nhóm học phần"
                        placeholder="Kinh tế - Chính trị - Xã hội - Luật"
                        hint="Tên do bạn tự đặt, không giới hạn theo danh sách cố định."
                        rules={[
                            { required: true, whitespace: true, message: 'Nhập tên nhóm học phần.' },
                            { max: 255, message: 'Tên nhóm tối đa 255 ký tự.' },
                        ]}
                    />

                    <FormField
                        name="code"
                        label="Mã khối myBK"
                        placeholder="TOTNGHIEP"
                        hint="Mã quyết định loại khối: CC_GDTC, CC_GDQP, DIEUKIEN_TOTNGHIEP = điều kiện tốt nghiệp (quản lý ở tab Điều kiện tốt nghiệp); TOTNGHIEP = tốt nghiệp; CHUYENNGANH = chuyên ngành; mã khác hoặc trống = khối thường."
                        rules={[{ pattern: /^[A-Za-z0-9_]{1,40}$/, message: 'Chỉ dùng chữ, số và dấu gạch dưới.' }]}
                    />

                    <Form.Item
                        name="course_ids"
                        label="Môn trong nhóm"
                        extra="Chỉ chọn được môn đã có trong chương trình; một môn có thể nằm trong nhiều nhóm. Lưu nhóm sẽ thay toàn bộ danh sách môn của nhóm."
                    >
                        <Select
                            mode="multiple"
                            allowClear
                            placeholder="Chọn môn cho nhóm"
                            showSearch={{ optionFilterProp: 'label' }}
                            options={courseOptions}
                            loading={coursesQuery.isLoading}
                            style={{ width: '100%' }}
                        />
                    </Form.Item>
                </Form>
            </Modal>
        </div>
    );
};

export default CategoriesTab;
