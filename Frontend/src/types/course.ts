import type { PageParams } from './common';

/** Thông tin môn tối thiểu mà các endpoint khác nhúng kèm. */
export interface CourseSummary {
    id: string;
    code: string;
    name: string;
    credits: number;
}

export type Course = CourseSummary;

export interface CourseOpenedSemester {
    course_id: string;
    semester_code: string;
}

export interface CourseQueryParams extends PageParams {
    search?: string;
}

export interface CoursePayload {
    code: string;
    name: string;
    credits: number;
}

export type GraduationKind = 'internship' | 'specialized_project' | 'thesis';

/** Cùng nhãn với trang Phân tích học tập (mốc tín chỉ QĐ 285). */
export const GRADUATION_KIND_LABEL: Record<GraduationKind, string> = {
    internship: 'Thực tập tốt nghiệp',
    specialized_project: 'Đồ án chuyên ngành',
    thesis: 'Luận văn / Đồ án tốt nghiệp',
};

/** Quy tắc xếp lịch của một môn. Môn thuộc khối Tốt nghiệp bắt buộc có `graduation_kind`. */
export interface CoursePlanningRule {
    course_code: string;
    graduation_kind: GraduationKind | null;
    summer_excluded: boolean;
}
