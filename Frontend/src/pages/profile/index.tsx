import { Alert, Card, Descriptions, Form, Input, Select } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { ISolidBtn, PageHeader, TablePageSkeleton } from '@/components';
import { listAllCurricula, listSpecializations } from '@/apis/curriculum';
import { getMyProfile, saveMyProfile } from '@/apis/student';
import { useApiMutation, useApiQuery, useCurrentUser } from '@/hooks';
import { ROLE, ROLE_LABEL, type StudentProfile, type StudentProfilePayload } from '@/types';
import CurriculumPicker from './CurriculumPicker';

const AcademicSettings = ({ profile }: { profile: StudentProfile }) => {
    const queryClient = useQueryClient();
    const specializations = useApiQuery(
        ['curricula', profile.curriculum_id, 'specializations'],
        () => listSpecializations(profile.curriculum_id, false),
    );
    const save = useApiMutation<StudentProfile, StudentProfilePayload>({
        mutationFn: saveMyProfile,
        successMessage: 'Đã lưu hồ sơ học tập.',
        onSuccess: result => {
            queryClient.setQueryData(['my-profile'], result);
        },
    });

    return (
        <Card title="Thông tin học tập">
            <Form<StudentProfilePayload>
                layout="vertical"
                initialValues={profile}
                onFinish={values => save.mutate({
                    specialization_id: values.specialization_id ?? null,
                    current_semester: values.current_semester?.trim() || null,
                })}
            >
                <Form.Item name="specialization_id" label="Chuyên ngành">
                    <Select
                        allowClear
                        disabled={specializations.isError}
                        loading={specializations.isLoading}
                        options={specializations.data?.map(item => ({ value: item.id, label: item.name }))}
                        placeholder="Chọn chuyên ngành"
                    />
                </Form.Item>
                {specializations.isError && <Alert type="error" title="Không tải được danh sách chuyên ngành." />}
                <Form.Item
                    name="current_semester"
                    label="Học kỳ hiện tại"
                    rules={[{ pattern: /^[1-9][0-9][123]$/, message: 'Nhập mã học kỳ myBK, ví dụ 261.' }]}
                >
                    <Input inputMode="numeric" maxLength={3} placeholder="Ví dụ 261" />
                </Form.Item>
                <ISolidBtn htmlType="submit" loading={save.isPending}>Lưu thông tin học tập</ISolidBtn>
            </Form>
        </Card>
    );
};

const ProfilePage = () => {
    const user = useCurrentUser();
    const isStudent = user?.role === ROLE.STUDENT;
    const profile = useApiQuery(['my-profile'], getMyProfile, { enabled: isStudent });
    const curricula = useApiQuery(['curricula', 'profile-options'], () => listAllCurricula(), { enabled: isStudent });

    if (profile.isLoading) return <TablePageSkeleton rows={5} />;

    return (
        <section>
            <PageHeader title="Hồ sơ cá nhân" />
            <div className="stack">
                {isStudent && (
                    <Card title="Chương trình đào tạo">
                        {profile.isError || curricula.isError ? (
                            <Alert type="error" title="Không tải được hồ sơ hoặc danh sách chương trình đào tạo." />
                        ) : (
                            <CurriculumPicker
                                value={profile.data?.curriculum_id ?? null}
                                curricula={curricula.data ?? []}
                                loading={curricula.isLoading}
                            />
                        )}
                    </Card>
                )}
                {isStudent && profile.data && (
                    <AcademicSettings key={profile.data.curriculum_id} profile={profile.data} />
                )}
                <Card title="Tài khoản đăng nhập">
                    <Descriptions column={{ xs: 1, sm: 2 }} size="middle">
                        <Descriptions.Item label="Email">{user?.email ?? '—'}</Descriptions.Item>
                        <Descriptions.Item label="Vai trò">{user ? ROLE_LABEL[user.role] : '—'}</Descriptions.Item>
                    </Descriptions>
                </Card>
            </div>
        </section>
    );
};

export default ProfilePage;
