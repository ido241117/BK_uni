import { useMemo, useState } from 'react';
import { Alert, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQueryClient } from '@tanstack/react-query';
import { LuPencil, LuPlus, LuTrash2 } from 'react-icons/lu';
import { EmptyState, FormField, ISolidBtn, ITable, ITextBtn } from '@/components';
import {
    createSpecialization,
    createSpecializationGroup,
    listCourseGroups,
    listSpecializations,
    removeCourseGroup,
    removeSpecialization,
    updateCourseGroup,
    updateSpecialization,
} from '@/apis/curriculum';
import { useApiMutation, useApiQuery } from '@/hooks';
import {
    COURSE_GROUP_SCOPE,
    type CourseGroup,
    type CurriculumSpecialization,
    type CurriculumSpecializationPayload,
} from '@/types';
import type { CurriculumTabProps } from '../types';

const { Text } = Typography;

type GroupValues = {
    parent_group_id: string;
    name: string;
    required_count: number | null;
    required_credits: number | null;
    course_ids: string[];
};

/** Đang sửa khối có sẵn, hoặc tạo khối mới cho một chuyên ngành. */
type GroupEditor = { specialization: CurriculumSpecialization; group: CourseGroup | null };

const requirement = (group: CourseGroup) => [
    group.required_count !== null ? `${group.required_count} môn` : null,
    group.required_credits !== null ? `${group.required_credits} TC` : null,
].filter(Boolean).join(' / ') || '—';

/**
 * Chuyên ngành của CTĐT và các khối chuyên ngành: mỗi khối thu hẹp một khối tự chọn gốc (`listed`),
 * chỉ chứa môn của khối gốc và không cộng thêm tín chỉ tốt nghiệp.
 */
