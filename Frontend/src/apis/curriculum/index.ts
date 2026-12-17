import { queryMethod } from '@/config/query-method';
import type {
    CourseGroup,
    CourseGroupMember,
    CourseGroupPayload,
    CourseRelation,
    CourseRelationsPayload,
    Curriculum,
    CurriculumCategory,
    CurriculumCategoryMember,
    CurriculumCategoryPayload,
    CurriculumCourse,
    CurriculumCoursePayload,
    CurriculumOpenedSemester,
    CurriculumPayload,
    CurriculumQueryParams,
    CurriculumRegulation,
    CurriculumSpecialization,
    CurriculumSpecializationPayload,
    OutlineDiscrepancyReport,
    SpecializationGroupPayload,
} from '@/types';

/* ------------------------------- Chương trình ------------------------------ */

export const listCurricula = (params: CurriculumQueryParams = {}) =>
    queryMethod.getPage<Curriculum>('/curricula', { params });

/** Mọi chương trình (backend giới hạn 100 bản ghi mỗi trang nên gọi lần lượt từng trang). */
export const listAllCurricula = async (params: Omit<CurriculumQueryParams, 'page' | 'take'> = {}) => {
    const items: Curriculum[] = [];
    for (let page = 1; ; page++) {
        const result = await listCurricula({ ...params, page, take: 100 });
        items.push(...result.items);
        if (!result.pagination.hasNextPage) return items;
    }
};

export const getCurriculum = (curriculumId: string) =>
    queryMethod.get<Curriculum>(`/curricula/${curriculumId}`);

export const createCurriculum = (payload: CurriculumPayload) =>
    queryMethod.post<Curriculum>('/curricula', payload);

export const updateCurriculum = (curriculumId: string, payload: Partial<CurriculumPayload>) =>
    queryMethod.patch<Curriculum>(`/curricula/${curriculumId}`, payload);

export const deleteCurriculum = (curriculumId: string) =>
    queryMethod.delete(`/curricula/${curriculumId}`);

/* ---------------------------- Môn trong chương trình ----------------------- */

export const listCurriculumCourses = (curriculumId: string) =>
    queryMethod.get<CurriculumCourse[]>(`/curricula/${curriculumId}/courses`);

/** Upsert: môn đã có trong chương trình thì cập nhật năm/kỳ khuyến nghị. */
export const upsertCurriculumCourse = (curriculumId: string, payload: CurriculumCoursePayload) =>
    queryMethod.post<CurriculumCourse>(`/curricula/${curriculumId}/courses`, payload);

export const updateCurriculumCourse = (
    curriculumId: string,
    courseId: string,
    payload: Partial<Pick<CurriculumCoursePayload, 'recommended_year' | 'recommended_term'>>,
) => queryMethod.patch<CurriculumCourse>(`/curricula/${curriculumId}/courses/${courseId}`, payload);

export const removeCurriculumCourse = (curriculumId: string, courseId: string) =>
    queryMethod.delete(`/curricula/${curriculumId}/courses/${courseId}`);

/* --------------------------------- Nhóm môn -------------------------------- */

export const listCourseGroups = (curriculumId: string) =>
    queryMethod.get<CourseGroup[]>(`/curricula/${curriculumId}/groups`);

export const createCourseGroup = (curriculumId: string, payload: CourseGroupPayload) =>
    queryMethod.post<CourseGroup>(`/curricula/${curriculumId}/groups`, payload);

export const updateCourseGroup = (
    curriculumId: string,
    groupId: string,
    payload: Partial<CourseGroupPayload>,
) => queryMethod.patch<CourseGroup>(`/curricula/${curriculumId}/groups/${groupId}`, payload);

export const removeCourseGroup = (curriculumId: string, groupId: string) =>
    queryMethod.delete(`/curricula/${curriculumId}/groups/${groupId}`);

export const listGroupMembers = (curriculumId: string, groupId: string) =>
    queryMethod.get<CourseGroupMember[]>(`/curricula/${curriculumId}/groups/${groupId}/members`);

export const replaceGroupMembers = (curriculumId: string, groupId: string, courseIds: string[]) =>
    queryMethod.put<CourseGroup>(`/curricula/${curriculumId}/groups/${groupId}/members`, {
        course_ids: courseIds,
    });

/* --------------------------- Nhóm học phần (mô tả) ------------------------- */

