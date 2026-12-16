import { queryMethod } from '@/config/query-method';
import type {
    StudentCourse,
    StudentCourseStatus,
    StudentProfile,
    StudentProfilePayload,
} from '@/types';

/* --------------------------------- Hồ sơ ---------------------------------- */

/** `null` khi tài khoản chưa tạo hồ sơ (backend trả data: null, không phải 404). */
export const getMyProfile = () =>
    queryMethod.get<StudentProfile | null>('/student-profiles/me', { suppressGlobalErrorToast: true });

export const saveMyProfile = (payload: StudentProfilePayload) =>
    queryMethod.patch<StudentProfile>('/student-profiles/me', payload);

/* ---------------------------- Trạng thái môn học --------------------------- */

export const listMyCourses = () =>
    queryMethod.get<StudentCourse[]>('/student-courses/me');

/**
 * Khai nhiều môn một lần (nhập tiến độ ở trang Gợi ý); môn không gửi giữ nguyên.
 * `removeCourseIds`: môn bỏ khai báo. Trả toàn bộ trạng thái sau khi lưu.
 */
export const bulkUpsertMyCourses = (
    items: { course_id: string; status: StudentCourseStatus }[],
    removeCourseIds: string[] = [],
) =>
    queryMethod.put<StudentCourse[]>('/student-courses/me', {
        items,
        ...(removeCourseIds.length ? { remove_course_ids: removeCourseIds } : {}),
    });

export interface MybkExcelPreview {
    curriculum_id: string;
    warnings: string[];
    changes: {
        code: string;
        previous_status: StudentCourseStatus;
        status: StudentCourseStatus;
        score: string | null;
        letter_grade: string | null;
    }[];
}

const mybkExcelForm = (file: File, curriculumId?: string) => {
    const form = new FormData();
    form.append('file', file);
    if (curriculumId) form.append('curriculum_id', curriculumId);
    return form;
};

export const previewMybkExcel = (file: File) =>
    queryMethod.post<MybkExcelPreview>('/student-courses/me/mybk/preview', mybkExcelForm(file));

export const importMybkExcel = (file: File, curriculumId: string) =>
    queryMethod.post<{ written_courses: number; warnings: string[] }>(
        '/student-courses/me/mybk/import', mybkExcelForm(file, curriculumId),
    );