const SpecializationsTab = ({ curriculumId }: CurriculumTabProps) => {
    const queryClient = useQueryClient();
    const [specForm] = Form.useForm<CurriculumSpecializationPayload>();
    const [groupForm] = Form.useForm<GroupValues>();
    const [specEditor, setSpecEditor] = useState<{ spec: CurriculumSpecialization | null } | null>(null);
    const [groupEditor, setGroupEditor] = useState<GroupEditor | null>(null);

    const specsQuery = useApiQuery(['curriculum-specializations', curriculumId], () => listSpecializations(curriculumId, true));
    const groupsQuery = useApiQuery(['curriculum-groups', curriculumId], () => listCourseGroups(curriculumId));
    const specs = specsQuery.data ?? [];
    const allGroups = useMemo(() => groupsQuery.data ?? [], [groupsQuery.data]);
    const groupById = useMemo(() => new Map(allGroups.map(group => [group.id, group])), [allGroups]);
    const rootGroups = allGroups.filter(group => group.specialization_id === null && group.pool_scope === COURSE_GROUP_SCOPE.LISTED);
    // Khối chuyên ngành lấy từ danh sách nhóm đầy đủ (có thành viên), lọc theo chuyên ngành.
    const groupsOf = (specId: string) => allGroups.filter(group => group.specialization_id === specId);

    const refresh = async () => { await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['curriculum-specializations', curriculumId] }),
        queryClient.invalidateQueries({ queryKey: ['curriculum-groups', curriculumId] }),
    ]); };

    const saveSpec = useApiMutation<unknown, CurriculumSpecializationPayload>({
        mutationFn: payload => (specEditor?.spec
            ? updateSpecialization(curriculumId, specEditor.spec.id, payload)
            : createSpecialization(curriculumId, payload)),
        successMessage: specEditor?.spec ? 'Đã cập nhật chuyên ngành.' : 'Đã tạo chuyên ngành.',
        onSuccess: async () => { setSpecEditor(null); await refresh(); },
    });
    const removeSpec = useApiMutation<unknown, string>({
        mutationFn: id => removeSpecialization(curriculumId, id),
        successMessage: 'Đã xoá chuyên ngành.',
        onSuccess: () => refresh(),
    });
    const saveGroup = useApiMutation<unknown, GroupValues>({
        mutationFn: values => {
            const base = {
                name: values.name.trim(),
                required_count: values.required_count ?? null,
                required_credits: values.required_credits ?? null,
                course_ids: values.course_ids ?? [],
            };
            const editor = groupEditor!;
            if (editor.group) return updateCourseGroup(curriculumId, editor.group.id, base);
            const parent = groupById.get(values.parent_group_id)!;
            return createSpecializationGroup(curriculumId, {
                ...base,
                kind: parent.kind,
                pool_scope: COURSE_GROUP_SCOPE.LISTED,
                specialization_id: editor.specialization.id,
                parent_group_id: parent.id,
            });
        },
        successMessage: groupEditor?.group ? 'Đã cập nhật khối chuyên ngành.' : 'Đã tạo khối chuyên ngành.',
        onSuccess: async () => { setGroupEditor(null); await refresh(); },
    });
    const removeGroup = useApiMutation<unknown, string>({
        mutationFn: id => removeCourseGroup(curriculumId, id),
        successMessage: 'Đã xoá khối chuyên ngành.',
        onSuccess: () => refresh(),
    });

    const openSpec = (spec: CurriculumSpecialization | null) => {
        specForm.resetFields();
        specForm.setFieldsValue(spec ? { code: spec.code, name: spec.name, description: spec.description } : { code: '', name: '', description: null });
        setSpecEditor({ spec });
    };
    const openGroup = (specialization: CurriculumSpecialization, group: CourseGroup | null) => {
        groupForm.resetFields();
        if (group) {
            groupForm.setFieldsValue({
                parent_group_id: group.parent_group_id ?? undefined,
                name: group.name,
                required_count: group.required_count,
                required_credits: group.required_credits,
                course_ids: group.members.map(member => member.course_id),
            });
        }
        setGroupEditor({ specialization, group });
    };

    const parentId = Form.useWatch('parent_group_id', groupForm);
    const parent = parentId ? groupById.get(parentId) : undefined;
    const parentOptions = (parent?.members ?? []).map(member => ({
        value: member.course_id,
        label: `${member.course.code} · ${member.course.name} (${member.course.credits} TC)`,
    }));

    const groupColumns = (spec: CurriculumSpecialization): ColumnsType<CourseGroup> => [
        { title: 'Khối chuyên ngành', dataIndex: 'name', render: (name: string) => <Text strong>{name}</Text> },
        { title: 'Thu hẹp khối gốc', render: (_v, group) => groupById.get(group.parent_group_id ?? '')?.name ?? '—' },
        { title: 'Yêu cầu', width: 120, align: 'center', render: (_v, group) => <Tag>{requirement(group)}</Tag> },
        { title: 'Số môn', width: 90, align: 'center', render: (_v, group) => group.members.length },
        {
            title: 'Hành động', width: 170, render: (_v, group) => (
                <Space size={8}>
                    <ITextBtn size="small" icon={<LuPencil />} onClick={() => openGroup(spec, group)}>Sửa</ITextBtn>
                    <Popconfirm title="Xoá khối chuyên ngành?" okText="Xoá" cancelText="Huỷ" okButtonProps={{ danger: true }}
                        onConfirm={() => removeGroup.mutateAsync(group.id)}>
                        <ITextBtn size="small" color="danger" icon={<LuTrash2 />}
                            loading={removeGroup.isPending && removeGroup.variables === group.id}>Xoá</ITextBtn>
                    </Popconfirm>
                </Space>
            ),
        },
    ];

    const columns: ColumnsType<CurriculumSpecialization> = [
        { title: 'Mã', dataIndex: 'code', width: 110, render: (code: string) => <Text strong>{code}</Text> },
        { title: 'Tên chuyên ngành', dataIndex: 'name' },
        { title: 'Khối', width: 80, align: 'center', render: (_v, spec) => groupsOf(spec.id).length },
        {
            title: 'Hành động', width: 290, render: (_v, spec) => (
                <Space size={8} wrap>
                    <ITextBtn size="small" icon={<LuPlus />} disabled={!rootGroups.length} onClick={() => openGroup(spec, null)}>Thêm khối</ITextBtn>
                    <ITextBtn size="small" icon={<LuPencil />} onClick={() => openSpec(spec)}>Sửa</ITextBtn>
                    <Popconfirm title={`Xoá chuyên ngành ${spec.code}?`} description="Các khối chuyên ngành của nó cũng bị xoá; sinh viên đang chọn sẽ mất chuyên ngành."
                        okText="Xoá" cancelText="Huỷ" okButtonProps={{ danger: true }} onConfirm={() => removeSpec.mutateAsync(spec.id)}>
                        <ITextBtn size="small" color="danger" icon={<LuTrash2 />}
                            loading={removeSpec.isPending && removeSpec.variables === spec.id}>Xoá</ITextBtn>
                    </Popconfirm>
                </Space>
            ),
        },
    ];

    const loading = specsQuery.isLoading || groupsQuery.isLoading;
    const isEmpty = !loading && !specsQuery.isError && specs.length === 0;

    return (
        <div className="stack">
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'space-between' }}>
                <Text type="secondary">
                    Khối chuyên ngành thu hẹp một nhóm tự chọn gốc: sinh viên theo chuyên ngành chỉ chọn trong các môn của khối này.
                </Text>
                <ISolidBtn icon={<LuPlus />} onClick={() => openSpec(null)}>Tạo chuyên ngành</ISolidBtn>
            </div>
            {(specsQuery.isError || groupsQuery.isError) && <Alert type="error" showIcon title="Không tải được chuyên ngành hoặc nhóm môn." />}
            {!loading && !rootGroups.length && (
                <Alert type="info" showIcon title="Chưa có nhóm tự chọn gốc dạng “trong danh sách” nên chưa tạo được khối chuyên ngành. Tạo ở tab Nhóm tự chọn." />
            )}
            {isEmpty ? (
                <EmptyState title="CTĐT chưa có chuyên ngành" description="Tạo chuyên ngành rồi thêm khối chuyên ngành cho nó."
                    action={<ISolidBtn icon={<LuPlus />} onClick={() => openSpec(null)}>Tạo chuyên ngành</ISolidBtn>} />
            ) : (
                <ITable<CurriculumSpecialization>
                    syncLocation={false}
                    showIndex={false}
                    rowKey="id"
                    columns={columns}
                    dataSource={specs}
                    pagination={false}
                    loading={loading}
                    expandable={{
                        expandedRowRender: spec => (groupsOf(spec.id).length
                            ? <ITable<CourseGroup> showIndex={false} syncLocation={false} rowKey="id" size="small" pagination={false}
                                columns={groupColumns(spec)} dataSource={groupsOf(spec.id)} />
                            : <Text type="secondary">Chưa có khối chuyên ngành.</Text>),
                    }}
                />
            )}

            <Modal open={!!specEditor} title={specEditor?.spec ? 'Sửa chuyên ngành' : 'Tạo chuyên ngành'}
                okText={specEditor?.spec ? 'Lưu' : 'Tạo'} cancelText="Huỷ" forceRender
                confirmLoading={saveSpec.isPending} onCancel={() => setSpecEditor(null)} onOk={() => specForm.submit()}>
                <Form<CurriculumSpecializationPayload> name="specialization" form={specForm} layout="vertical"
                    onFinish={values => saveSpec.mutate({ code: values.code.trim(), name: values.name.trim(), description: values.description?.trim() || null })}>
                    <FormField name="code" label="Mã chuyên ngành" placeholder="CNPM" inputProps={{ maxLength: 40 }}
                        rules={[{ required: true, whitespace: true, message: 'Nhập mã chuyên ngành.' }]} />
                    <FormField name="name" label="Tên chuyên ngành" placeholder="Công nghệ Phần mềm" inputProps={{ maxLength: 255 }}
                        rules={[{ required: true, whitespace: true, message: 'Nhập tên chuyên ngành.' }]} />
                    <Form.Item name="description" label="Mô tả">
                        <Input.TextArea rows={3} maxLength={1000} showCount />
                    </Form.Item>
                </Form>
            </Modal>

            <Modal open={!!groupEditor} forceRender width={640}
                title={(groupEditor?.group ? 'Sửa khối chuyên ngành' : 'Thêm khối chuyên ngành') + (groupEditor ? ` · ${groupEditor.specialization.name}` : '')}
                okText={groupEditor?.group ? 'Lưu' : 'Tạo khối'} cancelText="Huỷ"
                confirmLoading={saveGroup.isPending} onCancel={() => setGroupEditor(null)} onOk={() => groupForm.submit()}>
                <Form<GroupValues> name="specialization-group" form={groupForm} layout="vertical" initialValues={{ course_ids: [] }}
                    onValuesChange={changed => { if ('parent_group_id' in changed) groupForm.setFieldValue('course_ids', []); }}
                    onFinish={values => saveGroup.mutate(values)}>
                    <Form.Item name="parent_group_id" label="Khối gốc được thu hẹp"
                        extra={groupEditor?.group ? 'Không đổi được sau khi tạo; muốn đổi thì xoá và tạo lại khối.' : undefined}
                        rules={[{ required: true, message: 'Chọn khối gốc.' }]}>
                        <Select disabled={!!groupEditor?.group} showSearch={{ optionFilterProp: 'label' }}
                            options={rootGroups.map(group => ({ value: group.id, label: `${group.name} (${requirement(group)})` }))} />
                    </Form.Item>
                    <FormField name="name" label="Tên khối" inputProps={{ maxLength: 255 }}
                        placeholder={parent && groupEditor ? `${parent.name} - ${groupEditor.specialization.name}` : undefined}
                        rules={[{ required: true, whitespace: true, message: 'Nhập tên khối.' }]} />
                    <Space size={12} wrap>
                        <Form.Item name="required_count" label="Số môn cần"><InputNumber min={1} max={200} precision={0} /></Form.Item>
                        <Form.Item name="required_credits" label="Số tín chỉ cần"
                            dependencies={['required_count']}
                            extra={groupEditor?.group ? undefined : 'Bỏ trống cả hai = giữ yêu cầu của khối gốc.'}
                            rules={[({ getFieldValue }) => ({
                                // Khi tạo, backend tự kế thừa yêu cầu khối gốc nếu bỏ trống cả hai.
                                validator: (_r, value: number | null) => (groupEditor?.group && value == null && getFieldValue('required_count') == null
                                    ? Promise.reject(new Error('Nhập số môn hoặc số tín chỉ.'))
                                    : Promise.resolve()),
                            })]}>
                            <InputNumber min={1} max={200} precision={0} />
                        </Form.Item>
                    </Space>
                    <Form.Item name="course_ids" label="Môn của khối" extra="Chỉ chọn trong môn của khối gốc."
                        rules={[{ required: true, type: 'array', min: 1, message: 'Chọn ít nhất một môn.' }]}>
                        <Select mode="multiple" allowClear disabled={!parent} showSearch={{ optionFilterProp: 'label' }}
                            placeholder={parent ? 'Chọn môn' : 'Chọn khối gốc trước'} options={parentOptions} />
                    </Form.Item>
                </Form>
            </Modal>
        </div>
    );
};

export default SpecializationsTab;