export const listCurriculumCategories = (curriculumId: string) =>
    queryMethod.get<CurriculumCategory[]>(`/curricula/${curriculumId}/categories`);

export const createCurriculumCategory = (curriculumId: string, payload: CurriculumCategoryPayload) =>
    queryMethod.post<CurriculumCategory>(`/curricula/${curriculumId}/categories`, payload);

export const updateCurriculumCategory = (
    curriculumId: string,
    categoryId: string,
    payload: Partial<CurriculumCategoryPayload>,
) => queryMethod.patch<CurriculumCategory>(`/curricula/${curriculumId}/categories/${categoryId}`, payload);

export const removeCurriculumCategory = (curriculumId: string, categoryId: string) =>
    queryMethod.delete(`/curricula/${curriculumId}/categories/${categoryId}`);

/** Gán một môn vào nhiều nhóm học phần (thay toàn bộ nhóm hiện có của môn). */
export const replaceCourseCategories = (curriculumId: string, courseId: string, categoryIds: string[]) =>
    queryMethod.put<CurriculumCategoryMember[]>(`/curricula/${curriculumId}/courses/${courseId}/categories`, {
        category_ids: categoryIds,
    });

/* -------------------------------- Chuyên ngành ----------------------------- */

export const listSpecializations = (curriculumId: string, includeGroups = true) =>
    queryMethod.get<CurriculumSpecialization[]>(`/curricula/${curriculumId}/specializations?include_groups=${includeGroups}`);

export const createSpecialization = (curriculumId: string, payload: CurriculumSpecializationPayload) =>
    queryMethod.post<CurriculumSpecialization>(`/curricula/${curriculumId}/specializations`, payload);

export const updateSpecialization = (
    curriculumId: string,
    specializationId: string,
    payload: Partial<CurriculumSpecializationPayload>,
) => queryMethod.patch<CurriculumSpecialization>(`/curricula/${curriculumId}/specializations/${specializationId}`, payload);

/** Xóa chuyên ngành kèm các khối chuyên ngành của nó. */
export const removeSpecialization = (curriculumId: string, specializationId: string) =>
    queryMethod.delete(`/curricula/${curriculumId}/specializations/${specializationId}`);

/** Tạo khối chuyên ngành (thu hẹp một khối gốc) qua `POST /groups`. */
export const createSpecializationGroup = (curriculumId: string, payload: SpecializationGroupPayload) =>
    queryMethod.post<CourseGroup>(`/curricula/${curriculumId}/groups`, payload);

/* ------------------------------- Học kỳ mở lớp ----------------------------- */

/** Học kỳ đã mở lớp của mọi môn trong chương trình (một lần gọi). */
export const listCurriculumOpenedSemesters = (curriculumId: string) =>
    queryMethod.get<CurriculumOpenedSemester[]>(`/curricula/${curriculumId}/opened-semesters`);

/* -------------------------------- Quan hệ môn ------------------------------ */

export const listCourseRelations = (curriculumId: string, courseId?: string) =>
    queryMethod.get<CourseRelation[]>(`/curricula/${curriculumId}/relations`, {
        params: courseId ? { course_id: courseId } : undefined,
    });

export const getDirectCourseRelations = (curriculumId: string, courseId: string) =>
    queryMethod.get<{
        in_curriculum: boolean;
        edges: { course: string; requires: string; type: CourseRelation['type'] }[];
        names: Record<string, string>;
    }>(`/curricula/${curriculumId}/courses/${courseId}/direct-relations`);

/** Thay quan hệ của một môn; trường không gửi thì giữ nguyên. */
export const replaceCourseRelations = (
    curriculumId: string,
    courseId: string,
    payload: CourseRelationsPayload,
) => queryMethod.put<CourseRelation[]>(`/curricula/${curriculumId}/courses/${courseId}/relations`, payload);

/* --------------------------------- Quy định -------------------------------- */

export const listRegulations = (curriculumId: string) =>
    queryMethod.get<CurriculumRegulation[]>(`/curricula/${curriculumId}/regulations`);

/* --------------------------- Đối chiếu với đề cương ------------------------- */

/** Chỉ admin; `semester` bỏ trống = học kỳ hiện tại. */
export const getOutlineDiscrepancies = (curriculumId: string, semester?: string) =>
    queryMethod.get<OutlineDiscrepancyReport>('/course-outlines/discrepancies', {
        params: { curriculum_id: curriculumId, ...(semester ? { semester } : {}) },
    });

