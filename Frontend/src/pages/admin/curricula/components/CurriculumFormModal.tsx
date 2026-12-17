import { Checkbox, Form, InputNumber, Modal, Space } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { createCurriculum, updateCurriculum } from '@/apis/curriculum';
import { FormField } from '@/components';
import { useApiMutation } from '@/hooks';
import type { Curriculum, CurriculumPayload } from '@/types';

interface CurriculumFormModalProps {
    open: boolean;
    /** `null` = tạo mới. */
    curriculum: Curriculum | null;
    onClose: () => void;
    onSaved?: (curriculum: Curriculum) => void;
}

const CODE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;

/** Tạo/sửa thông tin chung của CTĐT; môn, khối, nhóm… sửa ở các tab của trang chi tiết. */
export default function CurriculumFormModal({ open, curriculum, onClose, onSaved }: CurriculumFormModalProps) {
    const queryClient = useQueryClient();
    const [form] = Form.useForm<CurriculumPayload>();
    const isEditing = curriculum !== null;

    const save = useApiMutation<Curriculum, CurriculumPayload>({
        mutationFn: payload => (curriculum ? updateCurriculum(curriculum.id, payload) : createCurriculum(payload)),
        successMessage: isEditing ? 'Đã cập nhật CTĐT.' : 'Đã tạo CTĐT.',
        onSuccess: async saved => {
            await queryClient.invalidateQueries({ queryKey: ['curricula'] });
            await queryClient.invalidateQueries({ queryKey: ['curriculum', saved.id] });
            onClose();
            onSaved?.(saved);
        },
    });

    const submit = (values: CurriculumPayload) => save.mutate({
        ...values,
        code: values.code.trim().toUpperCase(),
        name: values.name.trim(),
        specialization_required: values.specialization_required ?? false,
    });

    return (
        <Modal
            open={open}
            title={isEditing ? `Sửa CTĐT ${curriculum.code}` : 'Tạo chương trình đào tạo'}
            okText={isEditing ? 'Lưu' : 'Tạo CTĐT'}
            cancelText="Huỷ"
            confirmLoading={save.isPending}
            maskClosable={!save.isPending}
            onOk={() => form.submit()}
            onCancel={onClose}
            destroyOnHidden
        >
            <Form<CurriculumPayload>
                key={curriculum?.id ?? 'create'}
                form={form}
                layout="vertical"
                preserve={false}
                initialValues={curriculum
                    ? {
                        code: curriculum.code,
                        name: curriculum.name,
                        cohort: curriculum.cohort,
                        duration_years: curriculum.duration_years,
                        min_semester_credits: curriculum.min_semester_credits,
                        max_semester_credits: curriculum.max_semester_credits,
                        specialization_required: curriculum.specialization_required,
                    }
                    : {
                        cohort: new Date().getFullYear(),
                        duration_years: 4,
                        min_semester_credits: 14,
                        max_semester_credits: 24,
                        specialization_required: false,
                    }}
                onFinish={submit}
            >
                <FormField
                    name="code"
                    label="Mã CTĐT"
                    placeholder="CS-2027-KHMT"
                    hint="Chữ in hoa, số, dấu gạch ngang/gạch dưới; không trùng CTĐT khác."
                    inputProps={{ maxLength: 40 }}
                    rules={[
                        { required: true, whitespace: true, message: 'Nhập mã CTĐT.' },
                        { pattern: CODE_PATTERN, message: 'Chỉ dùng chữ, số, "-" và "_".' },
                    ]}
                />
                <FormField
                    name="name"
                    label="Tên CTĐT"
                    placeholder="Khoa học Máy tính (Computer Science) - khóa 2027"
                    inputProps={{ maxLength: 255 }}
                    rules={[{ required: true, whitespace: true, message: 'Nhập tên CTĐT.' }]}
                />
                <Space size={12} wrap>
                    <Form.Item name="cohort" label="Khóa" rules={[{ required: true, message: 'Nhập khóa.' }]}>
                        <InputNumber min={2000} max={2099} precision={0} style={{ width: 120 }} />
                    </Form.Item>
                    <Form.Item name="duration_years" label="Số năm đào tạo" rules={[{ required: true, message: 'Nhập số năm.' }]}>
                        <InputNumber min={1} max={8} precision={0} style={{ width: 140 }} />
                    </Form.Item>
                </Space>
                <Space size={12} wrap>
                    <Form.Item name="min_semester_credits" label="Tín chỉ tối thiểu / kỳ" rules={[{ required: true, message: 'Nhập số tín chỉ.' }]}>
                        <InputNumber min={0} max={60} precision={0} style={{ width: 170 }} />
                    </Form.Item>
                    <Form.Item
                        name="max_semester_credits"
                        label="Tín chỉ tối đa / kỳ"
                        dependencies={['min_semester_credits']}
                        rules={[
                            { required: true, message: 'Nhập số tín chỉ.' },
                            ({ getFieldValue }) => ({
                                validator: (_rule, value: number | null) => (value == null || value >= (getFieldValue('min_semester_credits') ?? 0)
                                    ? Promise.resolve()
                                    : Promise.reject(new Error('Phải lớn hơn hoặc bằng tối thiểu.'))),
                            }),
                        ]}
                    >
                        <InputNumber min={0} max={60} precision={0} style={{ width: 170 }} />
                    </Form.Item>
                </Space>
                <Form.Item name="specialization_required" valuePropName="checked" style={{ marginBottom: 0 }}>
                    <Checkbox>Sinh viên phải đạt đúng một chuyên ngành mới đủ điều kiện tốt nghiệp</Checkbox>
                </Form.Item>
            </Form>
        </Modal>
    );
}
