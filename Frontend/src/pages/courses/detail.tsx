import { Alert, Card, Space, Spin, Tabs, Tag, Typography } from 'antd';
import { useMemo } from 'react';
import { useParams } from 'react-router';
import { PageHeader } from '@/components';
import { getCourseByCode, getOpenedSemesters } from '@/apis/course';
import { getCurriculum, listCourseRelations, listCurriculumCategories, listCurriculumCourses } from '@/apis/curriculum';
import { getCourseOutlineByCode } from '@/apis/outline';
import { getMyProfile, listMyCourses } from '@/apis/student';
import { useApiQuery, useCurrentRole } from '@/hooks';
import OpenedSemesterChart from './components/OpenedSemesterChart';
import { PhysicalEducationCourses } from './components/PhysicalEducationCourses';
import { isGenericPhysicalEducation } from './physical-education';
import { CourseOutlineSection, type CurriculumRelationView, type RelationGraph } from './components/outline/CourseOutlineSection';
import {
    ROLE,
    STUDENT_COURSE_STATUS_COLOR as STATUS_COLOR,
    STUDENT_COURSE_STATUS_LABEL,
} from '@/types';

const { Paragraph, Text } = Typography;

const CourseDetailPage = () => {
    const { code = '' } = useParams<{ code: string }>();
    const role = useCurrentRole();
    const isStudent = role === ROLE.STUDENT;
    // Không có nút Quay lại / Danh sách môn (bỏ 30/11): người dùng về bằng nút back của trình duyệt.

    const courseQuery = useApiQuery(['course', code], () => getCourseByCode(code), {
        enabled: Boolean(code),
        retry: false,
    });
    const course = courseQuery.data;

    // Đề cương nằm riêng khỏi danh mục môn: môn chưa có trong danh mục vẫn có thể có đề cương.
    const outlineQuery = useApiQuery(['course-outline-by-code', code.toUpperCase()], () => getCourseOutlineByCode(code), {
        enabled: Boolean(code),
    });
    const outline = outlineQuery.data ?? null;

    const semestersQuery = useApiQuery(
        ['course', course?.id, 'opened-semesters'],
        () => getOpenedSemesters(course!.id),
        { enabled: Boolean(course?.id) },
    );

    const myCoursesQuery = useApiQuery(
        ['student-courses'],
        listMyCourses,
        { enabled: isStudent },
    );

    // Nhóm học phần và điều kiện môn là dữ liệu theo chương trình của sinh viên, không nằm trên môn dùng chung.
    const profileQuery = useApiQuery(['my-profile'], getMyProfile, { enabled: isStudent });
    const curriculumId = profileQuery.data?.curriculum_id ?? undefined;
    const categoriesQuery = useApiQuery(
        ['curriculum-categories', curriculumId],
        () => listCurriculumCategories(curriculumId!),
        { enabled: isStudent && Boolean(curriculumId) },
    );
    const curriculumQuery = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId!), {
        enabled: isStudent && Boolean(curriculumId),
    });
    // Cả đồ thị quan hệ của chương trình (một lần gọi) để vẽ chuỗi điều kiện nhiều bậc, không chỉ bậc kề.
    const relationsQuery = useApiQuery(
        ['curriculum-relations', curriculumId],
        () => listCourseRelations(curriculumId!),
        { enabled: isStudent && Boolean(curriculumId) },
    );
    // Tên môn cho các nút trong cây (dùng chung cache với trang Chương trình đào tạo).
    const curriculumCoursesQuery = useApiQuery(
        ['curriculum-courses', curriculumId],
        () => listCurriculumCourses(curriculumId!),
        { enabled: isStudent && Boolean(curriculumId) },
    );

    const categoryNames = useMemo(() => {
        if (!course) return [];
        return (categoriesQuery.data ?? [])
            .filter(category => category.members.some(member => member.course_id === course.id))
            .map(category => category.name);
    }, [categoriesQuery.data, course]);

    const courseId = course?.id;
    const relations = relationsQuery.data;
    const curriculumRelations = useMemo<CurriculumRelationView[] | undefined>(() => {
        if (!isStudent || !curriculumId || !relations) return undefined;
        return relations
            .filter(relation => relation.course_id === courseId)
            .map(relation => ({ related_course_code: relation.related_course_code.toUpperCase(), type: relation.type }));
    }, [isStudent, curriculumId, relations, courseId]);
    const relationGraph = useMemo<RelationGraph | undefined>(() => {
        if (!isStudent || !curriculumId || !relations) return undefined;
        const names: Record<string, string> = {};
        for (const item of curriculumCoursesQuery.data ?? []) names[item.course.code.toUpperCase()] = item.course.name;
        return {
            edges: relations.map(relation => ({
                course: relation.course_code.toUpperCase(),
                requires: relation.related_course_code.toUpperCase(),
                type: relation.type,
            })),
            names,
        };
    }, [isStudent, curriculumId, relations, curriculumCoursesQuery.data]);

    const currentStatus = myCoursesQuery.data?.find(item => item.course_id === course?.id);

    if (courseQuery.isLoading || outlineQuery.isLoading) {
        return <div style={{ display: 'grid', placeItems: 'center', minHeight: '40vh' }}><Spin size="large" /></div>;
    }

    if (!course && !outline) {
        return (
            <Alert
                type="error"
                showIcon
                title="Không tìm thấy môn học"
                description={`Không có môn học hay đề cương nào với mã "${code}".`}
            />
        );
    }

    const semesters = semestersQuery.data ?? [];
    const openedSemesters = semestersQuery.isLoading
        ? <Spin />
        : semesters.length === 0
            ? <Paragraph type="secondary">Môn học chưa được mở ở học kỳ nào.</Paragraph>
            : <OpenedSemesterChart semesterCodes={semesters.map(semester => semester.semester_code)} />;
    const displayCode = course?.code ?? outline!.course_code;
    const displayName = course?.name ?? outline?.selected?.name_vi ?? outline?.versions.at(-1)?.name_vi ?? '';
    const credits = course?.credits ?? outline?.selected?.credits ?? outline?.versions.at(-1)?.credits;
    // Tên trong danh mục thường là "Tên Việt / English name": tách để tên tiếng Anh làm phụ đề.
    const [nameVi, ...nameRest] = displayName.split(' / ');
    const nameEn = nameRest.join(' / ') || outline?.selected?.name_en || null;
    const noOutline = (
        <Paragraph type="secondary" style={{ margin: 0 }}>
            {outlineQuery.isError ? 'Không tải được đề cương.' : 'Môn học này chưa có đề cương trong hệ thống.'}
        </Paragraph>
    );
    // GDTC 1/2 (PE1003/PE1005) là mã chung: thêm tab liệt kê các học phần thể chất thực tế được học.
    const peTabs = isGenericPhysicalEducation(displayCode)
        ? [{
            key: 'physical-education',
            label: 'Các môn thể chất',
            children: <PhysicalEducationCourses statuses={isStudent ? myCoursesQuery.data ?? [] : undefined} />,
        }]
        : [];

    return (
        <section>
            <PageHeader
                title={`${displayCode} · ${displayName}`}
                subtitle={outline ? 'Thông tin môn học, đề cương và các học kỳ đã mở.' : 'Thông tin môn học và các học kỳ đã mở.'}
            />

            <Space orientation="vertical" size={16} style={{ width: '100%' }}>
                {!course && (
                    <Alert type="info" showIcon title="Môn chưa có trong danh mục môn học của hệ thống" description="Chỉ có đề cương nhập từ myBK; chưa xếp được vào chương trình hay khai trạng thái." />
                )}
                <Card>
                    <div className="course-hero">
                        <div className="course-hero-main">
                            <span className="course-hero-code">{displayCode}</span>
                            <div className="course-hero-name">{nameVi}</div>
                            {nameEn && <div className="course-hero-name-en">{nameEn}</div>}
                        </div>
                        {credits !== undefined && credits !== null && (
                            <div className="course-hero-credits">
                                <span className="course-hero-credits-value">{credits}</span>
                                <span className="course-hero-credits-label">tín chỉ</span>
                            </div>
                        )}
                    </div>
                    {course?.description && <Paragraph className="course-hero-description">{course.description}</Paragraph>}
                    {isStudent && course && (
                        <dl className="outline-facts-grid course-hero-facts">
                            <div>
                                <dt>Trạng thái học tập của tôi</dt>
                                <dd>
                                    {currentStatus
                                        ? (
                                            <Space size={8} wrap>
                                                <Tag color={STATUS_COLOR[currentStatus.status]} className="course-hero-status">
                                                    {STUDENT_COURSE_STATUS_LABEL[currentStatus.status]}
                                                </Tag>
                                                <Text type="secondary" className="course-hero-hint">Chỉnh sửa nhanh ở danh sách môn học.</Text>
                                            </Space>
                                        )
                                        : <Text type="secondary" className="course-hero-hint">Chưa khai báo — chọn trạng thái ở danh sách môn học.</Text>}
                                </dd>
                            </div>
                            <div>
                                <dt>Nhóm học phần</dt>
                                <dd>
                                    {categoryNames.length
                                        ? (
                                            <Space wrap size={[4, 4]}>
                                                {categoryNames.map(name => <Tag key={name} color="cyan">{name}</Tag>)}
                                            </Space>
                                        )
                                        : <Text type="secondary" className="course-hero-hint">Chưa xếp nhóm</Text>}
                                </dd>
                            </div>
                        </dl>
                    )}
                    {course && (
                        <div className="outline-facts-source course-hero-updated">
                            Cập nhật lần cuối {new Date(course.updated_at).toLocaleString('vi-VN')}
                        </div>
                    )}
                </Card>

                {outline && (
                    <CourseOutlineSection
                        key={outline.course_code}
                        data={outline}
                        curriculumRelations={curriculumRelations}
                        relationGraph={relationGraph}
                        curriculumCode={curriculumQuery.data?.code}
                        openedSemesters={course ? openedSemesters : undefined}
                        extraTabs={peTabs}
                    />
                )}

                {/* Không có đề cương nhưng là GDTC 1/2: gom đề cương trống, học kỳ đã mở và các môn thể chất vào một khung tab. */}
                {!outline && peTabs.length > 0 && (
                    <Card>
                        <Tabs
                            items={[
                                ...peTabs,
                                { key: 'outline', label: 'Đề cương', children: noOutline },
                                ...(course ? [{ key: 'opened', label: 'Học kỳ đã mở', children: openedSemesters }] : []),
                            ]}
                        />
                    </Card>
                )}

                {!outline && peTabs.length === 0 && <Card title="Đề cương môn học">{noOutline}</Card>}

                {/* Có đề cương thì "Học kỳ đã mở" là một tab trong khung đề cương; không có thì giữ thẻ riêng. */}
                {course && !outline && peTabs.length === 0 && <Card title="Học kỳ đã mở">{openedSemesters}</Card>}
            </Space>
        </section>
    );
};

export default CourseDetailPage;
